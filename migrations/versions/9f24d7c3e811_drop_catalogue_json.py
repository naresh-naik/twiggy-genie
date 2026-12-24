"""Drop the JSON documents once every running version reads the typed columns.

Revision ID: 9f24d7c3e811
Revises: 7c1e5a90b2d4

"""

import sqlalchemy as sa
from alembic import op

revision = "9f24d7c3e811"
down_revision = "7c1e5a90b2d4"
branch_labels = None
depends_on = None

FIELDS = {
    "restaurants": "id name city cuisine description lat lng rating open_hours is_open price_band",
    "dishes": "id restaurant_id name veg_type jain_friendly spice_level allergens price "
    "prep_minutes rating",
}


def upgrade():
    for table in FIELDS:
        op.drop_column(table, "data")


def downgrade():
    for table, names in FIELDS.items():
        op.add_column(table, sa.Column("data", sa.JSON(), nullable=True))
        pairs = ", ".join(f"'{name}', {name}" for name in names.split())
        op.execute(f"UPDATE {table} SET data = json_build_object({pairs})")
        op.alter_column(table, "data", nullable=False)
