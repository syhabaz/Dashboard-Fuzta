
# ============================================================
# INVENTORY PIZZA FUZTA
# STOCK STATUS + STOCK SUMMARY
# ============================================================

import pandas as pd

from sqlalchemy import text

from src.database import engine


# ============================================================
# 1. KONFIGURASI OUTLET
# ============================================================

VALID_OUTLETS = [
    "Pizza Fuzta Karah",
    "Pizza Fuzta Medokan"
]


# ============================================================
# 2. VALIDASI PARAMETER
# ============================================================

def validate_filter(value, parameter_name):

    if value is None:
        return None

    if not isinstance(value, str):
        raise TypeError(
            f"{parameter_name} harus berupa teks."
        )

    value = value.strip()

    if not value:
        return None

    if len(value) > 100:
        raise ValueError(
            f"{parameter_name} maksimal 100 karakter."
        )

    return value


def validate_branch_name(branch_name):

    branch_name = validate_filter(
        branch_name,
        "Nama outlet"
    )

    if branch_name is None:
        return None

    matched_outlets = [
        outlet
        for outlet in VALID_OUTLETS
        if branch_name.lower() in outlet.lower()
    ]

    if not matched_outlets:
        raise ValueError(
            f"Outlet tidak valid: {branch_name}. "
            f"Outlet tersedia: {VALID_OUTLETS}"
        )

    # Gunakan nama outlet lengkap agar filter konsisten.
    if len(matched_outlets) == 1:
        return matched_outlets[0]

    return branch_name


# ============================================================
# 3. GET STOCK STATUS
# ============================================================

def get_stock_status(
    branch_name=None,
    ingredient_name=None
):
    """
    Mengambil status stok bahan baku.

    Parameters
    ----------
    branch_name : str, optional
        Nama outlet yang ingin diperiksa.

    ingredient_name : str, optional
        Nama bahan baku yang ingin dicari.

    Returns
    -------
    pandas.DataFrame
        Data status stok bahan baku.
    """

    # --------------------------------------------------------
    # VALIDASI PARAMETER
    # --------------------------------------------------------

    branch_name = validate_branch_name(
        branch_name
    )

    ingredient_name = validate_filter(
        ingredient_name,
        "Nama bahan baku"
    )

    # --------------------------------------------------------
    # SQL QUERY
    # --------------------------------------------------------

    query = text("""
        SELECT
            b.name AS outlet,

            i.name AS bahan_baku,

            sb.quantity AS jumlah_stok,

            u.code AS kode_satuan,

            u.name AS satuan,

            i.low_stock_threshold AS batas_minimum,

            CASE
                WHEN sb.quantity <= 0
                    THEN 'Habis'

                WHEN sb.quantity <= i.low_stock_threshold
                    THEN 'Menipis'

                ELSE 'Aman'
            END AS kondisi_stok

        FROM stock_balances sb

        INNER JOIN branches b
            ON sb.branch_id = b.id

        INNER JOIN ingredients i
            ON sb.ingredient_id = i.id

        INNER JOIN units u
            ON i.base_unit_id = u.id

        WHERE
            (
                :branch_name IS NULL
                OR b.name = :branch_name
            )

            AND

            (
                :ingredient_name IS NULL
                OR i.name ILIKE :ingredient_name
            )

        ORDER BY
            b.name,
            i.name;
    """)

    # --------------------------------------------------------
    # SQL PARAMETERS
    # --------------------------------------------------------

    params = {
        "branch_name": branch_name,

        "ingredient_name": (
            f"%{ingredient_name}%"
            if ingredient_name is not None
            else None
        )
    }

    # --------------------------------------------------------
    # EXECUTE QUERY
    # --------------------------------------------------------

    try:

        with engine.connect() as conn:

            df = pd.read_sql(
                query,
                conn,
                params=params
            )

        # ----------------------------------------------------
        # VALIDASI HASIL QUERY
        # ----------------------------------------------------

        expected_columns = [
            "outlet",
            "bahan_baku",
            "jumlah_stok",
            "kode_satuan",
            "satuan",
            "batas_minimum",
            "kondisi_stok"
        ]

        if not df.empty:

            missing_columns = [
                column
                for column in expected_columns
                if column not in df.columns
            ]

            if missing_columns:
                raise ValueError(
                    "Kolom hasil query tidak lengkap: "
                    f"{missing_columns}"
                )

            if not df["kondisi_stok"].isin([
                "Aman",
                "Menipis",
                "Habis"
            ]).all():

                raise ValueError(
                    "Ditemukan kondisi stok yang tidak dikenal."
                )

        return df

    except Exception as e:

        raise RuntimeError(
            f"Gagal mengambil data stok: {e}"
        ) from e


# ============================================================
# 4. GET STOCK SUMMARY
# ============================================================

def get_stock_summary(branch_name=None):
    """
    Menghitung ringkasan kondisi stok bahan baku.

    Parameters
    ----------
    branch_name : str, optional
        Nama outlet yang ingin diperiksa.

    Returns
    -------
    dict
        Ringkasan jumlah bahan baku berdasarkan kondisi stok.
    """

    # --------------------------------------------------------
    # AMBIL DATA STOK
    # --------------------------------------------------------

    df = get_stock_status(
        branch_name=branch_name
    )

    # --------------------------------------------------------
    # JIKA DATA KOSONG
    # --------------------------------------------------------

    if df.empty:

        return {
            "total_bahan": 0,
            "aman": 0,
            "menipis": 0,
            "habis": 0
        }

    # --------------------------------------------------------
    # HITUNG RINGKASAN
    # --------------------------------------------------------

    summary = {
        "total_bahan": int(len(df)),

        "aman": int(
            (df["kondisi_stok"] == "Aman").sum()
        ),

        "menipis": int(
            (df["kondisi_stok"] == "Menipis").sum()
        ),

        "habis": int(
            (df["kondisi_stok"] == "Habis").sum()
        )
    }

    return summary


# ============================================================
# 5. TESTING MODULE
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("TEST INVENTORY PIZZA FUZTA")
    print("=" * 60)

    try:

        # ----------------------------------------------------
        # TEST 1: SELURUH OUTLET
        # ----------------------------------------------------

        print("\n1. STATUS SELURUH STOK")

        df_stock = get_stock_status()

        print(df_stock.to_string(index=False))

        # ----------------------------------------------------
        # TEST 2: RINGKASAN STOK
        # ----------------------------------------------------

        print("\n2. RINGKASAN SELURUH OUTLET")

        summary = get_stock_summary()

        print(summary)

        # ----------------------------------------------------
        # TEST 3: STOK OUTLET KARAH
        # ----------------------------------------------------

        print("\n3. STOK OUTLET KARAH")

        df_karah = get_stock_status(
            branch_name="Karah"
        )

        print(df_karah.to_string(index=False))

        # ----------------------------------------------------
        # TEST 4: STOK OUTLET MEDOKAN
        # ----------------------------------------------------

        print("\n4. STOK OUTLET MEDOKAN")

        df_medokan = get_stock_status(
            branch_name="Medokan"
        )

        print(df_medokan.to_string(index=False))

    except Exception as e:

        print("\nTEST INVENTORY GAGAL")
        print("Error:", e)
