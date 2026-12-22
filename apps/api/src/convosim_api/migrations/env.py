"""Runs migrations against the URL passed in by `convosim_api.store.migrate`."""

from alembic import context
from convosim_api.tables import Base
from sqlalchemy import create_engine

engine = create_engine(context.config.attributes["database_url"])
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
