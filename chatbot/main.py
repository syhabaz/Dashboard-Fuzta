# ==========================================
# 1. IMPORT LIBRARIES
# ==========================================

import os
import pandas as pd
import numpy as np

from pathlib import Path
from dotenv import load_dotenv

from sqlalchemy import create_engine, text
from IPython.display import display, Markdown

print("Libraries berhasil di-import!")


import logging

from src.chatbot import chat


# ============================================================
# 0. SELECT USER ROLE
# ============================================================

def select_user_role():

    print("\n" + "=" * 65)
    print("       SELAMAT DATANG DI PIZZA FUZTA AI ASSISTANT")
    print("=" * 65)

    print("\nSilakan pilih Anda sebagai siapa:")
    print("1. Admin")
    print("2. Kasir")
    print("3. Customer")

    while True:

        choice = input("\nMasukkan pilihan (1/2/3): ").strip()

        if choice == "1":
            return "admin"

        elif choice == "2":
            return "cashier"

        elif choice == "3":
            return "customer"

        else:
            print("Pilihan tidak valid. Silakan pilih 1, 2, atau 3.")

# ============================================================
# 1. CONFIGURATION
# ============================================================

CHATBOT_NAME = "PIZZA FUZTA AI ASSISTANT"

SUGGESTED_QUESTIONS = [
    "Berapa pendapatan Pizza Fuzta hari ini?",
    "Berapa omzet Pizza Fuzta bulan ini?",
    "Outlet mana yang memiliki penjualan tertinggi?",
    "Bahan baku apa yang stoknya paling sedikit?",
    "Bahan baku apa yang sudah habis?",
    "Bagaimana kondisi stok bahan baku outlet Karah?",
    "Apa produk yang paling banyak terjual?",
    "Apa produk yang paling jarang dibeli?",
    "Bandingkan prediksi omzet kedua outlet untuk 7 hari ke depan",
    "Berapa prediksi omzet kedua outlet untuk 7 hari ke depan?",
    "Tunjukkan dashboard penjualan",
    "Bagaimana analisis sentimen pelanggan Pizza Fuzta?",
    "Bagaimana perbandingan sentimen pelanggan kedua outlet?",
    "Tampilkan 10 komentar negatif pelanggan Pizza Fuzta.",
    "Apa menu paling laris bulan ini?"
]


# ============================================================
# 2. DISPLAY HEADER
# ============================================================

def display_header(user_role):
    
    print("\n" + "=" * 65)
    print(f"       {CHATBOT_NAME}")
    print("=" * 65)

    print(f"\nSelamat datang! Anda masuk sebagai: {user_role.upper()}")

    print("\nSilakan tanyakan informasi atau analisis terkait Pizza Fuzta.")

    print("\n" + "-" * 65)
    print("Ketik pertanyaanmu pada kolom di bawah.")
    print("Ketik 'exit' atau 'keluar' untuk mengakhiri chatbot.")
    print("=" * 65)


# ============================================================
# 3. DISPLAY AI RESPONSE
# ============================================================

def display_response(response):

    print("\n" + "=" * 65)
    print("PIZZA FUZTA AI")
    print("=" * 65)

    print(response)

    print("\n" + "=" * 65)


# ============================================================
# 4. MAIN APPLICATION
# ============================================================


def main():

    # Memilih role pengguna
    user_role = select_user_role()

    # Menyimpan percakapan selama aplikasi berjalan
    history = []

    display_header(user_role)


    while True:

        try:

            user_message = input("\nKamu: ").strip()

            # ------------------------------------------------
            # A. EMPTY INPUT
            # ------------------------------------------------

            if not user_message:
                print("Silakan masukkan pertanyaan terlebih dahulu.")
                continue

            # ------------------------------------------------
            # B. EXIT APPLICATION
            # ------------------------------------------------

            if user_message.lower() in [
                "exit",
                "keluar",
                "quit"
            ]:

                print("\nTerima kasih telah menggunakan Pizza Fuzta AI!")
                break

            # ------------------------------------------------
            # C. PROCESS QUESTION WITH AI
            # ------------------------------------------------

            print("\nPizza Fuzta AI sedang menganalisis pertanyaan...")

            result = chat(
                user_message=user_message,
                history=history,
                user_role=user_role
)
            # Update conversation history
            history = result["history"]

            # ------------------------------------------------
            # D. DISPLAY RESPONSE
            # ------------------------------------------------

            display_response(result["response"])

        except KeyboardInterrupt:

            print("\n\nChatbot dihentikan oleh pengguna.")
            break

        except Exception as e:

            logging.exception("Terjadi kesalahan pada aplikasi.")

            print("\nMaaf, terjadi kesalahan pada sistem.")
            print("Silakan coba kembali.")


# ============================================================
# 5. RUN APPLICATION
# ============================================================

if __name__ == "__main__":
    main()
