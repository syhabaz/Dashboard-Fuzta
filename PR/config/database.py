import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

# Load .env for local development. Streamlit Community Cloud uses st.secrets.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _get_setting(name: str, default=None):
    """Read Streamlit Secrets first, then environment/.env."""
    try:
        value = st.secrets.get(name)
        if value not in (None, ""):
            return value
    except Exception:
        # st.secrets may be unavailable during local development.
        pass

    value = os.getenv(name, default)
    return value


DB_USER = _get_setting("DB_USER")
DB_PASSWORD = _get_setting("DB_PASSWORD")
DB_HOST = _get_setting("DB_HOST")
DB_PORT = _get_setting("DB_PORT", "5432")
DB_NAME = _get_setting("DB_NAME")
DB_SSLMODE = _get_setting("DB_SSLMODE")

required = {
    "DB_HOST": DB_HOST,
    "DB_NAME": DB_NAME,
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
}
missing = [key for key, value in required.items() if value in (None, "")]

if missing:
    raise RuntimeError(
        "Konfigurasi database belum lengkap. Isi Streamlit Secrets "
        f"atau file .env. Variabel yang belum tersedia: {', '.join(missing)}"
    )

query = {}
if DB_SSLMODE:
    query["sslmode"] = str(DB_SSLMODE)

DATABASE_URL = URL.create(
    drivername="postgresql+psycopg2",
    username=str(DB_USER),
    password=str(DB_PASSWORD),
    host=str(DB_HOST),
    port=int(DB_PORT or 5432),
    database=str(DB_NAME),
    query=query,
)

@st.cache_resource
def get_engine():
    return create_engine(
        DATABASE_URL,
        pool_size=1,
        max_overflow=0,
        pool_timeout=30,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"connect_timeout": 15},
    )

engine = get_engine()


def test_connection():
    """Test read access to the PostgreSQL database."""
    try:
        with engine.connect() as conn:
            result = conn.execute(
                text("""
                    SELECT
                        current_database(),
                        current_user,
                        NOW(),
                        has_schema_privilege(current_user, 'mart', 'USAGE')
                """)
            )
            data = result.fetchone()
            print("Koneksi berhasil!")
            print("Database :", data[0])
            print("User     :", data[1])
            print("Waktu    :", data[2])
            print("Akses mart :", data[3])
            return True
    except Exception as exc:
        print("Koneksi gagal!")
        print("Error:", exc)
        return False
