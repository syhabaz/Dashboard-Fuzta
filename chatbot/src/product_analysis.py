
import logging

import pandas as pd
from sqlalchemy import text

from src.database import engine


# ============================================================
# 1. CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

MIN_LIMIT = 1
MAX_LIMIT = 50


# ============================================================
# 2. VALIDATE LIMIT
# ============================================================

def validate_limit(limit=10):
    """
    Memvalidasi jumlah produk yang ingin ditampilkan.
    """

    if isinstance(limit, bool):
        raise ValueError("limit harus berupa integer.")

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise ValueError(
            "limit harus berupa angka integer."
        ) from None

    if limit < MIN_LIMIT or limit > MAX_LIMIT:
        raise ValueError(
            f"limit harus antara {MIN_LIMIT} sampai {MAX_LIMIT}."
        )

    return limit


# ============================================================
# 3. GET PRODUCT FREQUENCY
# ============================================================

def get_product_frequency():
    """
    Menghitung frekuensi transaksi setiap produk.

    frekuensi_transaksi:
        Jumlah transaksi berbeda yang membeli produk.

    jumlah_kemunculan:
        Jumlah kemunculan produk dalam seluruh transaksi.

    Sumber:
        mart.vw_chatbot_transactions

    Outlet:
        Karah dan Medokan digabung.
    """

    query = text("""
        WITH product_split AS (

            SELECT
                t.transaction_number,
                LOWER(TRIM(p.menu)) AS menu

            FROM mart.vw_chatbot_transactions t

            CROSS JOIN LATERAL
                REGEXP_SPLIT_TO_TABLE(
                    t.product,
                    ','
                ) AS p(menu)

            WHERE
                t.product IS NOT NULL
                AND TRIM(p.menu) <> ''
                AND t.transaction_number IS NOT NULL
        )

        SELECT
            menu,

            COUNT(DISTINCT transaction_number)
                AS frekuensi_transaksi,

            COUNT(*) AS jumlah_kemunculan

        FROM product_split

        GROUP BY menu

        ORDER BY
            frekuensi_transaksi DESC,
            jumlah_kemunculan DESC,
            menu ASC;
    """)

    try:

        with engine.connect() as conn:
            df = pd.read_sql(
                query,
                conn
            )

        if df.empty:
            logger.warning(
                "Data frekuensi produk tidak ditemukan."
            )

            return pd.DataFrame(
                columns=[
                    "menu",
                    "frekuensi_transaksi",
                    "jumlah_kemunculan"
                ]
            )

        df["menu"] = df["menu"].astype(str)

        df["frekuensi_transaksi"] = pd.to_numeric(
            df["frekuensi_transaksi"],
            errors="coerce"
        ).fillna(0).astype(int)

        df["jumlah_kemunculan"] = pd.to_numeric(
            df["jumlah_kemunculan"],
            errors="coerce"
        ).fillna(0).astype(int)

        return df

    except Exception:
        logger.exception(
            "Gagal mengambil frekuensi produk."
        )
        raise


# ============================================================
# 4. MOST PURCHASED PRODUCTS
# ============================================================

def get_top_products(limit=10):
    """
    Mengambil produk yang paling sering dibeli.

    Pengurutan berdasarkan:
    1. Frekuensi transaksi tertinggi.
    2. Jumlah kemunculan tertinggi.
    """

    limit = validate_limit(limit)

    df = get_product_frequency()

    if df.empty:
        return df

    return (
        df.sort_values(
            by=[
                "frekuensi_transaksi",
                "jumlah_kemunculan",
                "menu"
            ],
            ascending=[
                False,
                False,
                True
            ]
        )
        .head(limit)
        .reset_index(drop=True)
    )


# ============================================================
# 5. RARELY PURCHASED PRODUCTS
# ============================================================

def get_rare_products(limit=10):
    """
    Mengambil produk yang paling jarang dibeli.

    Pengurutan berdasarkan:
    1. Frekuensi transaksi terendah.
    2. Jumlah kemunculan terendah.
    """

    limit = validate_limit(limit)

    df = get_product_frequency()

    if df.empty:
        return df

    return (
        df.sort_values(
            by=[
                "frekuensi_transaksi",
                "jumlah_kemunculan",
                "menu"
            ],
            ascending=[
                True,
                True,
                True
            ]
        )
        .head(limit)
        .reset_index(drop=True)
    )


# ============================================================
# 6. BEST SELLERS THIS MONTH
# ============================================================

def get_best_sellers_month(limit=10):
    """
    Mengambil menu best seller bulan berjalan
    berdasarkan total kuantitas terjual.

    Sumber:
        mart.vw_chatbot_transactions

    Outlet:
        Karah dan Medokan digabung.

    Catatan:
        Nama produk dan kuantitas dipasangkan
        berdasarkan posisi masing-masing dalam transaksi.
    """

    limit = validate_limit(limit)

    query = text("""
        WITH filtered_transactions AS (

            SELECT
                id,
                product,
                combination

            FROM mart.vw_chatbot_transactions

            WHERE
                order_time >= DATE_TRUNC(
                    'month',
                    CURRENT_DATE
                )

                AND order_time < (
                    DATE_TRUNC(
                        'month',
                        CURRENT_DATE
                    ) + INTERVAL '1 month'
                )

                AND product IS NOT NULL
                AND combination IS NOT NULL
        ),

        product_items AS (

            SELECT
                t.id,

                TRIM(p.product_name) AS product_name,

                p.position

            FROM filtered_transactions t

            CROSS JOIN LATERAL
                REGEXP_SPLIT_TO_TABLE(
                    t.product,
                    '\\s*,\\s*'
                ) WITH ORDINALITY
                AS p(product_name, position)

            WHERE
                TRIM(p.product_name) <> ''
        ),

        quantity_items AS (

            SELECT
                t.id,

                TRIM(q.quantity) AS quantity,

                q.position

            FROM filtered_transactions t

            CROSS JOIN LATERAL
                REGEXP_SPLIT_TO_TABLE(
                    TRIM(BOTH '()' FROM t.combination),
                    '\\s*,\\s*'
                ) WITH ORDINALITY
                AS q(quantity, position)

            WHERE
                TRIM(q.quantity) ~ '^\\d+$'
        )

        SELECT
            p.product_name,

            SUM(
                q.quantity::INTEGER
            ) AS total_quantity

        FROM product_items p

        INNER JOIN quantity_items q
            ON p.id = q.id
            AND p.position = q.position

        GROUP BY
            p.product_name

        ORDER BY
            total_quantity DESC,
            p.product_name ASC

        LIMIT :limit;
    """)

    try:

        with engine.connect() as conn:

            df = pd.read_sql(
                query,
                conn,
                params={
                    "limit": limit
                }
            )

        if df.empty:

            logger.warning(
                "Tidak ditemukan data best seller bulan ini."
            )

            return pd.DataFrame(
                columns=[
                    "product_name",
                    "total_quantity"
                ]
            )

        df["total_quantity"] = pd.to_numeric(
            df["total_quantity"],
            errors="coerce"
        ).fillna(0).astype(int)

        return df

    except Exception:
        logger.exception(
            "Gagal mengambil data best seller bulan ini."
        )
        raise


# ============================================================
# 7. TESTING
# ============================================================

if __name__ == "__main__":

    print("\n========================================")
    print("TEST PRODUCT ANALYSIS - PIZZA FUZTA")
    print("========================================")

    try:

        print("\n1. PRODUCT FREQUENCY")

        df_frequency = get_product_frequency()

        print(df_frequency.head(10).to_string(index=False))

        print("\n2. TOP 10 PRODUCTS")

        df_top = get_top_products(limit=10)

        print(df_top.to_string(index=False))

        print("\n3. RARE 10 PRODUCTS")

        df_rare = get_rare_products(limit=10)

        print(df_rare.to_string(index=False))

        print("\n4. BEST SELLERS THIS MONTH")

        df_best = get_best_sellers_month(limit=10)

        print(df_best.to_string(index=False))

        print("\n========================================")
        print("TEST SELESAI")
        print("========================================")

    except Exception as e:

        print("\nTEST GAGAL")
        print(f"ERROR: {e}")
        raise
