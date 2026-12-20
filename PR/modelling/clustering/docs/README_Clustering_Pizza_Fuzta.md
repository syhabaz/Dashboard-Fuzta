# Clustering Produk Pizza Fuzta

Dokumentasi ini menjelaskan alur lengkap pengelompokan produk Pizza
Fuzta, mulai dari hasil preprocessing transaksi, Feature Engineering,
hingga pemodelan dan interpretasi cluster.

## 1. Tujuan

Proyek ini bertujuan mengelompokkan produk Pizza Fuzta berdasarkan
kemiripan pola penjualannya. Hasil clustering digunakan untuk memahami
karakteristik produk dan membantu menyusun prioritas tindak lanjut
operasional.

Metode yang digunakan adalah *unsupervised learning*. Karena tidak ada
label target, proses ini tidak menggunakan pembagian data latih dan data
uji.

## 2. Ringkasan alur pengerjaan

Proses dikerjakan secara berurutan:

``` text
Data transaksi awal
       |
       v
Preprocessing yang sudah tersedia
       |
       v
CSV transaksi gabungan + data harga + data kombo
       |
       v
Feature Engineering utama (tanpa dummy)
       |
       v
produk_fitur_klaster.csv
       |
       v
Modeling Clustering
       |
       v
Evaluasi, profil cluster, dan rekomendasi bisnis
```

FE Dummy merupakan jalur tambahan untuk eksplorasi data dummy, bukan
pengganti FE utama dan bukan input utama untuk menghasilkan kesimpulan
clustering.

## 3. Struktur notebook

  --------------------------------------------------------------------------------------------------------------------------------------
  Urutan                  Notebook                                                                               Fungsi
  ----------------------- -------------------------------------------------------------------------------------- -----------------------
  1                       Notebook preprocessing yang sudah digunakan sebelumnya                                 Membersihkan dan
                                                                                                                 menyiapkan data
                                                                                                                 transaksi hingga
                                                                                                                 menghasilkan file CSV
                                                                                                                 gabungan yang
                                                                                                                 dibutuhkan FE. Gunakan
                                                                                                                 notebook/kode
                                                                                                                 preprocessing proyek
                                                                                                                 yang sudah ada; tidak
                                                                                                                 perlu mengulang proses
                                                                                                                 ini di notebook
                                                                                                                 Modeling.

  2                       `FE_Klaster_Produk_Periodik_Seimbang_Diperbaiki_rev2.ipynb`                            Feature Engineering
                                                                                                                 utama menggunakan
                                                                                                                 transaksi aktual tanpa
                                                                                                                 dummy.

  Opsional                `FE_Klaster_Produk_Periodik_Seimbang_Dummy_rev2.ipynb`                                 Feature Engineering
                                                                                                                 dengan dummy Medokan
                                                                                                                 pada jendela waktu yang
                                                                                                                 diperpanjang untuk
                                                                                                                 eksplorasi
                                                                                                                 sensitivitas.

  3                       `Modeling_Klaster_Produk_Periodik_Seimbang_Diperbaiki_rev3_Rekomendasi_Bisnis.ipynb`   Pemilihan jumlah
                                                                                                                 cluster, perbandingan
                                                                                                                 algoritma, evaluasi
                                                                                                                 stabilitas,
                                                                                                                 interpretasi, dan
                                                                                                                 rekomendasi bisnis.
  --------------------------------------------------------------------------------------------------------------------------------------

**Catatan:** nama file preprocessing mengikuti file yang sudah digunakan
dalam proyek. README ini tidak mengganti atau membuat ulang notebook
preprocessing tersebut.

## 4. Data masukan Feature Engineering

Notebook FE membaca tiga file berikut:

  ------------------------------------------------------------------------------
  File                                       Kegunaan
  ------------------------------------------ -----------------------------------
  `data_karah_medokan_gabungan_fixing.csv`   Data transaksi gabungan Karah dan
                                             Medokan hasil preprocessing.

  `hasil_data_harga_ya_allah.csv`            Daftar harga dan informasi/kode
                                             produk.

  `data_combo_karah_ya_allah.csv`            Daftar komposisi produk dalam paket
                                             kombo.
  ------------------------------------------------------------------------------

Letakkan ketiga CSV tersebut di folder kerja notebook atau sesuaikan
variabel `FILE_DATA`, `FILE_HARGA`, dan `FILE_KOMBO` pada sel
konfigurasi FE.

## 5. Tahap 1 --- Preprocessing data

Gunakan kode atau notebook preprocessing yang sudah ada di proyek Pizza
Fuzta. Tahap ini dilakukan sebelum menjalankan Feature Engineering.

Pastikan hasil preprocessing menyediakan file
`data_karah_medokan_gabungan_fixing.csv` dengan kolom yang dibutuhkan
FE, antara lain:

-   `Waktu Order`
-   `Outlet`
-   `No Transaksi`
-   `Produk`
-   `Kombinasi`
-   `Jenis Order`
-   `Sumber Data`

File daftar harga dan komposisi kombo juga harus tersedia. Jika nama
kolom atau nama file berbeda, sesuaikan konfigurasi FE berdasarkan hasil
preprocessing aktual.

## 6. Tahap 2 --- Feature Engineering utama

Jalankan `FE_Klaster_Produk_Periodik_Seimbang_Diperbaiki_rev2.ipynb`
dari sel pertama sampai terakhir.

### Konfigurasi utama

  -----------------------------------------------------------------------
  Parameter               Nilai                   Keterangan
  ----------------------- ----------------------- -----------------------
  `GUNAKAN_DUMMY`         `False`                 Data dummy tidak
                                                  digunakan pada analisis
                                                  utama.

  `TGL_MULAI`             `2025-07-30`            Awal periode bersama.

  `TGL_AKHIR_UTAMA`       `2026-07-09`            Akhir periode bersama.

  `MIN_QTY`               `30`                    Produk dengan total
                                                  penjualan di bawah 30
                                                  unit dikecualikan.

  `MIN_HARI_TERJUAL`      `10`                    Produk yang terjual
                                                  pada kurang dari 10
                                                  hari berbeda
                                                  dikecualikan.

  `JENDELA_TREN`          `90`                    Jendela untuk
                                                  menghitung tren
                                                  penjualan.

  `CV_PER_CABANG`         `True`                  CV bulanan dihitung per
                                                  cabang, lalu
                                                  dirata-rata berbobot
                                                  jumlah penjualan.

  `BATAS_SKEW_LOG`        `1.0`                   Ambang skewness untuk
                                                  transformasi `log1p`.

  `BATAS_KORELASI`        `0.90`                  Ambang korelasi untuk
                                                  seleksi fitur.
  -----------------------------------------------------------------------

### Proses Feature Engineering

1.  Membaca data transaksi, daftar harga, dan komposisi kombo.
2.  Mengubah waktu transaksi menjadi format tanggal.
3.  Membatasi data pada periode 30 Juli 2025--9 Juli 2026.
4.  Mengeluarkan transaksi dummy.
5.  Memecah daftar produk dan kuantitas dalam satu transaksi.
6.  Mengagregasi penjualan berdasarkan tanggal, cabang, dan produk.
7.  Membongkar paket kombo menjadi produk penyusunnya.
8.  Menghitung fitur per produk.
9.  Menyaring produk berdasarkan `MIN_QTY` dan `MIN_HARI_TERJUAL`.
10. Mengisi nilai kosong pada CV bulanan dengan median.
11. Melakukan transformasi `log1p` pada fitur yang memenuhi ambang
    skewness.
12. Mengurangi fitur yang memiliki korelasi tinggi.
13. Melakukan standardisasi menggunakan `StandardScaler`.
14. Menjalankan validasi dan menyimpan hasil.

### Fitur yang dibentuk

Fitur kandidat yang dihitung meliputi:

-   **Volume dan frekuensi:** `qty_total`, `n_transaksi`,
    `hari_terjual`, `qty_per_hari_terjual`, `frekuensi_hari`.
-   **Harga:** `harga_toko`.
-   **Pola keranjang:** `rata_ukuran_keranjang`, `porsi_solo`.
-   **Kanal dan cabang:** `porsi_ojol`, `porsi_medokan`,
    `porsi_via_kombo`.
-   **Waktu pembelian:** `porsi_weekend`, `porsi_gajian`.
-   **Konsistensi dan tren:** `cv_bulanan`, `rasio_tren_90`.

Fitur kandidat berjumlah 15. Jumlah fitur yang benar-benar digunakan
dapat berkurang setelah seleksi korelasi. Kategori dan ukuran produk
hanya menjadi informasi untuk interpretasi, bukan fitur clustering.

### Keluaran FE utama

Hasil disimpan otomatis pada folder `klaster_produk/`:

  -----------------------------------------------------------------------
  File                                Keterangan
  ----------------------------------- -----------------------------------
  `menu_harian.csv`                   Agregasi jumlah penjualan per
                                      tanggal, cabang, dan menu.

  `produk_fitur_full.csv`             Fitur dan informasi seluruh produk,
                                      termasuk produk yang dikecualikan.

  `produk_fitur_klaster.csv`          Fitur terpilih yang sudah
                                      ditransformasi dan di-scale; input
                                      utama Modeling.

  `produk_dikecualikan.csv`           Daftar produk yang tidak masuk
                                      clustering beserta alasan
                                      pengecualiannya.

  `scaler_produk.joblib`              Scaler dan informasi fitur yang
                                      digunakan.

  `periode.json`                      Mode, periode, jumlah transaksi,
                                      jumlah baris dummy, dan jumlah
                                      produk.
  -----------------------------------------------------------------------

Pada run acuan yang dibahas dalam revisi proyek, FE menghasilkan 52
produk untuk clustering dan 12 fitur terpilih. Jumlah aktual dapat
berubah jika data sumber atau konfigurasi diperbarui.

## 7. Tahap opsional --- FE Dummy

Jalankan `FE_Klaster_Produk_Periodik_Seimbang_Dummy_rev2.ipynb` hanya
jika ingin melakukan eksplorasi dengan data dummy Medokan.

Konfigurasi mode dummy:

-   `GUNAKAN_DUMMY = True`
-   `TGL_MULAI = "2025-07-30"`
-   `TGL_AKHIR_DUMMY = "2026-10-31"`

Data dummy Medokan baru dimulai pada 10 Juli 2026. Karena itu, jendela
FE Dummy diperpanjang sampai 31 Oktober 2026 agar baris dummy
benar-benar masuk. Notebook memiliki pemeriksaan agar mode dummy tidak
berjalan jika jumlah baris dummy dalam periode sama dengan nol.

Keluaran disimpan terpisah pada folder `klaster_produk_dummy/`.

**Batasan interpretasi:** periode FE utama dan FE Dummy memiliki tanggal
akhir berbeda. Perbandingan keduanya mencampur pengaruh penambahan data
dummy dan pengaruh perpanjangan periode. Oleh sebab itu, hasil
sensitivitas tersebut bukan bukti murni dampak dummy dan tidak digunakan
sebagai dasar kesimpulan utama.

## 8. Tahap 3 --- Modeling Clustering

Jalankan
`Modeling_Klaster_Produk_Periodik_Seimbang_Diperbaiki_rev3_Rekomendasi_Bisnis.ipynb`
setelah FE utama selesai dan validasinya lolos.

### Input Modeling

Input utama dibaca dari folder `klaster_produk/`:

-   `produk_fitur_klaster.csv`
-   `produk_fitur_full.csv`
-   `periode.json`

Folder `klaster_produk_dummy/` bersifat opsional dan hanya digunakan
untuk analisis sensitivitas tambahan jika tersedia.

### Tahapan Modeling

1.  Memuat data fitur dan metadata periode.
2.  Memeriksa indeks produk, nilai kosong, nilai tak hingga, dan
    kesesuaian periode.
3.  Memeriksa produk ekstrem. Pada konfigurasi utama, produk ekstrem
    ditandai tetapi tetap dipertahankan (`PISAH_PENCILAN = False`).
4.  Mencoba jumlah cluster dari `k = 2` sampai `k = 8`.
5.  Menentukan kandidat jumlah cluster dengan mempertimbangkan
    Silhouette, Davies-Bouldin, ARI bootstrap, dan ukuran minimum
    cluster.
6.  Membandingkan empat algoritma:
    -   K-Means
    -   Agglomerative Hierarchical Clustering (Ward)
    -   Gaussian Mixture Model (GMM)
    -   K-Medoids (PAM)
7.  Menguji kestabilan melalui random seed dan bootstrap.
8.  Memeriksa hubungan cluster dengan kategori dan ukuran produk.
9.  Membentuk profil dan nama deskriptif cluster.
10. Membuat visualisasi PCA dua dimensi.
11. Menyusun kandidat aksi dan rekomendasi bisnis.
12. Menjalankan validasi dan menyimpan hasil.

DBSCAN tidak digunakan dalam perbandingan final karena pendekatannya
berbasis kepadatan dan dapat memberi label noise, sehingga tidak
langsung sebanding dengan empat algoritma partisi yang digunakan.

### Metrik evaluasi

  -----------------------------------------------------------------------
  Metrik                              Interpretasi
  ----------------------------------- -----------------------------------
  Inertia / Elbow                     Membantu melihat titik siku untuk
                                      pemilihan jumlah cluster.

  Silhouette Score                    Semakin tinggi semakin baik; nilai
                                      rendah menunjukkan pemisahan
                                      cluster lemah.

  Davies-Bouldin Index                Semakin rendah semakin baik.

  Calinski-Harabasz Index             Semakin tinggi umumnya semakin
                                      baik.

  ARI antar-seed                      Mengukur kesamaan hasil pada
                                      inisialisasi acak yang berbeda.

  ARI bootstrap                       Mengukur konsistensi hasil pada
                                      pengambilan sampel ulang.
  -----------------------------------------------------------------------

Matriks ko-penugasan bootstrap menghitung apakah dua produk berada dalam
cluster yang sama. Perhitungan ini tidak membutuhkan penyelarasan nomor
label karena identitas kelompok tidak berubah ketika nomor label
dipertukarkan.

Nomor cluster di file profil dan file produk diseragamkan untuk setiap
algoritma. Namun, Cluster 1 K-Means tidak otomatis setara dengan Cluster
1 Ward, GMM, atau K-Medoids.

### Keluaran Modeling

Hasil disimpan pada folder `hasil_klaster/`:

  -----------------------------------------------------------------------
  File                                Keterangan
  ----------------------------------- -----------------------------------
  `produk_klaster.csv`                Label cluster K-Means, nama
                                      cluster, fitur, silhouette, dan
                                      stabilitas produk.

  `produk_klaster_semua_model.csv`    Label produk dari algoritma
                                      pembanding.

  `perbandingan_empat_model.csv`      Perbandingan metrik empat
                                      algoritma.

  `profil_semua_model.csv`            Profil fitur setiap cluster pada
                                      masing-masing algoritma.

  `ari_antar_model.csv`               Kesamaan hasil antaralgoritma
                                      berdasarkan ARI.

  `ringkasan_cluster.csv`             Jumlah anggota, profil, silhouette,
                                      dan stabilitas cluster.

  `kandidat_aksi.csv`                 Produk yang memenuhi aturan
                                      kandidat tindak lanjut bisnis.

  `metrik_k.csv`                      Metrik untuk setiap nilai k yang
                                      diuji.

  `uji_dummy.csv`                     Hasil sensitivitas dummy jika
                                      pemeriksaan kelayakan terpenuhi.

  `model_klaster.joblib`              Model dan informasi pendukung untuk
                                      penggunaan ulang.

  Grafik PNG                          Visualisasi evaluasi, profil
                                      cluster, dendrogram, dan PCA sesuai
                                      sel notebook.
  -----------------------------------------------------------------------

Uji dummy dapat dilewati oleh notebook jika metadata mode, jumlah baris
dummy, atau tanggal mulai tidak memenuhi pemeriksaan. Jika uji
dijalankan, interpretasinya tetap harus mempertimbangkan perbedaan
tanggal akhir periode.

## 9. Hasil run acuan dan interpretasi

Hasil berikut merupakan angka run acuan yang dicatat pada revisi
Modeling. Hasil dapat berubah jika data sumber atau konfigurasi berubah.

  Komponen                                   Hasil run acuan
  ------------------------------ ---------------------------
  Periode utama                    30 Juli 2025--9 Juli 2026
  Transaksi non-dummy                                  7.113
  Produk yang masuk clustering                            52
  Fitur terpilih                                          12
  Jumlah cluster K-Means                                   5
  Silhouette total K-Means                             0,235
  ARI bootstrap rata-rata                              0,604
  ARI bootstrap persentil ke-5                         0,299
  ARI antar-seed rata-rata                             0,850

Silhouette 0,235 menunjukkan struktur cluster masih lemah. Cluster 4 dan
Cluster 5 memiliki silhouette rata-rata yang rendah. Oleh karena itu,
hasil lebih tepat diperlakukan sebagai **segmentasi deskriptif**, bukan
kelompok produk yang terpisah secara tegas.

### Ringkasan rekomendasi bisnis dari run acuan

-   **Cluster 1 --- volume tinggi dan relatif stabil:** prioritaskan
    pemantauan ketersediaan produk dan kebutuhan bahan baku. Validasi
    dengan data stok dan margin.
-   **Cluster 2 --- andalan kombo dan kuat di kanal ojol:** evaluasi
    komposisi paket, harga, biaya bahan, dan margin setelah komisi
    platform.
-   **Cluster 3 --- rasio tren 90 hari relatif tinggi dan porsi Medokan
    besar:** pantau tren per cabang selama 3--6 bulan sebelum menambah
    stok secara permanen. Pertumbuhan awal outlet Medokan dapat
    memengaruhi tren.
-   **Cluster 4 --- volume relatif rendah:** tinjau produk satu per satu
    menggunakan margin kontribusi, waste, dan penjualan per outlet.
    Jangan langsung menghapus seluruh kelompok.
-   **Cluster 5 --- pembelian solo relatif menonjol dan porsi ojol
    rendah:** uji penawaran pendamping atau bundling offline secara
    terbatas. Stabilitas kelompok ini perlu diperhatikan.

### Kandidat aksi tingkat produk

**Produk yang perlu ditinjau lebih lanjut:** - Burger Cheese Chicken -
Mix S - Sausage S - Sea Food L - Vegan S

**Produk dengan indikasi kenaikan 90 hari:** - Burger Beef Ori - Burger
Chicken Ori - Tebs Sparkling - Teh Pucuk Harum

**Kandidat uji bundling:** - Botol Air Mineral Santri 600 ml - Deluxe
Cheese M - Meat Lover L - Pepperoni L - Super Supreme L

Daftar tersebut merupakan kandidat untuk pemeriksaan atau uji terbatas,
bukan keputusan otomatis untuk menghapus menu, menambah stok, atau
menetapkan paket.

## 10. Keterbatasan analisis

1.  Periode bersama dipilih agar Karah dan Medokan dibandingkan pada
    jendela pengamatan yang sama. Konsekuensinya, transaksi Karah
    sebelum 30 Juli 2025 dan transaksi setelah 9 Juli 2026 tidak
    digunakan.
2.  Pada perbandingan data yang dicatat dalam review, transaksi
    non-dummy turun dari 12.875 menjadi 7.113 dan sembilan produk tidak
    lagi memenuhi ambang `MIN_QTY` pada periode lebih pendek.
3.  Masa awal operasional Medokan masih berada dalam periode analisis.
    Peningkatan transaksi outlet dapat memengaruhi `rasio_tren_90` dan
    `cv_bulanan`, terutama pada produk yang dominan dijual di Medokan.
4.  ARI antara hasil clustering lama dan baru pada 52 produk yang sama
    tercatat 0,51. Ini menunjukkan hasil clustering cukup sensitif
    terhadap pemilihan periode.
5.  Jam penjualan tidak digunakan karena data jam Medokan tidak
    tersedia.
6.  Fitur tren dan konsistensi bulanan dapat dipengaruhi bulan
    pertama/terakhir yang tidak penuh serta produk yang baru
    diluncurkan.
7.  Fitur harga menggunakan harga toko; harga ojol dan markup tidak
    dimasukkan.
8.  Produk yang tidak memenuhi `MIN_QTY` atau `MIN_HARI_TERJUAL` tidak
    masuk clustering, tetapi tetap dicatat pada tabel fitur lengkap dan
    daftar pengecualian.
9.  Informasi keranjang untuk transaksi Medokan mengikuti pengelompokan
    data gabungan yang bersifat perkiraan.
10. Clustering tidak mengukur HPP, margin, profitabilitas, waste, atau
    kapasitas operasional. Keputusan bisnis perlu divalidasi menggunakan
    data tersebut dan masukan pengelola outlet.
11. Silhouette yang rendah dan stabilitas bootstrap yang terbatas pada
    sebagian produk membuat label cluster tidak boleh dianggap permanen.

## 11. Urutan menjalankan proyek

1.  Jalankan preprocessing yang sudah ada hingga menghasilkan file
    transaksi gabungan dan pastikan file harga serta kombo tersedia.
2.  Jalankan FE utama dengan `GUNAKAN_DUMMY = False`.
3.  Pastikan validasi FE lolos dan file terbaru tersedia di
    `klaster_produk/`.
4.  Jalankan Modeling rev3 dari awal sampai akhir.
5.  Tinjau hasil perbandingan algoritma, ringkasan cluster, stabilitas
    produk, kandidat aksi, dan rekomendasi.
6.  Jalankan FE Dummy secara terpisah hanya jika diperlukan untuk
    eksplorasi data dummy. Jangan mengganti hasil FE utama dengan output
    dummy.

**Jangan mencampur file keluaran dari periode atau konfigurasi yang
berbeda.** Pastikan `produk_fitur_klaster.csv`, `produk_fitur_full.csv`,
dan `periode.json` berasal dari satu eksekusi FE yang sama.

## 12. Ringkasan folder proyek

Contoh struktur folder setelah seluruh tahapan dijalankan:

``` text
MODELLING PIZZA FUZTA/
|
|-- [notebook preprocessing yang sudah digunakan]
|-- FE_Klaster_Produk_Periodik_Seimbang_Diperbaiki_rev2.ipynb
|-- FE_Klaster_Produk_Periodik_Seimbang_Dummy_rev2.ipynb
|-- Modeling_Klaster_Produk_Periodik_Seimbang_Diperbaiki_rev3_Rekomendasi_Bisnis.ipynb
|
|-- data_karah_medokan_gabungan_fixing.csv
|-- hasil_data_harga_ya_allah.csv
|-- data_combo_karah_ya_allah.csv
|
|-- klaster_produk/
|   |-- menu_harian.csv
|   |-- produk_fitur_full.csv
|   |-- produk_fitur_klaster.csv
|   |-- produk_dikecualikan.csv
|   |-- scaler_produk.joblib
|   |-- periode.json
|
|-- klaster_produk_dummy/       [opsional]
|   |-- output FE mode dummy
|
|-- hasil_klaster/
    |-- produk_klaster.csv
    |-- produk_klaster_semua_model.csv
    |-- perbandingan_empat_model.csv
    |-- profil_semua_model.csv
    |-- ari_antar_model.csv
    |-- ringkasan_cluster.csv
    |-- kandidat_aksi.csv
    |-- metrik_k.csv
    |-- model_klaster.joblib
    |-- grafik hasil analisis
```

------------------------------------------------------------------------

**Proyek:** Clustering Produk Pizza Fuzta\
**Metode:** Feature Engineering dan Unsupervised Learning\
**Periode analisis utama:** 30 Juli 2025--9 Juli 2026\
**Notebook Modeling:** Rev3 --- Rekomendasi Bisnis
