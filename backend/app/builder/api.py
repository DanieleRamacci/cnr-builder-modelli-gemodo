"""Builder admin API: read available structure, create models/versions, publish workflow.

Protected by GEMODO_MODELLI_GESTORE, scoped per DEC-001-CONTESTO-SOSTITUISCE-
UFFICIO (verify_scrittura_su_contesto, enforced in BuilderService, never here
directly - the target tipo documento's codice_contesto is only known after
loading it from the DB).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, Response

from app.builder.integrazioni_service import IntegrazioniManagerService, get_integrazioni_manager_service
from app.builder.schemas import (
    StoricoModelloResponse,
    CorniceModello,
    CorniceTipoDocumento,
    ContestoProfilo,
    PermessoProfilo,
    ProfiloResponse,
    ImpaginazioneResponse,
    InizioPaginaResponse,
    RichiestaAnteprima,
    SezioneResponse,
    SezioniResponse,
    SostituisciSezioniRequest,
    FiltriModelli,
    VociFiltriModelli,
    LinguaFiltro,
    StatoVersioneFiltro,
    CreaModelloRequest,
    CreaEdizioneDerivataRequest,
    CreaVarianteRequest,
    CreaVersioneRequest,
    IntegrazioneVisibile,
    ModelloResponse,
    ModelloDettaglioResponse,
    ModelloGestioneResponse,
    PolicyDimensioneResponse,
    PolicyDimensioniResponse,
    VersioneDettaglioResponse,
    StrutturaDisponibileResponse,
    StrutturaTipoDocumentoResponse,
    VersioneResponse,
)
from app.builder import repository as builder_service_repository
from app.configurazione.service import IntegrazioniService, get_integrazioni_service
from app.documentale.schemas import CornicePagina, MascheraIntestazione, MascheraPiePagina
from app.builder.repository import NOME_LIVELLO
from app.builder.service import BuilderService, get_builder_service
from app.catalog.models import ModelloDocumento, ModelloDocumentoVersione
from app.common.security import (
    DESCRIZIONI_PERMESSI,
    PrincipalGEMODO,
    permessi_nel_contesto,
    require_principal,
)

router = APIRouter(prefix="/api/v1/builder", tags=["builder"])


@router.get("/contesti", response_model=list[str])
def lista_contesti(principal: PrincipalGEMODO = Depends(require_principal),
                  service: BuilderService = Depends(get_builder_service)):
    return service.contesti(principal)


@router.get("/modelli", response_model=list[ModelloGestioneResponse])
def lista_modelli(
    codice_contesto: str = Query(min_length=1, max_length=64),
    offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100),
    # Filtri espliciti invece di un modello annidato: compaiono uno per uno
    # nell'OpenAPI, che e' il contratto che il frontend consuma (007 FR-028).
    codice_tipo_documento: str | None = Query(default=None, min_length=1, max_length=128),
    integrazione_id: uuid.UUID | None = Query(default=None),
    codice_tipologia: str | None = Query(default=None, min_length=1, max_length=128),
    codice_categoria: str | None = Query(default=None, min_length=1, max_length=128),
    lingua: LinguaFiltro | None = Query(default=None),
    livello_professionale: str | None = Query(default=None, min_length=1, max_length=64),
    variante: str | None = Query(default=None, min_length=1, max_length=64),
    stato_versione: StatoVersioneFiltro | None = Query(default=None),
    ricerca: str | None = Query(default=None, min_length=1, max_length=200),
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
):
    filtri = FiltriModelli(
        codice_tipo_documento=codice_tipo_documento, integrazione_id=integrazione_id,
        codice_tipologia=codice_tipologia, codice_categoria=codice_categoria,
        lingua=lingua, livello_professionale=livello_professionale,
        variante=variante, stato_versione=stato_versione, ricerca=ricerca,
    )
    modelli = service.lista(principal, codice_contesto, offset=offset, limit=limit, filtri=filtri)
    creatori = service.creatori(modelli)
    return [_modello_gestione_response(model, creatori.get(model.id)) for model in modelli]


# Dichiarata prima di /modelli/{modelloId}: altrimenti "filtri" verrebbe
# interpretato come un id e la rotta risponderebbe 422.
@router.get("/modelli/filtri", response_model=VociFiltriModelli)
def voci_filtro_modelli(
    codice_contesto: str = Query(min_length=1, max_length=64),
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VociFiltriModelli:
    return VociFiltriModelli(**service.voci_filtro(principal, codice_contesto))


@router.get("/modelli/{modelloId}/storico", response_model=StoricoModelloResponse)
def storico_modello(
    modelloId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
):
    """Chi ha fatto cosa sul modello e da dove (interfaccia o API), solo amministratori."""
    modello, eventi = service.storico(principal, modelloId)
    return StoricoModelloResponse(
        modello_id=modello.id, codice=modello.codice, nome=modello.nome,
        codice_contesto=modello.tipo_documento.codice_contesto, stato=modello.stato, eventi=eventi,
    )


@router.get("/modelli/{modelloId}", response_model=ModelloDettaglioResponse)
def dettaglio_modello(
    modelloId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
):
    """Dettaglio con il contratto dati, leggibile anche su una BOZZA (2b ridotta)."""
    modello = service.dettaglio(principal, modelloId)
    return ModelloDettaglioResponse(
        **_modello_response(modello).model_dump(),
        codice_contesto=modello.tipo_documento.codice_contesto,
        integrazione_id=modello.tipo_documento.integrazione_id,
        created_at=modello.created_at,
        dimensioni_non_disponibili=service.dimensioni_non_disponibili(modello),
        edizioni_derivate=[
            {"id": e.id, "codice": e.codice, "nome": e.nome, "dimensioni": e.dimensioni}
            for e in sorted(modello.edizioni_derivate, key=lambda e: e.codice)
            if e.stato != "ELIMINATO"
        ],
        versioni=[
            VersioneDettaglioResponse(
                **_versione_response(v).model_dump(),
                campi=[
                    {
                        "codice": campo.codice,
                        "etichetta": campo.etichetta,
                        "tipo": campo.tipo_dato,
                        "lingua": campo.lingua,
                        "obbligatorio": campo.obbligatorio,
                        "ordine": campo.ordine,
                        "descrizione": campo.descrizione,
                        "sotto_campi": campo.sotto_campi,
                    }
                    for campo in sorted(v.campi, key=lambda c: (c.ordine, c.codice))
                ],
            )
            for v in sorted(modello.versioni, key=lambda v: v.versione, reverse=True)
        ],
    )


def _modello_response(modello: ModelloDocumento) -> ModelloResponse:
    return ModelloResponse(
        id=str(modello.id),
        public_id=modello.public_id,
        codice=modello.codice,
        nome=modello.nome,
        codice_tipo_documento=modello.tipo_documento.codice,
        codice_categoria=modello.codice_categoria,
        codice_tipologia=modello.codice_tipologia,
        percorso_categorizzazione=modello.percorso_categorizzazione,
        variante=modello.variante,
        dimensioni=modello.dimensioni,
        lingua=modello.dimensioni.get("lingua"),
        livello_professionale=modello.dimensioni.get(NOME_LIVELLO),
        derivato_da_modello_id=str(modello.derivato_da_modello_id) if modello.derivato_da_modello_id else None,
        nota=modello.nota,
        multiplo=modello.multiplo,
    )


def _modello_gestione_response(modello: ModelloDocumento, creato_da: str | None = None) -> ModelloGestioneResponse:
    return ModelloGestioneResponse(
        **_modello_response(modello).model_dump(),
        codice_contesto=modello.tipo_documento.codice_contesto,
        integrazione_id=modello.tipo_documento.integrazione_id,
        created_at=modello.created_at,
        creato_da=creato_da,
        versioni=[_versione_response(v) for v in sorted(
            modello.versioni, key=lambda v: v.versione, reverse=True
        )],
    )


def _versione_response(versione: ModelloDocumentoVersione) -> VersioneResponse:
    return VersioneResponse(
        id=str(versione.id),
        public_id=versione.public_id,
        modello_id=str(versione.modello_documento_id),
        numero_versione=versione.versione,
        stato=versione.stato,
        pubblicato_at=versione.pubblicato_at,
    )


@router.get("/tipi-documento/{codiceTipoDocumento}/policy-dimensioni", response_model=PolicyDimensioniResponse)
def leggi_policy_dimensioni(
    codiceTipoDocumento: str,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
):
    """Policy registrate e dimensioni ancora prive di policy (DEC-002-POLICY)."""
    tipo, policy, non_configurate, conteggi, impatti, ripieghi = service.policy_dimensioni(
        principal, codiceTipoDocumento
    )
    return PolicyDimensioniResponse(
        codice_tipo_documento=tipo.codice,
        policy=[
            PolicyDimensioneResponse(
                nome_dimensione=p.nome_dimensione,
                consente_valore_generico=p.consente_valore_generico,
                valore_default=p.valore_default,
                modelli_pubblicati_che_la_valorizzano=conteggi[p.nome_dimensione],
                modelli_pubblicati_senza_valore=impatti[p.nome_dimensione],
            )
            for p in policy
        ] + [
            # Le dimensioni senza riga registrata, col valore che il backend
            # applica comunque: chi legge vede la regola vera, non deve
            # ricostruirla. Restano segnalate anche in
            # `dimensioni_non_configurate`, che e' il segnale per l'admin.
            PolicyDimensioneResponse(
                nome_dimensione=nome,
                consente_valore_generico=ripieghi[nome],
                valore_default=None,
                modelli_pubblicati_che_la_valorizzano=conteggi[nome],
                modelli_pubblicati_senza_valore=impatti[nome],
                origine="ripiego",
            )
            for nome in non_configurate
        ],
        dimensioni_non_configurate=[
            {
                "nome_dimensione": nome,
                "modelli_pubblicati_che_la_valorizzano": conteggi[nome],
            }
            for nome in non_configurate
        ],
    )


# La policy si scrive da un endpoint solo, quello di `configurazione`
# (`PUT /api/v1/configurazione/integrazioni/{id}/tipi-documento/{codice}/policy-dimensioni`):
# e' li' che arriva l'albero dell'integrazione, quindi e' l'unico punto che puo'
# verificare che la dimensione sia davvero dichiarata prima di registrarne la
# policy. Qui esisteva un secondo PUT che quella verifica non la faceva e
# accettava ruoli piu' larghi: due strade per lo stesso dato, con controlli
# diversi. La lettura resta invece disponibile anche qui, perche' serve al
# builder per costruire il form e non richiede il ruolo di amministratore.


@router.get("/tipi-documento/{codiceTipoDocumento}/struttura-disponibile", response_model=StrutturaDisponibileResponse, response_model_exclude_none=True)
def get_struttura_disponibile(
    codiceTipoDocumento: str,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> StrutturaDisponibileResponse:
    return service.struttura_disponibile(principal, codiceTipoDocumento)


@router.get("/integrazioni", response_model=list[IntegrazioneVisibile])
def lista_integrazioni_manager(
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniManagerService = Depends(get_integrazioni_manager_service),
) -> list[IntegrazioneVisibile]:
    return service.lista(principal)


@router.get("/integrazioni/{integrazioneId}/tipi-documento", response_model=list[str])
def lista_tipi_documento_live(
    integrazioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniManagerService = Depends(get_integrazioni_manager_service),
) -> list[str]:
    return service.tipi_documento(integrazioneId, principal)


@router.get(
    "/integrazioni/{integrazioneId}/tipi-documento/{codice}/struttura",
    response_model=StrutturaTipoDocumentoResponse,
    response_model_exclude_none=True,
)
def get_struttura_live_per_integrazione(
    integrazioneId: uuid.UUID,
    codice: str,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniManagerService = Depends(get_integrazioni_manager_service),
) -> StrutturaTipoDocumentoResponse:
    return service.struttura(integrazioneId, codice, principal)


@router.post("/modelli", response_model=ModelloResponse, status_code=201)
def crea_modello(
    request: CreaModelloRequest,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> ModelloResponse:
    modello = service.crea_modello(principal, request)
    return _modello_response(modello)


@router.delete("/modelli/{modelloId}", status_code=204)
def elimina_modello(
    modelloId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
):
    service.elimina(principal, modelloId)


@router.post(
    "/modelli/{modelloId}/edizioni-derivate",
    response_model=ModelloGestioneResponse,
    status_code=201,
)
def crea_edizione_derivata(
    modelloId: uuid.UUID,
    request: CreaEdizioneDerivataRequest,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> ModelloGestioneResponse:
    return _modello_gestione_response(
        service.crea_edizione_derivata(principal, modelloId, request)
    )


@router.post(
    "/modelli/{modelloId}/varianti",
    response_model=ModelloGestioneResponse,
    status_code=201,
)
def crea_variante(
    modelloId: uuid.UUID,
    request: CreaVarianteRequest,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> ModelloGestioneResponse:
    """Una variante dello stesso modello (002 FR-019, T048).

    Eredita categorizzazione, dimensioni e livello dall'origine: si indica solo
    in cosa differisce. Distinta da `edizioni-derivate`, che cambia il valore
    di una dimensione e non la variante.
    """
    return _modello_gestione_response(service.crea_variante(principal, modelloId, request))


@router.post("/modelli/{modelloId}/multiplo", response_model=ModelloGestioneResponse, status_code=201)
def crea_multiplo(
    modelloId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> ModelloGestioneResponse:
    """Il modello multiplo della stessa categorizzazione, dal testo del singolo (014 FR-009e)."""
    return _modello_gestione_response(service.crea_multiplo(principal, modelloId))


@router.post("/modelli/{modelloId}/versioni", response_model=VersioneResponse, status_code=201)
def crea_versione(
    modelloId: uuid.UUID,
    request: CreaVersioneRequest,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VersioneResponse:
    versione = service.crea_versione(principal, modelloId, request.campi)
    return _versione_response(versione)


def _sezioni_response(versione) -> SezioniResponse:
    return SezioniResponse(
        modello_versione_id=str(versione.id),
        stato_versione=versione.stato,
        # Il builder non deve dedurre da se' se il form e' scrivibile:
        # la regola di FR-005 sta nel backend, e questa ne e' la proiezione.
        modificabile=versione.stato == "BOZZA",
        sezioni=[
            SezioneResponse(codice=s.codice, ordine=s.ordine, contenuto=s.contenuto or [], ripeti_per=s.ripeti_per)
            for s in sorted(versione.sezioni, key=lambda s: (s.ordine, s.codice))
        ],
        documento=builder_service_repository.composizione_documentale(versione),
    )


_MASCHERE = {
    "maschere_intestazione": [m.value for m in MascheraIntestazione],
    "maschere_pie_pagina": [m.value for m in MascheraPiePagina],
}
_CORNICE = "/integrazioni/{integrazioneId}/tipi-documento/{codice}/cornice"


@router.get(_CORNICE, response_model=CorniceTipoDocumento)
def cornice_tipo_documento(
    integrazioneId: uuid.UUID,
    codice: str,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniService = Depends(get_integrazioni_service),
) -> CorniceTipoDocumento:
    """Intestazione e pie' di pagina del tipo documento (012 FR-011, T067).

    Per il gestore del contesto dell'integrazione e per l'amministratore.
    """
    cornice, logo = service.cornice_live(integrazioneId, codice, principal)
    return CorniceTipoDocumento(cornice=cornice, logo_presente=logo, **_MASCHERE)


@router.put(_CORNICE, response_model=CorniceTipoDocumento)
def imposta_cornice_tipo_documento(
    integrazioneId: uuid.UUID,
    codice: str,
    request: CornicePagina,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniService = Depends(get_integrazioni_service),
) -> CorniceTipoDocumento:
    """Registra la cornice: vale da subito per tutti i modelli del tipo, anteprima compresa."""
    cornice, logo = service.imposta_cornice_live(integrazioneId, codice, request, principal)
    return CorniceTipoDocumento(cornice=cornice, logo_presente=logo, **_MASCHERE)


@router.get(_CORNICE + "/logo", response_class=Response, responses={200: {"content": {"image/png": {}}}})
def logo_cornice(
    integrazioneId: uuid.UUID,
    codice: str,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniService = Depends(get_integrazioni_service),
) -> Response:
    return Response(service.logo_cornice(integrazioneId, codice, principal), media_type="image/png")


@router.put(_CORNICE + "/logo", status_code=204)
async def carica_logo_cornice(
    integrazioneId: uuid.UUID,
    codice: str,
    richiesta: Request,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniService = Depends(get_integrazioni_service),
) -> Response:
    """Il logo dell'intestazione, come corpo della richiesta (PNG o JPEG, al massimo 1 MB)."""
    service.carica_logo_cornice(integrazioneId, codice, await richiesta.body(), principal)
    return Response(status_code=204)


@router.delete(_CORNICE + "/logo", status_code=204)
def rimuovi_logo_cornice(
    integrazioneId: uuid.UUID,
    codice: str,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: IntegrazioniService = Depends(get_integrazioni_service),
) -> Response:
    service.rimuovi_logo_cornice(integrazioneId, codice, principal)
    return Response(status_code=204)


@router.get("/modelli/{modelloId}/cornice", response_model=CorniceModello)
def cornice_modello(
    modelloId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> CorniceModello:
    """La cornice che il modello eredita dal suo tipo documento, per l'editor (012 T070)."""
    tipo = service.dettaglio(principal, modelloId).tipo_documento
    return CorniceModello(
        cornice=CornicePagina.model_validate(tipo.cornice_pagina) if tipo.cornice_pagina else None,
        logo_presente=tipo.logo_cornice is not None,
        integrazione_id=str(tipo.integrazione_id) if tipo.integrazione_id else None,
        codice_tipo_documento=tipo.codice,
        codice_contesto=tipo.codice_contesto,
        **_MASCHERE,
    )


@router.get("/profilo", response_model=ProfiloResponse)
def profilo(principal: PrincipalGEMODO = Depends(require_principal)) -> ProfiloResponse:
    """Contesti, ruoli e permessi dell'utente, per la pagina profilo e per l'interfaccia (007 FR-034).

    Basta essere autenticati: dire a qualcuno cosa puo' fare non richiede
    alcun permesso. Un contesto i cui ruoli non sono mappati compare con
    nessun permesso, ed e' proprio cio' che l'utente deve poter vedere.
    """
    def descritto(codice: str) -> PermessoProfilo:
        return PermessoProfilo(codice=codice, descrizione=DESCRIZIONI_PERMESSI.get(codice, codice))

    contesti = [
        ContestoProfilo(
            codice=codice,
            ruoli=list(ruoli),
            permessi=[descritto(p) for p in sorted(permessi_nel_contesto(principal, codice))],
        )
        for codice, ruoli in principal.ruoli_contesto
    ]
    return ProfiloResponse(
        soggetto=principal.subject,
        client_id=principal.client_id,
        permessi_diretti=[descritto(p) for p in principal.ruoli_diretti],
        contesti=contesti,
        # L'unione esplicita, non `principal.ruoli`: e' la stessa che
        # verificano le rotte, contesto per contesto, qualunque sia il modo in
        # cui il principale e' stato costruito.
        permessi=sorted(
            set(principal.ruoli)
            | {p.codice for contesto in contesti for p in contesto.permessi}
        ),
    )


@router.get(
    "/modelli/{modelloId}/versioni/{versioneId}/sezioni",
    response_model=SezioniResponse,
)
def leggi_sezioni(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> SezioniResponse:
    """Sezioni della versione e documento che compongono (003 T006).

    Leggibili in qualunque stato: vedere com'e' fatto un documento pubblicato
    e' lecito, ed e' modificarlo che non lo e'.
    """
    return _sezioni_response(service.sezioni(principal, modelloId, versioneId))


@router.put(
    "/modelli/{modelloId}/versioni/{versioneId}/sezioni",
    response_model=SezioniResponse,
)
def sostituisci_sezioni(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    request: SostituisciSezioniRequest,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> SezioniResponse:
    """Sostituisce l'intero insieme di sezioni (003 T007/T008).

    Ogni invio e' una definizione completa, non una modifica incrementale.
    Su una versione che non e' in `BOZZA` risponde `409
    MODELLO_VERSIONE_NON_MODIFICABILE`.
    """
    versione = service.sostituisci_sezioni(principal, modelloId, versioneId, request.sezioni)
    return _sezioni_response(versione)


@router.post(
    "/modelli/{modelloId}/versioni/{versioneId}/anteprima",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def anteprima_versione(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    request: RichiestaAnteprima | None = None,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> Response:
    """Anteprima PDF di una versione in BOZZA, con valori fac-simile (012 US4).

    Non e' una generazione: niente documento registrato, niente idempotenza,
    niente permessi di generazione (FR-010). Autorizza chi compone.
    """
    pdf, nome_file = service.anteprima(
        principal, modelloId, versioneId, (request.valori if request else {}),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{nome_file}"',
            "X-GEMODO-Anteprima": "true",
        },
    )


@router.post(
    "/modelli/{modelloId}/versioni/{versioneId}/impaginazione",
    response_model=ImpaginazioneResponse,
)
def impaginazione_versione(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    request: SostituisciSezioniRequest | None = None,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> ImpaginazioneResponse:
    """Dove comincia ogni pagina dell'anteprima della bozza (012 T080, T081).

    L'editor lo usa per mostrare dove finisce un foglio. Con le sezioni nel
    corpo misura il testo non ancora salvato, senza scriverlo; senza corpo,
    quello salvato. Stesse regole e stesse autorizzazioni dell'anteprima.
    """
    pagine, inizi = service.impaginazione(
        principal, modelloId, versioneId, request.sezioni if request else None,
    )
    return ImpaginazioneResponse(
        pagine=pagine, inizi_pagina=[InizioPaginaResponse(**inizio) for inizio in inizi],
    )


@router.post("/modelli/{modelloId}/versioni/{versioneId}/invia-revisione", response_model=VersioneResponse)
def invia_revisione(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VersioneResponse:
    return _versione_response(service.transizione(principal, versioneId, "IN_REVISIONE", modello_id=modelloId))


@router.post("/modelli/{modelloId}/versioni/{versioneId}/approva", response_model=VersioneResponse)
def approva(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VersioneResponse:
    return _versione_response(service.transizione(principal, versioneId, "APPROVATO", modello_id=modelloId))


@router.post("/modelli/{modelloId}/versioni/{versioneId}/archivia", response_model=VersioneResponse)
def archivia(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VersioneResponse:
    """Ritira dal catalogo una versione pubblicata o sospesa (002 T032).

    La transizione era gia' ammessa e raggiungibile dal service, ma nessun
    endpoint la esponeva: l'unico modo di archiviare era pubblicarne un'altra
    sullo stesso slot, cioe' un effetto collaterale invece di una scelta.
    """
    return _versione_response(service.transizione(principal, versioneId, "ARCHIVIATO", modello_id=modelloId))


@router.post("/modelli/{modelloId}/versioni/{versioneId}/sospendi", response_model=VersioneResponse)
def sospendi(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VersioneResponse:
    """Sospende una versione pubblicata (002 T032).

    Da `SOSPESO` si puo' solo archiviare: la sospensione non e' una pausa da
    cui si torna indietro, ed e' la stessa macchina a stati a dirlo.
    """
    return _versione_response(service.transizione(principal, versioneId, "SOSPESO", modello_id=modelloId))


@router.post("/modelli/{modelloId}/versioni/{versioneId}/pubblica", response_model=VersioneResponse)
def pubblica(
    modelloId: uuid.UUID,
    versioneId: uuid.UUID,
    principal: PrincipalGEMODO = Depends(require_principal),
    service: BuilderService = Depends(get_builder_service),
) -> VersioneResponse:
    return _versione_response(service.transizione(principal, versioneId, "PUBBLICATO", modello_id=modelloId))
