import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./duma.db"
)

database_url = make_url(DATABASE_URL)
connect_args = {"check_same_thread": False}
if database_url.get_backend_name() == "postgresql":
    connect_args = {"connect_timeout": 3}
elif database_url.get_backend_name() != "sqlite":
    connect_args = {}

engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
