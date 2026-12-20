# Pizza Fuzta Dashboard

Dashboard Streamlit untuk membaca Data Mart PostgreSQL pada schema `mart`.

## Struktur
- `app.py`: aplikasi dashboard.
- `config/database.py`: koneksi PostgreSQL; mendukung `.env` untuk lokal dan Streamlit Secrets untuk Community Cloud.
- `logo.png`: logo dashboard.
- `requirements.txt`: dependensi Python.
- `.env.example`: contoh konfigurasi lokal tanpa kredensial asli.

## Menjalankan secara lokal
1. Buat virtual environment.
2. Install dependensi: `pip install -r requirements.txt`.
3. Salin `.env.example` menjadi `.env`.
4. Isi kredensial PostgreSQL yang benar pada `.env`.
5. Jalankan `streamlit run app.py`.

## Streamlit Community Cloud
Pada pengaturan aplikasi, buka **Settings > Secrets** dan masukkan konfigurasi dengan format TOML:

```toml
DB_HOST = "alamat_host_postgresql_vps"
DB_PORT = "5432"
DB_NAME = "pizza_fruzta"
DB_USER = "username_read_only_dashboard"
DB_PASSWORD = "password_database"
# DB_SSLMODE = "require"
```

Jangan memasukkan kredensial asli ke GitHub atau membagikannya di chat.

## Database
Aplikasi membaca Data Mart dari schema `mart`, terutama:
- `fact_sales`
- `fact_sales_item`
- `fact_product_sales`
- `dim_product`
- `dim_outlet`
- `dim_order`
- `dim_payment`

User database untuk dashboard cukup diberi izin `USAGE` pada schema `mart` dan `SELECT` pada tabel/view yang diperlukan. Jangan gunakan akun database yang memiliki hak INSERT, UPDATE, atau DELETE.

## Catatan jaringan
Streamlit Community Cloud berjalan di luar VPS. Host database harus dapat dijangkau dari layanan tersebut melalui konfigurasi jaringan yang aman. `127.0.0.1` tidak dapat digunakan sebagai alamat VPS dari Community Cloud. Jangan membuka PostgreSQL ke seluruh internet; minta administrator VPS mengatur akses terbatas dan SSL sesuai konfigurasi server.