# Dummy Data Transaksi Pizza Fuzta Medokan

Notebook ini digunakan untuk menghasilkan data transaksi Dummy untuk outlet Pizza Fuzta Medokan pada periode Juli hingga Oktober 2026. Data dibuat berdasarkan pola transaksi historis Medokan, meliputi harga produk, jenis order, metode pembayaran, dan kuantitas pembelian.

Proses generasi dilakukan dengan mempertahankan karakteristik distribusi transaksi historis, kemudian menyesuaikan jumlah penjualan agar mendekati target omzet setiap bulan.

**Data yang dihasilkan merupakan data simulasi, bukan transaksi asli, sehingga tidak boleh digunakan sebagai catatan penjualan aktual.**

## File

- `dummy_pizzafuzta.ipynb`: notebook utama untuk proses pembuatan data Dummy.
- `data/raw/dummy/dummy_medokan_20260710_20261031.xlsx`: dataset historis yang digunakan sebagai referensi, dengan sheet `Data Transaksi Medokan`.
- `Medokan_Data_Dummy_Juli_Okt.xlsx`: hasil generasi data Dummy saja.
- `Medokan_Historis_Dummy_Gabungan.xlsx`: hasil penggabungan data Historis dan Dummy.

## Cara Pakai

Install library yang dibutuhkan:

```bash
pip install pandas numpy openpyxl jupyter
```

Pastikan file Excel historis tersedia pada lokasi yang sesuai dengan variabel `file_medokan` di notebook.

Buka notebook menggunakan Jupyter Notebook, Google Colab, atau VS Code, kemudian jalankan seluruh sel secara berurutan dari atas ke bawah.

File hasil akan disimpan pada direktori kerja saat notebook dijalankan.

## Cara Kerja

1. **Memuat Data Historis**

   Dataset historis Medokan dibaca dari file Excel pada sheet `Data Transaksi Medokan`. Nilai kosong pada kolom `Metode Pembayaran` diisi dengan `Tunai` agar tidak mengganggu proses pengelompokan.

2. **Menghitung Harga Satuan Produk**

   Harga satuan dihitung dari total penjualan dibagi kuantitas produk. Selanjutnya, nilai median digunakan sebagai harga referensi untuk setiap kombinasi produk dan jenis order.

3. **Menghitung Probabilitas Transaksi**

   Probabilitas dihitung berdasarkan frekuensi kemunculan kombinasi Produk, Jenis Order, dan Metode Pembayaran. Distribusi kuantitas juga dihitung berdasarkan frekuensi jumlah PCS pada data historis.

4. **Menentukan Target Omzet Bulanan**

   Target omzet ditentukan untuk masing-masing bulan Juli hingga Oktober 2026. Setiap bulan memiliki periode dan target penjualan yang berbeda.

5. **Menghasilkan Data Dummy**

   Transaksi dibuat secara acak berdasarkan probabilitas kombinasi transaksi dan distribusi kuantitas historis. Tanggal transaksi dipilih secara acak dengan bobot akhir pekan sebesar 1,33 kali dibandingkan hari biasa agar pola transaksi akhir pekan lebih padat.

6. **Menyesuaikan Target Omzet**

   Proses generasi berlangsung sampai omzet mencapai target bulanan. Apabila transaksi berikutnya menyebabkan omzet melebihi target, sistem mencari kombinasi produk dengan harga satuan paling rendah yang masih dapat dimasukkan ke dalam sisa target, menggunakan kuantitas satu.

   Apabila tidak ditemukan produk yang sesuai, proses generasi untuk bulan tersebut dihentikan. Dengan demikian, omzet akhir dapat sedikit lebih rendah daripada target.

7. **Mengekspor Data Dummy**

   Data yang dihasilkan disusun menggunakan struktur kolom yang sama dengan data historis, kemudian diurutkan berdasarkan waktu order dan disimpan dalam file `Medokan_Data_Dummy_Juli_Okt.xlsx`.

8. **Menggabungkan Data Historis dan Dummy**

   Data historis diberi label `Historis`, sedangkan data hasil generasi diberi label `Dummy` pada kolom `Sumber Data`. Kedua dataset kemudian digabungkan, diurutkan berdasarkan waktu order, dan diberi nomor identifikasi baris melalui kolom `ID_Baris`.

   Hasil penggabungan disimpan dalam file `Medokan_Historis_Dummy_Gabungan.xlsx`.

## Target Omzet

Target omzet yang digunakan dalam proses generasi:

| Bulan | Periode | Target Omzet (Rp) |
|---|---|---:|
| Juli | 10–31 Juli 2026 | 10.337.500 |
| Agustus | 1–31 Agustus 2026 | 18.318.000 |
| September | 1–30 September 2026 | 21.751.000 |
| Oktober | 1–31 Oktober 2026 | 23.314.000 |
| **Total** | | **73.720.500** |

## Kolom Data

Data Dummy menggunakan struktur kolom yang sama dengan data kasir asli:

| Kolom | Keterangan |
|---|---|
| Waktu Order | Tanggal transaksi dilakukan. |
| Waktu Bayar | Tanggal pembayaran transaksi. |
| Outlet | Nama outlet, yaitu Medokan. |
| kode produk | Kode produk yang diambil dari data historis. |
| Produk | Nama produk yang dibeli. |
| Kuantitas | Jumlah produk yang dibeli dalam PCS. |
| Jenis Order | Jenis pesanan berdasarkan data historis. |
| Metode Pembayaran | Metode pembayaran berdasarkan probabilitas historis. |
| Sisa Tagihan (Rp.) | Sisa tagihan transaksi, diisi 0. |
| Total Penjualan (Rp) | Hasil perkalian harga satuan dengan kuantitas. |
| Bayar | Diisi dengan `Owner`. |
| Order | Diisi dengan `Owner`. |
| Sumber Data | Penanda asal data, yaitu `Historis` atau `Dummy`. |
| ID_Baris | Nomor identifikasi baris yang ditambahkan pada dataset gabungan. |

## Pengaturan yang Bisa Diubah

Beberapa parameter dapat disesuaikan pada notebook:

- **Target dan periode:** dictionary `targets` untuk mengubah tanggal awal, tanggal akhir, dan target omzet setiap bulan.
- **Bobot akhir pekan:** nilai `1.33` untuk mengatur probabilitas pemilihan tanggal pada Sabtu dan Minggu.
- **Hasil acak:** `np.random.seed(42)` untuk menjaga agar hasil generasi dapat direproduksi. Nilainya dapat diubah untuk menghasilkan variasi data yang berbeda.
- **File input:** variabel `file_medokan` untuk menentukan lokasi dan nama file historis.
- **File output:** nama file pada fungsi `to_excel()` untuk mengubah nama hasil generasi maupun hasil penggabungan.

## Catatan dan Keterbatasan

- Data yang dihasilkan merupakan simulasi berdasarkan distribusi transaksi historis, bukan transaksi aktual.
- Harga satuan menggunakan nilai median berdasarkan kombinasi produk dan jenis order.
- Kombinasi produk, jenis order, dan metode pembayaran mengikuti probabilitas kemunculan pada data historis.
- Kuantitas produk mengikuti distribusi kuantitas historis.
- Pemilihan tanggal menggunakan bobot akhir pekan sebesar 1,33 kali hari biasa, sehingga pola akhir pekan dibuat lebih padat.
- Waktu transaksi pada data Dummy hanya menggunakan tanggal, tanpa informasi jam dan menit.
- Target omzet diupayakan tercapai tanpa melewatinya. Namun, omzet akhir dapat lebih rendah jika tidak ada produk yang sesuai untuk menutup sisa target.
- Harga produk diasumsikan tetap selama periode generasi dan belum mempertimbangkan perubahan harga, promo, maupun faktor eksternal lainnya.
- Kolom `Sumber Data` digunakan untuk membedakan transaksi historis dan hasil simulasi agar keduanya dapat dipisahkan pada analisis berikutnya.