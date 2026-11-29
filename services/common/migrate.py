"""Serialize migrations in each owning database, including concurrent container starts."""
from sqlalchemy import text
from alembic import command
from alembic.config import Config
from common.runtime import engine

def main():
    with engine.connect() as lock:
        lock.execute(text("SELECT pg_advisory_lock(hashtextextended('echo-rent-schema-migration',0))"));lock.commit()
        try:command.upgrade(Config('alembic.ini'),'head')
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(hashtextextended('echo-rent-schema-migration',0))"));lock.commit()
if __name__=='__main__':main()
