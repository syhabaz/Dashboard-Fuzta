
import os

from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


# ==========================================
# LOAD ENVIRONMENT
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")


# ==========================================
# VALIDATE DATABASE CONFIGURATION
# ==========================================

required_settings = {
    "DB_HOST": DB_HOST,
    "DB_PORT": DB_PORT,
    "DB_NAME": DB_NAME,
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
}

missing_settings = [
    key
    for key, value in required_settings.items()
    if value is None or str(value).strip() == ""
]

if missing_settings:
    raise RuntimeError(
        "Konfigurasi database belum lengkap di .env: "
        + ", ".join(missing_settings)
    )


try:
    DB_PORT = int(DB_PORT)
except ValueError:
    raise RuntimeError("DB_PORT harus berupa angka.")


# ==========================================
# CREATE DATABASE URL
# ==========================================

DATABASE_URL = URL.create(
    drivername="postgresql+psycopg2",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)


# ==========================================
# CREATE DATABASE ENGINE
# ==========================================

engine = create_engine(
    DATABASE_URL,
    pool_size=1,
    max_overflow=0,
    pool_timeout=30,
    pool_pre_ping=True,
    pool_recycle=1800,
    future=True,
)


# ==========================================
# DATABASE CONNECTION TEST
# ==========================================

def test_connection():
    try:
        with engine.connect() as conn:

            result = conn.execute(
                text("""
                    SELECT
                        current_database(),
                        current_user,
                        current_schema(),
                        current_setting('search_path')
                """)
            )

            database, username, schema, search_path = result.fetchone()

            return {
                "status": True,
                "database": database,
                "username": username,
                "schema": schema,
                "search_path": search_path
            }

    except Exception as e:
        return {
            "status": False,
            "error": str(e)
        }
