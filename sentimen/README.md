# sentiment_service: layanan Sentiment Analysis Pizza Fuzta

Satu folder ini adalah **seluruh model final** yang di-deploy. Isinya sudah cukup untuk dijalankan tanpa training ulang.
Model: ensemble voting tanpa Transformer. Detail anggota, metrik, dan batasan ada di `MODEL_CARD.md`.

## Isi folder
| File | Fungsi | Siapa yang perlu membaca |
|---|---|---|
| `main.py` | API HTTP (FastAPI). Titik masuk: `uvicorn main:app` | FS, AE |
| `model.py` | Memuat model dan memprediksi: `predict_sentiment(text)`, `predict_batch(texts)` | AE |
| `preprocessing.py` | Seluruh logika membersihkan teks mentah (satu-satunya tempat) | FS (agar paham), AE |
| `requirements.txt` | Versi library yang sama dengan saat training | AE |
| `MODEL_CARD.md` | Model, metrik, batasan | semua |
| `artifacts/` | Model terlatih, kamus slang, konfigurasi, `versions.json`, `SHA256SUMS` | AE |
| `tests/` | `test_service.py` (uji API) dan `sample_requests.json` | AE |

## Menjalankan (tanpa training)
Pakai **Python minor yang sama dengan training** (tertulis di baris kedua `requirements.txt`).
```bash
cd deployment/sentiment_service
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # lihat komentar di dalamnya untuk torch versi CPU
(cd artifacts && sha256sum -c SHA256SUMS)                # pastikan artefak utuh
python tests/test_service.py                             # semua baris harus [ok]
uvicorn main:app --host 0.0.0.0 --port 8001
```
Model dimuat satu kali saat server start. Folder artefak dapat dipindah dengan env `SENTIMENT_ARTIFACT_DIR`.

## Kontrak API (usulan; sepakati dengan AE sebelum produksi)
**Prediksi satu ulasan:** `POST /sentiment/predict`
```json
{"text": "Pizzanya enak, kejunya melimpah!"}
```
Respons 200 (nilai di bawah hanya contoh format):
```json
{"text": "...", "clean_text": "...", "sentiment": "positive", "label_id": 2, "confidence": 0.94,
 "probabilities": {"negative": 0.02, "neutral": 0.04, "positive": 0.94},
 "method": "soft", "model_version": "<versi dari /sentiment/health>"}
```
- `sentiment`: `negative` | `neutral` | `positive`. `label_id`: 0 | 1 | 2 (urutan tetap).
- `confidence`: probabilitas kelas terpilih (0 sampai 1). Gunakan sebagai petunjuk, bukan jaminan.
- Bila metode hard voting, respons juga berisi `votes`.

**Prediksi banyak ulasan:** `POST /sentiment/predict-batch` dengan `{"texts": ["...", "..."]}` (1 sampai 1000 item).
Respons: `{"count": n, "results": [ ... ]}` dengan urutan sama seperti input. **Item yang tidak valid tidak menggagalkan batch**;
item itu berisi `{"text": ..., "error": "..."}`, jadi FS wajib memeriksa kunci `error` per item. Batch jauh lebih cepat daripada memanggil satu per satu.

**Cek layanan:** `GET /sentiment/health` -> `{"status": "ok", "model_version": ..., "method": ..., "members": [...], "labels": [...]}`.
Simpan `model_version` bersama hasil prediksi di database agar hasil lama bisa ditelusuri setelah model diganti.

| Kondisi | Respons |
|---|---|
| Teks kosong, hanya spasi, atau tidak menyisakan kata setelah dibersihkan (misal `!!!`) | 422 (`/predict`) atau item `error` (`/predict-batch`) |
| Field `text`/`texts` hilang, batch kosong, atau lebih dari 1000 item | 422 |
| Teks lebih dari 5000 karakter | dipotong otomatis di 5000 karakter |

Contoh pemanggilan:
```bash
curl -s -X POST http://localhost:8001/sentiment/predict -H "Content-Type: application/json" -d '{"text":"Pizzanya enak banget!"}'
```
```php
// Laravel (contoh, belum diuji di proyek FS)
$res = Http::timeout(10)->post(config('services.sentiment.url').'/sentiment/predict', ['text' => $review]);
$hasil = $res->json();   // $hasil['sentiment'], $hasil['confidence'], $hasil['model_version']
```

## Dari teks mentah sampai prediksi
1. `preprocessing.py` membersihkan teks: unescape HTML, huruf kecil, buang URL dan mention, emoji menjadi token `emo_<nama>`,
   buang tanda baca, huruf berulang dipendekkan, kamus slang (dari `artifacts/preprocessor.json`), negasi (gak, nggak, tdk) menjadi `tidak`.
2. Setiap anggota ensemble memberi probabilitas tiga kelas dari teks bersih itu.
3. Probabilitas digabung sesuai `method` di `artifacts/ensemble_config.json` (soft = rata-rata probabilitas, hard = suara terbanyak).

Preprocessing tidak boleh diubah tanpa melatih ulang model, karena model dilatih pada teks hasil fungsi yang sama.

## Dipakai langsung sebagai library Python (AE)
```python
from model import predict_sentiment, predict_batch
predict_sentiment("Pizzanya enak, kejunya melimpah!")
predict_batch(["ulasan 1", "ulasan 2"])
```

## Masalah umum
| Gejala | Penyebab | Solusi |
|---|---|---|
| Peringatan "dilatih dengan scikit-learn X, terpasang Y" | Versi tidak sama | `pip install -r requirements.txt` di venv baru |
| `ImportError` tentang `emoji` | Paket `emoji` belum terpasang | Pasang dari `requirements.txt`; tanpa itu hasil menyimpang dari training |
| `ModuleNotFoundError: torch` | Anggota BiLSTM butuh PyTorch | Pasang torch versi CPU (lihat `requirements.txt`) |
| `RuntimeError ... versi arsitektur` | Bobot dan kode tidak cocok | Gunakan `model.py` dan `artifacts/` dari paket yang sama |
| `sha256sum -c` gagal | File artefak rusak/tidak lengkap | Unduh ulang paket |
