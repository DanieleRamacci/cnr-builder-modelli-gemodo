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


@pytest.mark.integration
def test_il_codice_del_modello_porta_otto_cifre_dell_id(builder_client, catalogo_esterno):
    modello = _crea_modello(builder_client, codice="codice-corto-018", lingua="IT")

    suffisso = modello["codice"].rsplit("-", 1)[-1]
    assert suffisso == modello["id"].replace("-", "")[:8]


@pytest.mark.integration
def test_un_codice_gia_assegnato_non_si_riusa(builder_client, catalogo_esterno, monkeypatch):
    """Con 8 cifre una coincidenza e' possibile: si riprova con un altro id, senza errore per chi crea."""
    import uuid as uuid_reale

    from app.builder import service as servizio

    primo = _crea_modello(builder_client, codice="collisione-018", lingua="IT")
    _crea_versione(builder_client, primo["id"])

    # Il primo tentativo produce lo stesso codice del modello esistente, come
    # se le 8 cifre coincidessero; il secondo un codice libero.
    proposti = iter([uuid_reale.UUID("1" * 32), uuid_reale.UUID("f" * 32)])

    class UuidControllato:
        UUID = uuid_reale.UUID

        @staticmethod
        def uuid4():
            return next(proposti, uuid_reale.uuid4())

    originale = servizio._identita_modello
    tentativi: list[str] = []

    def identita(**kwargs):
        codice, nome = originale(**kwargs)
        codice = primo["codice"] if not tentativi else codice
        tentativi.append(codice)
        return codice, nome

    monkeypatch.setattr(servizio, "uuid", UuidControllato)
    monkeypatch.setattr(servizio, "_identita_modello", identita)
    variante = builder_client.post(
        f"/api/v1/builder/modelli/{primo['id']}/varianti", json={"nota": "Collisione simulata"},
    )

    assert variante.status_code == 201, variante.text
    assert variante.json()["id"] == str(uuid_reale.UUID("f" * 32))
    assert tentativi[0] == primo["codice"]
    assert variante.json()["codice"] == tentativi[1] != primo["codice"]


@pytest.mark.integration
def test_un_modello_con_edizioni_collegate_non_si_elimina(builder_client, catalogo_esterno):
    """In test l'italiano eliminato lasciava l'inglese senza origine, e GEBAN non lo abbinava piu'."""
    italiano = _crea_modello(builder_client, codice="elimina-018", lingua="IT")
    _crea_versione(builder_client, italiano["id"])
    inglese = builder_client.post(
        f"/api/v1/builder/modelli/{italiano['id']}/edizioni-derivate", json={"lingua": "EN"},
    ).json()

    rifiutata = builder_client.delete(f"/api/v1/builder/modelli/{italiano['id']}")
    assert rifiutata.status_code == 409, rifiutata.text
    assert rifiutata.json()["codice"] == "MODELLO_HA_EDIZIONI_COLLEGATE"
    assert [d["codice"] for d in rifiutata.json()["dettagli"]] == [inglese["codice"]]
    assert builder_client.get(f"/api/v1/builder/modelli/{italiano['id']}").status_code == 200

    assert builder_client.delete(f"/api/v1/builder/modelli/{inglese['id']}").status_code == 204
    assert builder_client.delete(f"/api/v1/builder/modelli/{italiano['id']}").status_code == 204


@pytest.mark.integration
def test_il_dettaglio_elenca_le_edizioni_collegate_vive(builder_client, catalogo_esterno):
    """Il builder porta all'edizione inglese che esiste invece di proporre di ricrearla."""
    italiano = _crea_modello(builder_client, codice="dettaglio-018", lingua="IT")
    _crea_versione(builder_client, italiano["id"])
    assert builder_client.get(f"/api/v1/builder/modelli/{italiano['id']}").json()["edizioni_derivate"] == []

    inglese = builder_client.post(
        f"/api/v1/builder/modelli/{italiano['id']}/edizioni-derivate", json={"lingua": "EN"},
    ).json()
    dettaglio = builder_client.get(f"/api/v1/builder/modelli/{italiano['id']}").json()
    assert dettaglio["edizioni_derivate"] == [{
        "id": inglese["id"], "codice": inglese["codice"], "nome": inglese["nome"], "dimensioni": {"lingua": "EN"},
    }]

    assert builder_client.delete(f"/api/v1/builder/modelli/{inglese['id']}").status_code == 204
    assert builder_client.get(f"/api/v1/builder/modelli/{italiano['id']}").json()["edizioni_derivate"] == []
