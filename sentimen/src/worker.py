
from sqlalchemy import text

from src.database import engine
from src.sentiment_service import SentimentService


# =========================================================
# KONFIGURASI
# =========================================================

BATCH_SIZE = 128
DUMMY_MODEL_VERSION = "dummy-test-v1"


# =========================================================
# QUERY DATABASE
# =========================================================

GET_UNANALYZED_COMMENTS = text("""
    SELECT
        cc.comment_id,
        cc.comment_text
    FROM mart.customer_comments AS cc
    LEFT JOIN mart.comment_sentiment AS cs
        ON cc.comment_id = cs.comment_id
    WHERE
        cs.comment_id IS NULL
        OR cs.model_version = :dummy_version
    ORDER BY cc.comment_id
    LIMIT :batch_size;
""")


SAVE_SENTIMENT = text("""
    INSERT INTO mart.comment_sentiment (
        comment_id,
        sentiment_label,
        confidence,
        probability_positive,
        probability_neutral,
        probability_negative,
        model_version
    )
    VALUES (
        :comment_id,
        :sentiment_label,
        :confidence,
        :probability_positive,
        :probability_neutral,
        :probability_negative,
        :model_version
    )
    ON CONFLICT (comment_id)
    DO UPDATE SET
        sentiment_label = EXCLUDED.sentiment_label,
        confidence = EXCLUDED.confidence,
        probability_positive = EXCLUDED.probability_positive,
        probability_neutral = EXCLUDED.probability_neutral,
        probability_negative = EXCLUDED.probability_negative,
        model_version = EXCLUDED.model_version,
        analyzed_at = CURRENT_TIMESTAMP
    WHERE mart.comment_sentiment.model_version = :dummy_version;
""")


# =========================================================
# WORKER
# =========================================================

def run_worker():
    print("=" * 60)
    print("PIZZA FUZTA - SENTIMENT WORKER")
    print("=" * 60)

    service = SentimentService()

    total_processed = 0
    total_failed = 0

    while True:

        # 1. Ambil komentar yang belum dianalisis
        with engine.connect() as conn:
            comments = conn.execute(
                GET_UNANALYZED_COMMENTS,
                {
                    "dummy_version": DUMMY_MODEL_VERSION,
                    "batch_size": BATCH_SIZE,
                }
            ).mappings().all()

        if not comments:
            print("\nTidak ada komentar yang perlu dianalisis.")
            break

        comment_ids = [row["comment_id"] for row in comments]
        comment_texts = [row["comment_text"] for row in comments]

        print(f"\nMemproses {len(comments)} komentar...")

        try:
            # 2. Prediksi menggunakan model ensemble
            predictions = service.predict_batch(comment_texts)

            if len(predictions) != len(comments):
                raise ValueError(
                    "Jumlah hasil prediksi tidak sesuai dengan jumlah komentar."
                )

            # 3. Siapkan hasil prediksi
            payloads = []

            for comment_id, prediction in zip(comment_ids, predictions):

                probabilities = prediction["probabilities"]

                payloads.append({
                    "comment_id": comment_id,
                    "sentiment_label": prediction["sentiment"],
                    "confidence": float(prediction["confidence"]),
                    "probability_positive": float(
                        probabilities["positive"]
                    ),
                    "probability_neutral": float(
                        probabilities["neutral"]
                    ),
                    "probability_negative": float(
                        probabilities["negative"]
                    ),
                    "model_version": prediction["model_version"],
                    "dummy_version": DUMMY_MODEL_VERSION,
                })

            # 4. Simpan hasil secara transaksional
            with engine.begin() as conn:
                for payload in payloads:
                    conn.execute(SAVE_SENTIMENT, payload)

            total_processed += len(payloads)

            print(
                f"Berhasil memproses {len(payloads)} komentar."
            )

        except Exception as error:
            total_failed += len(comments)

            print("Gagal memproses batch.")
            print(f"Error: {error}")

            # Hentikan worker agar tidak mengulang batch yang sama terus-menerus.
            break

    # 5. Ringkasan
    print("\n" + "=" * 60)
    print("WORKER SELESAI")
    print("=" * 60)
    print(f"Berhasil diproses : {total_processed}")
    print(f"Gagal diproses    : {total_failed}")
    print("=" * 60)

    return {
        "processed": total_processed,
        "failed": total_failed,
    }
