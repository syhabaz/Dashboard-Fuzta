# EDA Penjualan Pizza Fuzta: Karah vs Medokan

Notebook ini berisi analisis data penjualan dua cabang Pizza Fuzta, yaitu Karah dan Medokan. Analisis mencakup omzet, transaksi, produk terlaris, tren penjualan, karakteristik pelanggan berdasarkan perilaku pembelian, hingga perbandingan performa antar cabang. Hasil analisis ditutup dengan insight dan rekomendasi bisnis berdasarkan pola penjualan yang ditemukan.

## File

- `EDA_pizzafuzta.ipynb`: notebook analisis penjualan.
- `data_karah_medokan_gabungan.csv`: data input gabungan Karah dan Medokan.

Data yang digunakan terdiri dari **15.325 baris transaksi**, dengan rincian:

- Karah: 10.117 transaksi.
- Medokan: 5.208 transaksi.

Sebelum dianalisis, data melalui beberapa tahap persiapan dan pembersihan:

- Penanganan 10 No Transaksi ganda pada data Karah.
- Penyeragaman kode outlet Medokan menjadi `03`.
- Penyeragaman jenis order Medokan `Normal` menjadi `Bungkus`.
- Penambahan kolom `Sumber Data` untuk membedakan data Karah, Historis, dan Dummy.
- Pemisahan informasi produk untuk mendukung analisis kategori, ukuran, dan kuantitas penjualan.

## Soal Data Dummy

Data Medokan terdiri dari data Historis dan Dummy. Data Dummy mulai digunakan pada Juli 2026 dan mendominasi periode terbaru. Pada Oktober hingga Desember 2026, seluruh transaksi Medokan berasal dari data Dummy.

Penggunaan data Dummy memengaruhi hasil analisis, khususnya tren penjualan, Average Order Value (AOV), dan perbandingan performa antar cabang. Oleh karena itu, hasil analisis pada periode tersebut perlu diinterpretasikan secara hati-hati dan tidak sepenuhnya dianggap sebagai gambaran kondisi transaksi aktual.

Untuk menjalankan analisis tanpa menyertakan data Dummy, ubah konfigurasi berikut pada notebook:

```python
GUNAKAN_DUMMY = False
```

## Cara Pakai

Install library yang dibutuhkan:

```bash
pip install pandas numpy matplotlib seaborn jupyter
```

Letakkan file CSV di folder yang sama dengan notebook atau sesuaikan nilai `PATH_DATA` pada bagian konfigurasi jika lokasi file berbeda.

Selanjutnya, buka notebook menggunakan Jupyter Notebook atau VS Code, lalu jalankan seluruh sel secara berurutan dari atas ke bawah.

Pengaturan lain yang tersedia pada bagian konfigurasi:

- `FORMAT_WAKTU`: format kolom waktu pada CSV, secara default menggunakan `%d-%m-%Y %H:%M:%S`.
- `MULAI_BANDING`: tanggal awal periode perbandingan antar cabang, secara default `2025-08-01`.
- `GUNAKAN_DUMMY`: mengatur apakah data Dummy disertakan dalam analisis.

## Isi Notebook

1. **Pertanyaan Bisnis**: menentukan fokus dan tujuan analisis penjualan Pizza Fuzta.
2. **Import dan Konfigurasi**: memuat library, pengaturan visualisasi, dan parameter analisis.
3. **Load dan Persiapan Data**: membaca data, membersihkan dan menyiapkan atribut, serta memecah informasi produk untuk analisis lebih lanjut.
4. **Gambaran dan Kualitas Data**: memeriksa struktur data, nilai kosong, duplikasi, konsistensi data, dan outlier.
5. **Omzet dan Transaksi**: menganalisis KPI setiap cabang, komposisi jenis pesanan, metode pembayaran, serta kontribusi kanal online dan offline.
6. **Tren Penjualan**: menganalisis tren bulanan, pola penjualan berdasarkan hari, jam ramai, dan perubahan performa pada tiga bulan terakhir.
7. **Produk Terlaris**: menganalisis produk teratas, kategori, ukuran pizza, distribusi penjualan menggunakan Pareto, serta perilaku pembelian.
8. **Perbandingan Antar Cabang**: membandingkan performa Karah dan Medokan pada periode pengamatan yang sama.
9. **Ringkasan Insight Otomatis**: menyajikan temuan utama berdasarkan hasil perhitungan EDA.
10. **Rekomendasi Bisnis**: menyusun rekomendasi berdasarkan pola dan karakteristik penjualan masing-masing cabang.
11. **Keterbatasan Analisis**: menjelaskan keterbatasan data dan interpretasi hasil analisis.

## Pertanyaan yang Dijawab

Analisis ini disusun untuk menjawab beberapa pertanyaan bisnis berikut:

- **Omzet dan Transaksi:** Berapa total omzet, jumlah transaksi, dan AOV setiap cabang? Jenis pesanan dan metode pembayaran apa yang memberikan kontribusi terbesar terhadap penjualan?
- **Produk:** Produk apa yang paling banyak terjual? Kategori dan ukuran apa yang paling diminati? Seberapa besar konsentrasi penjualan pada produk-produk teratas?
- **Tren Penjualan:** Bagaimana perkembangan omzet dari waktu ke waktu? Hari dan jam berapa penjualan paling ramai? Apakah performa penjualan terbaru mengalami peningkatan atau penurunan?
- **Perbandingan Cabang:** Cabang mana yang memiliki performa lebih baik pada periode yang sama? Apa perbedaan karakteristik penjualan antara Karah dan Medokan?

## Ringkasan Temuan

Berdasarkan hasil analisis data sampai **12 Desember 2026**, diperoleh beberapa temuan utama:

- Total omzet mencapai **Rp1.116.518.241** dari 15.325 transaksi.