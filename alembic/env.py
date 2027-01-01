"""Connects Alembic to the app's database and tables."""

from logging.config import fileConfig

from alembic import context

from app.core.database import Base, engine

# Alembic only sees tables whose model file is imported.
from app.models import application, candidate, interview, job, user  # noqa: F401

# Without this flag, running migrations inside the tests would turn off the app's loggers.
fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def run_migrations() -> None:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)

        with context.begin_transaction():
            context.run_migrations()


run_migrations()
