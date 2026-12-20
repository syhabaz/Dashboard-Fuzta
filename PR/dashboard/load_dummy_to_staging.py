
import os
import pandas as pd

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# =====================================================
# 1. KONFIGURASI
# =====================================================

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

CSV_FILE = "dummy_transaksi_20261101_20261212.csv"

EXPECTED_TOTAL = 981

EXPECTED_OUTLETS = {
    "Pizza Fuzta Karah": "Dummy (Karah)",
    "Pizza Fuzta Medokan": "Dummy (Medokan)",
}

COLUMNS = [
    "no_transaksi",
    "waktu_order",
    "waktu_bayar",
    "outlet",
    "produk",
    "jenis_order",
    "order_type",
    "kombinasi",
    "sisa_tagihan_rp",
    "total_penjualan_rp",
    "metode_pembayaran",
    "bayar",
    "persen_sisa",
    "sumber_data",
]

# =====================================================
# 2. KONEKSI DATABASE
# =====================================================

url = URL.create(
    drivername="postgresql+psycopg2",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
    query={
        "sslmode": os.getenv("DB_SSLMODE", "require")
    },
)

engine = create_engine(url, pool_pre_ping=True)

# =====================================================
# 3. BACA DAN VALIDASI CSV
# =====================================================

print("Membaca CSV...")

if not os.path.exists(CSV_FILE):
    raise FileNotFoundError(f"File tidak ditemukan: {CSV_FILE}")

df = pd.read_csv(CSV_FILE)

if list(df.columns) != COLUMNS:
    raise ValueError("Struktur kolom CSV tidak sesuai.")

if len(df) != EXPECTED_TOTAL:
    raise ValueError(
        f"Jumlah baris tidak sesuai: {len(df)}"
    )

if df["no_transaksi"].duplicated().any():
    raise ValueError("Ada nomor transaksi duplikat dalam CSV.")

if df[COLUMNS].isna().any().any():
    raise ValueError("Ada nilai kosong pada kolom wajib.")

df["waktu_order"] = pd.to_datetime(df["waktu_order"])
df["waktu_bayar"] = pd.to_datetime(
    df["waktu_bayar"], errors="coerce"
)

if df["waktu_order"].min().date().isoformat() != "2026-11-01":
    raise ValueError("Tanggal awal CSV tidak sesuai.")

if df["waktu_order"].max().date().isoformat() != "2026-12-12":
    raise ValueError("Tanggal akhir CSV tidak sesuai.")

for outlet, source in EXPECTED_OUTLETS.items():
    subset = df[df["outlet"] == outlet]

    if subset.empty:
        raise ValueError(f"Data outlet tidak ditemukan: {outlet}")

    if not (subset["sumber_data"] == source).all():
        raise ValueError(f"Label sumber data salah untuk {outlet}")

print("Validasi CSV berhasil.")

# =====================================================
# 4. SIAPKAN RECORD UNTUK INSERT
# =====================================================

def clean_value(value):
    if pd.isna(value):
        return None

    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    if hasattr(value, "item"):
        return value.item()

    return value


records = [
    {
        column: clean_value(row[column])
        for column in COLUMNS
    }
    for _, row in df.iterrows()
]

insert_sql = text("""
    INSERT INTO mart.stg_transaksi_bersih (
        no_transaksi,
        waktu_order,
        waktu_bayar,
        outlet,
        produk,
        jenis_order,
        order_type,
        kombinasi,
        sisa_tagihan_rp,
        total_penjualan_rp,
        metode_pembayaran,
        bayar,
        persen_sisa,
        sumber_data
    )
    VALUES (
        :no_transaksi,
        :waktu_order,
        :waktu_bayar,
        :outlet,
        :produk,
        :jenis_order,
        :order_type,
        :kombinasi,
        :sisa_tagihan_rp,
        :total_penjualan_rp,
        :metode_pembayaran,
        :bayar,
        :persen_sisa,
        :sumber_data
    )
""")

# =====================================================
# 5. INSERT DENGAN TRANSAKSI ATOMIK
# =====================================================

print("\nMemeriksa database sebelum INSERT...")

with engine.begin() as conn:

    # Pastikan tidak ada nomor transaksi yang sudah ada
    existing = conn.execute(
        text("""
            SELECT no_transaksi
            FROM mart.stg_transaksi_bersih
            WHERE no_transaksi = ANY(:ids)
        """),
        {
            "ids": df["no_transaksi"].tolist()
        },
    ).fetchall()

    if existing:
        raise ValueError(
            f"INSERT dibatalkan. Ada {len(existing)} "
            "nomor transaksi yang sudah terdapat di staging."
        )

    # Pastikan tidak ada sumber dummy pada periode target
    existing_dummy = conn.execute(
        text("""
            SELECT COUNT(*)
            FROM mart.stg_transaksi_bersih
            WHERE waktu_order >= TIMESTAMP '2026-11-01'
              AND waktu_order < TIMESTAMP '2026-12-13'
              AND sumber_data IN (
                  'Dummy (Karah)',
                  'Dummy (Medokan)'
              )
        """)
    ).scalar_one()

    if existing_dummy > 0:
        raise ValueError(
            f"INSERT dibatalkan. Sudah ada {existing_dummy} "
            "transaksi dummy pada periode target."
        )

    print("Pemeriksaan database berhasil.")
    print("Memasukkan 981 transaksi...")

    conn.execute(insert_sql, records)

    # Verifikasi jumlah data dalam transaksi yang sama
    inserted = conn.execute(
        text("""
            SELECT COUNT(*)
            FROM mart.stg_transaksi_bersih
            WHERE waktu_order >= TIMESTAMP '2026-11-01'
              AND waktu_order < TIMESTAMP '2026-12-13'
              AND sumber_data IN (
                  'Dummy (Karah)',
                  'Dummy (Medokan)'
              )
        """)
    ).scalar_one()

    if inserted != EXPECTED_TOTAL:
        raise RuntimeError(
            f"Jumlah hasil INSERT tidak sesuai: {inserted}"
        )

print("\n====================================")
print("INSERT BERHASIL")
print("====================================")
print(f"Jumlah transaksi: {EXPECTED_TOTAL}")
print("Periode: 1 November - 12 Desember 2026")
print("Data masuk ke mart.stg_transaksi_bersih")
print("Transaksi database sudah di-commit.")