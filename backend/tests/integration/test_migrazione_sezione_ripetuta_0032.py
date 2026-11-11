from __future__ import annotations

import uuid

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from tests.integration.test_migrazione_multiplo_0031 import _modello, _tipo
from tests.support.postgres import postgres_database_url  # noqa: F401  (fixture)


def _colonna(engine) -> int:
    with engine.connect() as connection:
        return connection.scalar(sa.text(
            "SELECT count(*) FROM information_schema.columns"
            " WHERE table_name = 'sezione_modello' AND column_name = 'ripeti_per'"
        ))


def _sezione(connection, versione_id: uuid.UUID, codice: str, *, ripeti_per: str | None = None) -> uuid.UUID:
    sezione_id = uuid.uuid4()
    colonna, valore = (", ripeti_per", ", :ripeti_per") if ripeti_per is not None else ("", "")
    connection.execute(sa.text(f"""
        INSERT INTO sezione_modello (id, modello_versione_id, codice, ordine, contenuto{colonna})
        VALUES (:id, :versione_id, :codice, 0, '[]'::jsonb{valore})
    """), {"id": sezione_id, "versione_id": versione_id, "codice": codice, "ripeti_per": ripeti_per})
    return sezione_id


@pytest.mark.integration
def test_upgrade_e_downgrade_0032_sezione_ripetuta(postgres_database_url, monkeypatch):
    """La ripetizione e' una colonna facoltativa della sezione (014 FR-016i, T049)."""
    monkeypatch.setenv("DATABASE_URL", postgres_database_url)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = sa.create_engine(postgres_database_url, pool_pre_ping=True)
    try:
        versione_id = uuid.uuid4()
        with engine.begin() as connection:
            modello_id = _modello(connection, _tipo(connection), multiplo=True)
            connection.execute(sa.text("""
                INSERT INTO modello_versione
                    (id, modello_documento_id, versione, stato, formato_documentale, struttura_documentale)
                VALUES (:id, :modello_id, 1, 'BOZZA', 'GEMODO_DOCUMENT_V1', '{}'::jsonb)
            """), {"id": versione_id, "modello_id": modello_id})
            # Una sezione scritta senza dire nulla esce una volta: e' cio' che
            # sono tutte le sezioni esistenti al momento della migrazione.
            fissa = _sezione(connection, versione_id, "premessa")
            assert connection.scalar(sa.text(
                "SELECT ripeti_per FROM sezione_modello WHERE id = :id"
            ), {"id": fissa}) is None
            ripetuta = _sezione(connection, versione_id, "tematica", ripeti_per="articolazioni")

        # Con una sezione ripetuta il downgrade si ferma: senza la colonna
        # uscirebbe una volta sola, con i segnaposti degli elementi vuoti.
        with pytest.raises(RuntimeError, match="1 sezioni ripetute"):
            command.downgrade(config, "0031")
        assert _colonna(engine) == 1

        with engine.begin() as connection:
            connection.execute(sa.text("UPDATE sezione_modello SET ripeti_per = NULL WHERE id = :id"),
                               {"id": ripetuta})
        command.downgrade(config, "0031")
        assert _colonna(engine) == 0
        with engine.connect() as connection:
            assert connection.scalar(sa.text(
                "SELECT count(*) FROM sezione_modello WHERE modello_versione_id = :id"
            ), {"id": versione_id}) == 2, "il downgrade toglie la colonna, non le sezioni"
    finally:
        command.upgrade(config, "head")
        engine.dispose()
