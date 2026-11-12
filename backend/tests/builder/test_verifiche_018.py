"""Verifiche dalle prove in test del 2026-11-12 (018).

Via HTTP su PostgreSQL reale.
"""

from __future__ import annotations

import pytest

from tests.builder.test_builder_flow_api import (  # noqa: F401  (fixtures)
    _crea_modello,
    _crea_versione,
    _pubblica_fino_in_fondo,
    builder_client,
    catalogo_esterno,
    db_engine,
    integrazione_connessa,
)
from tests.discovery.conftest import discovery_server  # noqa: F401  (fixture)
from tests.support.postgres import postgres_database_url  # noqa: F401  (fixture)

CATALOGO = "/api/v1/catalogo/modelli?tipo_documento=BANDO_CONCORSO&profilo=RICERCATORE"


@pytest.mark.integration
def test_un_bando_inglese_trova_il_modello_anche_con_la_sigla_eng(builder_client, catalogo_esterno):
    """Il discovery GEBAN dichiara `ENG`; il catalogo accettava solo `EN` e rispondeva 400."""
    italiano = _crea_modello(builder_client, codice="lingua-018", lingua="IT")
    versione = _crea_versione(builder_client, italiano["id"])
    inglese = builder_client.post(
        f"/api/v1/builder/modelli/{italiano['id']}/edizioni-derivate", json={"lingua": "EN"},
    ).json()
    _pubblica_fino_in_fondo(builder_client, italiano["id"], versione["id"])
    _pubblica_fino_in_fondo(builder_client, inglese["id"], inglese["versioni"][0]["id"])

    for richiesta in ("&lingua=EN", "&lingua=ENG", "&lingua=eng", "&dimensione[lingua]=ENG"):
        risposta = builder_client.get(CATALOGO + richiesta)
        assert risposta.status_code == 200, (richiesta, risposta.text)
        assert inglese["public_id"] in [m["modello_id"] for m in risposta.json()["modelli"]], richiesta
        assert {m["lingua"] for m in risposta.json()["modelli"]} == {"EN"}, richiesta

    italiani = builder_client.get(CATALOGO + "&lingua=ITA")
    assert italiani.status_code == 200, italiani.text
    assert italiano["public_id"] in [m["modello_id"] for m in italiani.json()["modelli"]]

    sconosciuta = builder_client.get(CATALOGO + "&lingua=FR")
    assert sconosciuta.status_code == 400


@pytest.mark.integration
def test_l_edizione_inglese_di_una_variante_ne_porta_la_descrizione(builder_client, catalogo_esterno):
    """In test l'edizione inglese di una variante compariva come "variante - descrizione non indicata"."""
    base = _crea_modello(builder_client, codice="variante-018", lingua="IT")
    _crea_versione(builder_client, base["id"])
    variante = builder_client.post(
        f"/api/v1/builder/modelli/{base['id']}/varianti", json={"nota": "Senza prova preselettiva"},
    )
    assert variante.status_code == 201, variante.text

    inglese = builder_client.post(
        f"/api/v1/builder/modelli/{variante.json()['id']}/edizioni-derivate", json={"lingua": "EN"},
    )

    assert inglese.status_code == 201, inglese.text
    assert inglese.json()["variante"] == variante.json()["variante"]
    assert inglese.json()["nota"] == "Senza prova preselettiva"
    assert inglese.json()["derivato_da_modello_id"] == variante.json()["id"]
