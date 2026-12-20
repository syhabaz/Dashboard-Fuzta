# Pizza Fuzta – Data Science

Repository ini berisi source code dan dokumentasi pekerjaan Data Science untuk mendukung analisis penjualan Pizza Fuzta pada outlet Karah dan Medokan. Proyek mencakup validasi data dari PostgreSQL, Exploratory Data Analysis (EDA), pengolahan data pendukung, eksperimen clustering produk, serta dashboard interaktif untuk melihat ringkasan penjualan dan hasil pengelompokan produk.

> **Catatan data:** Repository ini tidak menyertakan kredensial database maupun dataset transaksi mentah. Dashboard dan beberapa script membutuhkan akses ke PostgreSQL yang telah dikonfigurasi secara terpisah. Data simulasi (dummy) harus dibedakan dari transaksi aktual ketika menginterpretasikan hasil analisis.

## Daftar Isi

- [Tujuan Proyek](#tujuan-proyek)
- [Cakupan Pekerjaan](#cakupan-pekerjaan)
- [Arsitektur dan Alur Data](#arsitektur-dan-alur-data)
- [Analisis dan Metode](#analisis-dan-metode)
- [Dashboard](#dashboard)
- [Struktur Repository](#struktur-repository)
- [Teknologi](#teknologi)
- [Persyaratan](#persyaratan)
- [Instalasi dan Konfigurasi](#instalasi-dan-konfigurasi)
- [Menjalankan Aplikasi](#menjalankan-aplikasi)
- [Menjalankan Script dan Notebook](#menjalankan-script-dan-notebook)
- [Keamanan dan Pengelolaan Data](#keamanan-dan-pengelolaan-data)
- [Dokumentasi Tambahan](#dokumentasi-tambahan)

## Tujuan Proyek

Mengolah dan menganalisis data penjualan Pizza Fuzta agar dapat digunakan untuk:

- Memahami kualitas dan karakteristik data transaksi.
- Mengidentifikasi pola omzet, transaksi, produk, waktu penjualan, dan perbedaan antaroutlet.
- Mengelompokkan produk berdasarkan kemiripan karakteristik penjualannya.
- Menyajikan informasi penjualan dan hasil clustering melalui dashboard interaktif.
- Mendukung pengambilan keputusan operasional dan bisnis berbasis data.

## Cakupan Pekerjaan

Cakupan implementasi yang tersedia pada repository ini meliputi:

1. **Data validation** – pemeriksaan struktur, kelengkapan, konsistensi, dan kualitas data transaksi dari PostgreSQL.
2. **Exploratory Data Analysis (EDA)** – analisis omzet, transaksi, Average Order Value (AOV), jenis order, metode pembayaran, produk, tren waktu, dan perbandingan outlet Karah dan Medokan.
3. **Data preparation dan data simulation** – script pendukung untuk validasi data serta pembuatan data dummy berdasarkan pola historis.
4. **Product clustering** – feature engineering dan pemodelan unsupervised learning untuk mengelompokkan produk berdasarkan pola penjualan.
5. **Interactive dashboard** – aplikasi Streamlit yang menampilkan ringkasan penjualan dan pengelompokan produk.

README ini hanya mendeskripsikan komponen yang tersedia pada repository. Model atau eksperimen lain yang tidak disertakan dalam source code repository ini tidak dianggap sebagai bagian implementasi yang dapat dijalankan dari repository ini.

## Arsitektur dan Alur Data

Alur kerja tingkat tinggi:

```text
PostgreSQL
   |
   v
Schema mart
   |
   +--> mart.stg_transaksi_bersih
   |        |
   |        +--> Data validation
   |        +--> Exploratory Data Analysis
   |        +--> Feature Engineering untuk clustering
   |
   +--> Data Mart (fact dan dimension tables)
            |
            v
       Streamlit Dashboard
            |
            +--> Ringkasan Penjualan
            +--> Pengelompokan Produk

Data historis dan data dummy
   |
   +--> Script / notebook pendukung
   +--> Eksplorasi dan pengujian sesuai kebutuhan
```

Dashboard membaca data dari PostgreSQL melalui konfigurasi pada `config/database.py`. Schema dan tabel yang digunakan dashboard mencakup Data Mart pada schema `mart`, termasuk tabel fakta dan dimensi seperti `fact_sales`, `fact_sales_item`, `fact_product_sales`, `dim_product`, `dim_outlet`, `dim_order`, dan `dim_payment`.

Script ETL dan pemuatan data dummy merupakan utilitas terpisah. Jalankan hanya setelah memahami dampaknya terhadap database dan memastikan konfigurasi serta backup yang diperlukan tersedia.

## Analisis dan Metode

### 1. Data Validation

Script `scripts/data_preparation/gabungan_data_pizzafuzta.py` mengambil data dari `mart.stg_transaksi_bersih` dan melakukan pemeriksaan terhadap struktur data, tipe data, nilai kosong, transaksi duplikat, validitas waktu, nilai penjualan, serta ringkasan transaksi dan penjualan.

### 2. Exploratory Data Analysis (EDA)

Script `scripts/eda/eda_pizzafuzta.py` digunakan untuk mengeksplorasi:

- Omzet, jumlah transaksi, dan AOV.
- Kontribusi jenis order dan metode pembayaran.
- Produk terlaris, kategori, ukuran, dan konsentrasi penjualan.
- Tren penjualan berdasarkan waktu, hari, dan jam.
- Perbandingan performa outlet Karah dan Medokan.
- Insight dan rekomendasi bisnis berdasarkan hasil analisis.

Interpretasi periode yang mengandung data dummy perlu memperhatikan bahwa data tersebut merupakan simulasi, bukan catatan transaksi aktual.

### 3. Product Clustering

Eksperimen clustering tersedia pada `modelling/clustering/notebooks/`. Alur umumnya:

1. Menyiapkan data transaksi, harga produk, dan komposisi produk combo.
2. Melakukan feature engineering pada tingkat produk.
3. Menyeleksi produk dan fitur yang digunakan.
4. Melakukan transformasi dan standardisasi fitur.
5. Menjalankan pemodelan clustering.
6. Mengevaluasi kandidat model dan jumlah cluster.
7. Menginterpretasikan profil cluster dan menyusun kandidat rekomendasi bisnis.

Clustering merupakan metode unsupervised learning sehingga tidak menggunakan label target seperti supervised classification. Detail konfigurasi, proses, keluaran, dan interpretasi clustering dijelaskan pada dokumentasi khusus clustering.

## Dashboard

Dashboard dibuat menggunakan Streamlit dan memiliki dua bagian utama:

### Ringkasan Penjualan

Menampilkan ringkasan dan visualisasi penjualan berdasarkan filter yang tersedia, antara lain:

- Jenis order.
- Outlet.
- Periode analisis (harian, bulanan, tahunan, atau seluruh waktu, sesuai opsi aplikasi).
- Distribusi pendapatan berdasarkan kanal.
- Tren pendapatan.
- Distribusi kategori produk.
- Distribusi ukuran pizza.
- Top 5 produk.

### Pengelompokan Produk

Menampilkan hasil pengelompokan produk berdasarkan periode dan filter yang diterapkan, termasuk informasi kelompok dan daftar produk teratas pada masing-masing kelompok.

Tampilan dan komponen dashboard mengikuti implementasi pada `dashboard/app.py`.

## Struktur Repository

```text
data-science/
├── .env.example
├── .gitignore
├── README.md
├── struktur_proyek.txt
│
├── config/
│   └── database.py
│
├── dashboard/
│   ├── app.py
│   ├── clustering_service.py
│   ├── etl_fact_sales_from_staging.py
│   ├── load_dummy_to_staging.py
│   ├── README.md
│   ├── requirements.txt
│   └── assets/
│       └── logo.png
│
├── scripts/
│   ├── data_preparation/
│   │   ├── gabungan_data_pizzafuzta.py
│   │   └── README.md
│   ├── dummy_generation/
│   │   ├── generate_dummy(nov - des 2026).py
│   │   ├── generate_dummy_medokan_20260710_20261031.py
│   │   └── README.md
│   └── eda/
│       ├── eda_pizzafuzta.py
│       └── README.md
│
└── modelling/
    └── clustering/
        ├── docs/
        │   └── README_Clustering_Pizza_Fuzta_Lengkap.md
        └── notebooks/
            ├── FE_Klaster_Produk_Periodik_Dummy.ipynb
            ├── FE_Klaster_Produk_Periodik_Historis.ipynb
            └── Modeling_Klaster_Produk_Periodik_PostgreSQL.ipynb
```

Folder `data/` digunakan sebagai lokasi kerja untuk data mentah, data hasil pemrosesan, fitur, dan output analisis. File data bisnis dan artefak hasil proses tidak otomatis disertakan dalam repository. Siapkan data sesuai kebutuhan dan kebijakan akses proyek.

## Teknologi

Teknologi yang terlihat pada implementasi repository ini meliputi:

- **Bahasa:** Python
- **Dashboard:** Streamlit
- **Analisis data:** Pandas dan NumPy
- **Visualisasi:** Plotly (dashboard), serta library visualisasi yang digunakan pada script/notebook EDA
- **Database:** PostgreSQL
- **Koneksi database:** SQLAlchemy dan psycopg2
- **Konfigurasi environment:** python-dotenv
- **Pemodelan clustering:** scikit-learn dan joblib pada alur clustering
- **Eksperimen:** Jupyter Notebook

## Persyaratan

- Python yang kompatibel dengan versi dependensi pada `dashboard/requirements.txt`.
- Akses ke PostgreSQL yang berisi schema `mart` dan tabel/view yang diperlukan.
- Kredensial database dengan izin baca untuk menjalankan dashboard.
- File data input yang diperlukan jika menjalankan script atau notebook yang menggunakan file lokal.

Dependensi dashboard dipasang dari `dashboard/requirements.txt`. Notebook dan script analisis mungkin membutuhkan dependensi tambahan sesuai import yang digunakan pada masing-masing file.

## Instalasi dan Konfigurasi

### 1. Clone repository

```bash
git clone <URL_REPOSITORY>
cd data-science
```

### 2. Buat virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Jika PowerShell membatasi aktivasi script, ikuti kebijakan environment Python pada perangkat yang digunakan.

### 3. Install dependensi dashboard

```powershell
pip install -r dashboard/requirements.txt
```

### 4. Siapkan konfigurasi database

Salin `.env.example` menjadi `.env` pada root proyek:

```powershell
Copy-Item .env.example .env
```

Isi `.env` dengan konfigurasi database milik environment masing-masing:

```env
DB_HOST=your_database_host
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_SSLMODE=require
```

`config/database.py` membaca konfigurasi dari Streamlit Secrets terlebih dahulu, kemudian environment variable atau file `.env`. Jangan commit file `.env` atau membagikan kredensial database.

Untuk deployment Streamlit Community Cloud, masukkan variabel yang sama melalui pengaturan **App Settings → Secrets**.

## Menjalankan Aplikasi

Dari root repository:

```powershell
python -m streamlit run dashboard/app.py
```

Setelah aplikasi berjalan, buka alamat lokal yang ditampilkan Streamlit pada terminal.

Jika koneksi gagal, periksa kembali host, port, nama database, username, password, SSL mode, izin akses schema `mart`, dan akses jaringan dari perangkat tempat aplikasi dijalankan.

## Menjalankan Script dan Notebook

- **Validasi data:** jalankan `scripts/data_preparation/gabungan_data_pizzafuzta.py` setelah konfigurasi database tersedia.
- **EDA:** jalankan `scripts/eda/eda_pizzafuzta.py` sesuai sumber data dan konfigurasi path yang digunakan script.
- **Dummy generation:** baca `scripts/dummy_generation/README.md` terlebih dahulu. Pastikan hasil simulasi diberi penanda dan tidak diperlakukan sebagai transaksi aktual.
- **Clustering:** baca `modelling/clustering/docs/README_Clustering_Pizza_Fuzta_Lengkap.md`, lalu jalankan notebook sesuai urutan dan ketersediaan file input yang dijelaskan di dalamnya.

Script `dashboard/etl_fact_sales_from_staging.py` memiliki mode DRY-RUN sebagai default. Mode perubahan database hanya boleh dijalankan setelah meninjau argumen script, memastikan backup database, dan memperoleh persetujuan pihak yang bertanggung jawab atas database.

## Keamanan dan Pengelolaan Data

- Jangan commit `.env`, password, token, connection string, atau kredensial lainnya.
- Jangan mengunggah transaksi mentah, data pelanggan, atau data internal bisnis tanpa izin pemilik data.
- Pastikan notebook tidak menyimpan kredensial atau output yang mengandung informasi sensitif.
- Data dummy harus diberi label dan dibedakan dari data aktual dalam analisis maupun presentasi.
- Gunakan akun database dengan hak akses minimum yang diperlukan. Untuk dashboard, utamakan akun read-only.
- Tinjau kembali script yang melakukan operasi tulis atau rebuild tabel sebelum menjalankannya.

## Dokumentasi Tambahan

- [Panduan Dashboard](dashboard/README.md)
- [Panduan Data Preparation](scripts/data_preparation/README.md)
- [Panduan Dummy Generation](scripts/dummy_generation/README.md)
- [Panduan EDA](scripts/eda/README.md)
- [Dokumentasi Clustering Produk](modelling/clustering/docs/README_Clustering_Pizza_Fuzta.md)

---

**Pizza Fuzta – Data Science Project**