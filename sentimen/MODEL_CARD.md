# Model Card: Sentiment Analysis Pizza Fuzta

Dibuat otomatis dari `artifacts/ensemble_config.json` pada 2026-12-11 16:24. Jangan diedit manual.

## Model final
- **Versi model:** `20261211-67fd3f` (dibekukan 2026-12-11T15:03:39)
- **Konfigurasi:** `Soft [BiLSTM + Logistic Regression + Linear SVM]`, metode **soft voting**
- **Dipilih berdasarkan:** validation Macro-F1 (aturan kesederhanaan DELTA=0.005)
- **Tanpa Transformer.** Model yang tidak terpilih tidak disertakan di paket deployment.
- **Kelas keluaran:** `negative`, `neutral`, `positive` (urutan tetap, `label_id` 0/1/2)

| Anggota | Model | Strategi imbalance | Val Macro-F1 (tunggal) | Tipe |
|---|---|---|---|---|
| `bilstm` | BiLSTM | weighted_random_sampler | 0,8694 | torch |
| `logreg` | Logistic Regression | random_oversampling | 0,8614 | sklearn |
| `linear_svm` | Linear SVM | smote | 0,8567 | sklearn |

## Hasil evaluasi
| Set | Accuracy | Macro-F1 | Macro-Precision | Macro-Recall | F1 Neg / Neu / Pos |
|---|---|---|---|---|---|
| Validation (dipakai memilih model) | 0,9104 | 0,8799 | 0,8889 | 0,8729 | 0,8590 / 0,8282 / 0,9525 |
| Test (evaluasi akhir) | 0,8962 | 0,8593 | 0,8649 | 0,8551 | 0,8431 / 0,7912 / 0,9435 |
| Eksternal: ulasan asli Pizza Fuzta (tidak dipakai training/seleksi) | 0,8867 | 0,7997 | 0,7797 | 0,8429 | 0,7556 / 0,7000 / 0,9435 |

Kecepatan inferensi (batch, CPU): 1.844 ms/ulasan. Prediksi satu teks per request lebih lambat dari batch.

## Lingkungan training
Python 3.13.18, numpy 2.4.6, scikit-learn 1.6.1, torch 2.14.1, emoji 2.16.0, joblib 1.6.0, imbalanced-learn 0.14.2. Data namespace `3b755d63`.

## Batasan yang perlu diketahui
- Hasil eksternal Pizza Fuzta berasal dari ulasan dalam jumlah kecil dengan kelas negatif sangat sedikit, sehingga angka per kelas mudah bergeser.
- Pada test, ensemble ini tidak terbukti berbeda bermakna dari model tunggal terbaik atau hard voting; lihat `experiments/reports/as2/significance_test.csv`.
- Ulasan bernada informasi netral tanpa opini cenderung diprediksi positif. Ulasan dengan negasi atau kata kontras lebih sering salah.
- Teks sangat pendek, bahasa campuran, atau di luar topik makanan dapat menghasilkan keyakinan yang tidak mencerminkan makna sebenarnya. Gunakan `confidence` sebagai petunjuk, bukan jaminan.
