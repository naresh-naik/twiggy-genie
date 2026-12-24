"""Typed catalogue columns, filled from the JSON documents they replace.

Revision ID: 7c1e5a90b2d4
Revises: 485efdb1c3d1

"""

import sqlalchemy as sa
from alembic import op

revision = "7c1e5a90b2d4"
down_revision = "485efdb1c3d1"
branch_labels = None
depends_on = None

COLUMNS = {
    "restaurants": {
        "name": sa.String(),
        "city": sa.String(),
        "cuisine": sa.String(),
        "description": sa.String(),
        "lat": sa.Float(),
        "lng": sa.Float(),
        "rating": sa.Float(),
        "open_hours": sa.String(),
        "is_open": sa.Boolean(),
        "price_band": sa.Integer(),
    },
    "dishes": {
        "name": sa.String(),
        "veg_type": sa.String(),
        "jain_friendly": sa.Boolean(),
        "spice_level": sa.Integer(),
        "allergens": sa.ARRAY(sa.String()),
        "price": sa.Integer(),
        "prep_minutes": sa.Integer(),
        "rating": sa.Float(),
    },
}
CHECKS = {
    "restaurants_rating": "rating BETWEEN 0 AND 5",
    "restaurants_price_band": "price_band BETWEEN 1 AND 4",
    "dishes_veg_type": "veg_type IN ('veg', 'egg', 'nonveg')",
    "dishes_spice_level": "spice_level BETWEEN 0 AND 5",
    "dishes_price": "price > 0",
    "dishes_prep_minutes": "prep_minutes >= 0",
    "dishes_rating": "rating BETWEEN 0 AND 5",
}


def upgrade():
    for table, columns in COLUMNS.items():
        for name, kind in columns.items():
            op.add_column(table, sa.Column(name, kind, nullable=True))
        values = ", ".join(
            f"{name} = ARRAY(SELECT json_array_elements_text(data->'{name}'))"
            if isinstance(kind, sa.ARRAY)
            else f"{name} = CAST(data->>'{name}' AS {kind.compile()})"
            for name, kind in columns.items()
        )
        op.execute(f"UPDATE {table} SET {values}")
        for name in columns:
            op.alter_column(table, name, nullable=False)
    for name, rule in CHECKS.items():
        op.create_check_constraint(name, name.split("_")[0], rule)
    op.create_index("ix_restaurants_city", "restaurants", ["city"])


def downgrade():
    op.drop_index("ix_restaurants_city", table_name="restaurants")
    for name in CHECKS:
        op.drop_constraint(name, name.split("_")[0], type_="check")
    for table, columns in COLUMNS.items():
        for name in columns:
            op.drop_column(table, name)
