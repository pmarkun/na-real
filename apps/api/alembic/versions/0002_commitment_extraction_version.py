"""Versiona lotes de compromissos.

Revision ID: 0002_commitment_extraction_version
Revises: 0001_initial
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_commitment_extraction_version"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("commitments")}
    if "extraction_version" not in columns:
        op.add_column(
            "commitments",
            sa.Column(
                "extraction_version",
                sa.String(length=80),
                nullable=False,
                server_default="legacy",
            ),
        )

    indexes = {index["name"] for index in inspector.get_indexes("commitments")}
    index_name = op.f("ix_commitments_extraction_version")
    if index_name not in indexes:
        op.create_index(
            index_name,
            "commitments",
            ["extraction_version"],
            unique=False,
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_commitments_extraction_version"), table_name="commitments")
    op.drop_column("commitments", "extraction_version")
