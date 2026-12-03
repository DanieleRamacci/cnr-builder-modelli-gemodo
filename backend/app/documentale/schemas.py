"""Grammatica del documento composto: blocchi, asset, pagina (003 T002).

Queste definizioni nascevano in `app/quality/schemas.py`, che descrive le
entita' della readiness di qualita' della `009`. Finche' nessuno le usava a
runtime la collocazione era indifferente; ora le sezioni di una versione
modello ne serializzano una lista, e far dipendere `catalog`/`builder` dal
modulo che verifica la qualita' del progetto avrebbe invertito il verso della
dipendenza - il dominio non dipende da chi lo ispeziona.

Sono quindi **spostate qui**, non ricopiate: `app/quality/schemas.py` le
importa da questo modulo, cosi' la `009` continua a vedere gli stessi nomi e
non esistono due definizioni che possono divergere. E' l'alternativa che
`003` T002 prevede esplicitamente quando la separazione fra moduli rende
scomodo l'import diretto.

`GEMODO_DOCUMENT_V1` e' il formato: struttura controllata, nessun HTML o CSS
libero, nessuno script. I placeholder sono validati contro i campi del modello
alla scrittura delle sezioni e alla pubblicazione (003 US2).
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

FORMATO_DOCUMENTALE = "GEMODO_DOCUMENT_V1"


class DocumentaleBaseModel(BaseModel):
    """Base rigida: una chiave sconosciuta e' un errore, non un'estensione.

    Il documento e' una struttura controllata (decisione 2026-07-31): accettare
    chiavi non previste significherebbe far entrare contenuto arbitrario dalla
    porta di servizio, che e' proprio cio' che il formato esclude.
    """

    model_config = ConfigDict(extra="forbid")


class TipoBloccoDocumento(str, Enum):
    INTESTAZIONE = "INTESTAZIONE"
    LOGO = "LOGO"
    TITOLO = "TITOLO"
    PARAGRAFO = "PARAGRAFO"
    TABELLA = "TABELLA"
    COLONNE = "COLONNE"
    FIRMA = "FIRMA"
    FOOTER = "FOOTER"
    INTERRUZIONE_PAGINA = "INTERRUZIONE_PAGINA"
    ELENCO = "ELENCO"
    SOTTOSEZIONE_RIPETUTA = "SOTTOSEZIONE_RIPETUTA"


class PosizionamentoBlocco(str, Enum):
    TOP = "TOP"
    BODY = "BODY"
    BOTTOM_LEFT = "BOTTOM_LEFT"
    BOTTOM_RIGHT = "BOTTOM_RIGHT"
    BOTTOM_CENTER = "BOTTOM_CENTER"
    INLINE = "INLINE"
    COLUMN_LEFT = "COLUMN_LEFT"
    COLUMN_RIGHT = "COLUMN_RIGHT"


class AllineamentoTesto(str, Enum):
    """Come si dispone il testo **dentro** il blocco (012 FR-004).

    Distinto da `PosizionamentoBlocco`, che dice dove sta il blocco nella
    pagina: un paragrafo nel `BODY` puo' essere giustificato o centrato, e il
    posizionamento non sa dirlo.
    """

    SINISTRA = "SINISTRA"
    CENTRO = "CENTRO"
    DESTRA = "DESTRA"
    GIUSTIFICATO = "GIUSTIFICATO"


class TipoMarcatore(str, Enum):
    NUMERICO = "NUMERICO"
    ALFABETICO = "ALFABETICO"
    PUNTATO = "PUNTATO"


class FrammentoTesto(DocumentaleBaseModel):
    """Porzione di paragrafo con la propria enfasi (012 FR-001).

    `testo` e' testo puro: il formato non definisce alcun linguaggio di
    marcatura, quindi nessun carattere vi ha significato speciale. Il markup e'
    rifiutato alla scrittura (`quality/document_model.py`), non ripulito.
    """

    testo: str
    grassetto: bool = False
    corsivo: bool = False
    sottolineato: bool = False
    collegamento: str | None = None


class ElementoElenco(DocumentaleBaseModel):
    """Una voce di elenco. Il numero mostrato non e' un campo: lo calcola la resa (FR-015)."""

    livello: int = 0
    marcatore: TipoMarcatore = TipoMarcatore.NUMERICO
    frammenti: list[FrammentoTesto] = Field(default_factory=list)
    # 021 FR-005: la voce riparte da 1 (o da a) al suo livello; le seguenti
    # proseguono da li'. Falso non si scrive: i documenti di prima restano
    # identici, anche nel confronto delle sezioni per l'audit (FR-008).
    ricomincia: bool = Field(default=False, exclude_if=lambda valore: not valore)


class CellaTabella(DocumentaleBaseModel):
    """Una cella di tabella: testo a frammenti, con le stesse regole del paragrafo (014)."""

    frammenti: list[FrammentoTesto] = Field(default_factory=list)


class RigaTabella(DocumentaleBaseModel):
    """Una riga di tabella, tante celle quante colonne (014 R6).

    `ripeti_per` e' il codice di un campo ripetibile della versione: in
    generazione la riga si ripete una volta per ogni elemento di quel campo, e
    i segnaposti `{{<campo>.codice}}`, `{{<campo>.descrizione}}`,
    `{{<campo>.campi.<sotto-campo>}}` prendono i valori di quell'elemento
    (FR-016). `None` e' una riga fissa, che esce una volta.
    """

    celle: list[CellaTabella] = Field(default_factory=list)
    ripeti_per: str | None = None


class MascheraIntestazione(str, Enum):
    """Le impaginazioni dell'intestazione che si possono scegliere (012 T065)."""

    LOGO_CENTRO_TESTO_SOTTO = "LOGO_CENTRO_TESTO_SOTTO"


class MascheraPiePagina(str, Enum):
    TESTO_SINISTRA_NUMERO_DESTRA = "TESTO_SINISTRA_NUMERO_DESTRA"


class IntestazionePagina(DocumentaleBaseModel):
    maschera: MascheraIntestazione = MascheraIntestazione.LOGO_CENTRO_TESTO_SOTTO
    # Il logo e' quello caricato per il tipo documento: qui si dice solo se usarlo.
    con_logo: bool = True
    testo: list[FrammentoTesto] = Field(default_factory=list)


class PiePagina(DocumentaleBaseModel):
    maschera: MascheraPiePagina = MascheraPiePagina.TESTO_SINISTRA_NUMERO_DESTRA
    testo: list[FrammentoTesto] = Field(default_factory=list)
    numerazione_pagine: bool = True


class CornicePagina(DocumentaleBaseModel):
    """Cio' che si ripete su **ogni** pagina (012 FR-011).

    Appartiene al tipo documento, non al modello: vale per tutti i modelli di
    quel tipo. La impostano il gestore del contesto e l'amministratore
    (chiarimento del 2026-10-01). Intestazione e pie' di pagina sono
    indipendenti: si puo' averne uno solo. Il testo usa la grammatica a
    frammenti dei blocchi, con le stesse regole: niente markup.
    """

    intestazione: IntestazionePagina | None = None
    pie_pagina: PiePagina | None = None


class BloccoDocumento(DocumentaleBaseModel):
    """Elemento visuale ammesso nel modello documentale controllato.

    Dalla 012 il testo e' una sequenza di `frammenti`, non una stringa: il
    campo `contenuto` non esiste piu' e un blocco che lo porta e' rifiutato da
    `extra="forbid"` (FR-016, una sola forma).
    """

    id: str
    tipo: TipoBloccoDocumento
    frammenti: list[FrammentoTesto] = Field(default_factory=list)
    allineamento: AllineamentoTesto | None = None
    elementi: list[ElementoElenco] = Field(default_factory=list)
    posizionamento: PosizionamentoBlocco
    ordine: int = 0
    stile: str | None = None
    placeholder_usati: list[str] = Field(default_factory=list)
    regole_layout: dict[str, str] = Field(default_factory=dict)
    asset_ref: str | None = None
    colonne: list[str] = Field(default_factory=list)
    # 014: le righe di una TABELLA. Vuota e' la forma di prima, intestazione e
    # testo nei `frammenti`, che si rende come allora. Vuota non si serializza:
    # i blocchi salvati prima della 014 restano identici a quelli riletti, e
    # lo storico non vede sezioni "cambiate" che nessuno ha toccato.
    righe: list[RigaTabella] = Field(default_factory=list, exclude_if=lambda righe: not righe)
    ripeti_per: str | None = Field(default=None, min_length=1, max_length=128, exclude_if=lambda campo: campo is None)
    blocchi: list[BloccoDocumento] | None = Field(default=None, exclude_if=lambda blocchi: blocchi is None)


class TipoAsset(str, Enum):
    LOGO = "LOGO"
    IMMAGINE = "IMMAGINE"
    TIMBRO = "TIMBRO"
    ALTRO = "ALTRO"


class AssetDocumento(DocumentaleBaseModel):
    id: str
    tipo: TipoAsset
    versione: str | None = None
    storage_ref: str | None = None
    hash_file: str | None = None
    dimensioni_consentite: str | None = None
    spec_owner: str | None = None


class PaginaDocumento(DocumentaleBaseModel):
    size: str = "A4"
    orientamento: str = "PORTRAIT"
    margini: str = "standard-cnr"


class ModelloDocumentaleControllato(DocumentaleBaseModel):
    """Sorgente strutturata e versionata del layout/contenuto documentale."""

    id: str
    modello_versione_id: str
    formato: str = FORMATO_DOCUMENTALE
    pagina: PaginaDocumento = Field(default_factory=PaginaDocumento)
    regioni: list[str] = Field(default_factory=list)
    blocchi: list[BloccoDocumento] = Field(default_factory=list)
    asset: list[AssetDocumento] = Field(default_factory=list)
    stili_ammessi: list[str] = Field(default_factory=list)
    placeholder_usati: list[str] = Field(default_factory=list)
    spec_owner: str
    contiene_html_libero: bool = False
    contiene_css_libero: bool = False
    contiene_script: bool = False


# Lo stesso riconoscimento dei segnaposto dell'editor (`frontend/.../frammenti.ts`).
# Gli spazi ai bordi si tollerano (016 FR-003): l'editor li toglie, la
# generazione li riempie lo stesso.
SEGNAPOSTO = re.compile(r"{{\s*([A-Za-z0-9_.-]+)\s*}}")
_NOME_SEGNAPOSTO = re.compile(r"[A-Za-z0-9_.-]+")
# Fra due graffe doppie, senza attraversarne altre: `{{a {{b}}` e' `{{b}}`
# valida piu' un `{{` rimasto aperto.
_TRA_GRAFFE = re.compile(r"{{((?:(?!{{|}}).)*?)}}", re.DOTALL)


_APERTA = re.compile(r"{{\S*")
_CHIUSA = re.compile(r"\S*}}")


def _estratto(testo: str, lunghezza: int = 30) -> str:
    testo = " ".join(testo.split())
    return testo if len(testo) <= lunghezza else testo[:lunghezza] + "..."


def difetti_etichette(frammenti: list[FrammentoTesto]) -> list[tuple[str, str]]:
    """Le etichette scritte male nel testo, come (testo scritto, motivo) (016 FR-004).

    Cio' che sta fra `{{` e `}}` e' un'etichetta, comunque ci sia arrivato:
    scritto a mano, incollato o dal menu. Se non e' un nome di campo usabile,
    nel PDF uscirebbe con le graffe. Il testo si legge **concatenato**, cosi'
    da vedere anche l'etichetta spezzata da un cambio di enfasi, che il
    servizio non sostituirebbe perche' sostituisce per frammento.
    """
    testo = "".join(frammento.testo for frammento in frammenti)
    inizi: list[int] = []
    posizione = 0
    for frammento in frammenti:
        inizi.append(posizione)
        posizione += len(frammento.testo)

    def frammento_di(indice: int) -> int:
        return max(i for i, inizio in enumerate(inizi) if inizio <= indice) if inizi else 0

    difetti: list[tuple[str, str]] = []
    resti: list[str] = []
    ultimo = 0
    for trovata in _TRA_GRAFFE.finditer(testo):
        scritto = trovata.group(0)
        nome = trovata.group(1).strip()
        if not nome:
            difetti.append((scritto, "etichetta vuota"))
        elif not _NOME_SEGNAPOSTO.fullmatch(nome):
            if any(carattere.isspace() for carattere in nome):
                difetti.append((scritto, "il nome non puo' contenere spazi"))
            else:
                estranei = sorted({c for c in nome if not _NOME_SEGNAPOSTO.fullmatch(c)})
                difetti.append((scritto, "caratteri non ammessi nel nome: " + " ".join(estranei)))
        elif frammento_di(trovata.start()) != frammento_di(trovata.end() - 1):
            difetti.append((
                scritto,
                "spezzata da un cambio di formattazione: va riscritta tutta con lo stesso stile",
            ))
        resti.append(testo[ultimo:trovata.start()])
        ultimo = trovata.end()
    resti.append(testo[ultimo:])
    for resto in resti:
        # Si cita la parola con le graffe, quella che chi scrive deve cercare.
        if aperta := _APERTA.search(resto):
            difetti.append((_estratto(aperta.group(0)), "graffe aperte e mai chiuse"))
        if chiusa := _CHIUSA.search(resto):
            difetti.append((_estratto(chiusa.group(0)), "graffe chiuse senza apertura"))
    return difetti


def frammenti_del_blocco(blocco: BloccoDocumento) -> list[FrammentoTesto]:
    """Tutti i frammenti di testo di un blocco: i suoi, delle voci e delle celle."""
    return [
        *blocco.frammenti,
        *(frammento for voce in blocco.elementi for frammento in voce.frammenti),
        *(frammento for riga in blocco.righe for cella in riga.celle for frammento in cella.frammenti),
    ]


def blocco_con_contenuto(blocco: BloccoDocumento) -> bool:
    """Un blocco che rende qualcosa, anche se non contiene un segnaposto."""
    return bool(
        any(frammento.testo.strip() for frammento in frammenti_del_blocco(blocco))
        or blocco.colonne
        or blocco.asset_ref
    )


def blocchi_con_figli(blocchi: list[BloccoDocumento]) -> list[BloccoDocumento]:
    """I blocchi e il loro eventuale contenuto, nell'ordine del documento."""
    return [figlio for blocco in blocchi for figlio in [blocco, *(blocco.blocchi or [])]]


def segnaposti_nei_frammenti(frammenti: list[FrammentoTesto]) -> list[str]:
    """I segnaposti scritti nel testo, nell'ordine in cui compaiono, senza ripetizioni."""
    trovati: list[str] = []
    for frammento in frammenti:
        for nome in SEGNAPOSTO.findall(frammento.testo):
            if nome not in trovati:
                trovati.append(nome)
    return trovati
