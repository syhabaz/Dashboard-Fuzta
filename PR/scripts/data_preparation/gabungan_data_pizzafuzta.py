
# ============================================================
# VALIDASI DATA PIZZA FUZTA
# PostgreSQL
# ============================================================

import pandas as pd
from sqlalchemy import text
from config.database import engine


# ============================================================
# 1. LOAD DATA DARI POSTGRESQL
# ============================================================

print("=" * 65)
print("1. LOAD DATA POSTGRESQL")
print("=" * 65)

query = """
    SELECT
        no_transaksi,
        waktu_order,
        waktu_bayar,
        outlet,
        produk,
        jenis_order,
        sisa_tagihan_rp,
        total_penjualan_rp,
        metode_pembayaran,
        bayar,
        order_type,
        kombinasi,
        persen_sisa,
        sumber_data
    FROM mart.stg_transaksi_bersih
    ORDER BY waktu_order
"""

with engine.connect() as conn:
    df = pd.read_sql(text(query), conn)

print("Jumlah transaksi :", len(df))
print("Jumlah kolom     :", len(df.columns))

print("\nSampel data:")
print(df.head(5).to_string(index=False))


# ============================================================
# 2. INSPEKSI DATA
# ============================================================

print("\n" + "=" * 65)
print("2. INSPEKSI DATA")
print("=" * 65)

info = pd.DataFrame({
    "Tipe Data": df.dtypes.astype(str),
    "Nilai Kosong": df.isna().sum(),
    "Jumlah Unik": df.nunique()
})

print(info.to_string())


# ============================================================
# 3. VALIDASI KUALITAS DATA
# ============================================================

print("\n" + "=" * 65)
print("3. VALIDASI KUALITAS DATA")
print("=" * 65)

# 3.1 Nilai kosong
print("\nJumlah nilai kosong:")
print(df.isna().sum().to_string())

# 3.2 Duplikasi transaksi
print(
    "\nNo Transaksi duplikat:",
    df["no_transaksi"].duplicated().sum()
)

# 3.3 Validasi waktu
print(
    "Waktu bayar sebelum order:",
    (df["waktu_bayar"] < df["waktu_order"]).sum()
)

# 3.4 Validasi penjualan
print(
    "Total penjualan <= 0:",
    (df["total_penjualan_rp"] <= 0).sum()
)

# 3.5 Validasi outlet
print("\nJumlah transaksi per outlet:")
print(df["outlet"].value_counts().to_string())

# 3.6 Validasi sumber data
print("\nJumlah transaksi per sumber data:")
print(df["sumber_data"].value_counts().to_string())


# ============================================================
# 4. RINGKASAN TRANSAKSI
# ============================================================

print("\n" + "=" * 65)
print("4. RINGKASAN TRANSAKSI")
print("=" * 65)

ringkasan = (
    df.groupby(["outlet", "sumber_data"])
    .agg(
        transaksi=("no_transaksi", "count"),
        omzet=("total_penjualan_rp", "sum"),
        rata_rata_transaksi=("total_penjualan_rp", "mean")
    )
    .reset_index()
)

print(ringkasan.to_string(index=False))


# ============================================================
# 5. REKAP BULANAN
# ============================================================

print("\n" + "=" * 65)
print("5. REKAP BULANAN")
print("=" * 65)

df["bulan"] = df["waktu_order"].dt.to_period("M")

rekap_bulanan = (
    df.pivot_table(
        index="bulan",
        columns="outlet",
        values="total_penjualan_rp",
        aggfunc="sum"
    )
)

print(rekap_bulanan.tail(12).to_string())


# ============================================================
# 6. RINGKASAN AKHIR
# ============================================================

print("\n" + "=" * 65)
print("6. RINGKASAN AKHIR")
print("=" * 65)

print("Total transaksi :", len(df))
print("Transaksi unik  :", df["no_transaksi"].nunique())
print("Total omzet     : Rp{:,.0f}".format(
    df["total_penjualan_rp"].sum()
))

print("Tanggal awal    :", df["waktu_order"].min())
print("Tanggal akhir   :", df["waktu_order"].max())

print("\nVALIDASI DATA SELESAI")