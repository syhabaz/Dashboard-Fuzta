PIZZA FUZTA - VERSI SATU FILE .ENV
=================================

1. Ekstrak ZIP ke folder yang mudah ditemukan.
2. Di folder utama, salin .env.example menjadi .env.
3. Buka .env dan isi kredensialmu sendiri. Jangan kirim .env ke siapa pun.
   Semua komponen membaca satu file .env di folder utama.
4. Buat virtual environment (cukup sekali):
   py -m venv .venv
5. Install seluruh dependency (cukup sekali):
   .venv\Scripts\python -m pip install --upgrade pip
   .venv\Scripts\python -m pip install -r requirements-all.txt
6. Jalankan dengan klik dua kali JALANKAN_DASHBOARD.bat.
   Atau dari terminal folder utama:
   .venv\Scripts\python -m streamlit run PR/dashboard/app.py

Dashboard berjalan di http://localhost:8501.
Saat tab Chatbot dipakai, aplikasi akan mencoba menjalankan FastAPI lokal
secara otomatis di http://127.0.0.1:8000. Log API ada di chatbot/chatbot_api.log.

CATATAN PENTING
- ZIP ini sengaja TIDAK menyertakan .env berisi password/API key.
- Masukkan satu .env milikmu di folder utama berdasarkan .env.example.
- Database harus sudah ada di PostgreSQL lokal dan skema/tabelnya sesuai proyek.
- Model forecasting dan file artefak tetap berada di folder masing-masing.
- Jika chatbot gagal, buka chatbot/chatbot_api.log untuk detailnya.
- Telegram bot tidak otomatis dijalankan oleh dashboard; fitur Telegram adalah proses terpisah bila ingin digunakan.
