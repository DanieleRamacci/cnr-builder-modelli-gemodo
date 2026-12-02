"""Repository helpers for the builder admin domain (model/version creation and workflow)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from copy import deepcopy
from datetime import datetime, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload, selectinload

from app.catalog.models import (
    ModelloCampoRichiesto,
    ModelloDocumento,
    ModelloDocumentoVersione,
    PolicyDimensione,
    SezioneModello,
    TipoDocumento,
)
from app.storage.models import DocumentoGenerato
from app.documentale.schemas import (
    CornicePagina,
    FORMATO_DOCUMENTALE,
    BloccoDocumento,
    ModelloDocumentaleControllato,
    blocchi_con_figli,
    frammenti_del_blocco,
    segnaposti_nei_frammenti,
)

def modelli_con_documenti(db: Session, modello_ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
    """I modelli, fra quelli dati, con almeno un documento generato da una loro versione (010 T105).

    Sono i modelli che non si cancellano mai davvero: il documento resta agli
    atti e deve poter dire da quale versione e' nato. Il database lo impone gia'
    (`documento_generato` e `generazione_documento` riferiscono la versione
    senza cascata); qui lo si sa prima, per spiegarlo invece di fallire.
    `generazione_documento` e' la tabella del primo schema, senza modello ORM.
    """
    if not modello_ids:
        return set()
    versioni = select(ModelloDocumentoVersione.id).where(
        ModelloDocumentoVersione.modello_documento_id == ModelloDocumento.id
    )
    con_documenti = (
        select(ModelloDocumento.id)
        .where(ModelloDocumento.id.in_(modello_ids))
        .where(
            select(DocumentoGenerato.id).where(DocumentoGenerato.modello_versione_id.in_(versioni)).exists()
            | text(
                "EXISTS (SELECT 1 FROM generazione_documento g JOIN modello_versione v "
                "ON v.id = g.modello_versione_id WHERE v.modello_documento_id = modello_documento.id)"
            )
        )
    )
    return set(db.scalars(con_documenti))


# Valore del filtro livello che seleziona i modelli generici, cioe' quelli che
# non valorizzano la dimensione. Serve un token esplicito perche' "assente" in
# un filtro significa gia' "non filtrare".
LIVELLO_GENERICO = "TUTTI"

# 011 T054: il nome della dimensione del livello e' uniformato a quello della
# colonna che sostituisce e del campo di contratto. Tenere due nomi avrebbe
# cablato la traduzione fra loro.
NOME_LIVELLO = "livello_professionale"


def _filtro_dimensione(nome: str, valore: str):
    """Condizione sul valore di una dimensione dentro il documento `dimensioni`.

    `LIVELLO_GENERICO` seleziona i modelli che **non** valorizzano la dimensione:
    con le colonne era `IS NULL`, con il documento e' l'assenza della chiave, che
    e' il modo in cui 011 FR-006 esprime "dimensione non valorizzata".
    """
    if valore == LIVELLO_GENERICO:
        return ~ModelloDocumento.dimensioni.has_key(nome)  # noqa: W601 - operatore JSONB, non dict.has_key
    return ModelloDocumento.dimensioni[nome].astext == valore


def lista_modelli(
    db: Session,
    codice_contesto: str,
    *,
    offset: int,
    limit: int,
    codice_tipo_documento: str | None = None,
    integrazione_id: uuid.UUID | None = None,
    codice_tipologia: str | None = None,
    codice_categoria: str | None = None,
    lingua: str | None = None,
    livello_professionale: str | None = None,
    variante: str | None = None,
    stato_versione: str | None = None,
    ricerca: str | None = None,
):
    """Modelli del contesto, filtrati lato server (007 FR-028).

    I filtri sono condizioni su colonne gia' esistenti, non richiedono il
    discovery. Devono stare qui e non nel client perche' la query e' paginata:
    filtrare dopo `limit` restituirebbe la pagina in mano invece dell'insieme.
    """
    query = (
        select(ModelloDocumento)
        .join(TipoDocumento, ModelloDocumento.tipo_documento_id == TipoDocumento.id)
        .where(TipoDocumento.codice_contesto == codice_contesto, ModelloDocumento.stato != "ELIMINATO")
    )
    if codice_tipo_documento is not None:
        query = query.where(TipoDocumento.codice == codice_tipo_documento)
    if integrazione_id is not None:
        query = query.where(TipoDocumento.integrazione_id == integrazione_id)
    if codice_tipologia is not None:
        query = query.where(ModelloDocumento.codice_tipologia == codice_tipologia)
    if codice_categoria is not None:
        query = query.where(ModelloDocumento.codice_categoria == codice_categoria)
    if lingua is not None:
        query = query.where(_filtro_dimensione("lingua", lingua))
    if livello_professionale is not None:
        query = query.where(_filtro_dimensione(NOME_LIVELLO, livello_professionale))
    if variante is not None:
        query = query.where(ModelloDocumento.variante == variante)
    if stato_versione is not None:
        query = query.where(
            select(ModelloDocumentoVersione.id)
            .where(
                ModelloDocumentoVersione.modello_documento_id == ModelloDocumento.id,
                ModelloDocumentoVersione.stato == stato_versione,
            )
            .exists()
        )
    if ricerca:
        # Sottostringa su nome e codice. `ilike` non usa indice: accettabile con
        # modelli nell'ordine delle centinaia, da rivedere se crescessero di
        # ordini di grandezza (007 FR-028, nota sulla scala).
        schema = f"%{ricerca.strip()}%"
        query = query.where(
            ModelloDocumento.nome.ilike(schema) | ModelloDocumento.codice.ilike(schema)
        )
    return list(db.scalars(
        query
        .options(joinedload(ModelloDocumento.tipo_documento), selectinload(ModelloDocumento.versioni))
        .order_by(ModelloDocumento.created_at.desc(), ModelloDocumento.id)
        .offset(offset).limit(limit)
    ))


def voci_filtro(db: Session, codice_contesto: str) -> dict[str, list[str]]:
    """Valori selezionabili nei filtri, ricavati dai modelli esistenti (007 FR-028).

    Non dall'albero discovery, per due ragioni. L'elenco modelli funziona anche
    quando l'integrazione e' irraggiungibile - il contratto lo dichiara, "non
    richiede discovery online" - e prendere le voci di la' legherebbe la pagina
    alla disponibilita' di GEBAN per riempire due tendine. Inoltre l'albero
    offre ogni combinazione possibile, comprese quelle senza alcun modello:
    tendine piene di voci che danno sempre elenco vuoto.

    Il livello generico e' esposto come `LIVELLO_GENERICO`, perche' nel filtro
    "assente" significa gia' "non filtrare".
    """
    def distinti(colonna) -> list[str]:
        query = (
            select(colonna)
            # Lato sinistro esplicito: selezionando una colonna di TipoDocumento
            # SQLAlchemy non saprebbe da dove partire per il join.
            .select_from(ModelloDocumento)
            .join(TipoDocumento, ModelloDocumento.tipo_documento_id == TipoDocumento.id)
            .where(
                TipoDocumento.codice_contesto == codice_contesto,
                ModelloDocumento.stato != "ELIMINATO",
            )
            .distinct()
        )
        return sorted(valore for valore in db.scalars(query) if valore is not None)

    def distinti_dimensione(nome: str) -> list[str]:
        """Valori distinti di una dimensione, letti dentro il documento JSONB.

        Sostituisce il `DISTINCT` su colonna: e' il costo accettato di
        DEC-011-PERSISTENZA-DIMENSIONI, ed e' circoscritto a questa funzione.
        """
        query = (
            select(ModelloDocumento.dimensioni[nome].astext)
            .select_from(ModelloDocumento)
            .join(TipoDocumento, ModelloDocumento.tipo_documento_id == TipoDocumento.id)
            .where(
                TipoDocumento.codice_contesto == codice_contesto,
                ModelloDocumento.stato != "ELIMINATO",
            )
            .distinct()
        )
        return sorted(valore for valore in db.scalars(query) if valore is not None)

    def esiste_senza_dimensione(nome: str) -> bool:
        return db.scalar(
            select(ModelloDocumento.id)
            .join(TipoDocumento, ModelloDocumento.tipo_documento_id == TipoDocumento.id)
            .where(
                TipoDocumento.codice_contesto == codice_contesto,
                ModelloDocumento.stato != "ELIMINATO",
                ~ModelloDocumento.dimensioni.has_key(nome),  # noqa: W601 - operatore JSONB
            )
            .limit(1)
        ) is not None

    livelli = distinti_dimensione(NOME_LIVELLO)
    return {
        "codici_tipo_documento": distinti(TipoDocumento.codice),
        "codici_tipologia": distinti(ModelloDocumento.codice_tipologia),
        "codici_categoria": distinti(ModelloDocumento.codice_categoria),
        "lingue": distinti_dimensione("lingua"),
        "livelli_professionali": (
            [LIVELLO_GENERICO] + livelli if esiste_senza_dimensione(NOME_LIVELLO) else livelli
        ),
        "varianti": distinti(ModelloDocumento.variante),
    }


def modello_con_campi(db: Session, modello_id):
    """Dettaglio di un modello con i campi di ogni versione, bozze incluse."""
    return db.scalar(select(ModelloDocumento)
        .where(ModelloDocumento.id == modello_id, ModelloDocumento.stato != "ELIMINATO")
        .options(
            joinedload(ModelloDocumento.tipo_documento),
            selectinload(ModelloDocumento.versioni).selectinload(ModelloDocumentoVersione.campi),
        ))


def policy_dimensioni(db: Session, tipo_documento_id) -> list[PolicyDimensione]:
    return list(db.scalars(select(PolicyDimensione)
        .where(PolicyDimensione.tipo_documento_id == tipo_documento_id)
        .order_by(PolicyDimensione.nome_dimensione)))


def _modelli_pubblicati(tipo_documento_id):
    return (
        select(ModelloDocumento)
        .join(
            ModelloDocumentoVersione,
            ModelloDocumentoVersione.modello_documento_id == ModelloDocumento.id,
        )
        .where(
            ModelloDocumento.tipo_documento_id == tipo_documento_id,
            ModelloDocumento.stato != "ELIMINATO",
            ModelloDocumentoVersione.stato == "PUBBLICATO",
        )
    )


def conta_modelli_pubblicati_con_dimensione(
    db: Session, tipo_documento_id, nome_dimensione: str
) -> int:
    """Conta i modelli pubblicati che valorizzano la dimensione richiesta."""
    return int(db.scalar(
        _modelli_pubblicati(tipo_documento_id)
        .with_only_columns(func.count(func.distinct(ModelloDocumento.id)))
        .where(ModelloDocumento.dimensioni.has_key(nome_dimensione))  # noqa: W601 - operatore JSONB
    ) or 0)


def modelli_pubblicati_senza_dimensione(
    db: Session, tipo_documento_id, nome_dimensione: str
) -> list[ModelloDocumento]:
    """I modelli pubblicati che **non** valorizzano la dimensione.

    Sono l'insieme opposto di `conta_modelli_pubblicati_con_dimensione`, ed e'
    quello che conta quando si chiude il generico: sono questi a restare senza
    un valore ammesso. Il conteggio mostrato prima del salvataggio guardava
    solo l'altro insieme, quindi annunciava zero proprio quando l'impatto
    c'era (DEC-011-POLICY-NON-INVALIDA-IL-PUBBLICATO).
    """
    return list(db.scalars(
        _modelli_pubblicati(tipo_documento_id)
        .where(~ModelloDocumento.dimensioni.has_key(nome_dimensione))  # noqa: W601 - operatore JSONB
        .distinct()
        .order_by(ModelloDocumento.codice)
    ))


def salva_policy_dimensione(
    db: Session, *, tipo_documento_id, nome_dimensione: str, consente_valore_generico: bool,
    soggetto: str | None, valore_default: str | None = None,
) -> tuple[PolicyDimensione, bool]:
    """Aggiorna la policy se esiste, altrimenti la crea. Mai due righe per lo stesso nome."""
    esistente = db.scalar(select(PolicyDimensione).where(
        PolicyDimensione.tipo_documento_id == tipo_documento_id,
        PolicyDimensione.nome_dimensione == nome_dimensione,
    ).with_for_update())
    if esistente is not None:
        esistente.consente_valore_generico = consente_valore_generico
        esistente.valore_default = valore_default
        esistente.updated_at = datetime.now(timezone.utc)
        esistente.updated_by = soggetto
        db.flush()
        return esistente, False
    creata = PolicyDimensione(
        tipo_documento_id=tipo_documento_id, nome_dimensione=nome_dimensione,
        consente_valore_generico=consente_valore_generico,
        valore_default=valore_default, updated_by=soggetto,
    )
    db.add(creata)
    db.flush()
    return creata, True


def _prossimo_public_id(db: Session, model) -> int:
    massimo = db.scalar(select(func.max(model.public_id)))
    return (massimo or 0) + 1


def crea_modello(
    db: Session,
    *,
    modello_id: uuid.UUID,
    codice: str,
    nome: str,
    tipo_documento_id: uuid.UUID,
    codice_categoria: str,
    codice_tipologia: str | None,
    percorso_categorizzazione: list[str],
    variante: str,
    dimensioni: dict[str, str],
    nota: str | None = None,
    derivato_da_modello_id: uuid.UUID | None = None,
    multiplo: bool = False,
) -> ModelloDocumento:
    modello = ModelloDocumento(
        id=modello_id,
        public_id=_prossimo_public_id(db, ModelloDocumento),
        tipo_documento_id=tipo_documento_id,
        codice_categoria=codice_categoria,
        codice_tipologia=codice_tipologia,
        percorso_categorizzazione=percorso_categorizzazione,
        codice=codice,
        nome=nome,
        variante=variante,
        nota=nota,
        dimensioni=dict(dimensioni),
        derivato_da_modello_id=derivato_da_modello_id,
        multiplo=multiplo,
        stato="ATTIVA",
    )
    db.add(modello)
    db.flush()
    return modello


def modelli_sullo_slot(
    db: Session,
    *,
    tipo_documento_id: uuid.UUID,
    percorso_categorizzazione: list[str],
    dimensioni: dict[str, str],
    multiplo: bool = False,
) -> list[ModelloDocumento]:
    """I modelli non eliminati che occupano la stessa categorizzazione (002 FR-019).

    E' lo stesso slot su cui `get_versione_pubblicata_corrente` decide quale
    versione e' "quella corrente", meno la variante: qui servono proprio le
    varianti gia' presenti, per sapere se la categorizzazione e' occupata e con
    quale numerazione proseguire.
    """
    stmt = (
        select(ModelloDocumento)
        .where(
            ModelloDocumento.tipo_documento_id == tipo_documento_id,
            ModelloDocumento.percorso_categorizzazione == percorso_categorizzazione,
            ModelloDocumento.dimensioni == dimensioni,
            # 014: singolo e multiplo non si contendono lo slot (FR-009f).
            ModelloDocumento.multiplo == multiplo,
            ModelloDocumento.stato != "ELIMINATO",
        )
        .order_by(ModelloDocumento.created_at, ModelloDocumento.id)
    )
    return list(db.scalars(stmt))


def get_modello(db: Session, modello_id: uuid.UUID) -> ModelloDocumento | None:
    stmt = (
        select(ModelloDocumento)
        .options(
            joinedload(ModelloDocumento.tipo_documento),
        )
        .where(ModelloDocumento.id == modello_id, ModelloDocumento.stato != "ELIMINATO")
    )
    return db.scalar(stmt)


def crea_versione(
    db: Session,
    *,
    modello_documento_id: uuid.UUID,
    campi: list[ModelloCampoRichiesto],
    sezioni: list[SezioneModello] | None = None,
    formato_documentale: str = FORMATO_DOCUMENTALE,
    struttura_documentale: dict | None = None,
) -> ModelloDocumentoVersione:
    numero_versione = (
        db.scalar(
            select(func.max(ModelloDocumentoVersione.versione)).where(
                ModelloDocumentoVersione.modello_documento_id == modello_documento_id
            )
        )
        or 0
    ) + 1
    versione = ModelloDocumentoVersione(
        id=uuid.uuid4(),
        public_id=_prossimo_public_id(db, ModelloDocumentoVersione),
        modello_documento_id=modello_documento_id,
        versione=numero_versione,
        stato="BOZZA",
        formato_documentale=formato_documentale,
        struttura_documentale=deepcopy(struttura_documentale) if struttura_documentale is not None else {},
    )
    db.add(versione)
    db.flush()
    for campo in campi:
        campo.modello_versione_id = versione.id
        db.add(campo)
    # 003 T004: le sezioni si ereditano come i campi. Una versione nuova parte
    # da com'era il documento, non da un foglio bianco: e' quasi sempre una
    # correzione di quello precedente, non una riscrittura.
    for sezione in sezioni or ():
        sezione.modello_versione_id = versione.id
        db.add(sezione)
    db.flush()
    return versione


def get_ultima_versione_con_campi(
    db: Session, modello_id: uuid.UUID,
) -> ModelloDocumentoVersione | None:
    stmt = (
        select(ModelloDocumentoVersione)
        .where(ModelloDocumentoVersione.modello_documento_id == modello_id)
        .options(selectinload(ModelloDocumentoVersione.campi))
        .order_by(ModelloDocumentoVersione.versione.desc())
        .limit(1)
    )
    return db.scalar(stmt)


def get_edizione_derivata(
    db: Session, modello_origine_id: uuid.UUID, nome_dimensione: str, valore: str,
) -> ModelloDocumento | None:
    """L'edizione gia' derivata dall'origine per quel valore di dimensione.

    011 FR-013: la derivazione non e' piu' definita sulla lingua ma sulla
    dimensione. Il criterio che rende disponibile la funzione e' la policy -
    si deriva su una dimensione obbligatoria, perche' e' li' che il modello di
    origine ha certamente il valore di partenza - non il nome `lingua`.
    """
    return db.scalar(select(ModelloDocumento).where(
        ModelloDocumento.derivato_da_modello_id == modello_origine_id,
        ModelloDocumento.dimensioni[nome_dimensione].astext == valore,
        ModelloDocumento.stato != "ELIMINATO",
    ))


def sostituisci_sezioni(db: Session, *, versione: ModelloDocumentoVersione, sezioni: list[dict]) -> None:
    """Rimpiazza l'insieme delle sezioni della versione (003 T007).

    Cancella e riscrive invece di riconciliare riga per riga: l'insieme
    inviato **e'** la definizione della versione, e una riconciliazione
    dovrebbe comunque decidere cosa fare dei codici spariti - cioe' cancellare
    gli stessi record, con piu' passaggi e piu' modi di sbagliare.
    """
    versione.sezioni.clear()
    db.flush()
    for sezione in sezioni:
        db.add(SezioneModello(
            id=uuid.uuid4(),
            modello_versione_id=versione.id,
            codice=sezione["codice"],
            ordine=sezione["ordine"],
            contenuto=deepcopy(sezione["contenuto"]),
            ripeti_per=sezione.get("ripeti_per"),
        ))
    db.flush()


def get_versione_con_sezioni(db: Session, versione_id: uuid.UUID) -> ModelloDocumentoVersione | None:
    return db.scalar(
        select(ModelloDocumentoVersione)
        .where(ModelloDocumentoVersione.id == versione_id)
        .options(selectinload(ModelloDocumentoVersione.sezioni))
    )


def clona_sezioni(versione: ModelloDocumentoVersione) -> list[SezioneModello]:
    """Copia le sezioni per una versione nuova (003 T004).

    `contenuto` va copiato in profondita': senza, due versioni
    condividerebbero la stessa lista di blocchi e modificare la bozza
    cambierebbe anche il documento gia' pubblicato.
    """
    return [SezioneModello(
        id=uuid.uuid4(),
        codice=sezione.codice,
        ordine=sezione.ordine,
        contenuto=deepcopy(sezione.contenuto),
        ripeti_per=sezione.ripeti_per,
    ) for sezione in versione.sezioni]


def _sezioni_ordinate(versione: ModelloDocumentoVersione, sezioni: Sequence | None) -> list:
    """Le sezioni salvate, o quelle date (non salvate: 012 T081), in ordine di documento."""
    return sorted(versione.sezioni if sezioni is None else sezioni, key=lambda s: (s.ordine, s.codice))


def _blocchi_per_sezione(
    versione: ModelloDocumentoVersione, sezioni: Sequence | None = None,
) -> list[list[BloccoDocumento]]:
    """I blocchi di ogni sezione, in ordine, con `ordine` progressivo sull'intero documento."""
    risultato: list[list[BloccoDocumento]] = []
    progressivo = 0

    def ordina(blocchi: Sequence[BloccoDocumento]) -> list[BloccoDocumento]:
        nonlocal progressivo
        ordinati: list[BloccoDocumento] = []
        for blocco in sorted(blocchi, key=lambda b: b.ordine):
            ordine = progressivo
            progressivo += 1
            # Include anche i segnaposti scritti da client che non li dichiarano.
            dichiarati = list(dict.fromkeys([
                *blocco.placeholder_usati,
                *segnaposti_nei_frammenti(frammenti_del_blocco(blocco)),
            ]))
            ordinati.append(blocco.model_copy(update={
                "ordine": ordine,
                "placeholder_usati": dichiarati,
                "blocchi": ordina(blocco.blocchi) if blocco.blocchi is not None else None,
            }))
        return ordinati

    for sezione in _sezioni_ordinate(versione, sezioni):
        risultato.append(ordina([BloccoDocumento.model_validate(b) for b in sezione.contenuto or ()]))
    return risultato


def cornice_del_tipo(versione: ModelloDocumentoVersione) -> CornicePagina | None:
    """La cornice di pagina del tipo documento della versione (012 FR-011), se configurata."""
    grezza = versione.modello.tipo_documento.cornice_pagina
    return CornicePagina.model_validate(grezza) if grezza else None


def logo_del_tipo(versione: ModelloDocumentoVersione) -> bytes | None:
    """Il logo caricato per il tipo documento della versione (012 T066), se c'e'."""
    return versione.modello.tipo_documento.logo_cornice


def sezione_e_blocco(
    versione: ModelloDocumentoVersione, sezioni: Sequence | None = None,
) -> dict[int, tuple[str, str]]:
    """Per ogni `ordine` del documento composto, la sezione e l'`id` del blocco (012 T080).

    Il renderer conosce i blocchi solo per posizione nel documento piatto;
    l'editor li conosce per sezione e `id`, che e' unico solo nella sezione.
    """
    ordinate = _sezioni_ordinate(versione, sezioni)
    return {
        blocco.ordine: (sezione.codice, blocco.id)
        for sezione, blocchi in zip(ordinate, _blocchi_per_sezione(versione, sezioni), strict=True)
        for blocco in blocchi_con_figli(blocchi)
    }


def inizi_sezione(
    versione: ModelloDocumentoVersione, sezioni: Sequence | None = None,
) -> frozenset[int]:
    """L'`ordine` del primo blocco di ogni sezione, nella numerazione di `composizione_documentale`.

    Il documento composto e' una sequenza piatta e non dice dove finisce una
    sezione; la resa pero' ne ha bisogno, perche' li' la numerazione degli
    elenchi riparte (012 FR-015, research.md R3). Resta un'informazione per la
    resa e non entra nel formato.
    """
    return frozenset(
        sezione[0].ordine for sezione in _blocchi_per_sezione(versione, sezioni) if sezione
    )


def sezioni_per_resa(
    versione: ModelloDocumentoVersione, sezioni: Sequence | None = None,
) -> list[tuple[str, str | None, list[BloccoDocumento]]]:
    """Per ogni sezione, il codice, il campo su cui si ripete e i blocchi (014 FR-016i).

    I blocchi hanno la numerazione di `composizione_documentale`: chi espande
    una sezione ripetuta sa cosi' da quale blocco del documento viene ogni copia.
    """
    ordinate = _sezioni_ordinate(versione, sezioni)
    return [
        (sezione.codice, getattr(sezione, "ripeti_per", None), blocchi)
        for sezione, blocchi in zip(ordinate, _blocchi_per_sezione(versione, sezioni), strict=True)
    ]


def composizione_documentale(
    versione: ModelloDocumentoVersione, sezioni: Sequence | None = None,
) -> ModelloDocumentaleControllato:
    """Assembla il documento completo dalle sezioni ordinate (003 T003).

    Le sezioni sono il modo in cui il documento e' **conservato**; questa e' la
    forma in cui viene **letto**: un unico `ModelloDocumentaleControllato` con
    i blocchi di tutte le sezioni in sequenza. I blocchi sono rinumerati con
    un `ordine` progressivo globale, cosi' che due sezioni che internamente
    partono entrambe da zero non si sovrappongano una volta concatenate.

    `placeholder_usati` raccoglie l'unione di quelli dei blocchi: e' l'insieme
    che la validazione (003 US2) confronta con i campi del modello.
    """
    blocchi = [blocco for sezione in _blocchi_per_sezione(versione, sezioni) for blocco in sezione]
    placeholder: list[str] = []
    for blocco in blocchi_con_figli(blocchi):
        for nome in blocco.placeholder_usati:
            if nome not in placeholder:
                placeholder.append(nome)
    return ModelloDocumentaleControllato(
        id=str(versione.id),
        modello_versione_id=str(versione.id),
        formato=versione.formato_documentale,
        blocchi=blocchi,
        placeholder_usati=placeholder,
        spec_owner="specs/003-sezioni-placeholder-versionamento",
    )


def clona_campi(versione: ModelloDocumentoVersione) -> list[ModelloCampoRichiesto]:
    return [ModelloCampoRichiesto(
        id=uuid.uuid4(),
        codice=campo.codice,
        etichetta=campo.etichetta,
        descrizione=campo.descrizione,
        tipo_dato=campo.tipo_dato,
        obbligatorio=campo.obbligatorio,
        lingua=campo.lingua,
        ordine=campo.ordine,
        formato=campo.formato,
        valore_default=campo.valore_default,
        opzioni=deepcopy(campo.opzioni),
        validazione=deepcopy(campo.validazione),
        sotto_campi=deepcopy(campo.sotto_campi),
    ) for campo in versione.campi]


def get_versione(db: Session, versione_id: uuid.UUID) -> ModelloDocumentoVersione | None:
    stmt = (
        select(ModelloDocumentoVersione)
        .options(joinedload(ModelloDocumentoVersione.modello))
        .where(ModelloDocumentoVersione.id == versione_id)
    )
    return db.scalar(stmt)


def get_versione_pubblicata_corrente(
    db: Session,
    *,
    tipo_documento_id: uuid.UUID,
    percorso_categorizzazione: list[str],
    variante: str,
    dimensioni: dict[str, str],
    escludi_versione_id: uuid.UUID,
    multiplo: bool = False,
) -> ModelloDocumentoVersione | None:
    """La versione pubblicata che occupa gia' lo stesso slot (011 FR-004).

    Lo slot passa da cinque colonne a quattro termini, di cui uno composito.
    `dimensioni` si confronta per **uguaglianza JSONB**, che PostgreSQL valuta
    per contenuto e non per ordine di inserimento delle chiavi: due modelli che
    differiscono anche per una sola dimensione occupano slot diversi e restano
    entrambi pubblicati, invece di archiviarsi a vicenda.

    `variante` resta un termine distinto e non entra in `dimensioni` (FR-012):
    la decide l'admin, mentre le dimensioni le dichiara l'integrazione.
    """
    stmt = (
        select(ModelloDocumentoVersione)
        .join(ModelloDocumento, ModelloDocumentoVersione.modello_documento_id == ModelloDocumento.id)
        .where(
            ModelloDocumento.tipo_documento_id == tipo_documento_id,
            ModelloDocumento.percorso_categorizzazione == percorso_categorizzazione,
            ModelloDocumento.variante == variante,
            ModelloDocumento.dimensioni == dimensioni,
            # 014: pubblicare il multiplo non archivia il singolo, e viceversa.
            ModelloDocumento.multiplo == multiplo,
            ModelloDocumentoVersione.stato == "PUBBLICATO",
            ModelloDocumentoVersione.id != escludi_versione_id,
        )
    )
    return db.scalar(stmt)


def transizione_stato(
    db: Session,
    versione: ModelloDocumentoVersione,
    *,
    nuovo_stato: str,
) -> ModelloDocumentoVersione:
    versione.stato = nuovo_stato
    versione.updated_at = datetime.now(timezone.utc)
    if nuovo_stato == "PUBBLICATO":
        versione.pubblicato_at = datetime.now(timezone.utc)
        versione.pubblicato_il = datetime.now(timezone.utc)
    db.add(versione)
    db.flush()
    return versione
