"""Pydantic schemas for the builder admin API (creation/publication of models)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.builder.repository import NOME_LIVELLO
from app.discovery.schemas import CatalogoDiscovery
from app.documentale.schemas import (
    BloccoDocumento,
    CornicePagina,
    MascheraIntestazione,
    MascheraPiePagina,
    ModelloDocumentaleControllato,
)

StrutturaDisponibileResponse = CatalogoDiscovery
StrutturaTipoDocumentoResponse = CatalogoDiscovery


LinguaFiltro = Literal["IT", "EN"]
StatoVersioneFiltro = Literal[
    "BOZZA", "IN_REVISIONE", "APPROVATO", "PUBBLICATO", "ARCHIVIATO", "SOSPESO"
]


from app.builder.storico import EventoStorico

class FiltriModelli(BaseModel):
    """Filtri dell'elenco modelli, applicati lato server (007 FR-028).

    Vivono qui e non nel client perche' la lista e' paginata: filtrare dopo
    `limit` restituirebbe la pagina in mano invece dell'insieme. Un campo
    assente significa "non filtrare"; per selezionare i modelli senza livello
    si usa il token esplicito `TUTTI`.
    """

    model_config = ConfigDict(extra="forbid")

    codice_tipo_documento: str | None = Field(default=None, min_length=1, max_length=128)
    integrazione_id: uuid.UUID | None = None
    codice_tipologia: str | None = Field(default=None, min_length=1, max_length=128)
    codice_categoria: str | None = Field(default=None, min_length=1, max_length=128)
    lingua: LinguaFiltro | None = None
    livello_professionale: str | None = Field(default=None, min_length=1, max_length=64)
    variante: str | None = Field(default=None, min_length=1, max_length=64)
    stato_versione: StatoVersioneFiltro | None = None
    ricerca: str | None = Field(default=None, min_length=1, max_length=200)


class VociFiltriModelli(BaseModel):
    """Valori selezionabili nei filtri dell'elenco modelli (007 FR-028).

    Ricavati dai modelli esistenti nel contesto, non dall'albero discovery:
    l'elenco modelli non dipende dal discovery e non deve iniziare a dipenderne
    per riempire delle tendine. Una voce presente qui produce sempre almeno un
    risultato.
    """

    codici_tipo_documento: list[str]
    codici_tipologia: list[str]
    codici_categoria: list[str]
    lingue: list[str]
    livelli_professionali: list[str]
    varianti: list[str]


class IntegrazioneVisibile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    codice: str
    nome: str
    codice_contesto: str


class CreaModelloRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    codice_tipo_documento: str = Field(min_length=1)
    integrazione_id: uuid.UUID | None = None
    percorso_categorizzazione: list[str] | None = Field(default=None, min_length=1, max_length=64)
    codice_categoria: str | None = None
    codice_tipologia: str | None = None
    # 011: la categorizzazione arriva come mappa per nome di dimensione. Una
    # chiave assente significa dimensione non valorizzata, ed e' l'unico modo per
    # esprimerlo (FR-006); un valore vuoto e' rifiutato perche' renderebbe
    # ambigua quella distinzione.
    dimensioni: dict[str, str] = Field(default_factory=dict)
    # 014 FR-009a: modello per bandi con articolazioni. Ammesso solo se la
    # foglia dichiara campi ripetibili; non si cambia dopo la creazione.
    multiplo: bool = False
    # Campi di transizione, equivalenti alle chiavi corrispondenti della mappa.
    # Restano finche' il frontend non ha adottato `dimensioni`.
    lingua: Literal["IT", "EN"] | None = None
    livello_professionale: str | None = Field(default=None, min_length=1, max_length=64)
    # 002 FR-019: il gestore scrive **in cosa** differisce, non il codice di
    # variante, che genera il sistema. Serve solo quando la categorizzazione e'
    # gia' occupata da un altro modello; li' diventa obbligatoria.
    nota: str | None = Field(default=None, min_length=1, max_length=500)

    def dimensioni_effettive(self) -> dict[str, str]:
        """La mappa, con i campi di transizione fusi dentro."""
        effettive = dict(self.dimensioni)
        if self.lingua is not None:
            effettive["lingua"] = self.lingua
        if self.livello_professionale is not None:
            effettive[NOME_LIVELLO] = self.livello_professionale
        return effettive

    @model_validator(mode="after")
    def verifica_selezione(self) -> CreaModelloRequest:
        if self.percorso_categorizzazione is None and not self.codice_categoria:
            raise ValueError("Indicare percorso_categorizzazione oppure codice_categoria")
        if self.percorso_categorizzazione is not None and any(not codice for codice in self.percorso_categorizzazione):
            raise ValueError("Il percorso non puo' contenere codici vuoti")
        for nome, valore in self.dimensioni.items():
            if not nome or not valore:
                raise ValueError("Nome e valore di una dimensione non possono essere vuoti")
        # Indicare lo stesso nome due volte con valori diversi e' un errore, non
        # una precedenza silenziosa: il chiamante non saprebbe quale ha vinto.
        for campo, nome in (("lingua", "lingua"), ("livello_professionale", NOME_LIVELLO)):
            valore = getattr(self, campo)
            if valore is not None and self.dimensioni.get(nome) not in (None, valore):
                raise ValueError(f"'{campo}' e dimensioni['{nome}'] indicano valori diversi")
        return self


class ModelloResponse(BaseModel):
    id: str
    public_id: int | None
    codice: str
    nome: str
    codice_tipo_documento: str
    codice_categoria: str
    codice_tipologia: str | None
    percorso_categorizzazione: list[str]
    variante: str
    # 011: l'insieme completo. `lingua` e `livello_professionale` restano come
    # proiezione per il frontend non ancora migrato, e sono ora nullable: un
    # tipo documento che non dichiara la lingua non ne ha una da esporre.
    dimensioni: dict[str, str] = Field(default_factory=dict)
    lingua: str | None = None
    livello_professionale: str | None = None
    derivato_da_modello_id: str | None = None
    nota: str | None = None
    multiplo: bool = False


class CreaVarianteRequest(BaseModel):
    """Una variante dello stesso modello (002 FR-019, T048).

    Eredita categorizzazione e dimensioni dal modello di origine: l'unica cosa
    che il gestore fornisce e' la nota. Da non confondere con
    `CreaEdizioneDerivataRequest`, che cambia una **dimensione** (tipicamente
    la lingua) e non la variante.
    """

    model_config = ConfigDict(extra="forbid")

    nota: str = Field(min_length=1, max_length=500)


class CreaEdizioneDerivataRequest(BaseModel):
    """Su quale dimensione, e con quale valore, derivare l'edizione (011 FR-013).

    `lingua` resta accettata come forma di transizione: e' il caso che la
    funzione copriva da sola prima che la derivazione si generalizzasse, ed e'
    l'unico che il bando usa oggi.
    """

    model_config = ConfigDict(extra="forbid")

    nome_dimensione: str | None = Field(default=None, min_length=1, max_length=64)
    valore: str | None = Field(default=None, min_length=1, max_length=64)
    lingua: Literal["IT", "EN"] | None = None

    def dimensione_derivata(self) -> tuple[str, str]:
        if self.nome_dimensione is not None:
            return self.nome_dimensione, self.valore
        return "lingua", self.lingua

    @model_validator(mode="after")
    def verifica_selezione(self) -> CreaEdizioneDerivataRequest:
        if self.nome_dimensione is not None and self.valore is None:
            raise ValueError("Indicando 'nome_dimensione' serve anche 'valore'")
        if self.nome_dimensione is None and self.lingua is None:
            raise ValueError("Indicare 'nome_dimensione' e 'valore', oppure 'lingua'")
        if self.nome_dimensione == "lingua" and self.lingua not in (None, self.valore):
            raise ValueError("'lingua' e 'valore' indicano valori diversi")
        return self


class CampoVersioneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    codice: str
    lingua: str = "IT"


class CreaVersioneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campi: list[CampoVersioneRequest]


class SezioneRequest(BaseModel):
    """Una sezione nella definizione completa inviata dal builder (003 T007)."""

    model_config = ConfigDict(extra="forbid")

    codice: str = Field(min_length=1, max_length=128)
    ordine: int = Field(ge=0)
    contenuto: list[BloccoDocumento] = Field(default_factory=list)
    # 014 FR-016i: il codice di un campo ripetibile della versione; la sezione
    # esce una volta per ogni suo elemento. Assente, esce una volta.
    ripeti_per: str | None = Field(default=None, min_length=1, max_length=128)


class RichiestaAnteprima(BaseModel):
    """Corpo facoltativo dell'anteprima (012 FR-009).

    `valori` sostituisce il fac-simile di alcuni segnaposto con testi
    realistici. Non sono dati ufficiali e non vengono conservati.
    """

    model_config = ConfigDict(extra="forbid")

    valori: dict[str, str] = Field(default_factory=dict)


class InizioPaginaResponse(BaseModel):
    """Dove comincia una pagina dopo la prima, nei termini dell'editor (012 T080).

    `sezione` e `blocco` sono il codice della sezione e l'`id` del blocco che si
    sta scrivendo quando la pagina finisce, `voce` l'indice della voce se e' un
    elenco; `riga` e' quante righe di quel blocco restano sulla pagina prima
    (0: il blocco comincia sulla pagina nuova). Senza blocco, la pagina e'
    cominciata fra due blocchi.

    Le misure in mm sono lo spazio fra i due fogli, come nel PDF (012 T083):
    il vuoto rimasto in fondo alla pagina prima, la zona del suo pie' di
    pagina e quella dell'intestazione della pagina nuova. L'editor ci disegna
    pie' di pagina e intestazione, perche' si veda quanto posto prendono.
    """

    pagina: int
    sezione: str | None
    blocco: str | None
    voce: int | None
    riga: int
    spazio_libero_mm: float
    margine_basso_mm: float
    margine_alto_mm: float


class ImpaginazioneResponse(BaseModel):
    """Le pagine dell'anteprima della bozza, come le scrive il renderer (012 T080)."""

    pagine: int
    inizi_pagina: list[InizioPaginaResponse]


class SostituisciSezioniRequest(BaseModel):
    """L'insieme completo delle sezioni della versione.

    Ogni invio e' una **definizione intera**, non una modifica incrementale:
    stessa semantica della configurazione in `010`. Con l'aggiornamento per
    singola sezione il riordino avrebbe richiesto una sequenza di chiamate,
    ognuna transitoriamente incoerente con le altre; qui l'ordine finale
    arriva in un colpo solo e il server non deve indovinare stati intermedi.
    """

    model_config = ConfigDict(extra="forbid")

    sezioni: list[SezioneRequest] = Field(default_factory=list)

    @model_validator(mode="after")
    def verifica_codici(self) -> SostituisciSezioniRequest:
        codici = [s.codice for s in self.sezioni]
        if len(set(codici)) != len(codici):
            raise ValueError("Due sezioni non possono avere lo stesso codice")
        return self


class SezioneResponse(BaseModel):
    codice: str
    ordine: int
    contenuto: list[BloccoDocumento]
    ripeti_per: str | None = None


class SezioniResponse(BaseModel):
    """Le sezioni, piu' il documento che compongono una volta concatenate."""

    modello_versione_id: str
    stato_versione: str
    modificabile: bool
    sezioni: list[SezioneResponse]
    documento: ModelloDocumentaleControllato


class VersioneResponse(BaseModel):
    id: str
    public_id: int | None
    modello_id: str
    numero_versione: int
    stato: str
    pubblicato_at: datetime | None


class PolicyDimensioneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nome_dimensione: str = Field(min_length=1, max_length=64)
    consente_valore_generico: bool
    # 011 DEC-011-DEFAULT-DIMENSIONE: il valore che il form preseleziona.
    # None significa "nessuna preselezione", che per una dimensione generica
    # equivale a "il default e' non valorizzarla".
    valore_default: str | None = Field(default=None, min_length=1, max_length=64)
    # Chiudere il generico lascia senza valore ammesso i modelli pubblicati che
    # non valorizzano la dimensione. Il cambio resta permesso - la scelta e'
    # dell'admin per DEC-011-POLICY-LINGUA-ALL-ADMIN, e vietarlo creerebbe un
    # vicolo cieco - ma non deve poter accadere per distrazione.
    conferma_impatto: bool = False


class PolicyDimensioneResponse(BaseModel):
    nome_dimensione: str
    consente_valore_generico: bool
    # Da dove viene il valore qui sopra: una riga salvata dall'admin, oppure il
    # ripiego che il backend applica comunque quando la riga non c'e'. Serve a
    # distinguere "deciso" da "non ancora deciso" senza costringere chi legge a
    # conoscere il ripiego: il comportamento e' gia' in `consente_valore_generico`.
    origine: Literal["registrata", "ripiego"] = "registrata"
    valore_default: str | None = None
    modelli_pubblicati_che_la_valorizzano: int = 0
    # Modelli pubblicati che NON la valorizzano: l'insieme che chiudere il
    # generico lascia senza valore ammesso, e quindi la conseguenza da leggere
    # prima di chiuderlo.
    modelli_pubblicati_senza_valore: int = 0


class DimensioneNonConfigurata(BaseModel):
    """Una dimensione vista sull'albero live ma priva di policy registrata.

    `NodoDiscovery` ha `extra="allow"`, quindi senza questa segnalazione una
    dimensione nuova sparirebbe in silenzio (DEC-002-POLICY).
    """

    nome_dimensione: str
    motivo: str = "Nessuna policy registrata per questa dimensione"
    modelli_pubblicati_che_la_valorizzano: int = 0


class PolicyDimensioniResponse(BaseModel):
    codice_tipo_documento: str
    policy: list[PolicyDimensioneResponse]
    dimensioni_non_configurate: list[DimensioneNonConfigurata]


class CampoVersioneResponse(BaseModel):
    """Il contratto dati della versione, come lo espone l'anteprima del builder.

    Deliberatamente identico per forma a `CampoRichiestoSchema` del catalogo, ma
    leggibile anche su una BOZZA: il catalogo risponde solo su versioni
    pubblicate.
    """

    codice: str
    etichetta: str
    tipo: str
    # Assente se la foglia discovery dichiara le lingue per se' (contratto 0.7.0):
    # il campo vale allora per tutte, e non ha una lingua propria da esporre.
    lingua: str | None = None
    obbligatorio: bool
    ordine: int
    descrizione: str | None = None
    # 014: solo per un campo ripetibile, i sotto-campi di ogni elemento.
    sotto_campi: list[dict[str, Any]] | None = None


class VersioneDettaglioResponse(VersioneResponse):
    campi: list[CampoVersioneResponse]


class EdizioneCollegataResponse(BaseModel):
    """Un'edizione derivata da questo modello, per esempio l'inglese (018)."""

    id: uuid.UUID
    codice: str
    nome: str
    dimensioni: dict[str, str]


class ModelloDettaglioResponse(ModelloResponse):
    codice_contesto: str
    integrazione_id: uuid.UUID | None
    created_at: datetime
    dimensioni_non_disponibili: list[str] = Field(default_factory=list)
    # 018: le edizioni collegate non eliminate. Il builder ci porta invece di
    # proporre di crearne una che esiste gia'.
    edizioni_derivate: list[EdizioneCollegataResponse] = Field(default_factory=list)
    versioni: list[VersioneDettaglioResponse]


class ModelloGestioneResponse(ModelloResponse):
    codice_contesto: str
    integrazione_id: uuid.UUID | None
    created_at: datetime
    # Username di chi ha creato il modello, dall'audit; None per i modelli nati
    # senza evento di creazione (seed storici).
    creato_da: str | None = None
    versioni: list[VersioneResponse]


class StoricoModelloResponse(BaseModel):
    """Chi ha fatto cosa su un modello, dal piu' recente (solo amministratori)."""

    modello_id: uuid.UUID
    codice: str
    nome: str
    codice_contesto: str
    stato: str
    eventi: list[EventoStorico]


class PermessoProfilo(BaseModel):
    codice: str
    descrizione: str


class ContestoProfilo(BaseModel):
    """Un contesto del token, i ruoli che vi si hanno e cio' che concedono (007 FR-034)."""

    codice: str
    ruoli: list[str]
    permessi: list[PermessoProfilo]


class ProfiloResponse(BaseModel):
    """Chi e' l'utente per GEMODO, calcolato dal backend (007 T114, T115).

    `permessi` e' l'unione di quelli diretti e di quelli dei contesti: e'
    l'insieme su cui l'interfaccia decide cosa mostrare, lo stesso su cui il
    backend decide cosa autorizzare.
    """

    soggetto: str
    client_id: str
    permessi_diretti: list[PermessoProfilo]
    contesti: list[ContestoProfilo]
    permessi: list[str]


class CorniceTipoDocumento(BaseModel):
    """La cornice di un tipo documento, per la pagina che la imposta (012 T067)."""

    cornice: CornicePagina | None = None
    logo_presente: bool = False
    maschere_intestazione: list[str] = Field(default_factory=list)
    maschere_pie_pagina: list[str] = Field(default_factory=list)


class CorniceModello(CorniceTipoDocumento):
    """La cornice che il modello eredita dal suo tipo documento, per l'editor (012 T070).

    Porta anche dove si imposta: l'editor la mostra e, se manca, rimanda li'.
    """

    integrazione_id: str | None = None
    codice_tipo_documento: str
    codice_contesto: str
