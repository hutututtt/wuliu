"""remove quotation and pricing data

Revision ID: 20260713_0002
Revises: 20260707_0001
Create Date: 2026-07-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260713_0002"
down_revision: str | None = "20260707_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _column_names(bind, table_name: str) -> set[str]:
    inspector = sa.inspect(bind)
    if table_name not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table_name)}


def _remove_json_keys(
    bind,
    table_name: str,
    column_name: str,
    keys: set[str],
) -> None:
    if column_name not in _column_names(bind, table_name):
        return
    table = sa.table(
        table_name,
        sa.column("id", sa.Integer),
        sa.column(column_name, sa.JSON),
    )
    rows = bind.execute(sa.select(table.c.id, table.c[column_name])).all()
    for row_id, value in rows:
        if not isinstance(value, dict) or not keys.intersection(value):
            continue
        cleaned = {key: item for key, item in value.items() if key not in keys}
        bind.execute(
            sa.update(table).where(table.c.id == row_id).values({column_name: cleaned})
        )


def upgrade() -> None:
    bind = op.get_bind()

    if {"status"}.issubset(_column_names(bind, "match_records")):
        bind.execute(
            sa.text(
                "UPDATE match_records SET status = 'recommended' WHERE status = 'quoted'"
            )
        )

    _remove_json_keys(bind, "match_records", "details", {"finance", "quote_source"})
    _remove_json_keys(
        bind,
        "business_sessions",
        "state",
        {"target_price", "price_per_ton", "freight_price"},
    )

    if "target_price" in _column_names(bind, "cargo"):
        op.drop_column("cargo", "target_price")
    if "quoted_price" in _column_names(bind, "match_records"):
        op.drop_column("match_records", "quoted_price")


def downgrade() -> None:
    bind = op.get_bind()
    if "target_price" not in _column_names(bind, "cargo"):
        op.add_column("cargo", sa.Column("target_price", sa.Numeric(10, 2), nullable=True))
    if "quoted_price" not in _column_names(bind, "match_records"):
        op.add_column(
            "match_records",
            sa.Column("quoted_price", sa.Numeric(10, 2), nullable=True),
        )
