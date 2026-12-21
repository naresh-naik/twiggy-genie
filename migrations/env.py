from alembic import context

import twiggy.commerce  # noqa: F401
from twiggy.db import Base, engine

with engine.connect() as connection:
    context.configure(connection=connection,target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
