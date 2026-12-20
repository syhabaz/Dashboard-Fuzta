
import logging

import pandas as pd
from sqlalchemy import text

from src.database import engine


# ============================================================
# 1. CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

VALID_SENTIMENT_LABELS = [
    "positive",
    "neutral",
    "negative"
]

VALID_PERIODS = [
    "day",
    "week",
    "month"
]

MIN_LIMIT = 1
MAX_LIMIT = 100


# ============================================================
# 2. VALIDATION HELPERS
# ============================================================

def validate_date(value, parameter_name):
    """
    Memvalidasi tanggal opsional.

    Menerima:
    - None
    - String tanggal, misalnya 2026-12-01
    - Objek datetime/date
    """

    if value is None:
        return None

    try:
        parsed = pd.to_datetime(
            value,
            errors="raise"
        )

        if pd.isna(parsed):
            raise ValueError

        return parsed.date()

    except (ValueError, TypeError):
        raise ValueError(
            f"{parameter_name} harus berupa tanggal yang valid."
        ) from None


def validate_date_range(start_date=None, end_date=None):
    """
    Memvalidasi rentang tanggal.
    """

    start_date = validate_date(
        start_date,
        "start_date"
    )

    end_date = validate_date(
        end_date,
        "end_date"
    )

    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise ValueError(
            "start_date tidak boleh lebih besar dari end_date."
        )

    return start_date, end_date


def validate_outlet_name(outlet_name=None):
    """
    Memvalidasi filter nama outlet.
    """

    if outlet_name is None:
        return None

    if not isinstance(outlet_name, str):
        raise ValueError(
            "Nama outlet harus berupa teks."
        )

    outlet_name = outlet_name.strip()

    if not outlet_name:
        return None

    if len(outlet_name) > 100:
        raise ValueError(
            "Nama outlet terlalu panjang."
        )

    return f"%{outlet_name}%"


def validate_sentiment_label(sentiment_label=None):
    """
    Memvalidasi label sentimen.
    """

    if sentiment_label is None:
        return None

    if not isinstance(sentiment_label, str):
        raise ValueError(
            "Label sentimen harus berupa teks."
        )

    sentiment_label = sentiment_label.strip().lower()

    if sentiment_label not in VALID_SENTIMENT_LABELS:
        raise ValueError(
            "sentiment_label harus positive, neutral, atau negative."
        )

    return sentiment_label


def validate_limit(limit=10):
    """
    Memvalidasi jumlah komentar yang ingin diambil.
    """

    try:
        limit = int(limit)

    except (ValueError, TypeError):
        raise ValueError(
            "limit harus berupa bilangan bulat."
        ) from None

    if limit < MIN_LIMIT or limit > MAX_LIMIT:
        raise ValueError(
            f"limit harus antara {MIN_LIMIT} sampai {MAX_LIMIT}."
        )

    return limit


def validate_period(period="day"):
    """
    Memvalidasi periode analisis tren.
    """

    if not isinstance(period, str):
        raise ValueError(
            "period harus berupa teks."
        )

    period = period.strip().lower()

    if period not in VALID_PERIODS:
        raise ValueError(
            "period harus day, week, atau month."
        )

    return period


# ============================================================
# 3. DATABASE VALIDATION
# ============================================================

def check_sentiment_tables():
    """
    Memastikan tabel yang dibutuhkan tersedia
    di schema public.

    Tabel yang dibutuhkan:
    - mart.customer_comments
    - mart.comment_sentiment

    Fungsi ini hanya memeriksa tabel.
    Tidak membuat atau mengubah tabel.
    """

    query = text("""
        SELECT
            table_name

        FROM information_schema.tables

        WHERE
            table_schema = 'public'

            AND table_name IN (
                'customer_comments',
                'comment_sentiment'
            );
    """)

    try:

        with engine.connect() as conn:
            result = conn.execute(query).scalars().all()

        available_tables = set(result)

        required_tables = {
            "customer_comments",
            "comment_sentiment"
        }

        missing_tables = (
            required_tables - available_tables
        )

        if missing_tables:

            missing_text = ", ".join(
                sorted(missing_tables)
            )

            raise RuntimeError(
                "Tabel sentiment belum lengkap di database. "
                f"Tabel yang belum ditemukan: {missing_text}. "
                "Periksa schema public dan jalankan migrasi "
                "atau pembuatan tabel yang sesuai."
            )

        return True

    except RuntimeError:
        raise

    except Exception:
        logger.exception(
            "Gagal memeriksa tabel sentiment."
        )
        raise


# ============================================================
# 4. DATABASE QUERY HELPER
# ============================================================

def execute_sentiment_query(query, params=None):
    """
    Menjalankan query sentiment dan mengembalikan DataFrame.
    """

    check_sentiment_tables()

    try:

        with engine.connect() as conn:
            df = pd.read_sql(
                query,
                conn,
                params=params or {}
            )

        return df

    except Exception:
        logger.exception(
            "Gagal menjalankan query sentiment."
        )
        raise


# ============================================================
# 5. SENTIMENT SUMMARY
# ============================================================

def get_sentiment_summary(
    start_date=None,
    end_date=None,
    outlet_name=None
):
    """
    Menghitung jumlah dan persentase sentimen
    positif, netral, dan negatif.

    Hanya menggunakan komentar yang sudah dianalisis.

    Jika satu komentar memiliki beberapa hasil prediksi,
    digunakan hasil analisis terbaru.
    """

    start_date, end_date = validate_date_range(
        start_date,
        end_date
    )

    outlet_name = validate_outlet_name(
        outlet_name
    )

    query = text("""
        WITH latest_sentiment AS (

            SELECT DISTINCT ON (comment_id)
                comment_id,
                sentiment_label,
                analyzed_at

            FROM mart.comment_sentiment

            ORDER BY
                comment_id,
                analyzed_at DESC
        ),

        sentiment_data AS (

            SELECT
                cs.sentiment_label

            FROM mart.customer_comments cc

            INNER JOIN latest_sentiment cs
                ON cc.comment_id = cs.comment_id

            WHERE
                (
                    CAST(:start_date AS DATE) IS NULL
                    OR DATE(cc.comment_date) >= CAST(:start_date AS DATE)
                )

                AND (
                    CAST(:end_date AS DATE) IS NULL
                    OR DATE(cc.comment_date) <= CAST(:end_date AS DATE)
                )

                AND (
                    :outlet_name IS NULL
                    OR cc.outlet_name ILIKE :outlet_name
                )
        )

        SELECT
            COUNT(*) AS total_komentar,

            COUNT(*) FILTER (
                WHERE sentiment_label = 'positive'
            ) AS positif,

            COUNT(*) FILTER (
                WHERE sentiment_label = 'neutral'
            ) AS netral,

            COUNT(*) FILTER (
                WHERE sentiment_label = 'negative'
            ) AS negatif,

            COALESCE(
                ROUND(
                    COUNT(*) FILTER (
                        WHERE sentiment_label = 'positive'
                    ) * 100.0 / NULLIF(COUNT(*), 0),
                    2
                ),
                0
            ) AS persentase_positif,

            COALESCE(
                ROUND(
                    COUNT(*) FILTER (
                        WHERE sentiment_label = 'neutral'
                    ) * 100.0 / NULLIF(COUNT(*), 0),
                    2
                ),
                0
            ) AS persentase_netral,

            COALESCE(
                ROUND(
                    COUNT(*) FILTER (
                        WHERE sentiment_label = 'negative'
                    ) * 100.0 / NULLIF(COUNT(*), 0),
                    2
                ),
                0
            ) AS persentase_negatif

        FROM sentiment_data;
    """)

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "outlet_name": outlet_name
    }

    return execute_sentiment_query(
        query,
        params=params
    )


# ============================================================
# 6. SENTIMENT BY OUTLET
# ============================================================

def get_sentiment_by_outlet(
    start_date=None,
    end_date=None
):
    """
    Menghitung jumlah sentimen berdasarkan outlet.

    Hasil:
    - outlet
    - total_komentar
    - positif
    - netral
    - negatif
    """

    start_date, end_date = validate_date_range(
        start_date,
        end_date
    )

    query = text("""
        WITH latest_sentiment AS (

            SELECT DISTINCT ON (comment_id)
                comment_id,
                sentiment_label,
                analyzed_at

            FROM mart.comment_sentiment

            ORDER BY
                comment_id,
                analyzed_at DESC
        )

        SELECT
            COALESCE(
                cc.outlet_name,
                'Umum / Tidak ditentukan'
            ) AS outlet,

            COUNT(*) AS total_komentar,

            COUNT(*) FILTER (
                WHERE cs.sentiment_label = 'positive'
            ) AS positif,

            COUNT(*) FILTER (
                WHERE cs.sentiment_label = 'neutral'
            ) AS netral,

            COUNT(*) FILTER (
                WHERE cs.sentiment_label = 'negative'
            ) AS negatif

        FROM mart.customer_comments cc

        INNER JOIN latest_sentiment cs
            ON cc.comment_id = cs.comment_id

        WHERE
            (
                CAST(:start_date AS DATE) IS NULL
                OR DATE(cc.comment_date) >= CAST(:start_date AS DATE)
            )

            AND (
                CAST(:end_date AS DATE) IS NULL
                OR DATE(cc.comment_date) <= CAST(:end_date AS DATE)
            )

        GROUP BY cc.outlet_name

        ORDER BY
            total_komentar DESC,
            outlet ASC;
    """)

    params = {
        "start_date": start_date,
        "end_date": end_date
    }

    return execute_sentiment_query(
        query,
        params=params
    )


# ============================================================
# 7. SENTIMENT TREND
# ============================================================

def get_sentiment_trend(
    period="day",
    start_date=None,
    end_date=None,
    outlet_name=None
):
    """
    Melihat perkembangan sentimen berdasarkan waktu.

    period:
    - day
    - week
    - month

    Hasil:
    - periode
    - total_komentar
    - positif
    - netral
    - negatif
    """

    period = validate_period(period)

    start_date, end_date = validate_date_range(
        start_date,
        end_date
    )

    outlet_name = validate_outlet_name(
        outlet_name
    )

    # DATE_TRUNC menggunakan nilai period yang
    # sudah divalidasi dari daftar yang diizinkan.
    query = text(f"""
        WITH latest_sentiment AS (

            SELECT DISTINCT ON (comment_id)
                comment_id,
                sentiment_label,
                analyzed_at

            FROM mart.comment_sentiment

            ORDER BY
                comment_id,
                analyzed_at DESC
        )

        SELECT
            DATE_TRUNC(
                '{period}',
                cc.comment_date
            ) AS periode,

            COUNT(*) AS total_komentar,

            COUNT(*) FILTER (
                WHERE cs.sentiment_label = 'positive'
            ) AS positif,

            COUNT(*) FILTER (
                WHERE cs.sentiment_label = 'neutral'
            ) AS netral,

            COUNT(*) FILTER (
                WHERE cs.sentiment_label = 'negative'
            ) AS negatif

        FROM mart.customer_comments cc

        INNER JOIN latest_sentiment cs
            ON cc.comment_id = cs.comment_id

        WHERE
            (
                CAST(:start_date AS DATE) IS NULL
                OR DATE(cc.comment_date) >= CAST(:start_date AS DATE)
            )

            AND (
                CAST(:end_date AS DATE) IS NULL
                OR DATE(cc.comment_date) <= CAST(:end_date AS DATE)
            )

            AND (
                :outlet_name IS NULL
                OR cc.outlet_name ILIKE :outlet_name
            )

        GROUP BY periode

        ORDER BY periode;
    """)

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "outlet_name": outlet_name
    }

    df = execute_sentiment_query(
        query,
        params=params
    )

    if not df.empty:
        df["periode"] = pd.to_datetime(
            df["periode"]
        )

    return df


# ============================================================
# 8. SENTIMENT COMMENTS
# ============================================================

def get_sentiment_comments(
    sentiment_label=None,
    limit=10,
    start_date=None,
    end_date=None,
    outlet_name=None
):
    """
    Mengambil contoh komentar berdasarkan kategori sentimen.

    Parameter:
    - sentiment_label: positive, neutral, negative, atau None
    - limit: jumlah komentar maksimal
    - start_date: tanggal awal
    - end_date: tanggal akhir
    - outlet_name: filter outlet

    Hasil:
    - comment_id
    - outlet_name
    - comment_text
    - comment_date
    - sentiment_label
    - confidence
    - analyzed_at
    """

    sentiment_label = validate_sentiment_label(
        sentiment_label
    )

    limit = validate_limit(limit)

    start_date, end_date = validate_date_range(
        start_date,
        end_date
    )

    outlet_name = validate_outlet_name(
        outlet_name
    )

    query = text("""
        WITH latest_sentiment AS (

            SELECT DISTINCT ON (comment_id)
                comment_id,
                sentiment_label,
                confidence,
                analyzed_at

            FROM mart.comment_sentiment

            ORDER BY
                comment_id,
                analyzed_at DESC
        )

        SELECT
            cc.comment_id,
            cc.outlet_name,
            cc.comment_text,
            cc.comment_date,

            cs.sentiment_label,
            cs.confidence,
            cs.analyzed_at

        FROM mart.customer_comments cc

        INNER JOIN latest_sentiment cs
            ON cc.comment_id = cs.comment_id

        WHERE
            (
                :sentiment_label IS NULL
                OR cs.sentiment_label = :sentiment_label
            )

            AND (
                CAST(:start_date AS DATE) IS NULL
                OR DATE(cc.comment_date) >= CAST(:start_date AS DATE)
            )

            AND (
                CAST(:end_date AS DATE) IS NULL
                OR DATE(cc.comment_date) <= CAST(:end_date AS DATE)
            )

            AND (
                :outlet_name IS NULL
                OR cc.outlet_name ILIKE :outlet_name
            )

        ORDER BY
            cc.comment_date DESC,
            cc.comment_id DESC

        LIMIT :limit;
    """)

    params = {
        "sentiment_label": sentiment_label,
        "start_date": start_date,
        "end_date": end_date,
        "outlet_name": outlet_name,
        "limit": limit
    }

    return execute_sentiment_query(
        query,
        params=params
    )


# ============================================================
# 9. TESTING
# ============================================================

if __name__ == "__main__":

    print("\n========================================")
    print("TEST SENTIMENT ANALYSIS - PIZZA FUZTA")
    print("========================================")

    try:

        # ----------------------------------------------------
        # TEST 1: CHECK TABLES
        # ----------------------------------------------------

        print("\n1. CHECK DATABASE TABLES")

        check_sentiment_tables()

        print(
            "Tabel customer_comments dan comment_sentiment tersedia."
        )

        # ----------------------------------------------------
        # TEST 2: SENTIMENT SUMMARY
        # ----------------------------------------------------

        print("\n2. SENTIMENT SUMMARY")

        df_summary = get_sentiment_summary()

        print(
            df_summary.to_string(index=False)
        )

        # ----------------------------------------------------
        # TEST 3: SENTIMENT BY OUTLET
        # ----------------------------------------------------

        print("\n3. SENTIMENT BY OUTLET")

        df_outlet = get_sentiment_by_outlet()

        print(
            df_outlet.to_string(index=False)
            if not df_outlet.empty
            else "Belum ada data sentimen."
        )

        # ----------------------------------------------------
        # TEST 4: SENTIMENT TREND
        # ----------------------------------------------------

        print("\n4. SENTIMENT TREND")

        df_trend = get_sentiment_trend(
            period="day"
        )

        print(
            df_trend.head(10).to_string(index=False)
            if not df_trend.empty
            else "Belum ada data tren sentimen."
        )

        # ----------------------------------------------------
        # TEST 5: SENTIMENT COMMENTS
        # ----------------------------------------------------

        print("\n5. SENTIMENT COMMENTS")

        df_comments = get_sentiment_comments(
            limit=10
        )

        print(
            df_comments.to_string(index=False)
            if not df_comments.empty
            else "Belum ada komentar yang dianalisis."
        )

        print("\n========================================")
        print("SELURUH TEST SENTIMENT SELESAI")
        print("========================================")

    except Exception as e:

        logger.exception(
            "Pengujian sentiment analysis gagal."
        )

        print("\nTEST GAGAL")
        print("ERROR:", e)

        raise
