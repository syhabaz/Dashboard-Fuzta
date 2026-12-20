
"""
Pizza Fuzta Chatbot API
Integrasi Laravel dan Telegram.
Mendukung role: admin, cashier, customer.
"""

import os
import hmac
import logging
import threading

from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field

# ============================================================
# 1. LOAD ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

from src.chatbot import chat


# ============================================================
# 2. CONFIGURATION
# ============================================================

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger("pizza_fuzta.api")

API_KEY = os.getenv("CHATBOT_API_KEY", "").strip()

ADMIN_IDS = {
    item.strip()
    for item in os.getenv("ADMIN_TELEGRAM_IDS", "").split(",")
    if item.strip()
}

CASHIER_IDS = {
    item.strip()
    for item in os.getenv("CASHIER_TELEGRAM_IDS", "").split(",")
    if item.strip()
}

MAX_MESSAGE_CHARS = int(
    os.getenv("CHATBOT_MAX_MESSAGE_CHARS", "2000")
)

MAX_HISTORY_ITEMS = int(
    os.getenv("CHATBOT_MAX_HISTORY_ITEMS", "20")
)

if len(API_KEY) < 32:
    raise RuntimeError(
        "CHATBOT_API_KEY belum diisi atau kurang dari 32 karakter."
    )


# ============================================================
# 3. FASTAPI
# ============================================================

app = FastAPI(
    title="Pizza Fuzta Chatbot API",
    description="""
    # Pizza Fuzta Chatbot API

    API untuk mengintegrasikan chatbot Pizza Fuzta
    dengan aplikasi Laravel dan Telegram.

    ## Fitur Utama

    - Chatbot untuk aplikasi web Laravel.
    - Chatbot untuk Telegram.
    - Identifikasi role pengguna Telegram.
    - Pengelolaan riwayat percakapan.
    - Pemeriksaan status API.

    ## Authentication

    Endpoint yang membutuhkan autentikasi harus menyertakan
    API Key melalui header `X-API-Key`.
    """,
    version="1.0.0",
    contact={
        "name": "Pizza Fuzta Chatbot Development Team"
    },
    docs_url="/docs",
    redoc_url="/redoc"
)


# ============================================================
# 4. CHATBOT LOCK
# ============================================================

chat_lock = threading.Lock()


# ============================================================
# 5. TELEGRAM CONVERSATION STORAGE
# ============================================================

telegram_histories = {}


# ============================================================
# 6. REQUEST SCHEMAS
# ============================================================

class HistoryItem(BaseModel):

    role: Literal["user", "assistant"]

    content: str


# class ChatRequest(BaseModel):

#     message: str = Field(
#         ...,
#         min_length=1,
#         max_length=MAX_MESSAGE_CHARS
#     )

#     history: list[HistoryItem] = Field(
#         default_factory=list,
#         max_length=MAX_HISTORY_ITEMS
#     )

class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        description="Pesan atau pertanyaan yang dikirimkan pengguna kepada chatbot.",
        examples=["Berapa omzet Pizza Fuzta hari ini?"]
    )

    history: list[HistoryItem] = Field(
        default_factory=list,
        description="Riwayat percakapan sebelumnya untuk mempertahankan konteks chat."
    )


class TelegramChatRequest(BaseModel):

    telegram_user_id: str

    message: str = Field(
        ...,
        min_length=1,
        max_length=MAX_MESSAGE_CHARS
    )


# ============================================================
# 7. AUTHENTICATION
# ============================================================

def verify_api_key(
    x_api_key: str = Header(default="")
):

    if not hmac.compare_digest(
        x_api_key.encode(),
        API_KEY.encode()
    ):

        raise HTTPException(
            status_code=401,
            detail="API key tidak valid."
        )


# ============================================================
# 8. ROLE MANAGEMENT
# ============================================================

def get_user_role(telegram_user_id: str):

    telegram_user_id = str(telegram_user_id).strip()

    if telegram_user_id in ADMIN_IDS:
        return "admin"

    if telegram_user_id in CASHIER_IDS:
        return "cashier"

    return "customer"


# ============================================================
# 9. HISTORY HELPER
# ============================================================

def clean_history(history):

    cleaned = []

    for item in history:

        if isinstance(item, dict):
            role = item.get("role")
            content = item.get("content")
        else:
            role = item.role
            content = item.content

        if role in ("user", "assistant"):

            cleaned.append({
                "role": role,
                "content": str(content)[:4000]
            })

    return cleaned[-MAX_HISTORY_ITEMS:]


# ============================================================
# 10. HEALTH CHECK
# ============================================================

@app.get(
    "/health",
    summary="Health Check",
    description="Memeriksa status operasional Pizza Fuzta Chatbot API.",
    tags=["System"]
)
def health():

    return {
        "success": True,
        "status": "healthy",
        "application": "Pizza Fuzta Chatbot API"
    }


# ============================================================
# 11. LARAVEL CHAT ENDPOINT
# ============================================================
@app.post(
    "/chat",
    summary="Chat dengan Pizza Fuzta",
    description="Mengirim pesan pengguna ke chatbot Pizza Fuzta dan mendapatkan jawaban berdasarkan data serta kemampuan chatbot yang tersedia.",
    tags=["Web Chatbot"],
    dependencies=[Depends(verify_api_key)]
)
def laravel_chat(payload: ChatRequest):

    message = payload.message.strip()

    history = clean_history(payload.history)

    try:

        with chat_lock:

            result = chat(
                user_message=message,
                history=history,
                user_role="admin"
            )

        return {
            "success": bool(result.get("success")),
            "response": str(result.get("response", "")),
            "history": clean_history(
                result.get("history", history)
            )
        }

    except Exception:

        logger.exception("Laravel chatbot error.")

        raise HTTPException(
            status_code=500,
            detail="Gagal memproses pertanyaan."
        )


# ============================================================
# 12. TELEGRAM PROFILE
# ============================================================

@app.get(
    "/telegram/profile/{telegram_user_id}",
    summary="Mendapatkan Profil Pengguna Telegram",
    description="Mengidentifikasi role pengguna Telegram berdasarkan Telegram User ID.",
    tags=["Telegram"],
    dependencies=[Depends(verify_api_key)]
)
def telegram_profile(telegram_user_id: str):

    if not telegram_user_id.isdigit():

        raise HTTPException(
            status_code=400,
            detail="Telegram User ID tidak valid."
        )

    return {
        "telegram_user_id": telegram_user_id,
        "role": get_user_role(telegram_user_id)
    }


# ============================================================
# 13. TELEGRAM CHAT
# ============================================================

@app.post(
    "/telegram/chat",
    summary="Chat melalui Telegram",
    description="Mengirim pesan pengguna Telegram ke chatbot Pizza Fuzta dan mengelola riwayat percakapan.",
    tags=["Telegram"],
    dependencies=[Depends(verify_api_key)]
)
def telegram_chat(payload: TelegramChatRequest):

    telegram_user_id = payload.telegram_user_id.strip()

    if not telegram_user_id.isdigit():

        raise HTTPException(
            status_code=400,
            detail="Telegram User ID tidak valid."
        )

    message = payload.message.strip()

    role = get_user_role(telegram_user_id)

    try:

        with chat_lock:

            history = telegram_histories.get(
                telegram_user_id,
                []
            )

            result = chat(
                user_message=message,
                history=history,
                user_role=role
            )

            new_history = clean_history(
                result.get("history", history)
            )

            telegram_histories[telegram_user_id] = new_history

        return {
            "success": bool(result.get("success")),
            "response": str(result.get("response", "")),
            "role": role,
            "history": new_history
        }

    except Exception:

        logger.exception("Telegram chatbot error.")

        raise HTTPException(
            status_code=500,
            detail="Gagal memproses pertanyaan Telegram."
        )


# ============================================================
# 14. RESET TELEGRAM HISTORY
# ============================================================

@app.delete(
    "/telegram/history/{telegram_user_id}",
    summary="Menghapus Riwayat Chat Telegram",
    description="Menghapus riwayat percakapan sementara milik pengguna Telegram berdasarkan Telegram User ID.",
    tags=["Telegram"],
    dependencies=[Depends(verify_api_key)]
)
def reset_telegram_history(telegram_user_id: str):

    if not telegram_user_id.isdigit():

        raise HTTPException(
            status_code=400,
            detail="Telegram User ID tidak valid."
        )

    with chat_lock:

        telegram_histories.pop(
            telegram_user_id,
            None
        )

    return {
        "success": True,
        "message": "Riwayat percakapan berhasil dihapus."
    }
