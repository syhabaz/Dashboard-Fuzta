
import os

from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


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
# CREATE DATABASE ENGINE
# ==========================================

DATABASE_URL = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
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
                        current_user
                """)
            )

            database, username = result.fetchone()

            return {
                "status": True,
                "database": database,
                "username": username
            }

    except Exception as e:

        return {
            "status": False,
            "error": str(e)
        }
