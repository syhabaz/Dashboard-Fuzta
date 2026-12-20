
"""
Telegram Bot Pizza Fuzta.

Menghubungkan Telegram dengan FastAPI.
Mendukung role:
- Admin
- Cashier
- Customer
"""

import os
import logging

import httpx

from pathlib import Path
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)


# ============================================================
# 1. LOAD ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

TELEGRAM_BOT_TOKEN = os.getenv(
    "TELEGRAM_BOT_TOKEN", ""
).strip()

API_KEY = os.getenv(
    "CHATBOT_API_KEY", ""
).strip()

API_URL = os.getenv(
    "TELEGRAM_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


# ============================================================
# 2. VALIDATE CONFIGURATION
# ============================================================

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError(
        "TELEGRAM_BOT_TOKEN belum diisi di file .env"
    )

if len(API_KEY) < 32:
    raise RuntimeError(
        "CHATBOT_API_KEY belum dikonfigurasi dengan benar."
    )


# ============================================================
# 3. LOGGING
# ============================================================

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO
)

logger = logging.getLogger("pizza_fuzta.telegram")


# ============================================================
# 4. API CONFIGURATION
# ============================================================

API_HEADERS = {
    "X-API-Key": API_KEY
}

HTTP_TIMEOUT = 120


# ============================================================
# 5. ROLE INFORMATION
# ============================================================

ROLE_NAMES = {
    "admin": "Admin",
    "cashier": "Kasir",
    "customer": "Customer"
}


# ============================================================
# 6. API REQUEST HELPER
# ============================================================

async def api_request(method, endpoint, **kwargs):

    url = f"{API_URL}{endpoint}"

    async with httpx.AsyncClient(
        timeout=HTTP_TIMEOUT
    ) as client:

        response = await client.request(
            method=method,
            url=url,
            headers=API_HEADERS,
            **kwargs
        )

        response.raise_for_status()

        return response.json()


# ============================================================
# 7. GET USER PROFILE
# ============================================================

async def get_user_profile(telegram_user_id):

    result = await api_request(
        "GET",
        f"/telegram/profile/{telegram_user_id}"
    )

    return result.get("role", "customer")


# ============================================================
# 8. SEND LONG MESSAGE
# ============================================================

async def send_long_message(
    update: Update,
    message: str
):

    # Batas aman di bawah batas Telegram 4096 karakter.
    max_length = 4000

    message = str(message)

    if not message:
        message = "Maaf, chatbot belum memberikan jawaban."

    while len(message) > max_length:

        split_index = message.rfind(
            "\n",
            0,
            max_length
        )

        if split_index < 1:
            split_index = max_length

        chunk = message[:split_index]

        await update.message.reply_text(chunk)

        message = message[split_index:].lstrip()

    if message:
        await update.message.reply_text(message)


# ============================================================
# 9. START COMMAND
# ============================================================

async def start_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user = update.effective_user

    telegram_user_id = str(user.id)

    try:

        role = await get_user_profile(
            telegram_user_id
        )

        role_name = ROLE_NAMES.get(
            role,
            "Customer"
        )

        welcome_message = (
            f"Halo, {user.first_name}! 👋\n\n"
            "Selamat datang di Pizza Fuzta Assistant 🍕\n\n"
            f"Role akun kamu: {role_name}\n\n"
            "Silakan kirim pertanyaan untuk memulai "
            "percakapan dengan chatbot Pizza Fuzta.\n\n"
            "Ketik /help untuk melihat panduan."
        )

        await update.message.reply_text(
            welcome_message
        )

    except httpx.RequestError:

        logger.exception("API tidak dapat dihubungi.")

        await update.message.reply_text(
            "Maaf, server chatbot sedang tidak dapat "
            "dihubungi. Silakan coba beberapa saat lagi."
        )

    except httpx.HTTPStatusError:

        logger.exception("Gagal mengambil profil pengguna.")

        await update.message.reply_text(
            "Maaf, gagal mengambil profil akun. "
            "Silakan coba kembali."
        )


# ============================================================
# 10. HELP COMMAND
# ============================================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    message = (
        "🍕 PIZZA FUZTA ASSISTANT\n\n"
        "Daftar perintah:\n\n"
        "/start - Memulai chatbot\n"
        "/help - Menampilkan bantuan\n"
        "/myid - Melihat Telegram User ID\n"
        "/reset - Menghapus riwayat percakapan\n\n"
        "Kamu juga bisa langsung mengirim pertanyaan "
        "dalam bentuk teks."
    )

    await update.message.reply_text(message)


# ============================================================
# 11. MY ID COMMAND
# ============================================================

async def myid_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user = update.effective_user

    telegram_user_id = str(user.id)

    try:

        role = await get_user_profile(
            telegram_user_id
        )

        role_name = ROLE_NAMES.get(
            role,
            "Customer"
        )

        message = (
            "INFORMASI AKUN\n\n"
            f"Nama: {user.full_name}\n"
            f"Telegram ID: {telegram_user_id}\n"
            f"Role: {role_name}"
        )

        await update.message.reply_text(message)

    except Exception:

        logger.exception("Gagal mengambil informasi akun.")

        await update.message.reply_text(
            f"Telegram User ID: {telegram_user_id}\n"
            "Gagal mengambil role dari server."
        )


# ============================================================
# 12. RESET COMMAND
# ============================================================

async def reset_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    telegram_user_id = str(
        update.effective_user.id
    )

    try:

        result = await api_request(
            "DELETE",
            f"/telegram/history/{telegram_user_id}"
        )

        if result.get("success"):

            await update.message.reply_text(
                "Riwayat percakapan berhasil dihapus. "
                "Kita bisa memulai percakapan baru! 😊"
            )

        else:

            await update.message.reply_text(
                "Gagal menghapus riwayat percakapan."
            )

    except Exception:

        logger.exception("Reset history gagal.")

        await update.message.reply_text(
            "Maaf, gagal menghapus riwayat. "
            "Silakan coba kembali."
        )


# ============================================================
# 13. HANDLE TEXT MESSAGE
# ============================================================

async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user = update.effective_user

    telegram_user_id = str(user.id)

    user_message = update.message.text.strip()

    if not user_message:
        return

    # Indikator bahwa bot sedang memproses.
    await update.message.chat.send_action(
        action="typing"
    )

    try:

        result = await api_request(
            "POST",
            "/telegram/chat",
            json={
                "telegram_user_id": telegram_user_id,
                "message": user_message
            }
        )

        response = result.get(
            "response",
            "Maaf, chatbot tidak memberikan jawaban."
        )

        await send_long_message(
            update,
            response
        )

        logger.info(
            "Pesan diproses | user_id=%s | role=%s",
            telegram_user_id,
            result.get("role")
        )

    except httpx.HTTPStatusError as error:

        logger.error(
            "API HTTP error: %s",
            error.response.status_code
        )

        await update.message.reply_text(
            "Maaf, terjadi kesalahan saat memproses "
            "pertanyaan. Silakan coba kembali."
        )

    except httpx.RequestError:

        logger.exception("Koneksi ke API gagal.")

        await update.message.reply_text(
            "Maaf, server chatbot tidak dapat dihubungi."
        )

    except Exception:

        logger.exception("Kesalahan saat menangani pesan.")

        await update.message.reply_text(
            "Maaf, terjadi kesalahan pada chatbot."
        )


# ============================================================
# 14. ERROR HANDLER
# ============================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE
):

    logger.error(
        "Terjadi error pada Telegram Bot.",
        exc_info=context.error
    )


# ============================================================
# 15. MAIN APPLICATION
# ============================================================

def main():

    logger.info("Memulai Pizza Fuzta Telegram Bot...")

    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .build()
    )

    # Register commands.
    application.add_handler(
        CommandHandler("start", start_command)
    )

    application.add_handler(
        CommandHandler("help", help_command)
    )

    application.add_handler(
        CommandHandler("myid", myid_command)
    )

    application.add_handler(
        CommandHandler("reset", reset_command)
    )

    # Register text messages.
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    # Register error handler.
    application.add_error_handler(error_handler)

    logger.info("Telegram Bot siap menerima pesan.")

    application.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


# ============================================================
# 16. RUN
# ============================================================

if __name__ == "__main__":
    main()
