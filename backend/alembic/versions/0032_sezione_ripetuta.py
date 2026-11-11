"""Sezione ripetuta per gli elementi di un campo ripetibile (014 FR-016i).

Oltre alla riga di tabella, un modello multiplo puo' ripetere una **sezione
intera** per ogni elemento (es. un articolo per tematica). `ripeti_per` e' il
codice del campo ripetibile su cui la sezione si ripete; `NULL` e' una sezione
che esce una volta, cioe' ogni sezione scritta finora.

Solo schema: una colonna facoltativa, nessun dato da convertire.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sezione_modello", sa.Column("ripeti_per", sa.String(128), nullable=True))


def downgrade() -> None:
    # Togliere la colonna con sezioni ripetute vive le farebbe uscire una
    # volta sola, con i segnaposti degli elementi senza valore.
    vive = op.get_bind().scalar(sa.text("SELECT count(*) FROM sezione_modello WHERE ripeti_per IS NOT NULL"))
    if vive:
        raise RuntimeError(
            f"Downgrade 0032 impossibile: {vive} sezioni ripetute. Toglierne la ripetizione prima di tornare alla 0031."
        )
    op.drop_column("sezione_modello", "ripeti_per")
