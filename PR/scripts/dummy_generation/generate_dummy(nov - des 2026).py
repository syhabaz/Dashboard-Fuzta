
import os
import ast
import numpy as np
import pandas as pd

from datetime import datetime, date, time, timedelta
from collections import defaultdict
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


# ==========================================================
# 1. KONFIGURASI
# ==========================================================

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

START_DATE = date(2026, 11, 1)
END_DATE = date(2026, 12, 12)

HIST_START = "2026-08-01"
HIST_END = "2026-11-01"

RANDOM_SEED = 42
rng = np.random.default_rng(RANDOM_SEED)

OUTPUT_FILE = "dummy_transaksi_20261101_20261212.csv"

TABLE = "mart.stg_transaksi_bersih"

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

OUTLETS = [
    {
        "name": "Pizza Fuzta Karah",
        "code": "01",
        "source": "Dummy (Karah)",
    },
    {
        "name": "Pizza Fuzta Medokan",
        "code": "03",
        "source": "Dummy (Medokan)",
    },
]

# ==========================================================
# 2. KONEKSI DATABASE
# ==========================================================

required_env = [
    "DB_HOST",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
]

for key in required_env:
    if not os.getenv(key):
        raise ValueError(f"Environment variable {key} belum diisi.")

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

engine = create_engine(
    url,
    pool_pre_ping=True,
)


# ==========================================================
# 3. AMBIL DATA HISTORIS
# ==========================================================

query = text("""
    SELECT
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
    FROM mart.stg_transaksi_bersih
    WHERE waktu_order >= :start_date
      AND waktu_order < :end_date
      AND (
    (outlet = 'Pizza Fuzta Karah'
     AND sumber_data = 'Karah')
    OR
    (outlet = 'Pizza Fuzta Medokan'
     AND sumber_data IN ('Dummy (Medokan)', 'Dummy'))
)

    ORDER BY waktu_order
""")

print("Mengambil data historis dari database...")

with engine.connect() as conn:
    historical = pd.read_sql(
        query,
        conn,
        params={
            "start_date": HIST_START,
            "end_date": HIST_END,
        },
    )

if historical.empty:
    raise ValueError("Data historis tidak ditemukan.")

historical["waktu_order"] = pd.to_datetime(
    historical["waktu_order"]
)

historical["waktu_bayar"] = pd.to_datetime(
    historical["waktu_bayar"],
    errors="coerce",
)

historical["tanggal"] = (
    historical["waktu_order"].dt.date
)

print(f"Data historis ditemukan: {len(historical)} transaksi")


# ==========================================================
# 4. FUNGSI PEMERIKSAAN FORMAT TRANSAKSI
# ==========================================================

def get_prefix(transaction_number):
    parts = str(transaction_number).split("/")

    if len(parts) != 4:
        raise ValueError(
            f"Format nomor transaksi tidak sesuai: "
            f"{transaction_number}"
        )

    prefix, outlet_code, transaction_date, sequence = parts

    if prefix not in ("CO", "CS"):
        raise ValueError(
            f"Prefix tidak dikenal: {transaction_number}"
        )

    return prefix


def validate_product_quantity(row):
    products = [
        x.strip()
        for x in str(row["produk"]).split(",")
        if x.strip()
    ]

    quantities = ast.literal_eval(
        str(row["kombinasi"])
    )

    if not isinstance(quantities, (tuple, list)):
        raise ValueError(
            f"Kombinasi bukan tuple/list: {row['no_transaksi']}"
        )

    if len(products) != len(quantities):
        raise ValueError(
            f"Produk dan kuantitas tidak cocok: "
            f"{row['no_transaksi']}"
        )

    if any(int(q) <= 0 for q in quantities):
        raise ValueError(
            f"Kuantitas tidak valid: {row['no_transaksi']}"
        )


print("Memeriksa format data historis...")

for _, row in historical.iterrows():
    get_prefix(row["no_transaksi"])
    validate_product_quantity(row)

print("Format produk, kuantitas, dan prefix historis valid.")


# ==========================================================
# 5. SIAPKAN POLA JUMLAH TRANSAKSI HARIAN
# ==========================================================

historical_profiles = {}

for outlet in OUTLETS:

    outlet_data = historical[
        historical["outlet"] == outlet["name"]
    ].copy()

    if outlet_data.empty:
        raise ValueError(
            f"Data historis tidak ditemukan untuk {outlet['name']}"
        )

    profile = (
        outlet_data
        .groupby(["tanggal", "jenis_order"])
        .size()
        .reset_index(name="jumlah")
    )

    historical_profiles[outlet["name"]] = {
        "data": outlet_data,
        "profile": profile,
    }


# ==========================================================
# 6. SIAPKAN REFERENSI JAM KARAH
# ==========================================================

karah_data = historical[
    historical["outlet"] == "Pizza Fuzta Karah"
].copy()

time_reference = {}

for jenis_order, group in karah_data.groupby("jenis_order"):

    hours = (
        group["waktu_order"]
        .dt.time
        .tolist()
    )

    time_reference[jenis_order] = hours

if not time_reference:
    raise ValueError("Referensi jam Karah tidak ditemukan.")


# ==========================================================
# 7. GENERATE TRANSAKSI
# ==========================================================

generated_rows = []

sequence_counter = defaultdict(int)

target_dates = pd.date_range(
    START_DATE,
    END_DATE,
    freq="D",
).date

print("\nMulai membuat data dummy...")

for outlet in OUTLETS:

    outlet_name = outlet["name"]
    outlet_code = outlet["code"]
    source_name = outlet["source"]

    outlet_data = historical_profiles[
        outlet_name
    ]["data"]

    profile = historical_profiles[
        outlet_name
    ]["profile"]

    available_dates = profile["tanggal"].unique()

    for target_date in target_dates:

        weekday = target_date.weekday()

        # Cari tanggal historis dengan hari yang sama
        same_weekday = [
            d for d in available_dates
            if pd.Timestamp(d).weekday() == weekday
        ]

        if len(same_weekday) == 0:
            same_weekday = list(available_dates)

        reference_date = rng.choice(same_weekday)

        daily_profile = profile[
            profile["tanggal"] == reference_date
        ]

        # Generate jumlah transaksi berdasarkan
        # profil historis tanggal yang terpilih
        for _, profile_row in daily_profile.iterrows():

            jenis_order = profile_row["jenis_order"]
            transaction_count = int(
                profile_row["jumlah"]
            )

            template_pool = outlet_data[
                outlet_data["jenis_order"] == jenis_order
            ]

            if template_pool.empty:
                continue

            for _ in range(transaction_count):

                # Ambil satu transaksi historis sebagai template
                selected_index = rng.integers(
                    0,
                    len(template_pool),
                )

                template = template_pool.iloc[
                    selected_index
                ]

                # Pertahankan prefix CO/CS dari pola historis
                prefix = get_prefix(
                    template["no_transaksi"]
                )

                # Nomor urut baru per tanggal, outlet, prefix
                sequence_key = (
                    target_date,
                    outlet_code,
                    prefix,
                )

                sequence_counter[sequence_key] += 1

                sequence = sequence_counter[
                    sequence_key
                ]

                new_number = (
                    f"{prefix}/{outlet_code}/"
                    f"{target_date.strftime('%y%m%d')}/"
                    f"{sequence:04d}"
                )

                # Tentukan waktu order
                if outlet_name == "Pizza Fuzta Karah":

                    generated_time = (
                        template["waktu_order"].time()
                    )

                else:
                    # Jam Medokan adalah sintetis,
                    # menggunakan distribusi jam Karah
                    available_hours = time_reference.get(
                        jenis_order,
                        karah_data["waktu_order"].dt.time.tolist(),
                    )

                    generated_time = available_hours[
                        rng.integers(
                            0,
                            len(available_hours),
                        )
                    ]

                new_order_time = datetime.combine(
                    target_date,
                    generated_time,
                )

                # Pertahankan selisih waktu pembayaran
                # terhadap waktu order dari template
                if pd.isna(template["waktu_bayar"]):
                    new_payment_time = pd.NaT
                else:
                    payment_delta = (
                        template["waktu_bayar"]
                        - template["waktu_order"]
                    )

                    new_payment_time = (
                        new_order_time + payment_delta
                    )

                new_row = {
                    "no_transaksi": new_number,
                    "waktu_order": new_order_time,
                    "waktu_bayar": new_payment_time,
                    "outlet": outlet_name,
                    "produk": template["produk"],
                    "jenis_order": template["jenis_order"],
                    "order_type": template["order_type"],
                    "kombinasi": template["kombinasi"],
                    "sisa_tagihan_rp": template["sisa_tagihan_rp"],
                    "total_penjualan_rp": template["total_penjualan_rp"],
                    "metode_pembayaran": template["metode_pembayaran"],
                    "bayar": template["bayar"],
                    "persen_sisa": template["persen_sisa"],
                    "sumber_data": source_name,
                }

                generated_rows.append(new_row)


# ==========================================================
# 8. BENTUK DATAFRAME
# ==========================================================

dummy = pd.DataFrame(
    generated_rows,
    columns=COLUMNS,
)

if dummy.empty:
    raise ValueError("Generator tidak menghasilkan transaksi.")

dummy["waktu_order"] = pd.to_datetime(
    dummy["waktu_order"]
)

dummy["waktu_bayar"] = pd.to_datetime(
    dummy["waktu_bayar"],
    errors="coerce",
)


# ==========================================================
# 9. VALIDASI HASIL GENERATOR
# ==========================================================

print("\nMenjalankan validasi hasil generator...")

assert dummy["no_transaksi"].is_unique, (
    "Ada nomor transaksi duplikat."
)

assert not dummy["no_transaksi"].isna().any()

assert dummy["waktu_order"].min().date() == START_DATE

assert dummy["waktu_order"].max().date() == END_DATE

assert set(dummy["outlet"].unique()) == {
    "Pizza Fuzta Karah",
    "Pizza Fuzta Medokan",
}

assert not dummy["total_penjualan_rp"].isna().any()

# Pastikan ID mengikuti kode outlet
for _, row in dummy.iterrows():

    parts = row["no_transaksi"].split("/")

    expected_code = (
        "01"
        if row["outlet"] == "Pizza Fuzta Karah"
        else "03"
    )

    assert parts[1] == expected_code

    assert parts[2] == row["waktu_order"].strftime("%y%m%d")

    validate_product_quantity(row)


# Cek potensi bentrok dengan nomor transaksi lama
with engine.connect() as conn:

    existing = pd.read_sql(
        text("""
            SELECT no_transaksi
            FROM mart.stg_transaksi_bersih
            WHERE waktu_order >= :start_date
              AND waktu_order < :end_date
        """),
        conn,
        params={
            "start_date": START_DATE,
            "end_date": END_DATE + timedelta(days=1),
        },
    )

existing_numbers = set(existing["no_transaksi"])

collision = set(dummy["no_transaksi"]) & existing_numbers

if collision:
    raise ValueError(
        f"Ditemukan {len(collision)} nomor transaksi "
        "yang sudah ada di database."
    )


# ==========================================================
# 10. SIMPAN CSV
# ==========================================================

dummy = dummy[COLUMNS]

dummy.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8-sig",
)

print("\n==========================================")
print("GENERATOR DATA DUMMY BERHASIL")
print("==========================================")

print(f"Periode       : {START_DATE} - {END_DATE}")
print(f"Total transaksi: {len(dummy):,}")
print(f"File          : {OUTPUT_FILE}")

print("\nDistribusi outlet:")
print(
    dummy.groupby("outlet")
    .size()
    .to_string()
)

print("\nDistribusi jenis order:")
print(
    dummy.groupby(["outlet", "jenis_order"])
    .size()
    .to_string()
)

print("\nDistribusi prefix:")
print(
    dummy["no_transaksi"]
    .str.split("/")
    .str[0]
    .value_counts()
    .to_string()
)

print("\nTotal penjualan sintetis:")
print(
    dummy.groupby("outlet")["total_penjualan_rp"]
    .sum()
    .to_string()
)

print("\nValidasi selesai. CSV berhasil dibuat.")
print("Database belum diubah.")

print("\nPemeriksaan sumber data:")
print(dummy.groupby(
    ["outlet", "sumber_data"]
).size())

print("\nPemeriksaan periode:")
print(dummy["waktu_order"].min())
print(dummy["waktu_order"].max())

print("\nPemeriksaan nomor transaksi:")
print("Unik:", dummy["no_transaksi"].is_unique)
print("Total:", len(dummy))