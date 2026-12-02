"""Salvataggio, anteprima e PDF di un bando con sottosezioni in più articoli."""

import pytest

from tests.builder.test_builder_flow_api import (  # noqa: F401 (fixture)
    _pubblica_fino_in_fondo,
    builder_client,
    catalogo_esterno,
    db_engine,
    integrazione_connessa,
)
from tests.builder.test_modello_multiplo import (  # noqa: F401 (fixture)
    DATI_367_501,
    _crea,
    _paragrafo,
    _richiesta,
    _versione,
    _violazioni,
    con_articolazioni,
    slot_pulito,
)
from tests.discovery.conftest import discovery_server  # noqa: F401 (fixture)
from tests.support.pdf import estrai_testo
from tests.support.postgres import postgres_database_url  # noqa: F401 (fixture)


def _sottosezione(*blocchi, id="figli", ordine=0, campo="articolazioni"):
    return {"id": id, "tipo": "SOTTOSEZIONE_RIPETUTA", "posizionamento": "BODY",
            "ordine": ordine, "ripeti_per": campo, "blocchi": list(blocchi)}


def _elenco(id, ordine, *voci):
    return {"id": id, "tipo": "ELENCO", "posizionamento": "BODY", "ordine": ordine,
            "elementi": [{"livello": livello, "marcatore": marcatore, "frammenti": [{"testo": testo}]}
                         for livello, marcatore, testo in voci]}


@pytest.mark.integration
def test_sottosezioni_nel_pdf_con_contatori_indipendenti(builder_client, con_articolazioni, slot_pulito):
    modello = _crea(builder_client, multiplo=True).json()
    versione = _versione(builder_client, modello["id"], con_articolazioni=True).json()
    base = f"/api/v1/builder/modelli/{modello['id']}/versioni/{versione['id']}"
    corpo = {"sezioni": [
        {"codice": "requisiti", "ordine": 0, "contenuto": [
            _elenco("prima", 0, (0, "NUMERICO", "Premessa comune {{titolo_it}}")),
            _sottosezione(
                # L'API ricava i segnaposti anche quando il client non li dichiara.
                _elenco("requisito", 0, (0, "NUMERICO", "Requisito {{articolazioni.codice}}"),
                        (1, "ALFABETICO", "Diploma"), (1, "ALFABETICO", "Titolo equivalente")),
                _paragrafo("capoverso", "Valgono le condizioni particolari indicate di seguito.", ordine=1),
                _elenco("esperienza", 2, (0, "NUMERICO", "Esperienza documentata")),
                ordine=1,
            ),
            _elenco("dopo", 2, (0, "NUMERICO", "Conclusione comune")),
        ]},
        {"codice": "sedi", "ordine": 1, "contenuto": [
            _sottosezione(_paragrafo("sede", "Sede assegnata {{articolazioni.campi.sede_lavoro}}")),
        ]},
    ]}
    salvate = builder_client.put(f"{base}/sezioni", json=corpo)
    assert salvate.status_code == 200, salvate.text
    riaperte = builder_client.get(f"{base}/sezioni").json()
    assert riaperte["sezioni"][0]["contenuto"][1]["blocchi"][0]["id"] == "requisito"
    assert "articolazioni.codice" in riaperte["documento"]["placeholder_usati"]

    anteprima = builder_client.post(f"{base}/anteprima", json={})
    assert anteprima.status_code == 200, anteprima.text
    testo = estrai_testo(anteprima.content)
    assert testo.count("1. Requisito") == 2
    assert "Codice (1)" in testo and "Codice (2)" in testo

    pubblicata = _pubblica_fino_in_fondo(builder_client, modello["id"], versione["id"])
    figli = list(reversed(DATI_367_501["articolazioni"]))
    for numero_figli in (1, 2, 3):
        dati = {**DATI_367_501, "articolazioni": figli[:numero_figli]}
        generazione = builder_client.post("/api/v1/documenti/genera", json=_richiesta(pubblicata["public_id"], dati))
        assert generazione.status_code == 200, generazione.text
        testo = estrai_testo(generazione.content)
        assert testo.count("1. Premessa comune Selezione CTER") == 1
        assert testo.count("2. Conclusione comune") == 1
        assert testo.count("a) Diploma") == testo.count("b) Titolo equivalente") == numero_figli
        assert testo.count("2. Esperienza documentata") == numero_figli
        requisiti = [testo.index(f"1. Requisito {figlio['codice']}") for figlio in dati["articolazioni"]]
        sedi = [testo.index(f"Sede assegnata {figlio['campi']['sede_lavoro']}") for figlio in dati["articolazioni"]]
        assert [testo.index("Premessa comune"), *requisiti, testo.index("Conclusione comune"), *sedi] == sorted([
            testo.index("Premessa comune"), *requisiti, testo.index("Conclusione comune"), *sedi,
        ])


@pytest.mark.integration
def test_piu_sottosezioni_nella_stessa_sezione(builder_client, con_articolazioni, slot_pulito):
    """020 FR-010: ogni sottosezione si ripete nel suo punto, con contatori propri."""
    modello = _crea(builder_client, multiplo=True).json()
    versione = _versione(builder_client, modello["id"], con_articolazioni=True).json()
    base = f"/api/v1/builder/modelli/{modello['id']}/versioni/{versione['id']}"
    contenuto = [
        _elenco("prima", 0, (0, "NUMERICO", "Comune iniziale")),
        _sottosezione(_elenco("uno", 0, (0, "NUMERICO", "Titolo {{articolazioni.codice}}")), ordine=1),
        _elenco("mezzo", 2, (0, "NUMERICO", "Comune centrale")),
        _sottosezione(_elenco("due", 0, (0, "NUMERICO", "Sede {{articolazioni.codice}}")), id="altri", ordine=3),
        _elenco("fine", 4, (0, "NUMERICO", "Comune finale")),
    ]
    salvate = builder_client.put(f"{base}/sezioni", json={"sezioni": [
        {"codice": "requisiti", "ordine": 0, "contenuto": contenuto}]})
    assert salvate.status_code == 200, salvate.text
    riaperte = builder_client.get(f"{base}/sezioni").json()["sezioni"][0]["contenuto"]
    assert [b["id"] for b in riaperte] == ["prima", "figli", "mezzo", "altri", "fine"]

    anteprima = builder_client.post(f"{base}/anteprima", json={})
    assert anteprima.status_code == 200, anteprima.text

    pubblicata = _pubblica_fino_in_fondo(builder_client, modello["id"], versione["id"])
    generazione = builder_client.post(
        "/api/v1/documenti/genera", json=_richiesta(pubblicata["public_id"], DATI_367_501))
    assert generazione.status_code == 200, generazione.text
    testo = estrai_testo(generazione.content)
    codici = [figlio["codice"] for figlio in DATI_367_501["articolazioni"]]
    attesi = ["1. Comune iniziale", *(f"1. Titolo {c}" for c in codici), "2. Comune centrale",
              *(f"1. Sede {c}" for c in codici), "3. Comune finale"]
    posizioni = [testo.index(atteso) for atteso in attesi]
    assert posizioni == sorted(posizioni)
    assert all(testo.count(atteso) == 1 for atteso in attesi)


@pytest.mark.integration
@pytest.mark.parametrize(("blocchi", "stato", "violazione"), [
    ([_sottosezione(_paragrafo("p", "{{titolo_it}}"))], 400, "in una sottosezione ripetuta vanno solo i suoi"),
    ([_sottosezione({**_paragrafo("p", "Testo"), "placeholder_usati": ["titolo_it"]})],
     400, "in una sottosezione ripetuta vanno solo i suoi"),
    ([_sottosezione({"id": "tabella", "tipo": "TABELLA", "posizionamento": "BODY",
                   "colonne": ["{{articolazioni.codice}}"]})], 400, "dal titolo della colonna in una cella"),
    ([_sottosezione(_paragrafo("p", "testo"), campo="sedi")], 400, "non è un campo ripetibile del modello"),
    ([_sottosezione(_sottosezione(id="annidata"))], 422, "una sottosezione ripetuta non può contenerne"),
])
def test_salvataggio_rifiuta_una_sottosezione_non_valida(
    builder_client, con_articolazioni, slot_pulito, blocchi, stato, violazione,
):
    modello = _crea(builder_client, multiplo=True).json()
    versione = _versione(builder_client, modello["id"], con_articolazioni=True).json()
    risposta = builder_client.put(f"/api/v1/builder/modelli/{modello['id']}/versioni/{versione['id']}/sezioni",
                                  json={"sezioni": [{"codice": "requisiti", "ordine": 0, "contenuto": blocchi}]})
    assert risposta.status_code == stato, risposta.text
    assert violazione in _violazioni(risposta)
