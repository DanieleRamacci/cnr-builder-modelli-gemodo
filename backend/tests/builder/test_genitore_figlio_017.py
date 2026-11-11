"""Bando genitore e bando figlio (017): una sola sezione figlio per campo ripetibile.

Via HTTP su PostgreSQL reale.
"""

from __future__ import annotations

import pytest

from tests.builder.test_builder_flow_api import (  # noqa: F401  (fixtures)
    builder_client,
    catalogo_esterno,
    db_engine,
    integrazione_connessa,
)
from tests.builder.test_modello_multiplo import (  # noqa: F401  (fixtures)
    ARTICOLO_TEMATICA,
    PREMESSA,
    _crea,
    _versione,
    _violazioni,
    con_articolazioni,
    slot_pulito,
)
from tests.discovery.conftest import discovery_server  # noqa: F401  (fixture)
from tests.support.postgres import postgres_database_url  # noqa: F401  (fixture)


def _salva(client, modello_id: str, versione_id: str, sezioni: list[dict]):
    return client.put(f"/api/v1/builder/modelli/{modello_id}/versioni/{versione_id}/sezioni",
                      json={"sezioni": sezioni})


@pytest.mark.integration
def test_una_seconda_sezione_figlio_e_rifiutata(builder_client, con_articolazioni, slot_pulito):
    modello = _crea(builder_client, multiplo=True).json()
    versione = _versione(builder_client, modello["id"], con_articolazioni=True).json()

    risposta = _salva(builder_client, modello["id"], versione["id"], [
        {"codice": "premessa", "ordine": 0, "contenuto": [PREMESSA]},
        {"codice": "tematica", "ordine": 1, "ripeti_per": "articolazioni", "contenuto": ARTICOLO_TEMATICA},
        {"codice": "tematica-bis", "ordine": 2, "ripeti_per": "articolazioni", "contenuto": ARTICOLO_TEMATICA},
    ])

    assert risposta.status_code == 400, risposta.text
    assert risposta.json()["codice"] == "PLACEHOLDER_NON_VALIDO"
    assert ("sezione tematica-bis: la sezione bando figlio per 'articolazioni' e' gia' 'tematica'"
            in _violazioni(risposta))


@pytest.mark.integration
def test_una_sezione_figlio_e_una_riga_ripetuta_in_una_sezione_genitore_convivono(
    builder_client, con_articolazioni, slot_pulito,
):
    """La riga ripetuta resta un'alternativa dentro una sezione genitore (017, chiarimento)."""
    modello = _crea(builder_client, multiplo=True).json()
    versione = _versione(builder_client, modello["id"], con_articolazioni=True).json()
    from tests.builder.test_modello_multiplo import RIGA_RIPETUTA, RIGA_TOTALE, _tabella

    risposta = _salva(builder_client, modello["id"], versione["id"], [
        {"codice": "premessa", "ordine": 0,
         "contenuto": [PREMESSA, _tabella("posti", [RIGA_RIPETUTA, RIGA_TOTALE])]},
        {"codice": "tematica", "ordine": 1, "ripeti_per": "articolazioni", "contenuto": ARTICOLO_TEMATICA},
    ])

    assert risposta.status_code == 200, risposta.text
