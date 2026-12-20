
from sqlalchemy import text

from src.database import engine
from src.sentiment_service import SentimentService


def input_komentar():
    print("=" * 60)
    print("PIZZA FUZTA - INPUT KOMENTAR")
    print("=" * 60)

    # 1. Input informasi komentar
    outlet_name = input("Nama outlet (Karah/Medokan): ").strip()

    if outlet_name.lower() not in ["karah", "medokan"]:
        print("Outlet tidak valid.")
        return

    outlet_name = f"Pizza Fuzta {outlet_name.title()}"

    customer_id_input = input(
        "Customer ID (kosongkan jika tidak tersedia): "
    ).strip()

    customer_id = int(customer_id_input) if customer_id_input else None

    comment_text = input("\nMasukkan komentar pelanggan: ").strip()

    if not comment_text:
        print("Komentar tidak boleh kosong.")
        return

    # 2. Simpan komentar ke database
    insert_query = text("""
        INSERT INTO mart.customer_comments (
            customer_id,
            outlet_name,
            comment_text,
            comment_date,
            created_at
        )
        VALUES (
            :customer_id,
            :outlet_name,
            :comment_text,
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        )
        RETURNING comment_id;
    """)

    with engine.begin() as conn:
        result = conn.execute(
            insert_query,
            {
                "customer_id": customer_id,
                "outlet_name": outlet_name,
                "comment_text": comment_text,
            }
        )

        comment_id = result.scalar_one()

    print(f"\nKomentar berhasil disimpan. ID: {comment_id}")

    # 3. Analisis menggunakan model ensemble
    service = SentimentService()

    try:
        prediction = service.predict_batch([comment_text])[0]

        probabilities = prediction["probabilities"]

        # 4. Simpan hasil analisis
        save_query = text("""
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
            );
        """)

        with engine.begin() as conn:
            conn.execute(
                save_query,
                {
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
                }
            )

        # 5. Tampilkan hasil
        print("\n" + "=" * 60)
        print("HASIL ANALISIS SENTIMEN")
        print("=" * 60)

        print(f"Comment ID : {comment_id}")
        print(f"Outlet     : {outlet_name}")
        print(f"Komentar   : {comment_text}")
        print(f"Sentimen   : {prediction['sentiment'].upper()}")
        print(f"Confidence : {prediction['confidence']:.4f}")
        print(f"Model      : {prediction['model_version']}")

        print("\nProbabilitas:")
        print(f"Positive   : {probabilities['positive']:.4f}")
        print(f"Neutral    : {probabilities['neutral']:.4f}")
        print(f"Negative   : {probabilities['negative']:.4f}")

        print("=" * 60)
        print("Komentar dan hasil analisis berhasil disimpan.")

    except Exception as error:
        print("\nAnalisis sentimen gagal.")
        print(f"Error: {error}")
        print(
            f"Komentar dengan ID {comment_id} tetap tersimpan "
            "dan dapat dianalisis ulang."
        )


if __name__ == "__main__":
    input_komentar()
