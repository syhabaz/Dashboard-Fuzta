
import logging

import pandas as pd
from sqlalchemy import text

from src.database import engine


# ============================================================
# 1. CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

VALID_OUTLETS = [
    "Pizza Fuzta Karah",
    "Pizza Fuzta Medokan"
]


# ============================================================
# 2. VALIDATION HELPERS
# ============================================================

def validate_branch_name(branch_name=None):
    """
    Memvalidasi nama outlet.

    Mendukung:
    - Karah
    - Medokan
    - Pizza Fuzta Karah
    - Pizza Fuzta Medokan

    None berarti mengambil seluruh outlet.
    """

    if branch_name is None:
        return None

    if not isinstance(branch_name, str):
        raise ValueError(
            "Nama outlet harus berupa teks."
        )

    branch_name = branch_name.strip()

    if not branch_name:
        return None

    if len(branch_name) > 100:
        raise ValueError(
            "Nama outlet terlalu panjang."
        )

    matches = [
        outlet
        for outlet in VALID_OUTLETS
        if branch_name.lower() in outlet.lower()
    ]

    if len(matches) == 1:
        return matches[0]

    if len(matches) > 1:
        raise ValueError(
            "Nama outlet ambigu. Gunakan Karah atau Medokan."
        )

    raise ValueError(
        "Outlet tidak valid. Pilih Karah atau Medokan."
    )


def validate_date(value, parameter_name):
    """
    Memvalidasi parameter tanggal opsional.
    Mengembalikan objek date agar kompatibel dengan PostgreSQL.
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


# ============================================================
# 3. EXECUTE QUERY HELPER
# ============================================================

def execute_dataframe_query(query, params=None):
    """
    Menjalankan SQL query dan mengembalikan DataFrame.
    """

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
            "Gagal menjalankan query sales."
        )
        raise


# ============================================================
# 4. SALES TODAY
# ============================================================

def get_sales_today(branch_name=None):
    """
    Mengambil total omzet dan jumlah transaksi hari ini.

    Hasil:
    - outlet
    - total_omzet
    - jumlah_transaksi
    """

    branch_name = validate_branch_name(
        branch_name
    )

    query = text("""
        SELECT
            outlet,

            COALESCE(
                SUM(total_sales),
                0
            ) AS total_omzet,

            COUNT(*) AS jumlah_transaksi

        FROM mart.vw_chatbot_transactions

        WHERE
            order_time >= CURRENT_DATE

            AND order_time < CURRENT_DATE + INTERVAL '1 day'

            AND (
                :branch_name IS NULL
                OR outlet = :branch_name
            )

        GROUP BY outlet

        ORDER BY
            total_omzet DESC,
            outlet ASC;
    """)

    return execute_dataframe_query(
        query,
        params={
            "branch_name": branch_name
        }
    )


# ============================================================
# 5. SALES THIS MONTH
# ============================================================

def get_sales_month(branch_name=None):
    """
    Mengambil total omzet dan jumlah transaksi bulan berjalan.

    Hasil:
    - outlet
    - total_omzet
    - jumlah_transaksi
    """

    branch_name = validate_branch_name(
        branch_name
    )

    query = text("""
        SELECT
            outlet,

            COALESCE(
                SUM(total_sales),
                0
            ) AS total_omzet,

            COUNT(*) AS jumlah_transaksi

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

            AND (
                :branch_name IS NULL
                OR outlet = :branch_name
            )

        GROUP BY outlet

        ORDER BY
            total_omzet DESC,
            outlet ASC;
    """)

    return execute_dataframe_query(
        query,
        params={
            "branch_name": branch_name
        }
    )


# ============================================================
# 6. SALES BY BRANCH
# ============================================================

def get_branch_sales():
    """
    Membandingkan penjualan seluruh outlet.

    Hasil:
    - outlet
    - total_omzet
    - jumlah_transaksi
    - jumlah_hari
    """

    query = text("""
        SELECT
            outlet,

            COALESCE(
                SUM(total_sales),
                0
            ) AS total_omzet,

            COUNT(*) AS jumlah_transaksi,

            COUNT(
                DISTINCT DATE(order_time)
            ) AS jumlah_hari

        FROM mart.vw_chatbot_transactions

        WHERE order_time IS NOT NULL

        GROUP BY outlet

        ORDER BY
            total_omzet DESC,
            outlet ASC;
    """)

    return execute_dataframe_query(query)


# ============================================================
# 7. GET LATEST SALES DATE
# ============================================================

def get_latest_sales_date():
    """
    Mengambil tanggal transaksi terakhir dari database.

    Return:
    - datetime.date
    - None jika belum ada transaksi.
    """

    query = text("""
        SELECT
            DATE(MAX(order_time))

        FROM mart.vw_chatbot_transactions;
    """)

    try:

        with engine.connect() as conn:
            result = conn.execute(query).scalar()

        return result

    except Exception:
        logger.exception(
            "Gagal mengambil tanggal penjualan terakhir."
        )
        raise


# ============================================================
# 8. GET SALES ON LATEST DATE
# ============================================================

def get_sales_latest_date():
    """
    Mengambil total penjualan masing-masing outlet
    pada tanggal transaksi terakhir.

    Hasil:
    - tanggal
    - outlet
    - total_omzet
    - jumlah_transaksi
    """

    query = text("""
        WITH latest_date AS (

            SELECT
                DATE(MAX(order_time)) AS tanggal

            FROM mart.vw_chatbot_transactions
        )

        SELECT
            DATE(t.order_time) AS tanggal,

            t.outlet,

            COALESCE(
                SUM(t.total_sales),
                0
            ) AS total_omzet,

            COUNT(*) AS jumlah_transaksi

        FROM mart.vw_chatbot_transactions t

        CROSS JOIN latest_date ld

        WHERE
            DATE(t.order_time) = ld.tanggal

        GROUP BY
            DATE(t.order_time),
            t.outlet

        ORDER BY
            total_omzet DESC,
            t.outlet ASC;
    """)

    return execute_dataframe_query(query)


# ============================================================
# 9. GET DAILY SALES HISTORY FOR FORECASTING
# ============================================================

def get_daily_sales_history(
    start_date=None,
    end_date=None,
    branch_name=None
):
    """
    Mengambil riwayat omzet harian masing-masing outlet.

    Digunakan untuk forecasting BiLSTM.

    Parameter:
    - start_date: tanggal awal (opsional)
    - end_date: tanggal akhir (opsional)
    - branch_name: nama outlet (opsional)

    Hasil:
    - tanggal
    - outlet
    - total_sales
    - jumlah_transaksi

    Catatan:
    Data Karah dan Medokan tetap dipisahkan.
    """

    start_date, end_date = validate_date_range(
        start_date,
        end_date
    )

    branch_name = validate_branch_name(
        branch_name
    )

    query = text("""
        SELECT
            DATE(order_time) AS tanggal,

            outlet,

            COALESCE(
                SUM(total_sales),
                0
            ) AS total_sales,

            COUNT(*) AS jumlah_transaksi

        FROM mart.vw_chatbot_transactions

        WHERE
            order_time IS NOT NULL

            AND (
                CAST(:start_date AS DATE) IS NULL
                OR DATE(order_time) >= CAST(:start_date AS DATE)
            )

            AND (
                CAST(:end_date AS DATE) IS NULL
                OR DATE(order_time) <= CAST(:end_date AS DATE)
            )

            AND (
                :branch_name IS NULL
                OR outlet = :branch_name
            )

        GROUP BY
            DATE(order_time),
            outlet

        ORDER BY
            outlet ASC,
            tanggal ASC;
    """)

    df = execute_dataframe_query(
        query,
        params={
            "start_date": start_date,
            "end_date": end_date,
            "branch_name": branch_name
        }
    )

    if not df.empty:

        df["tanggal"] = pd.to_datetime(
            df["tanggal"]
        )

        df["total_sales"] = pd.to_numeric(
            df["total_sales"],
            errors="coerce"
        )

        df["jumlah_transaksi"] = pd.to_numeric(
            df["jumlah_transaksi"],
            errors="coerce"
        ).fillna(0).astype(int)

    return df


# ============================================================
# 10. TESTING
# ============================================================

if __name__ == "__main__":

    print("\n========================================")
    print("TEST SALES - PIZZA FUZTA")
    print("========================================")

    try:

        # ----------------------------------------------------
        # TEST 1: SALES TODAY
        # ----------------------------------------------------

        print("\n1. PENJUALAN HARI INI")

        df_today = get_sales_today()

        print(
            df_today.to_string(index=False)
            if not df_today.empty
            else "Belum ada transaksi hari ini."
        )

        # ----------------------------------------------------
        # TEST 2: SALES THIS MONTH
        # ----------------------------------------------------

        print("\n2. PENJUALAN BULAN INI")

        df_month = get_sales_month()

        print(
            df_month.to_string(index=False)
            if not df_month.empty
            else "Belum ada transaksi bulan ini."
        )

        # ----------------------------------------------------
        # TEST 3: SALES BY BRANCH
        # ----------------------------------------------------

        print("\n3. PERBANDINGAN PENJUALAN OUTLET")

        df_branch = get_branch_sales()

        print(
            df_branch.to_string(index=False)
            if not df_branch.empty
            else "Data penjualan outlet tidak ditemukan."
        )

        # ----------------------------------------------------
        # TEST 4: LATEST SALES DATE
        # ----------------------------------------------------

        print("\n4. TANGGAL PENJUALAN TERAKHIR")

        latest_date = get_latest_sales_date()

        print(latest_date)

        # ----------------------------------------------------
        # TEST 5: SALES ON LATEST DATE
        # ----------------------------------------------------

        print("\n5. PENJUALAN PADA TANGGAL TERAKHIR")

        df_latest = get_sales_latest_date()

        print(
            df_latest.to_string(index=False)
            if not df_latest.empty
            else "Data penjualan terakhir tidak ditemukan."
        )

        # ----------------------------------------------------
        # TEST 6: DAILY SALES HISTORY
        # ----------------------------------------------------

        print("\n6. RIWAYAT OMZET HARIAN")

        df_history = get_daily_sales_history()

        print("Shape:", df_history.shape)

        if not df_history.empty:

            print("\nJumlah data per outlet:")

            print(
                df_history.groupby("outlet").size()
            )

            print("\nRentang tanggal:")

            print(
                df_history.groupby("outlet")["tanggal"].agg(
                    ["min", "max"]
                )
            )

            print("\nContoh data:")

            print(
                df_history.head(10).to_string(index=False)
            )

        # ----------------------------------------------------
        # TEST 7: FILTER OUTLET
        # ----------------------------------------------------

        print("\n7. FILTER OUTLET KARAH")

        df_karah = get_daily_sales_history(
            branch_name="Karah"
        )

        print("Jumlah data Karah:", len(df_karah))

        if not df_karah.empty:
            print(df_karah.head().to_string(index=False))

        print("\n========================================")
        print("SELURUH TEST SALES SELESAI")
        print("========================================")

    except Exception as e:

        logger.exception(
            "Pengujian sales gagal."
        )

        print("\nTEST GAGAL")
        print("ERROR:", e)

        raise
