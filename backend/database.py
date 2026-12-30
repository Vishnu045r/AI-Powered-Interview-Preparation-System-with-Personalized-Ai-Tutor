import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./interview_prep.db")

# check_same_thread=False is needed only for SQLite
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema():
    """Creates missing tables AND adds any missing columns to existing tables.

    SQLAlchemy's create_all() never alters a table that already exists, so after an update that adds
    a column (like the new resume education/experience fields) an old interview_prep.db would crash
    with 'no such column'. This adds the missing columns in place -- no data is lost and you no
    longer need to delete the database file after updating the code."""
    from sqlalchemy import inspect, text
    Base.metadata.create_all(bind=engine)
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                col_type = col.type.compile(dialect=engine.dialect)
                default = ""
                if not col.nullable:
                    default = " DEFAULT 0" if "BOOL" in col_type.upper() or "INT" in col_type.upper() else " DEFAULT ''"
                try:
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}{default}'))
                    print(f"[database] migrated: added column {table.name}.{col.name}")
                except Exception as e:
                    print(f"[database] could not add column {table.name}.{col.name}: {e}")
