"""Controlli sul testo del modello e sui dati ricevuti (016).

Via HTTP su PostgreSQL reale, con il renderer reale: il testo del PDF si legge
con un parser vero.
"""

from __future__ import annotations

import pytest

from tests.builder.test_builder_flow_api import (  # noqa: F401  (fixtures)
    _pubblica_fino_in_fondo,
    builder_client,
    catalogo_esterno,
    db_engine,
    integrazione_connessa,
)
from tests.builder.test_modello_multiplo import (  # noqa: F401  (fixtures)
    DATI_367_501,
    _crea,
    _multiplo_pubblicato,
    _richiesta,
    _sezioni,
    _versione,
    _violazioni,
    con_articolazioni,
    slot_pulito,
)
from tests.discovery.conftest import discovery_server  # noqa: F401  (fixture)
from tests.support.pdf import estrai_testo
from tests.support.postgres import postgres_database_url  # noqa: F401  (fixture)

DATI_SINGOLO = {k: v for k, v in DATI_367_501.items() if k != "articolazioni"}


def _paragrafo(*frammenti: dict, dichiarati: list[str] | None = None) -> dict:
    return {
        "id": "p", "tipo": "PARAGRAFO", "posizionamento": "BODY", "ordine": 0,
        "frammenti": list(frammenti), "placeholder_usati": dichiarati or [],
    }


def _bozza_singola(client) -> tuple[str, str]:
    modello = _crea(client, multiplo=False)
    assert modello.status_code == 201, modello.text
    versione = _versione(client, modello.json()["id"], con_articolazioni=False)
    assert versione.status_code == 201, versione.text
    return modello.json()["id"], versione.json()["id"]


# --- US2: etichette ------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.parametrize(("testo", "scritto", "motivo"), [
    ("Sede: {{sede lavoro}}.", "{{sede lavoro}}", "non puo' contenere spazi"),
    ("Sede: {{sedè}}.", "{{sedè}}", "caratteri non ammessi nel nome: è"),
    ("Sede: {{}}.", "{{}}", "etichetta vuota"),
    ("Sede: {{codice_bando e basta.", "{{codice_bando", "graffe aperte e mai chiuse"),
    ("Sede: codice_bando}} e basta.", "codice_bando}}", "graffe chiuse senza apertura"),
])
def test_un_etichetta_scritta_male_non_si_salva(builder_client, catalogo_esterno, slot_pulito, testo, scritto, motivo):
    modello_id, versione_id = _bozza_singola(builder_client)

    risposta = _sezioni(builder_client, modello_id, versione_id, [_paragrafo({"testo": testo})])

    assert risposta.status_code == 400, risposta.text
    assert risposta.json()["codice"] == "PLACEHOLDER_NON_VALIDO"
    violazioni = _violazioni(risposta)
    assert f'Sezione "posti": {scritto}' in violazioni
    assert motivo in violazioni


@pytest.mark.integration
def test_un_etichetta_spezzata_dalla_formattazione_non_si_salva(builder_client, catalogo_esterno, slot_pulito):
    """Il servizio sostituisce per frammento: `{{codice_` grassetto + `bando}}` resterebbe nel PDF."""
    modello_id, versione_id = _bozza_singola(builder_client)

    risposta = _sezioni(builder_client, modello_id, versione_id, [_paragrafo(
        {"testo": "Bando {{codice_", "grassetto": True}, {"testo": "bando}}."},
    )])

    assert risposta.status_code == 400, risposta.text
    assert "{{codice_bando}} non e' un'etichetta valida: spezzata da un cambio di formattazione" in _violazioni(risposta)


@pytest.mark.integration
def test_un_etichetta_nel_testo_ma_non_dichiarata_si_controlla_lo_stesso(builder_client, catalogo_esterno, slot_pulito):
    """FR-002: prima contava solo `placeholder_usati`, e un client diverso dall'editor poteva ometterla."""
    modello_id, versione_id = _bozza_singola(builder_client)

    ignota = _sezioni(builder_client, modello_id, versione_id,
                      [_paragrafo({"testo": "Sede: {{campo_che_non_esiste}}."})])
    assert ignota.status_code == 400, ignota.text
    assert "campo_che_non_esiste" in _violazioni(ignota)

    nota = _sezioni(builder_client, modello_id, versione_id, [_paragrafo({"testo": "Bando {{codice_bando}}."})])
    assert nota.status_code == 200, nota.text
    assert nota.json()["documento"]["placeholder_usati"] == ["codice_bando"]


@pytest.mark.integration
def test_le_etichette_si_controllano_anche_in_elenchi_e_tabelle(builder_client, catalogo_esterno, slot_pulito):
    modello_id, versione_id = _bozza_singola(builder_client)

    risposta = _sezioni(builder_client, modello_id, versione_id, [
        {"id": "e", "tipo": "ELENCO", "posizionamento": "BODY", "ordine": 0, "placeholder_usati": [],
         "elementi": [{"livello": 0, "frammenti": [{"testo": "voce {{in elenco}}"}]}]},
        {"id": "t", "tipo": "TABELLA", "posizionamento": "BODY", "ordine": 1, "placeholder_usati": [],
         "colonne": ["A"], "righe": [{"celle": [{"frammenti": [{"testo": "cella {{in cella}}"}]}]}]},
    ])

    assert risposta.status_code == 400, risposta.text
    violazioni = _violazioni(risposta)
    assert "{{in elenco}}" in violazioni and "{{in cella}}" in violazioni


@pytest.mark.integration
def test_un_etichetta_con_spazi_ai_bordi_si_riempie_nel_pdf(builder_client, catalogo_esterno, slot_pulito):
    """FR-003: prima passava la validazione e il PDF stampava `{{ codice_bando }}`."""
    modello_id, versione_id = _bozza_singola(builder_client)
    salvate = _sezioni(builder_client, modello_id, versione_id, [_paragrafo(
        {"testo": "Bando {{ codice_bando }} - {{titolo_it }}."},
    )])
    assert salvate.status_code == 200, salvate.text
    pubblicata = _pubblica_fino_in_fondo(builder_client, modello_id, versione_id)

    generazione = builder_client.post("/api/v1/documenti/genera", json=_richiesta(pubblicata["public_id"], DATI_SINGOLO))

    assert generazione.status_code == 200, generazione.text
    testo = estrai_testo(generazione.content)
    assert "Bando 367.501 - Selezione CTER." in testo
    assert "{{" not in testo


# --- US3: caratteri nei dati ---------------------------------------------------


def _errori(risposta) -> list[dict]:
    return [e for e in risposta.json()["errori"] if e["codice"] == "CARATTERE_NON_AMMESSO"]


@pytest.mark.integration
def test_un_carattere_che_il_pdf_non_stampa_e_rifiutato_e_nominato(builder_client, con_articolazioni, slot_pulito):
    """Prima `α` e `≥` sparivano dal PDF: fpdf2 li toglie con un avviso nel log."""
    _, pubblicata = _multiplo_pubblicato(builder_client)
    dati = {**DATI_367_501, "titolo_it": "Prova α ≥ 3 ✓"}

    valida = builder_client.post("/api/v1/documenti/valida", json=_richiesta(pubblicata["public_id"], dati))

    assert valida.status_code == 200, valida.text
    assert valida.json()["valido"] is False
    [errore] = _errori(valida)
    assert errore["campo"] == "titolo_it"
    for atteso in ("'α' (U+03B1)", "'≥' (U+2265)", "'✓' (U+2713)"):
        assert atteso in errore["messaggio"]

    genera = builder_client.post("/api/v1/documenti/genera", json=_richiesta(pubblicata["public_id"], dati))
    # Il contratto di `genera`: nessun PDF, l'esito dice perche'.
    assert genera.status_code == 200, genera.text
    assert genera.headers["content-type"].startswith("application/json")
    assert genera.json()["stato"] == "DATI_NON_VALIDI"
    errori = genera.json()["validazione"]["errori"]
    assert [(e["campo"], e["codice"]) for e in errori] == [("titolo_it", "CARATTERE_NON_AMMESSO")]


@pytest.mark.integration
def test_tag_html_e_caratteri_di_controllo_sono_rifiutati(builder_client, con_articolazioni, slot_pulito):
    _, pubblicata = _multiplo_pubblicato(builder_client)
    dati = {**DATI_367_501, "titolo_it": "<p>Selezione</p>", "sede_prescelta_it": "Roma\x07"}

    valida = builder_client.post("/api/v1/documenti/valida", json=_richiesta(pubblicata["public_id"], dati))

    per_campo = {e["campo"]: e["messaggio"] for e in _errori(valida)}
    assert "tag HTML <p>" in per_campo["titolo_it"]
    assert "carattere di controllo U+0007" in per_campo["sede_prescelta_it"]


@pytest.mark.integration
def test_codici_html_accentate_simboli_e_a_capo_sono_ammessi(builder_client, con_articolazioni, slot_pulito):
    _, pubblicata = _multiplo_pubblicato(builder_client)
    dati = {
        **DATI_367_501,
        "titolo_it": "CTER&nbsp;-&nbsp;con&nbsp;qualifiche&nbsp;speciali, citt&agrave; &amp; l&#8217;ufficio",
        "sede_prescelta_it": "Roma «sede» – € 1.000, § 3, n° 2\nseconda riga\tcon tab",
    }

    valida = builder_client.post("/api/v1/documenti/valida", json=_richiesta(pubblicata["public_id"], dati))

    assert valida.json() == {"valido": True, "errori": []}


@pytest.mark.integration
def test_il_controllo_vale_per_gli_elementi_di_un_campo_ripetibile(builder_client, con_articolazioni, slot_pulito):
    _, pubblicata = _multiplo_pubblicato(builder_client)
    articolazioni = [dict(e, campi=dict(e["campi"])) for e in DATI_367_501["articolazioni"]]
    articolazioni[0]["descrizione"] = "Tematica α"
    articolazioni[1]["campi"]["sede_lavoro"] = "ISMAR 😀"
    dati = {**DATI_367_501, "articolazioni": articolazioni}

    valida = builder_client.post("/api/v1/documenti/valida", json=_richiesta(pubblicata["public_id"], dati))

    campi = sorted(e["campo"] for e in _errori(valida))
    assert campi == ["articolazioni[TEMA_A].descrizione", "articolazioni[TEMA_B].campi.sede_lavoro"]
