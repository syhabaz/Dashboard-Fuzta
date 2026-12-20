# Data Validation – Pizza Fuzta

## 1. Deskripsi

Script `gabungan_data_pizzafuzta.py` digunakan untuk melakukan inspeksi dan validasi dataset transaksi penjualan Pizza Fuzta cabang Karah dan Medokan yang tersimpan di PostgreSQL.

Script ini tidak lagi melakukan proses cleaning, penyesuaian harga, maupun penggabungan data dari file CSV dan Excel. Seluruh proses tersebut telah dilakukan sebelumnya dan hasil akhirnya disimpan dalam tabel `mart.stg_transaksi_bersih`.

Data diambil secara langsung dari PostgreSQL menggunakan SQLAlchemy dan Pandas. Hasil pemeriksaan digunakan untuk memastikan data yang akan dianalisis pada tahap Exploratory Data Analysis (EDA) memiliki kualitas yang memadai.

## 2. Sumber Data

| Komponen | Keterangan |
|---|---|
| Database | PostgreSQL |
| Schema | `mart` |
| Tabel sumber | `stg_transaksi_bersih` |
| Jumlah kolom | 14 |
| Level data | Satu baris mewakili satu transaksi |
| Outlet | Pizza Fuzta Karah dan Pizza Fuzta Medokan |
| Periode data | 1 April 2024 – 12 Desember 2026 |

## 3. Struktur Kolom

Dataset memiliki 14 kolom:

| No. | Kolom | Keterangan |
|---:|---|---|
| 1 | `no_transaksi` | Nomor identitas transaksi |
| 2 | `waktu_order` | Waktu pesanan dibuat |
| 3 | `waktu_bayar` | Waktu pembayaran |
| 4 | `outlet` | Nama cabang |
| 5 | `produk` | Produk dalam transaksi |
| 6 | `jenis_order` | Jenis atau saluran pesanan |
| 7 | `sisa_tagihan_rp` | Sisa tagihan transaksi |
| 8 | `total_penjualan_rp` | Total nilai penjualan |
| 9 | `metode_pembayaran` | Metode pembayaran |
| 10 | `bayar` | Petugas penerima pembayaran |
| 11 | `order_type` | Informasi petugas atau order |
| 12 | `kombinasi` | Kombinasi kuantitas produk |
| 13 | `persen_sisa` | Persentase selisih harga terhadap harga toko |
| 14 | `sumber_data` | Asal data transaksi |

## 4. Proses Validasi Data

Script menjalankan beberapa tahapan pemeriksaan:

1. **Load Data PostgreSQL**  
   Mengambil data transaksi dari tabel `mart.stg_transaksi_bersih` menggunakan koneksi database yang tersedia pada `config.database`.

2. **Inspeksi Data**  
   Memeriksa jumlah baris, jumlah kolom, tipe data, nilai kosong, dan jumlah nilai unik setiap atribut.

3. **Validasi Kualitas Data**  
   Memeriksa duplikasi nomor transaksi, waktu pembayaran sebelum waktu pemesanan, nilai penjualan tidak valid, dan distribusi transaksi berdasarkan outlet serta sumber data.

4. **Ringkasan Transaksi**  
   Menghitung jumlah transaksi, total omzet, dan rata-rata nilai transaksi berdasarkan outlet dan sumber data.

5. **Rekap Penjualan Bulanan**  
   Mengelompokkan total penjualan berdasarkan bulan dan outlet untuk melihat perkembangan omzet.

6. **Ringkasan Akhir**  
   Menampilkan jumlah transaksi, transaksi unik, total omzet, serta rentang waktu dataset.

## 5. Hasil Validasi Terbaru

Berdasarkan eksekusi script pada 14 Desember 2026, diperoleh hasil berikut.

### 5.1 Ringkasan Dataset

| Atribut | Hasil |
|---|---:|
| Total transaksi | 15.325 |
| Total kolom | 14 |
| Transaksi unik | 15.325 |
| Total omzet | Rp1.116.518.241 |
| Tanggal awal | 1 April 2024 |
| Tanggal akhir | 12 Desember 2026 |
| Nilai kosong | 0 |

### 5.2 Distribusi Transaksi Berdasarkan Outlet

| Outlet | Jumlah Transaksi |
|---|---:|
| Pizza Fuzta Karah | 10.117 |
| Pizza Fuzta Medokan | 5.208 |
| **Total** | **15.325** |

### 5.3 Distribusi Berdasarkan Sumber Data

| Outlet | Sumber Data | Jumlah Transaksi |
|---|---|---:|
| Karah | Karah | 9.647 |
| Karah | Dummy (Karah) | 470 |
| Medokan | Historis | 3.328 |
| Medokan | Dummy (Medokan) | 1.880 |
| **Total** | | **15.325** |

### 5.4 Ringkasan Penjualan Berdasarkan Sumber Data

| Outlet | Sumber Data | Transaksi | Omzet |
|---|---|---:|---:|
| Karah | Karah | 9.647 | Rp785.125.508 |
| Karah | Dummy (Karah) | 470 | Rp36.843.500 |
| Medokan | Historis | 3.328 | Rp213.898.480 |
| Medokan | Dummy (Medokan) | 1.880 | Rp80.650.753 |
| **Total** | | **15.325** | **Rp1.116.518.241** |

### 5.5 Hasil Pemeriksaan Kualitas Data

| Pemeriksaan | Hasil |
|---|---:|
| Nilai kosong | 0 |
| Nomor transaksi duplikat | 0 |
| Waktu pembayaran sebelum waktu order | 0 |
| Total penjualan kurang dari atau sama dengan 0 | 0 |
| Transaksi unik | 15.325 |

Seluruh pemeriksaan tersebut menunjukkan bahwa data tidak memiliki nilai kosong, nomor transaksi duplikat, waktu pembayaran yang mendahului waktu pemesanan, maupun nilai pen