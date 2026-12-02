"""Builder domain service: model/version creation and publication workflow.

FR-002/FR-003/FR-014/FR-015 (specs/002-builder-modelli, riallineate 2026-09-15,
DEC-001-CONTESTO-SOSTITUISCE-UFFICIO): la struttura disponibile (tipologie,
profili, campi) si legge sempre dalla porta di discovery, mai direttamente
dalle tabelle catalogo; ogni scrittura e' autorizzata per il singolo contesto
del tipo documento target, mai sulla lista di permessi del principal gia'
appiattita su tutti i contesti del token.
"""

from __future__ import annotations

import uuid
import re
import unicodedata
from datetime import datetime, timezone

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.builder import repository as builder_repository
from app.builder import storico
from app.builder.audit import registra_evento
from app.builder.schemas import (
    CampoVersioneRequest,
    CreaEdizioneDerivataRequest,
    CreaModelloRequest,
    CreaVarianteRequest,
    FiltriModelli,
)
from app.catalog import repository as catalog_repository
from app.catalog.models import ModelloCampoRichiesto, ModelloDocumento, ModelloDocumentoVersione, TipoDocumento
from app.configurazione import repository as configurazione_repository
from app.common.errors import AuthorizationError, BuilderDomainError, DomainError, ErrorCode
from app.common.security import PrincipalGEMODO, ensure_roles, verify_scrittura_su_contesto, contesti_con_permesso, ROLE_GEMODO_MODELLI_GESTORE
from app.configurazione.security import ROLE_GEMODO_ADMIN
from app.core.settings import get_settings
from app.db.session import get_db
from app.discovery.configuration import discovery_per_tipo
from app.discovery.port import PortaDiscovery
from app.discovery.schemas import CatalogoDiscovery
# DEC-003-CORPO-DOCUMENTO-RIPIANIFICATO: il validatore del documento
# controllato e' di proprieta' della `009` e resta dove vive; `003` lo usa
# invece di riscriverlo. E' una dipendenza su una **regola**, non sui dati che
# il dominio persiste - quelli stanno in `app/documentale/schemas.py`.
from app.quality.document_model import (
    segnaposti_elemento,
    validate_document_model,
    violazioni_etichette,
    violazioni_ripetizioni,
    violazioni_struttura_blocchi,
)
from app.quality.errors import ContrattoNonValidoError
# Solo il renderer, mai lo storage: l'anteprima non e' una generazione (012 FR-010).
from app.generazione.renderer import InizioPagina, espandi_sezioni, render_documento, sostituisci_placeholder

TRANSIZIONI_VALIDE: dict[str, set[str]] = {
    "BOZZA": {"IN_REVISIONE"},
    "IN_REVISIONE": {"BOZZA", "APPROVATO"},
    "APPROVATO": {"PUBBLICATO"},
    "PUBBLICATO": {"ARCHIVIATO", "SOSPESO"},
    "SOSPESO": {"ARCHIVIATO"},
    "ARCHIVIATO": set(),
}


# 011 T054: il nome della dimensione del livello e' uniformato a quello della
# colonna che ha sostituito e del campo di contratto.
NOME_LIVELLO = "livello_professionale"

# Le due chiavi storiche dell'albero discovery e la dimensione che ne deriva.
# Sono un dettaglio del *formato* della risposta, non un elenco di dimensioni
# governate: ogni altra chiave con una lista diventa una dimensione senza che
# nessuno debba aggiungerla qui.
_CHIAVI_DIMENSIONE_STORICHE = {"lingue_possibili": "lingua", "livelli_possibili": NOME_LIVELLO}


def _ripetibili_della_versione(versione) -> dict[str, set[str]]:
    """Campo ripetibile -> codici dei suoi sotto-campi, dalla copia della versione (014)."""
    return {
        campo.codice: {sotto["codice"] for sotto in campo.sotto_campi}
        for campo in versione.campi if campo.sotto_campi
    }


def _campi_ripetibili(foglia) -> list:
    """I campi della foglia che si ripetono per elemento (014: le articolazioni)."""
    return [campo for campo in foglia.campi or () if campo.ripetibile]


def _campo_modello(sorgente, *, multiplo: bool) -> ModelloCampoRichiesto:
    """La copia di un campo della foglia nella versione.

    Per un campo ripetibile la copia porta anche i sotto-campi (014 FR-007), e
    nel modello multiplo e' sempre obbligatorio (FR-016c): la foglia lo dichiara
    facoltativo perche' vale anche per i bandi singoli, la versione multipla
    invece esiste proprio per stampare le articolazioni.
    """
    return ModelloCampoRichiesto(
        id=uuid.uuid4(),
        codice=sorgente.codice,
        etichetta=sorgente.etichetta,
        tipo_dato=sorgente.tipo,
        descrizione=sorgente.descrizione,
        obbligatorio=True if (multiplo and sorgente.ripetibile) else sorgente.obbligatorio,
        lingua=sorgente.lingua,
        ordine=sorgente.ordine,
        validazione=sorgente.validazione,
        sotto_campi=(
            [sotto.model_dump(mode="json", exclude_none=True) for sotto in sorgente.campi]
            if sorgente.ripetibile else None
        ),
    )


def _dimensioni_dichiarate(nodo) -> dict[str, tuple[str, ...]]:
    """Dimensioni e valori ammessi che una foglia dichiara.

    Legge le due chiavi storiche piu' qualunque altra chiave che porti una lista
    non vuota, perche' `NodoDiscovery` ha `extra="allow"`. E' lo stesso criterio
    di `IntegrazioniService._dimensioni_catalogo`, che era gia' generico: qui
    serve anche il valore, non solo il nome.
    """
    dichiarate: dict[str, tuple[str, ...]] = {}
    for chiave, nome in _CHIAVI_DIMENSIONE_STORICHE.items():
        valori = getattr(nodo, chiave, None)
        if valori:
            dichiarate[nome] = tuple(valori)
    for nome, valori in (nodo.model_extra or {}).items():
        if isinstance(valori, (list, tuple)) and valori and all(isinstance(v, str) for v in valori):
            dichiarate[nome] = tuple(valori)
    return dichiarate


def _dimensioni_dichiarate_ovunque(catalogo) -> set[str]:
    """Nomi di dimensione visti su almeno una foglia dell'albero."""
    nomi: set[str] = set()
    stack = list(catalogo.nodi)
    while stack:
        nodo = stack.pop()
        stack.extend(nodo.figli or ())
        if nodo.campi is not None:
            nomi.update(_dimensioni_dichiarate(nodo))
    return nomi


def _slug(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-") or "modello"


def _prossima_variante(esistenti: list[str]) -> str:
    """Il codice di variante che il sistema assegna (002 FR-019, T047).

    Il gestore scrive solo la nota: il codice viaggia verso GEBAN e nei log,
    quindi lo genera il sistema in maiuscolo e senza spazi. `STANDARD` e' il
    primo modello della categorizzazione; da li' in poi la numerazione conta
    **le varianti aggiunte**, quindi la prima dopo lo standard e' `VARIANTE_1`.

    Si numera a partire dal massimo gia' assegnato, non dal conteggio: un
    modello eliminato non deve far riusare un codice che potrebbe comparire in
    un log o in un documento gia' generato.
    """
    if not esistenti:
        return "STANDARD"
    numeri = [
        int(codice.removeprefix("VARIANTE_"))
        for codice in esistenti
        if codice.startswith("VARIANTE_") and codice.removeprefix("VARIANTE_").isdigit()
    ]
    return f"VARIANTE_{max(numeri, default=0) + 1}"


def _identita_modello(
    *,
    tipo: str,
    nodi,
    dimensioni: dict[str, str],
    modello_id: uuid.UUID,
    variante: str = "STANDARD",
    multiplo: bool = False,
) -> tuple[str, str]:
    """Codice e nome generati, distinti per ogni combinazione di dimensioni (011 FR-003).

    I valori entrano **in ordine alfabetico di nome dimensione**, non nell'ordine
    in cui l'integrazione li elenca: quell'ordine non e' garantito stabile dal
    contratto di discovery, quindi due creazioni identiche potrebbero altrimenti
    produrre codici diversi.

    I nomi umani di lingua e livello - "Italiano", "Livello VI", "Tutti i
    livelli" - sono spariti: esistevano solo per quelle due dimensioni, e per
    `area_geografica` non ci sarebbe stato nulla di simile. Tenerli avrebbe
    significato che due dimensioni hanno nomi belli e tutte le altre no, che e'
    il privilegio che 011 toglie.
    """
    valori = [dimensioni[nome] for nome in sorted(dimensioni)]
    # La variante entra nell'identita' solo quando c'e' davvero (002 FR-019):
    # aggiungere "-standard" a ogni modello renderebbe illeggibili i codici di
    # tutti per distinguere i pochi che hanno varianti.
    parti_variante = [] if variante == "STANDARD" else [variante]
    # 014: il singolo e il multiplo della stessa categorizzazione devono avere
    # codici e nomi diversi, a colpo d'occhio e per l'indice unico sul codice.
    parti_multiplo = ["MULTIPLO"] if multiplo else []
    # 018: 8 cifre esadecimali invece di 32, per un codice che si legge.
    # L'unicita' la verifica `_nuova_identita` contro i codici gia' assegnati.
    suffix = modello_id.hex[:8]
    prefix = _slug("-".join([tipo, *(n.codice for n in nodi), *valori, *parti_multiplo, *parti_variante]))
    codice = f"{prefix[:128 - len(suffix) - 1]}-{suffix}"
    # Una dimensione non valorizzata semplicemente non compare nel nome:
    # l'assenza e' l'informazione (FR-006), e non serve renderla con "tutti".
    etichetta_dimensioni = " - ".join(valori)
    parti_suffix = [
        p for p in (
            etichetta_dimensioni, *(["bando multiplo"] if multiplo else []), *parti_variante,
            f"{datetime.now(timezone.utc):%Y-%m-%d}",
        ) if p
    ]
    name_suffix = " - " + " - ".join(parti_suffix)
    descriptions = " - ".join(n.descrizione for n in nodi)
    return codice, f"{descriptions[:255 - len(name_suffix)]}{name_suffix}"


def _differenze_sezioni(
    prima: dict[str, tuple[int, object]], dopo: dict[str, tuple[int, object]],
) -> dict[str, object]:
    """Cosa ha cambiato un salvataggio del documento, sezione per sezione.

    Lo storico del modello deve poter dire "modificata la sezione Art. 3", non
    soltanto "documento salvato". `codici` resta per chi legge gli eventi di
    prima; le altre chiavi dicono cosa e' cambiato rispetto al salvataggio
    precedente. Un contenuto identico salvato di nuovo non e' una modifica.
    """
    comuni = prima.keys() & dopo.keys()
    return {
        "codici": list(dopo),
        "aggiunte": [codice for codice in dopo if codice not in prima],
        "modificate": [codice for codice in dopo if codice in comuni and prima[codice][1] != dopo[codice][1]],
        "rimosse": [codice for codice in prima if codice not in dopo],
        "riordinate": [c for c in comuni if prima[c][0] != dopo[c][0]] != [],
    }


class BuilderService:
    def __init__(self, db: Session, discovery: PortaDiscovery | None = None) -> None:
        self.db = db
        self.discovery = discovery

    def contesti(self, principal: PrincipalGEMODO) -> list[str]:
        return sorted(contesti_con_permesso(principal, ROLE_GEMODO_MODELLI_GESTORE,
                                           dict(principal.ruoli_contesto)))

    def lista(
        self,
        principal: PrincipalGEMODO,
        codice_contesto: str,
        *,
        offset: int,
        limit: int,
        filtri: FiltriModelli | None = None,
    ):
        verify_scrittura_su_contesto(principal, codice_contesto)
        return builder_repository.lista_modelli(
            self.db, codice_contesto, offset=offset, limit=limit,
            **(filtri.model_dump(exclude_none=True) if filtri is not None else {}),
        )

    def creatori(self, modelli: list[ModelloDocumento]) -> dict[uuid.UUID, str]:
        return storico.creatori(self.db, [modello.id for modello in modelli])

    def storico(self, principal: PrincipalGEMODO, modello_id: uuid.UUID):
        """Lo storico di un modello, anche eliminato: e' una lettura per l'amministratore."""
        ensure_roles(principal, (ROLE_GEMODO_ADMIN,))
        modello = builder_repository.get_modello(self.db, modello_id)
        if modello is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        interattivi = frozenset(get_settings().gemodo_allowed_interactive_clients)
        return modello, storico.storico_modello(self.db, modello.id, interattivi)

    def voci_filtro(self, principal: PrincipalGEMODO, codice_contesto: str) -> dict[str, list[str]]:
        verify_scrittura_su_contesto(principal, codice_contesto)
        return builder_repository.voci_filtro(self.db, codice_contesto)

    # Comportamento storico, usato solo come ripiego quando un tipo documento non
    # ha ancora una policy registrata: e' lo stesso che la migration 0018 scrive
    # per i tipi esistenti, quindi nulla cambia di nascosto. Una dimensione che
    # non compare qui resta richiesta, e la lettura delle policy la segnala.
    POLICY_DI_RIPIEGO = {"lingua": False, NOME_LIVELLO: True}

    @classmethod
    def _verifica_dimensione(cls, nome, valore, ammessi, policy):
        """Un valore assente e' ammesso solo se la policy consente il generico."""
        if valore is None:
            if policy.get(nome, cls.POLICY_DI_RIPIEGO.get(nome, False)):
                return
            raise BuilderDomainError(
                "DIMENSIONE_RICHIEDE_VALORE",
                f"La dimensione '{nome}' richiede un valore esplicito per questo tipo documento",
                status_code=400,
            )
        if valore not in (ammessi or ()):
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                f"Valore '{valore}' non disponibile per la dimensione '{nome}' nella categorizzazione scelta",
                status_code=400,
            )

    @classmethod
    def _verifica_dimensioni(cls, dimensioni: dict[str, str], dichiarate: dict[str, tuple[str, ...]], policy) -> None:
        """Enforcement su **tutte** le dimensioni dichiarate, non su due nomi (011 FR-002).

        Prima questo metodo veniva invocato esattamente due volte, con "lingua" e
        "livello" scritti a mano: una policy registrata su qualunque altra
        dimensione veniva salvata e poi ignorata, dando all'admin la falsa
        impressione di aver configurato qualcosa. Ora il ciclo copre tutte le
        dimensioni che la foglia dichiara.

        Il ciclo e' sulle dimensioni **dichiarate dalla foglia**, non sull'unione
        con le policy registrate. La policy vive sul tipo documento, ma l'albero
        puo' dichiarare dimensioni diverse su foglie diverse: pretendere un
        valore per una dimensione che questa foglia non ha renderebbe la
        creazione impossibile, perche' fornirlo violerebbe FR-006 e non fornirlo
        violerebbe la policy. Una policy non applicabile a questa foglia
        semplicemente non si applica.
        """
        for nome in sorted(dichiarate):
            cls._verifica_dimensione(nome, dimensioni.get(nome), dichiarate.get(nome), policy)
        # FR-006: nessun valore implicito, ma nemmeno valori inventati. Una
        # chiave che la foglia non dichiara non puo' essere registrata, altrimenti
        # il modello direbbe qualcosa che l'integrazione non ha mai dichiarato.
        for nome in sorted(set(dimensioni) - set(dichiarate)):
            raise BuilderDomainError(
                "DIMENSIONE_NON_DICHIARATA",
                f"La dimensione '{nome}' non e' dichiarata per la categorizzazione scelta",
                status_code=400,
            )

    def policy_dimensioni(self, principal: PrincipalGEMODO, codice_tipo_documento: str):
        tipo = self._resolve_tipo_documento(codice_tipo_documento)
        verify_scrittura_su_contesto(principal, tipo.codice_contesto)
        registrate = builder_repository.policy_dimensioni(self.db, tipo.id)
        nomi = {p.nome_dimensione for p in registrate}
        non_configurate = sorted(self._dimensioni_live(codice_tipo_documento, tipo) - nomi)
        tutte = nomi | set(non_configurate)
        conteggi = {
            nome: builder_repository.conta_modelli_pubblicati_con_dimensione(
                self.db, tipo.id, nome
            )
            for nome in tutte
        }
        # Quanti modelli pubblicati resterebbero senza valore ammesso se si
        # chiudesse il generico: la schermata lo mostra prima che l'admin lo
        # faccia, non dopo averglielo lasciato fare in silenzio.
        impatti = {
            nome: len(builder_repository.modelli_pubblicati_senza_dimensione(
                self.db, tipo.id, nome
            ))
            for nome in tutte
        }
        # La policy **effettiva**, non solo quella registrata. Dove non c'e' una
        # riga, la creazione di un modello applica comunque POLICY_DI_RIPIEGO
        # (`_verifica_dimensione`): se l'endpoint restituisse solo le righe
        # registrate, l'interfaccia dedurrebbe una regola diversa da quella che
        # l'API applica davvero - ed e' esattamente cosi' che il pulsante
        # "Crea modello derivato" spariva su un tipo documento senza policy,
        # mentre la derivazione sarebbe stata accettata.
        ripieghi = {
            nome: self.POLICY_DI_RIPIEGO.get(nome, False) for nome in non_configurate
        }
        return tipo, registrate, non_configurate, conteggi, impatti, ripieghi

    def _dimensioni_live(self, codice_tipo_documento: str, tipo) -> set[str]:
        """Le dimensioni che l'albero live dichiara, qualunque siano (011 FR-005).

        Sostituisce un `return {"lingua", "livello"}` scritto a mano, che era il
        motivo per cui una dimensione nuova non veniva nemmeno segnalata come
        priva di policy. L'albero e' gia' letto in modo generico: `NodoDiscovery`
        ha `extra="allow"`, quindi qualunque chiave con una lista di valori
        arriva fin qui senza che nessuno l'abbia prevista.
        """
        catalogo = self._catalogo(codice_tipo_documento, aggiornato=False, tipo=tipo)
        return set(_dimensioni_dichiarate_ovunque(catalogo))

    def dettaglio(self, principal: PrincipalGEMODO, modello_id: uuid.UUID) -> ModelloDocumento:
        modello = builder_repository.modello_con_campi(self.db, modello_id)
        if modello is None:
            raise DomainError("RISORSA_NON_TROVATA", "Risorsa non disponibile", status_code=404)
        verify_scrittura_su_contesto(principal, modello.tipo_documento.codice_contesto)
        return modello

    def dimensioni_non_disponibili(self, modello: ModelloDocumento) -> list[str]:
        """Segnala dimensioni storiche non piu' dichiarate dalla foglia live."""
        catalogo = self._catalogo(
            modello.tipo_documento.codice,
            aggiornato=True,
            tipo=modello.tipo_documento,
        )
        foglia = catalogo.indice_percorsi().get(tuple(modello.percorso_categorizzazione))
        dichiarate = set(_dimensioni_dichiarate(foglia)) if foglia is not None else set()
        return sorted(set(modello.dimensioni) - dichiarate)

    def _catalogo(self, codice: str, *, aggiornato: bool = False, tipo: TipoDocumento | None = None) -> CatalogoDiscovery:
        tipo = tipo if tipo is not None else self._resolve_tipo_documento(codice)
        porta = self.discovery if self.discovery is not None else discovery_per_tipo(self.db, tipo)
        return porta.catalogo_discovery(codice, forza_aggiornamento=aggiornato)

    def struttura_disponibile(self, principal: PrincipalGEMODO, codice_tipo_documento: str) -> CatalogoDiscovery:
        tipo = self._resolve_tipo_documento(codice_tipo_documento)
        verify_scrittura_su_contesto(principal, tipo.codice_contesto)
        return self._catalogo(codice_tipo_documento)

    def _tipo_per_integrazione(self, source, codice: str) -> TipoDocumento:
        """FR-024: al piu' un tipo non inattivo per (codice_contesto, codice).

        Riusa quello dell'integrazione, associa una configurazione amministrativa
        non ancora assegnata, rifiuta quella di un'altra integrazione.
        """
        esistenti = list(self.db.scalars(select(TipoDocumento).where(
            TipoDocumento.codice_contesto == source.codice_contesto,
            TipoDocumento.codice == codice,
            TipoDocumento.stato != "INATTIVA",
        ).with_for_update()))
        proprio = next((t for t in esistenti if t.integrazione_id == source.id), None)
        if proprio is not None:
            return proprio
        libero = next((t for t in esistenti if t.integrazione_id is None), None)
        if libero is not None:
            libero.integrazione_id = source.id
            self.db.flush()
            return libero
        if esistenti:
            raise DomainError(
                "TIPO_DOCUMENTO_ALTRA_INTEGRAZIONE",
                "Tipo documento gia' associato a un'altra integrazione dello stesso contesto",
                status_code=409,
            )
        # Persist only the document type identity, never the external tree.
        self.db.execute(insert(TipoDocumento).values(
            id=uuid.uuid4(), codice=codice, nome=codice, codice_contesto=source.codice_contesto,
            integrazione_id=source.id, stato="ATTIVA", spec_owner="specs/002-builder-modelli",
        ).on_conflict_do_nothing(constraint="uq_tipo_documento_integrazione_codice"))
        tipo = self.db.scalar(select(TipoDocumento).where(
            TipoDocumento.integrazione_id == source.id, TipoDocumento.codice == codice,
        ))
        # Un tipo nuovo nasce con le policy esplicite, come i tipi gia' esistenti
        # dopo la migration 0018: l'admin le rivede, non deve inventarle da zero.
        for nome, generico in self.POLICY_DI_RIPIEGO.items():
            builder_repository.salva_policy_dimensione(
                self.db, tipo_documento_id=tipo.id, nome_dimensione=nome,
                consente_valore_generico=generico,
                valore_default="IT" if nome == "lingua" else None,
                soggetto=None,
            )
        return tipo

    def crea_modello(self, principal: PrincipalGEMODO, request: CreaModelloRequest) -> ModelloDocumento:
        if request.integrazione_id is None:
            tipo = self._resolve_tipo_documento(request.codice_tipo_documento)
        else:
            source = configurazione_repository.integrazione(self.db, request.integrazione_id)
            if source is None:
                raise DomainError("RISORSA_NON_TROVATA", "Risorsa non disponibile", status_code=404)
            verify_scrittura_su_contesto(principal, source.codice_contesto)
            tipo = self._tipo_per_integrazione(source, request.codice_tipo_documento)
        verify_scrittura_su_contesto(principal, tipo.codice_contesto)

        indice = self._catalogo(request.codice_tipo_documento, aggiornato=True, tipo=tipo).indice_percorsi()

        def riferimenti(percorso: tuple[str, ...]) -> tuple[str, str | None]:
            nodi = [indice[percorso[:i]] for i in range(1, len(percorso) + 1)]
            categoria = next((n.codice for n in reversed(nodi) if n.tipo_livello == "profilo"), percorso[-1])
            tipologia = next((n.codice for n in nodi if n.tipo_livello == "tipologia"), None)
            return categoria, tipologia

        if request.percorso_categorizzazione is not None:
            percorso = tuple(request.percorso_categorizzazione)
            foglia = indice.get(percorso)
            if foglia is None or foglia.campi is None:
                raise BuilderDomainError(ErrorCode.CONTESTO_NON_VALIDO, "Percorso non disponibile o non foglia", status_code=404)
            categoria, tipologia = riferimenti(percorso)
            if ((request.codice_categoria is not None and request.codice_categoria != categoria)
                or (request.codice_tipologia is not None and request.codice_tipologia != tipologia)):
                raise BuilderDomainError(ErrorCode.CONTESTO_NON_VALIDO, "Codici incoerenti con il percorso scelto", status_code=400)
        else:
            candidati = [p for p, n in indice.items() if n.campi is not None
                         and riferimenti(p)[0] == request.codice_categoria
                         and (request.codice_tipologia is None or riferimenti(p)[1] == request.codice_tipologia)]
            if len(candidati) != 1:
                raise BuilderDomainError(
                    ErrorCode.CONTESTO_NON_VALIDO,
                    "Selezione ambigua: indicare il percorso completo" if candidati else "Categoria/tipologia non disponibile",
                    status_code=400 if candidati else 404,
                )
            percorso = candidati[0]
            categoria, tipologia = riferimenti(percorso)

        foglia = indice[percorso]
        # 014 FR-009a: il modello multiplo ha senso solo dove la foglia dichiara
        # qualcosa da ripetere.
        if request.multiplo and not _campi_ripetibili(foglia):
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                "La categorizzazione scelta non dichiara campi ripetibili: il modello multiplo non e' disponibile",
                status_code=400,
            )
        # DEC-002-POLICY: cosa rende due modelli distinti non e' piu' scritto qui,
        # ma dichiarato per nome di dimensione sul tipo documento.
        policy = {p.nome_dimensione: p.consente_valore_generico
                  for p in builder_repository.policy_dimensioni(self.db, tipo.id)}
        dimensioni = request.dimensioni_effettive()
        self._verifica_dimensioni(dimensioni, _dimensioni_dichiarate(foglia), policy)
        nodi = [indice[percorso[:i]] for i in range(1, len(percorso) + 1)]
        # Il lock sul tipo documento e' lo stesso che serializza le transizioni
        # di stato: la numerazione della variante si calcola sotto di lui,
        # altrimenti due creazioni simultanee leggono lo stesso massimo e
        # scelgono lo stesso codice (002 FR-019, T047).
        self.db.execute(select(TipoDocumento.id).where(TipoDocumento.id == tipo.id).with_for_update())
        variante = self._variante_per_slot(
            tipo_documento_id=tipo.id,
            percorso=list(percorso),
            dimensioni=dimensioni,
            nota=request.nota,
            multiplo=request.multiplo,
        )
        modello_id, codice, nome = self._nuova_identita(
            tipo.id,
            tipo=request.codice_tipo_documento,
            nodi=nodi,
            dimensioni=dimensioni,
            variante=variante,
            multiplo=request.multiplo,
        )

        modello = builder_repository.crea_modello(
            self.db,
            modello_id=modello_id,
            codice=codice,
            nome=nome,
            tipo_documento_id=tipo.id,
            codice_categoria=categoria,
            codice_tipologia=tipologia,
            percorso_categorizzazione=list(percorso),
            variante=variante,
            nota=request.nota,
            dimensioni=dimensioni,
            multiplo=request.multiplo,
        )
        registra_evento(
            self.db,
            tipo_evento="MODELLO_CREATO",
            principal=principal,
            modello_documento_id=modello.id,
            modello_versione_id=None,
            # Le dimensioni entrano nell'audit: erano ricavabili dalle due
            # colonne, che non esistono piu'. Senza, l'evento perderebbe la
            # categorizzazione del modello creato (Constitution V).
            payload_minimo={
                "codice": modello.codice,
                "codice_tipo_documento": request.codice_tipo_documento,
                "dimensioni": dimensioni,
                "multiplo": request.multiplo,
            },
        )
        self.db.commit()
        return modello

    def _variante_per_slot(
        self,
        *,
        tipo_documento_id: uuid.UUID,
        percorso: list[str],
        dimensioni: dict[str, str],
        nota: str | None,
        multiplo: bool = False,
    ) -> str:
        """Quale variante spetta a un modello nuovo su questa categorizzazione.

        Senza questo controllo due modelli sulla stessa categorizzazione
        nascevano entrambi `STANDARD` e alla pubblicazione il secondo
        archiviava il primo in silenzio. L'errore dice **quale** modello occupa
        gia' lo slot: e' l'informazione su cui il frontend costruisce la
        proposta di creare una variante, e senza il gestore vedrebbe solo un
        rifiuto senza sapere cosa ha davanti (002 FR-019, T043).
        """
        esistenti = builder_repository.modelli_sullo_slot(
            self.db,
            tipo_documento_id=tipo_documento_id,
            percorso_categorizzazione=percorso,
            dimensioni=dimensioni,
            multiplo=multiplo,
        )
        if not esistenti:
            return "STANDARD"
        if nota is None:
            occupante = esistenti[0]
            raise BuilderDomainError(
                "MODELLO_VARIANTE_RICHIESTA",
                "Esiste gia' un modello su questa categorizzazione: per affiancarne un altro "
                "indicare in cosa differisce",
                status_code=409,
                dettagli=[{
                    "modello_id": str(occupante.id),
                    "codice": occupante.codice,
                    "nome": occupante.nome,
                    "variante": occupante.variante,
                    "nota": occupante.nota,
                }],
            )
        if any((m.nota or "").strip().casefold() == nota.strip().casefold() for m in esistenti):
            raise BuilderDomainError(
                "MODELLO_VARIANTE_DUPLICATA",
                f"Esiste gia' una variante descritta come '{nota}' su questa categorizzazione",
                status_code=409,
            )
        return _prossima_variante([m.variante for m in esistenti])

    def _nuova_identita(self, tipo_documento_id: uuid.UUID, **identita) -> tuple[uuid.UUID, str, str]:
        """Id, codice e nome di un modello nuovo, con un codice mai assegnato nel tipo (018).

        Il codice porta solo 8 cifre dell'id: una coincidenza con un codice gia'
        esistente - anche di un modello eliminato, che lo conserva - e'
        rarissima ma possibile, e l'indice unico la rifiuterebbe. Si riprova
        con un altro id invece di trasformarla in un errore per chi crea.
        """
        for _ in range(8):
            modello_id = uuid.uuid4()
            codice, nome = _identita_modello(modello_id=modello_id, **identita)
            occupato = self.db.scalar(select(ModelloDocumento.id).where(
                ModelloDocumento.tipo_documento_id == tipo_documento_id,
                ModelloDocumento.codice == codice,
            ))
            if occupato is None:
                return modello_id, codice, nome
        raise RuntimeError("Nessun codice libero per il modello dopo 8 tentativi")

    def crea_variante(
        self,
        principal: PrincipalGEMODO,
        modello_id: uuid.UUID,
        request: CreaVarianteRequest,
    ) -> ModelloDocumento:
        """Una variante di un modello esistente (002 FR-019, T048).

        Eredita categorizzazione e dimensioni dall'origine: il gestore fornisce
        solo la nota. Non e' `crea_edizione_derivata`, che cambia il valore di
        una dimensione (tipicamente la lingua) e lascia invariata la variante.
        """
        origine = builder_repository.get_modello(self.db, modello_id)
        if origine is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        verify_scrittura_su_contesto(principal, origine.tipo_documento.codice_contesto)
        self.db.execute(select(TipoDocumento.id).where(
            TipoDocumento.id == origine.tipo_documento_id,
        ).with_for_update())
        self.db.refresh(origine)

        indice = self._catalogo(
            origine.tipo_documento.codice, aggiornato=True, tipo=origine.tipo_documento,
        ).indice_percorsi()
        percorso = tuple(origine.percorso_categorizzazione)
        foglia = indice.get(percorso)
        if foglia is None or foglia.campi is None:
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                "Il ramo del modello non e' piu' disponibile",
                status_code=404,
            )
        # La variante nasce da una **copia** dell'origine: e' lo stesso bando
        # con una differenza dichiarata, e si parte da li' per applicarla.
        # Crearla senza versione lasciava un modello che l'editor non poteva
        # modificare - nessuna bozza da aprire - cioe' una variante inservibile.
        sorgente = builder_repository.get_ultima_versione_con_campi(self.db, origine.id)
        if sorgente is None:
            raise BuilderDomainError(
                ErrorCode.MODELLO_VERSIONE_NON_TROVATO,
                "Il modello di origine non ha versioni da cui partire",
                status_code=409,
            )
        dimensioni = dict(origine.dimensioni)
        variante = self._variante_per_slot(
            tipo_documento_id=origine.tipo_documento_id,
            percorso=list(percorso),
            dimensioni=dimensioni,
            nota=request.nota,
            multiplo=origine.multiplo,
        )
        nodi = [indice[percorso[:i]] for i in range(1, len(percorso) + 1)]
        nuovo_id, codice, nome = self._nuova_identita(
            origine.tipo_documento_id,
            tipo=origine.tipo_documento.codice,
            nodi=nodi,
            dimensioni=dimensioni,
            variante=variante,
            multiplo=origine.multiplo,
        )
        try:
            modello = builder_repository.crea_modello(
                self.db,
                modello_id=nuovo_id,
                codice=codice,
                nome=nome,
                tipo_documento_id=origine.tipo_documento_id,
                codice_categoria=origine.codice_categoria,
                codice_tipologia=origine.codice_tipologia,
                percorso_categorizzazione=list(percorso),
                variante=variante,
                nota=request.nota,
                dimensioni=dimensioni,
                multiplo=origine.multiplo,
            )
        except IntegrityError as errore:
            # Il controllo applicativo non chiude la corsa fra due richieste
            # simultanee: l'indice parziale si', e qui diventa un 409 invece di
            # un 500 (stesso trattamento delle edizioni derivate, T040).
            self.db.rollback()
            raise BuilderDomainError(
                "MODELLO_VARIANTE_DUPLICATA",
                "Una variante con questa descrizione e' stata creata nel frattempo",
                status_code=409,
            ) from errore
        versione = builder_repository.crea_versione(
            self.db,
            modello_documento_id=modello.id,
            campi=builder_repository.clona_campi(sorgente),
            sezioni=builder_repository.clona_sezioni(sorgente),
            formato_documentale=sorgente.formato_documentale,
            struttura_documentale=sorgente.struttura_documentale,
        )
        registra_evento(
            self.db,
            tipo_evento="MODELLO_VARIANTE_CREATA",
            principal=principal,
            modello_documento_id=modello.id,
            modello_versione_id=versione.id,
            payload_minimo={
                "origine_modello_id": str(origine.id),
                "variante": variante,
                "dimensioni": dimensioni,
            },
        )
        self.db.commit()
        return modello

    def crea_edizione_derivata(
        self,
        principal: PrincipalGEMODO,
        modello_id: uuid.UUID,
        request: CreaEdizioneDerivataRequest,
    ) -> ModelloDocumento:
        origine = builder_repository.get_modello(self.db, modello_id)
        if origine is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        verify_scrittura_su_contesto(principal, origine.tipo_documento.codice_contesto)
        self.db.execute(select(TipoDocumento.id).where(
            TipoDocumento.id == origine.tipo_documento_id,
        ).with_for_update())
        self.db.refresh(origine)
        nome_dimensione, valore = request.dimensione_derivata()
        if origine.dimensioni.get(nome_dimensione) is None:
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                f"Il modello di origine non valorizza la dimensione '{nome_dimensione}': "
                "non c'e' un valore da cui derivare",
                status_code=400,
            )
        if valore == origine.dimensioni.get(nome_dimensione):
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                f"Il valore derivato di '{nome_dimensione}' deve essere diverso da quello del modello origine",
                status_code=400,
            )
        if builder_repository.get_edizione_derivata(self.db, origine.id, nome_dimensione, valore) is not None:
            raise BuilderDomainError(
                "EDIZIONE_DERIVATA_DUPLICATA",
                f"Esiste gia' un'edizione derivata con '{nome_dimensione}' = '{valore}'",
                status_code=409,
            )

        indice = self._catalogo(
            origine.tipo_documento.codice, aggiornato=True, tipo=origine.tipo_documento,
        ).indice_percorsi()
        percorso = tuple(origine.percorso_categorizzazione)
        foglia = indice.get(percorso)
        if foglia is None or foglia.campi is None:
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                "Il ramo del modello non e' piu' disponibile",
                status_code=404,
            )
        dichiarate = _dimensioni_dichiarate(foglia)
        # 011 FR-014: si deriva solo su una dimensione **obbligatoria**, perche'
        # e' li' che il modello di origine ha certamente il valore di partenza.
        # Dove la dimensione ammette il generico un modello puo' non valorizzarla,
        # e "derivane un'altra versione" non significherebbe nulla.
        policy = {p.nome_dimensione: p.consente_valore_generico
                  for p in builder_repository.policy_dimensioni(self.db, origine.tipo_documento_id)}
        if policy.get(nome_dimensione, self.POLICY_DI_RIPIEGO.get(nome_dimensione, False)):
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                f"La dimensione '{nome_dimensione}' ammette un valore generico per questo tipo documento: "
                "non e' una dimensione su cui derivare edizioni",
                status_code=400,
            )
        if valore not in (dichiarate.get(nome_dimensione) or ()):
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                f"Valore '{valore}' non disponibile per la dimensione '{nome_dimensione}' "
                "nella categorizzazione scelta",
                status_code=400,
            )
        sorgente = builder_repository.get_ultima_versione_con_campi(self.db, origine.id)
        if sorgente is None:
            raise BuilderDomainError(
                ErrorCode.MODELLO_VERSIONE_NON_TROVATO,
                "Il modello origine non ha versioni da clonare",
                status_code=409,
            )

        nodi = [indice[percorso[:i]] for i in range(1, len(percorso) + 1)]
        # L'edizione derivata conserva tutte le dimensioni dell'origine e cambia
        # solo quella su cui si deriva.
        dimensioni_derivate = {**origine.dimensioni, nome_dimensione: valore}
        derivato_id, codice, nome = self._nuova_identita(
            origine.tipo_documento_id,
            tipo=origine.tipo_documento.codice,
            nodi=nodi,
            dimensioni=dimensioni_derivate,
            multiplo=origine.multiplo,
        )
        derivato = builder_repository.crea_modello(
            self.db,
            modello_id=derivato_id,
            codice=codice,
            nome=nome,
            tipo_documento_id=origine.tipo_documento_id,
            codice_categoria=origine.codice_categoria,
            codice_tipologia=origine.codice_tipologia,
            percorso_categorizzazione=list(origine.percorso_categorizzazione),
            variante=origine.variante,
            # 018: l'edizione di una variante e' la stessa variante in un'altra
            # lingua: ne porta la descrizione, altrimenti l'elenco la mostrava
            # come "variante - descrizione non indicata".
            nota=origine.nota,
            dimensioni=dimensioni_derivate,
            derivato_da_modello_id=origine.id,
            multiplo=origine.multiplo,
        )
        versione = builder_repository.crea_versione(
            self.db,
            modello_documento_id=derivato.id,
            campi=builder_repository.clona_campi(sorgente),
            # L'edizione derivata eredita anche il documento composto: e' lo
            # stesso bando in un'altra dimensione, non un documento diverso.
            sezioni=builder_repository.clona_sezioni(sorgente),
            formato_documentale=sorgente.formato_documentale,
            struttura_documentale=sorgente.struttura_documentale,
        )
        registra_evento(
            self.db,
            tipo_evento="MODELLO_DERIVATO_CREATO",
            principal=principal,
            modello_documento_id=derivato.id,
            modello_versione_id=versione.id,
            payload_minimo={
                "modello_origine_id": str(origine.id),
                "dimensione": nome_dimensione,
                "valore": valore,
            },
        )
        try:
            self.db.commit()
        except IntegrityError as exc:
            # Due richieste simultanee per la stessa terna (origine, dimensione, valore):
            # l'indice parziale di 0019 le separa, il controllo applicativo sopra
            # non basta. Conflitto funzionale, mai un 500 (002 FR-018).
            self.db.rollback()
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise BuilderDomainError(
                    "EDIZIONE_DERIVATA_DUPLICATA",
                    f"Esiste gia' un'edizione derivata con '{nome_dimensione}' = '{valore}'",
                    status_code=409,
                ) from exc
            raise
        self.db.refresh(derivato)
        return derivato

    def crea_multiplo(self, principal: PrincipalGEMODO, modello_id: uuid.UUID) -> ModelloDocumento:
        """Il modello multiplo della stessa categorizzazione di un singolo (014 FR-009e).

        E' un modello a se', non una variante ne' un'edizione derivata: ha lo
        stesso tipo, percorso e dimensioni del singolo, ma un contratto dati
        diverso, perche' include i campi ripetibili. Parte dal testo del
        singolo, cosi' il gestore aggiunge solo la tabella delle articolazioni.
        """
        origine = builder_repository.get_modello(self.db, modello_id)
        if origine is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        verify_scrittura_su_contesto(principal, origine.tipo_documento.codice_contesto)
        self.db.execute(select(TipoDocumento.id).where(
            TipoDocumento.id == origine.tipo_documento_id,
        ).with_for_update())
        self.db.refresh(origine)
        if origine.multiplo:
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO, "Il modello di partenza e' gia' multiplo", status_code=400,
            )
        indice = self._catalogo(
            origine.tipo_documento.codice, aggiornato=True, tipo=origine.tipo_documento,
        ).indice_percorsi()
        percorso = tuple(origine.percorso_categorizzazione)
        foglia = indice.get(percorso)
        if foglia is None or foglia.campi is None:
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO, "Il ramo del modello non e' piu' disponibile", status_code=404,
            )
        ripetibili = _campi_ripetibili(foglia)
        if not ripetibili:
            raise BuilderDomainError(
                ErrorCode.CONTESTO_NON_VALIDO,
                "La categorizzazione del modello non dichiara campi ripetibili: il modello multiplo non e' disponibile",
                status_code=400,
            )
        dimensioni = dict(origine.dimensioni)
        occupanti = builder_repository.modelli_sullo_slot(
            self.db,
            tipo_documento_id=origine.tipo_documento_id,
            percorso_categorizzazione=list(percorso),
            dimensioni=dimensioni,
            multiplo=True,
        )
        if occupanti:
            occupante = occupanti[0]
            raise BuilderDomainError(
                "MODELLO_VARIANTE_DUPLICATA",
                "Esiste gia' un modello multiplo per questa categorizzazione",
                status_code=409,
                dettagli=[{"modello_id": str(occupante.id), "codice": occupante.codice, "nome": occupante.nome}],
            )
        sorgente = builder_repository.get_ultima_versione_con_campi(self.db, origine.id)
        if sorgente is None:
            raise BuilderDomainError(
                ErrorCode.MODELLO_VERSIONE_NON_TROVATO,
                "Il modello di partenza non ha versioni da cui partire",
                status_code=409,
            )
        nodi = [indice[percorso[:i]] for i in range(1, len(percorso) + 1)]
        nuovo_id, codice, nome = self._nuova_identita(
            origine.tipo_documento_id,
            tipo=origine.tipo_documento.codice, nodi=nodi, dimensioni=dimensioni, multiplo=True,
        )
        try:
            modello = builder_repository.crea_modello(
                self.db,
                modello_id=nuovo_id,
                codice=codice,
                nome=nome,
                tipo_documento_id=origine.tipo_documento_id,
                codice_categoria=origine.codice_categoria,
                codice_tipologia=origine.codice_tipologia,
                percorso_categorizzazione=list(percorso),
                variante="STANDARD",
                dimensioni=dimensioni,
                multiplo=True,
            )
        except IntegrityError as errore:
            self.db.rollback()
            raise BuilderDomainError(
                "MODELLO_VARIANTE_DUPLICATA",
                "Un modello multiplo per questa categorizzazione e' stato creato nel frattempo",
                status_code=409,
            ) from errore
        # I campi del singolo restano quelli scelti allora; i campi ripetibili
        # si prendono dalla foglia di adesso, che e' l'unica a dichiararli.
        campi = [c for c in builder_repository.clona_campi(sorgente)
                 if c.codice not in {r.codice for r in ripetibili}]
        campi.extend(_campo_modello(campo, multiplo=True) for campo in ripetibili)
        versione = builder_repository.crea_versione(
            self.db,
            modello_documento_id=modello.id,
            campi=campi,
            sezioni=builder_repository.clona_sezioni(sorgente),
            formato_documentale=sorgente.formato_documentale,
            struttura_documentale=sorgente.struttura_documentale,
        )
        registra_evento(
            self.db,
            tipo_evento="MODELLO_CREATO",
            principal=principal,
            modello_documento_id=modello.id,
            modello_versione_id=versione.id,
            payload_minimo={
                "codice": modello.codice,
                "codice_tipo_documento": origine.tipo_documento.codice,
                "dimensioni": dimensioni,
                "multiplo": True,
                "origine_modello_id": str(origine.id),
            },
        )
        self.db.commit()
        return modello

    def crea_versione(
        self, principal: PrincipalGEMODO, modello_id: uuid.UUID, campi_richiesti: list[CampoVersioneRequest]
    ) -> ModelloDocumentoVersione:
        modello = builder_repository.get_modello(self.db, modello_id)
        if modello is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        verify_scrittura_su_contesto(principal, modello.tipo_documento.codice_contesto)

        self.db.execute(select(TipoDocumento.id).where(TipoDocumento.id == modello.tipo_documento_id).with_for_update())
        self.db.refresh(modello)
        if modello.stato == "ELIMINATO":
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        foglia = self._catalogo(modello.tipo_documento.codice, aggiornato=True, tipo=modello.tipo_documento).indice_percorsi().get(
            tuple(modello.percorso_categorizzazione)
        )
        if foglia is None or foglia.campi is None:
            raise BuilderDomainError(ErrorCode.CONTESTO_NON_VALIDO, "Il ramo del modello non e' piu' disponibile", status_code=404)
        chiavi = [(campo.codice, campo.lingua) for campo in campi_richiesti]
        if len(set(chiavi)) != len(chiavi):
            raise BuilderDomainError(ErrorCode.CAMPO_NON_AMMESSO, "Campi duplicati nella versione", status_code=400)
        disponibili = {
            (campo.codice, campo.lingua): campo
            for campo in foglia.campi
        }
        campi_modello: list[ModelloCampoRichiesto] = []
        risolti: set[str] = set()
        for richiesto in campi_richiesti:
            chiave = (richiesto.codice, richiesto.lingua)
            # 0.7.0: un campo che non dichiara la lingua vale per tutte le lingue
            # della foglia, quindi la lingua non entra nella sua identita' e la
            # richiesta la trova comunque (il client ne manda una per default).
            sorgente = disponibili.get(chiave) or disponibili.get((richiesto.codice, None))
            if sorgente is not None and sorgente.lingua is None:
                if sorgente.codice in risolti:
                    raise BuilderDomainError(
                        ErrorCode.CAMPO_NON_AMMESSO, "Campi duplicati nella versione", status_code=400
                    )
                risolti.add(sorgente.codice)
            if sorgente is None:
                raise BuilderDomainError(
                    ErrorCode.CAMPO_NON_AMMESSO,
                    f"Campo '{richiesto.codice}' ({richiesto.lingua}) non presente nel ramo discovery selezionato",
                    status_code=404,
                )
            if sorgente.ripetibile and not modello.multiplo:
                # 014 FR-009b: il modello singolo non chiede articolazioni, cosi'
                # chi gliele manda riceve CAMPO_NON_AMMESSO invece di vederle
                # sparire dal documento.
                raise BuilderDomainError(
                    ErrorCode.CAMPO_NON_AMMESSO,
                    f"Il campo ripetibile '{sorgente.codice}' appartiene al modello multiplo, non al singolo",
                    status_code=400,
                )
            campi_modello.append(_campo_modello(sorgente, multiplo=modello.multiplo))

        if modello.multiplo:
            inclusi = {campo.codice for campo in campi_modello}
            mancanti = [c.codice for c in _campi_ripetibili(foglia) if c.codice not in inclusi]
            if mancanti:
                raise BuilderDomainError(
                    ErrorCode.CAMPO_NON_AMMESSO,
                    "Il modello multiplo deve includere i campi ripetibili della foglia: " + ", ".join(mancanti),
                    status_code=400,
                )
        versione = builder_repository.crea_versione(
            self.db, modello_documento_id=modello.id, campi=campi_modello
        )
        registra_evento(
            self.db,
            tipo_evento="VERSIONE_CREATA",
            principal=principal,
            modello_documento_id=modello.id,
            modello_versione_id=versione.id,
            payload_minimo={"numero_versione": versione.versione, "campi": [c.codice for c in campi_modello]},
        )
        self.db.commit()
        return versione

    @staticmethod
    def _placeholder_ammessi(versione: ModelloDocumentoVersione) -> set[str]:
        """I placeholder che il contratto dati della versione espone (003 T010).

        Sono i codici dei campi richiesti: un documento puo' citare solo cio'
        che il modello chiede davvero a chi genera. Non le etichette, che
        cambiano senza cambiare il contratto.

        014: un campo ripetibile non e' un segnaposto (una lista non si stampa
        com'e', FR-015); lo sono i dati di un suo elemento, che la regola delle
        righe ripetute colloca al posto giusto.
        """
        ammessi: set[str] = set()
        for campo, sotto in _ripetibili_della_versione(versione).items():
            ammessi |= segnaposti_elemento(campo, sotto)
        return ammessi | {campo.codice for campo in versione.campi if campo.sotto_campi is None}

    def _valida_documento(self, versione: ModelloDocumentoVersione, *, pubblicazione: bool = False) -> None:
        """Verifica il documento composto contro il contratto dati (003 T010/T011).

        Il validatore e' quello della `009` (`quality/document_model.py`):
        `DEC-003-CORPO-DOCUMENTO-RIPIANIFICATO` stabilisce che resta li' e che
        `003` lo **usa** invece di riscriverlo. Accettava gia'
        `placeholder_contratto_dati` e non aveva chiamanti: questo e' il
        cablaggio che mancava.

        `ContrattoNonValidoError` raccoglie **tutte** le violazioni, non la
        prima: chi sta componendo deve poterle correggere in un giro solo.

        La struttura si controlla **prima** dei segnaposto e con un codice
        proprio (012 T007): markup nel testo o un `javascript:` in un
        collegamento non sono un problema di contratto dati, sono un documento
        che il formato non ammette.
        """
        documento = builder_repository.composizione_documentale(versione)
        struttura = violazioni_struttura_blocchi(documento.blocchi)
        if struttura:
            raise BuilderDomainError(
                ErrorCode.MODELLO_DOCUMENTALE_NON_VALIDO,
                "Struttura del modello documentale non valida",
                status_code=422,
                dettagli=[{"violazione": violazione} for violazione in struttura],
            )
        # 016 FR-006: un'etichetta scritta male e' un segnaposto che il PDF
        # stamperebbe con le graffe, come uno che non esiste.
        violazioni: list[str] = violazioni_etichette(builder_repository.sezioni_per_resa(versione))
        try:
            validate_document_model(
                documento,
                placeholder_contratto_dati=self._placeholder_ammessi(versione),
            )
        except ContrattoNonValidoError as errore:
            violazioni.extend(errore.violazioni)
        violazioni.extend(violazioni_ripetizioni(
            builder_repository.sezioni_per_resa(versione),
            ripetibili=_ripetibili_della_versione(versione),
            multiplo=versione.modello.multiplo,
            pubblicazione=pubblicazione,
        ))
        if violazioni:
            raise BuilderDomainError(
                ErrorCode.PLACEHOLDER_NON_VALIDO,
                "Il documento non e' coerente con il contratto dati del modello",
                status_code=400,
                dettagli=[{"violazione": violazione} for violazione in violazioni],
            )

    def _versione_del_modello(
        self, principal: PrincipalGEMODO, modello_id: uuid.UUID, versione_id: uuid.UUID,
    ) -> ModelloDocumentoVersione:
        """Risolve la versione verificando che appartenga a quel modello.

        Il controllo non e' formale: senza, conoscendo un id di versione si
        leggerebbe una versione di un modello su cui non si ha scrittura,
        passando l'autorizzazione del modello indicato nell'URL.
        """
        versione = builder_repository.get_versione(self.db, versione_id)
        if versione is None or versione.modello_documento_id != modello_id:
            raise BuilderDomainError(
                ErrorCode.MODELLO_VERSIONE_NON_TROVATO, "Versione non trovata", status_code=404,
            )
        modello = builder_repository.get_modello(self.db, modello_id)
        if modello is None or modello.stato == "ELIMINATO":
            raise BuilderDomainError(
                ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404,
            )
        verify_scrittura_su_contesto(principal, modello.tipo_documento.codice_contesto)
        return versione

    def sezioni(
        self, principal: PrincipalGEMODO, modello_id: uuid.UUID, versione_id: uuid.UUID,
    ) -> ModelloDocumentoVersione:
        """Le sezioni della versione, leggibili in qualunque stato (003 T006)."""
        return self._versione_del_modello(principal, modello_id, versione_id)

    def anteprima(
        self,
        principal: PrincipalGEMODO,
        modello_id: uuid.UUID,
        versione_id: uuid.UUID,
        valori: dict[str, str],
    ) -> tuple[bytes, str]:
        """Il PDF che la versione in bozza produrrebbe, con valori fac-simile (012 FR-009).

        **Non e' una generazione** (FR-010, research.md R4). Condivide con
        `GenerazioneDocumentiService.genera` il solo renderer - cosi' che
        anteprima e documento finale non possano divergere (FR-008) - e nulla
        del resto: questo metodo non importa lo storage, non calcola l'hash dei
        dati e non conosce la chiave di idempotenza. Le tre negazioni di FR-010
        sono vere perche' qui quel codice non c'e', non perche' un
        condizionale lo salta.

        Nessun evento di audit (012 T054): l'anteprima non cambia stato, non
        produce un documento e non lascia nulla da ricostruire; registrarla
        mescolerebbe ai fatti del modello delle semplici consultazioni.
        """
        versione = self._versione_per_anteprima(principal, modello_id, versione_id)
        pdf = self._rendi_bozza(versione, valori)
        return pdf, f"anteprima-{versione.modello.codice}-v{versione.versione}.pdf"

    def impaginazione(
        self,
        principal: PrincipalGEMODO,
        modello_id: uuid.UUID,
        versione_id: uuid.UUID,
        sezioni: list | None = None,
    ) -> tuple[int, list[dict]]:
        """Dove comincia ogni pagina dell'anteprima della bozza (012 T080, T081).

        Non una stima: e' l'anteprima stessa, resa e misurata mentre la si
        scrive, cosi' che i fogli che l'editor disegna siano quelli del PDF.
        Stesse regole e stesse autorizzazioni dell'anteprima; il PDF prodotto
        si scarta. `sezioni`, se date, sono quelle che l'editor ha sullo
        schermo e non ha ancora salvato: si misurano senza scriverle.
        """
        versione = self._versione_per_anteprima(principal, modello_id, versione_id)
        inizi: list[InizioPagina] = []
        origine: dict[int, int] = {}
        self._rendi_bozza(versione, {}, inizi_pagina=inizi, sezioni=sezioni, origine=origine)
        blocchi = builder_repository.sezione_e_blocco(versione, sezioni)
        return len(inizi) + 1, [
            {
                "pagina": inizio.pagina,
                "sezione": blocchi[origine[inizio.ordine]][0] if inizio.ordine is not None else None,
                "blocco": blocchi[origine[inizio.ordine]][1] if inizio.ordine is not None else None,
                "voce": inizio.voce,
                "riga": inizio.riga,
                "spazio_libero_mm": round(inizio.libero, 2),
                "margine_basso_mm": round(inizio.basso, 2),
                "margine_alto_mm": round(inizio.alto, 2),
            }
            for inizio in inizi
        ]

    def _rendi_bozza(
        self,
        versione: ModelloDocumentoVersione,
        valori: dict[str, str],
        inizi_pagina: list[InizioPagina] | None = None,
        sezioni: list | None = None,
        origine: dict[int, int] | None = None,
    ) -> bytes:
        """Il PDF della bozza; se si passa `origine`, la si riempie come in `DocumentoEspanso`.

        Con `origine` si sta misurando l'impaginazione per l'editor, che mostra
        una sezione ripetuta una volta: se ne rende allora una copia sola.
        """
        if versione.stato != "BOZZA":
            raise BuilderDomainError(
                ErrorCode.MODELLO_VERSIONE_NON_MODIFICABILE,
                f"La versione e' in stato {versione.stato}: l'anteprima si chiede sulle bozze",
                status_code=409,
            )
        documento = builder_repository.composizione_documentale(versione, sezioni)
        struttura = violazioni_struttura_blocchi(documento.blocchi)
        if struttura:
            raise BuilderDomainError(
                ErrorCode.MODELLO_DOCUMENTALE_NON_VALIDO,
                "Struttura del modello documentale non valida",
                status_code=422,
                dettagli=[{"violazione": violazione} for violazione in struttura],
            )
        etichette = {
            campo.codice: campo.etichetta
            for campo in catalog_repository.list_required_fields(self.db, versione.id)
        }
        # «etichetta» si riconosce a colpo d'occhio come segnaposto e non come
        # testo (research.md R4). Un segnaposto che non e' fra i campi della
        # versione mostra il proprio nome: la pubblicazione lo rifiutera', ma
        # l'anteprima serve proprio a vederlo prima.
        dati: dict[str, object] = {
            nome: valori.get(nome) or f"\u00ab{etichette.get(nome, nome)}\u00bb"
            for nome in documento.placeholder_usati
        }
        # 014 FR-016f: una riga o una sezione ripetuta si vede ripetersi solo
        # con piu' di un elemento. Due bastano, e i numeri dicono quale e' quale.
        for campo in catalog_repository.list_required_fields(self.db, versione.id):
            if campo.sotto_campi:
                dati[campo.codice] = [
                    {
                        "codice": f"\u00abCodice ({numero})\u00bb",
                        "descrizione": f"\u00ab{campo.etichetta} ({numero})\u00bb",
                        "campi": {
                            sotto["codice"]: f"\u00ab{sotto['etichetta']} ({numero})\u00bb"
                            for sotto in campo.sotto_campi
                        },
                    }
                    for numero in (1, 2)
                ]
        espanso = espandi_sezioni(
            builder_repository.sezioni_per_resa(versione, sezioni), dati,
            copie_massime=1 if origine is not None else None,
        )
        if origine is not None:
            origine.update(espanso.origine)
        modello = versione.modello
        return render_documento(
            titolo=f"{modello.tipo_documento.nome} - {modello.nome}",
            blocchi=sostituisci_placeholder(espanso.blocchi, dati),
            inizi_sezione=espanso.inizi_sezione,
            ambiti_elenco=espanso.ambiti_elenco,
            anteprima=True,
            cornice=builder_repository.cornice_del_tipo(versione),
            logo=builder_repository.logo_del_tipo(versione),
            inizi_pagina=inizi_pagina,
        )

    def _versione_per_anteprima(
        self, principal: PrincipalGEMODO, modello_id: uuid.UUID, versione_id: uuid.UUID,
    ) -> ModelloDocumentoVersione:
        """Come `_versione_del_modello`, ma chi compone altrove riceve 404 (012 T038).

        A un gestore di un altro contesto si risponde come se la versione non
        esistesse: un 403 confermerebbe che c'e'. Chi non e' gestore da
        nessuna parte - per esempio un client che sa solo generare - riceve
        invece 403: non sta cercando qualcosa che non puo' vedere, sta usando
        un'azione che non e' sua (FR-010).
        """
        try:
            return self._versione_del_modello(principal, modello_id, versione_id)
        except AuthorizationError:
            contesti = [codice for codice, _ruoli in principal.ruoli_contesto]
            if contesti_con_permesso(principal, ROLE_GEMODO_MODELLI_GESTORE, contesti):
                raise BuilderDomainError(
                    ErrorCode.MODELLO_VERSIONE_NON_TROVATO, "Versione non trovata", status_code=404,
                ) from None
            raise

    def sostituisci_sezioni(
        self,
        principal: PrincipalGEMODO,
        modello_id: uuid.UUID,
        versione_id: uuid.UUID,
        sezioni: list,
    ) -> ModelloDocumentoVersione:
        """Sostituisce l'intero insieme di sezioni della versione (003 T007/T008).

        Si scrive **solo in BOZZA**. E' `002` FR-005 - il contenuto pubblicato
        non cambia sotto i piedi di chi lo sta usando - messo finalmente alla
        prova: finora nessun percorso di scrittura poteva violarlo, perche' un
        percorso per modificare il corpo del documento non esisteva.
        """
        versione = self._versione_del_modello(principal, modello_id, versione_id)
        if versione.stato != "BOZZA":
            raise BuilderDomainError(
                ErrorCode.MODELLO_VERSIONE_NON_MODIFICABILE,
                f"La versione e' in stato {versione.stato}: le sezioni si modificano solo in BOZZA",
                status_code=409,
            )
        # La ripetizione fa parte di cio' che la sezione e': cambiarla e' una modifica.
        prima = {
            sezione.codice: (sezione.ordine, (sezione.contenuto, sezione.ripeti_per))
            for sezione in versione.sezioni
        }
        builder_repository.sostituisci_sezioni(
            self.db,
            versione=versione,
            sezioni=[
                {"codice": s.codice, "ordine": s.ordine, "ripeti_per": s.ripeti_per,
                 "contenuto": [b.model_dump(mode="json") for b in s.contenuto]}
                for s in sezioni
            ],
        )
        self.db.flush()
        self.db.refresh(versione)
        self._valida_documento(versione)
        registra_evento(
            self.db,
            tipo_evento="SEZIONI_AGGIORNATE",
            principal=principal,
            modello_documento_id=modello_id,
            modello_versione_id=versione.id,
            payload_minimo=_differenze_sezioni(
                prima,
                {s.codice: (s.ordine, ([b.model_dump(mode="json") for b in s.contenuto], s.ripeti_per))
                 for s in sezioni},
            ),
        )
        self.db.commit()
        self.db.refresh(versione)
        return versione

    def transizione(self, principal: PrincipalGEMODO, versione_id: uuid.UUID, nuovo_stato: str, *, modello_id: uuid.UUID | None = None) -> ModelloDocumentoVersione:
        versione = builder_repository.get_versione(self.db, versione_id)
        if versione is None or (modello_id is not None and versione.modello_documento_id != modello_id):
            raise BuilderDomainError(ErrorCode.MODELLO_VERSIONE_NON_TROVATO, "Versione non trovata", status_code=404)
        modello = builder_repository.get_modello(self.db, versione.modello_documento_id)
        if modello is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        verify_scrittura_su_contesto(principal, modello.tipo_documento.codice_contesto)

        # Serialize state changes, including replacement publication, per document type.
        self.db.execute(select(TipoDocumento.id).where(
            TipoDocumento.id == modello.tipo_documento_id,
        ).with_for_update())
        self.db.refresh(versione)
        self.db.refresh(modello)
        if modello.stato == "ELIMINATO":
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)

        ammessi = TRANSIZIONI_VALIDE.get(versione.stato, set())
        if nuovo_stato not in ammessi:
            raise BuilderDomainError(
                ErrorCode.TRANSIZIONE_STATO_NON_VALIDA,
                f"Transizione da {versione.stato} a {nuovo_stato} non valida",
                status_code=409,
            )

        if nuovo_stato == "PUBBLICATO":
            # 003 T012, cancello di pubblicazione. E' il punto in cui `003`
            # protegge `004`: da qui in poi il documento e' immutabile e
            # genera output veri, quindi un placeholder che non corrisponde a
            # nessun campo del contratto diventerebbe un buco nel PDF che
            # nessuno puo' piu' chiudere senza una versione nuova.
            self._valida_documento(versione, pubblicazione=True)
            precedente = builder_repository.get_versione_pubblicata_corrente(
                self.db,
                tipo_documento_id=modello.tipo_documento_id,
                percorso_categorizzazione=modello.percorso_categorizzazione,
                variante=modello.variante,
                dimensioni=modello.dimensioni,
                escludi_versione_id=versione.id,
                multiplo=modello.multiplo,
            )
            if precedente is not None:
                builder_repository.transizione_stato(self.db, precedente, nuovo_stato="ARCHIVIATO")
                registra_evento(
                    self.db,
                    tipo_evento="VERSIONE_ARCHIVIATA",
                    principal=principal,
                    modello_documento_id=modello.id,
                    modello_versione_id=precedente.id,
                    payload_minimo={"motivo": "sostituita da nuova versione corrente"},
                )

        builder_repository.transizione_stato(self.db, versione, nuovo_stato=nuovo_stato)
        registra_evento(
            self.db,
            tipo_evento=f"VERSIONE_{nuovo_stato}",
            principal=principal,
            modello_documento_id=modello.id,
            modello_versione_id=versione.id,
            payload_minimo={"stato": nuovo_stato},
        )
        self.db.commit()
        return versione

    def elimina(self, principal: PrincipalGEMODO, modello_id: uuid.UUID) -> None:
        modello = builder_repository.get_modello(self.db, modello_id)
        if modello is None:
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        verify_scrittura_su_contesto(principal, modello.tipo_documento.codice_contesto)
        self.db.execute(select(TipoDocumento.id).where(TipoDocumento.id == modello.tipo_documento_id).with_for_update())
        self.db.refresh(modello)
        if modello.stato == "ELIMINATO":
            raise BuilderDomainError(ErrorCode.MODELLO_NON_TROVATO, "Modello non trovato", status_code=404)
        # 018 FR-006: le edizioni collegate (per esempio l'inglese) si trovano
        # attraverso questo modello: eliminarlo le lasciava senza origine, e il
        # sistema esterno non le abbinava piu' al bando (visto in test il
        # 2026-11-12). Si eliminano prima le edizioni, poi il modello.
        edizioni = list(self.db.scalars(select(ModelloDocumento).where(
            ModelloDocumento.derivato_da_modello_id == modello.id,
            ModelloDocumento.stato != "ELIMINATO",
        )))
        if edizioni:
            raise BuilderDomainError(
                "MODELLO_HA_EDIZIONI_COLLEGATE",
                f"Non eliminabile: {len(edizioni)} edizioni collegate dipendono da questo modello; "
                "eliminale prima",
                status_code=409,
                dettagli=[
                    {"codice": e.codice, "nome": e.nome, "dimensioni": e.dimensioni} for e in edizioni
                ],
            )
        # 010 T105: si decide adesso, non con una pulizia periodica. Un modello
        # che non ha mai prodotto documenti si cancella davvero; uno che li ha
        # prodotti resta `ELIMINATO`, perche' quei documenti devono poter dire
        # da quale versione sono nati. L'audit sopravvive in entrambi i casi.
        cancellato = not builder_repository.modelli_con_documenti(self.db, [modello.id])
        registra_evento(self.db, tipo_evento="MODELLO_ELIMINATO", principal=principal,
                       modello_documento_id=modello.id, modello_versione_id=None,
                       payload_minimo={"codice": modello.codice, "nome": modello.nome,
                                       "cancellato": cancellato})
        if cancellato:
            # Le cascate sono quelle del database (versioni, campi, sezioni);
            # l'ORM qui non le dichiara e proverebbe a svuotare le chiavi.
            self.db.execute(delete(ModelloDocumento).where(ModelloDocumento.id == modello.id))
            self.db.expunge(modello)
        else:
            modello.stato = "ELIMINATO"
            for versione in modello.versioni:
                self.db.refresh(versione)
                if versione.stato == "PUBBLICATO":
                    builder_repository.transizione_stato(self.db, versione, nuovo_stato="ARCHIVIATO")
        self.db.commit()

    def _resolve_tipo_documento(self, codice_tipo_documento: str):
        tipo = catalog_repository.get_tipo_documento_by_codice(self.db, codice_tipo_documento)
        if tipo is None:
            raise BuilderDomainError(ErrorCode.CONTESTO_NON_VALIDO, "Tipo documento non trovato", status_code=404)
        return tipo


def get_builder_service(db: Session = Depends(get_db)) -> BuilderService:
    return BuilderService(db)
