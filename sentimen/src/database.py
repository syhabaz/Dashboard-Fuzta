
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Root directory project
BASE_DIR = Path(__file__).resolve().parents[2]

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# Ambil konfigurasi database
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME")

# Validasi konfigurasi
required_vars = {
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
    "DB_HOST": DB_HOST,
    "DB_NAME": DB_NAME,
}

missing_vars = [
    key for key, value in required_vars.items()
    if not value
]

if missing_vars:
    raise ValueError(
        f"Konfigurasi database belum lengkap: {missing_vars}"
    )

# Buat URL koneksi
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg2",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DB_NAME,
)

# Buat engine dengan schema public
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={
        "options": "-csearch_path=public"
    }
)


def test_connection():
    """Menguji koneksi PostgreSQL."""

    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT
                    current_database(),
                    current_user,
                    current_schema()
            """)
        ).fetchone()

    return {
        "database": result[0],
        "user": result[1],
        "schema": result[2],
        "status": "connected",
    }


def close_connection():
    """Menutup connection pool."""
    engine.dispose()
