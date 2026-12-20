"""Rebuild Pizza Fuzta fact tables from mart.stg_transaksi_bersih.

Default mode is DRY-RUN (no database changes).
Apply only after a verified database backup:
    python dashboard/etl_fact_sales_from_staging.py --apply --confirm-rebuild

Place this file in the project's dashboard/ directory.
"""

from __future__ import annotations

import argparse
import ast
import calendar
import sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd
from sqlalchemy import text

# File location: <project-root>/dashboard/etl_fact_sales_from_staging.py
BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from config.database import engine  # noqa: E402

PRICE_CSV = BASE_DIR / "data" / "reference" / "data_harga_produk.csv"
COMBO_CSV = BASE_DIR / "data" / "reference" / "data_combo_karah.csv"
CENT = Decimal("0.01")
FOUR_DECIMALS = Decimal("0.0001")


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def to_money(value) -> Decimal:
    if value is None or pd.isna(value):
        return Decimal("0.00")
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def normalize(value) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def parse_quantities(value) -> list[int]:
    parsed = ast.literal_eval(str(value))
    if isinstance(parsed, int):
        result = [parsed]
    elif isinstance(parsed, (tuple, list)):
        result = [int(x) for x in parsed]
    else:
        raise ValueError(f"Format kombinasi tidak valid: {value!r}")
    if not result or any(x <= 0 for x in result):
        raise ValueError(f"Kuantitas tidak valid: {value!r}")
    return result


def allocate_revenue(total: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """Alokasi proporsional; jumlah hasil dijaga sama dengan total."""
    total = to_money(total)
    weights = [Decimal(str(x)) for x in weights]
    if not weights or any(x <= 0 for x in weights):
        raise ValueError("Bobot harga harus positif dan tidak boleh kosong.")

    weight_sum = sum(weights)
    raw = [total * weight / weight_sum for weight in weights]
    result = [x.quantize(CENT, rounding=ROUND_HALF_UP) for x in raw]
    difference = total - sum(result)

    if difference:
        remainders = [raw[i] - result[i] for i in range(len(raw))]
        order = sorted(
            range(len(remainders)),
            key=lambda i: remainders[i],
            reverse=(difference > 0),
        )
        step = CENT if difference > 0 else -CENT
        cents = int(abs(difference) / CENT)
        for i in range(cents):
            result[order[i % len(order)]] += step
    return result


def get_channel(order) -> str:
    value = normalize(order)
    if "gofood" in value:
        return "GOFOOD"
    if "grab" in value:
        return "GRAB"
    if "shopee" in value:
        return "SHOPEE"
    return "STORE"


def load_price_masters():
    if not PRICE_CSV.exists():
        raise FileNotFoundError(f"Master harga tidak ditemukan: {PRICE_CSV}")
    if not COMBO_CSV.exists():
        raise FileNotFoundError(f"Master harga combo tidak ditemukan: {COMBO_CSV}")

    df_price = pd.read_csv(PRICE_CSV)
    df_combo = pd.read_csv(COMBO_CSV)

    required_price = {
        "produk_asli", "harga_toko", "harga_gofood", "harga_grab", "harga_shopeefood"
    }
    required_combo = {"nama kombo", "GoFood Karah", "GrabFood Karah", "ShopeeFood"}
    if not required_price.issubset(df_price.columns):
        raise ValueError(f"Kolom master harga kurang: {required_price - set(df_price.columns)}")
    if not required_combo.issubset(df_combo.columns):
        raise ValueError(f"Kolom master combo kurang: {required_combo - set(df_combo.columns)}")

    price_master = {}
    for row in df_price.itertuples(index=False):
        name = normalize(getattr(row, "produk_asli"))
        if name:
            price_master[name] = {
                "STORE": to_money(getattr(row, "harga_toko")),
                "GOFOOD": to_money(getattr(row, "harga_gofood")),
                "GRAB": to_money(getattr(row, "harga_grab")),
                "SHOPEE": to_money(getattr(row, "harga_shopeefood")),
            }

    combo_price_master = {}
    for _, row in df_combo.iterrows():
        name = normalize(row["nama kombo"])
        if name:
            combo_price_master[name] = {
                "GOFOOD": to_money(row["GoFood Karah"]),
                "GRAB": to_money(row["GrabFood Karah"]),
                "SHOPEE": to_money(row["ShopeeFood"]),
            }
    return price_master, combo_price_master


def ensure_dimensions(conn):
    """Insert only missing dimension members; existing keys are preserved."""
    conn.execute(text("""
        INSERT INTO mart.dim_outlet (outlet_name)
        SELECT DISTINCT outlet
        FROM mart.stg_transaksi_bersih
        WHERE outlet IS NOT NULL AND BTRIM(outlet) <> ''
        ON CONFLICT (outlet_name) DO NOTHING
    """))
    conn.execute(text("""
        INSERT INTO mart.dim_order (order_type)
        SELECT DISTINCT jenis_order
        FROM mart.stg_transaksi_bersih
        WHERE jenis_order IS NOT NULL AND BTRIM(jenis_order) <> ''
        ON CONFLICT (order_type) DO NOTHING
    """))
    conn.execute(text("""
        INSERT INTO mart.dim_payment (payment_method)
        SELECT DISTINCT metode_pembayaran
        FROM mart.stg_transaksi_bersih
        WHERE metode_pembayaran IS NOT NULL AND BTRIM(metode_pembayaran) <> ''
        ON CONFLICT (payment_method) DO NOTHING
    """))
    conn.execute(text("""
        INSERT INTO mart.dim_date (
            date_key, full_date, day_number, day_name, month_number,
            month_name, quarter_number, year_number, week_number
        )
        SELECT
            TO_CHAR(d, 'YYYYMMDD')::INTEGER,
            d::DATE,
            EXTRACT(DAY FROM d)::INTEGER,
            TRIM(TO_CHAR(d, 'Day')),
            EXTRACT(MONTH FROM d)::INTEGER,
            TRIM(TO_CHAR(d, 'Month')),
            EXTRACT(QUARTER FROM d)::INTEGER,
            EXTRACT(YEAR FROM d)::INTEGER,
            EXTRACT(WEEK FROM d)::INTEGER
        FROM generate_series(
            (SELECT MIN(waktu_order)::DATE FROM mart.stg_transaksi_bersih),
            (SELECT MAX(waktu_order)::DATE FROM mart.stg_transaksi_bersih),
            INTERVAL '1 day'
        ) AS d
        ON CONFLICT (date_key) DO NOTHING
    """))


def read_dimensions(conn):
    products = pd.read_sql(text("""
        SELECT product_key, product_name, product_type
        FROM mart.dim_product
    """), conn)
    bridge = pd.read_sql(text("""
        SELECT b.combo_key, b.component_product_key, b.component_quantity,
               c.product_name AS combo_name, p.product_name AS component_name
        FROM mart.bridge_combo_product b
        JOIN mart.dim_product c ON b.combo_key = c.product_key
        JOIN mart.dim_product p ON b.component_product_key = p.product_key
    """), conn)
    outlets = pd.read_sql(text("SELECT outlet_key, outlet_name FROM mart.dim_outlet"), conn)
    orders = pd.read_sql(text("SELECT order_key, order_type FROM mart.dim_order"), conn)
    payments = pd.read_sql(text("SELECT payment_key, payment_method FROM mart.dim_payment"), conn)
    dates = pd.read_sql(text("SELECT date_key, full_date FROM mart.dim_date"), conn)

    product_map = {
        normalize(r.product_name): {
            "product_key": int(r.product_key),
            "product_type": r.product_type,
            "product_name": r.product_name,
        }
        for r in products.itertuples(index=False)
    }
    combo_components = defaultdict(list)
    for r in bridge.itertuples(index=False):
        combo_components[int(r.combo_key)].append({
            "product_key": int(r.component_product_key),
            "product_name": r.component_name,
            "quantity": int(r.component_quantity),
        })

    return {
        "product_map": product_map,
        "combo_components": dict(combo_components),
        "outlet_map": {str(r.outlet_name): int(r.outlet_key) for r in outlets.itertuples(index=False)},
        "order_map": {str(r.order_type): int(r.order_key) for r in orders.itertuples(index=False)},
        "payment_map": {str(r.payment_method): int(r.payment_key) for r in payments.itertuples(index=False)},
        "date_map": {pd.Timestamp(r.full_date).date(): int(r.date_key) for r in dates.itertuples(index=False)},
    }


def get_reference_price(name, product_type, channel, price_master, combo_price_master):
    key = normalize(name)
    if product_type == "COMBO":
        if channel == "STORE":
            raise ValueError(f"Harga combo offline belum tersedia: {name}")
        if key not in combo_price_master:
            raise ValueError(f"Harga combo tidak ditemukan: {name}")
        return combo_price_master[key][channel]
    if key not in price_master:
        raise ValueError(f"Harga produk tidak ditemukan: {name}")
    return price_master[key][channel]


def build_fact_rows(source, dims, price_master, combo_price_master):
    product_map = dims["product_map"]
    combo_components = dims["combo_components"]
    fact_sales_rows = []
    fact_item_rows = []
    fact_product_rows = []
    total_source = Decimal("0.00")
    total_processed = Decimal("0.00")
    seen_ids = set()

    for row in source.itertuples(index=False):
        transaction_id = str(row.no_transaksi).strip()
        if not transaction_id or transaction_id in seen_ids:
            raise ValueError(f"no_transaksi kosong/duplikat: {transaction_id!r}")
        seen_ids.add(transaction_id)

        order_time = pd.Timestamp(row.waktu_order)
        # Date keys are deterministic (YYYYMMDD). In dry-run mode, newly
        # required dates can be validated without inserting dim_date rows.
        date_key = dims["date_map"].get(order_time.date(), int(order_time.strftime("%Y%m%d")))
        outlet_key = dims["outlet_map"].get(str(row.outlet))
        order_key = dims["order_map"].get(str(row.jenis_order)) if pd.notna(row.jenis_order) else None
        payment_key = dims["payment_map"].get(str(row.metode_pembayaran)) if pd.notna(row.metode_pembayaran) else None
        if date_key is None:
            raise ValueError(f"Tanggal belum ada di dim_date: {order_time.date()}")
        if outlet_key is None:
            raise ValueError(f"Outlet belum ada di dim_outlet: {row.outlet}")
        if pd.notna(row.jenis_order) and order_key is None:
            raise ValueError(f"Jenis order belum ada di dim_order: {row.jenis_order}")
        if pd.notna(row.metode_pembayaran) and payment_key is None:
            raise ValueError(f"Metode pembayaran belum ada di dim_payment: {row.metode_pembayaran}")

        total = to_money(row.total_penjualan_rp)
        remaining = to_money(row.sisa_tagihan_rp) if pd.notna(row.sisa_tagihan_rp) else None
        total_source += total
        fact_sales_rows.append({
            "no_transaksi": transaction_id,
            "date_key": date_key,
            "outlet_key": outlet_key,
            "order_key": order_key,
            "payment_key": payment_key,
            "waktu_order": order_time.to_pydatetime(),
            "waktu_bayar": pd.Timestamp(row.waktu_bayar).to_pydatetime() if pd.notna(row.waktu_bayar) else None,
            "total_penjualan": total,
            "sisa_tagihan": remaining,
        })

        names = [part.strip() for part in str(row.produk).split(",")]
        quantities = parse_quantities(row.kombinasi)
        if len(names) != len(quantities):
            raise ValueError(f"Jumlah produk dan kuantitas tidak cocok: {transaction_id}")

        channel = get_channel(row.jenis_order)
        outlet_name = normalize(row.outlet)
        is_karah = "karah" in outlet_name
        is_medokan = "medokan" in outlet_name
        if not is_karah and not is_medokan:
            raise ValueError(f"Outlet tidak dikenali: {row.outlet}")

        items = []
        for name, quantity in zip(names, quantities):
            product = product_map.get(normalize(name))
            if product is None:
                raise ValueError(f"Produk tidak ditemukan di dim_product: {name}")
            ref_price = get_reference_price(
                name, product["product_type"], channel, price_master, combo_price_master
            )
            items.append({**product, "quantity": quantity, "reference_price": ref_price})

        if is_karah and channel != "STORE":
            weights = [x["reference_price"] * x["quantity"] for x in items]
            subtotals = allocate_revenue(total, weights)
            pricing_method = "KARAH_ONLINE_ALLOCATED"
        elif is_medokan and channel != "STORE":
            subtotals = [to_money(x["reference_price"] * x["quantity"]) for x in items]
            pricing_method = "MEDOKAN_MASTER_PRICE"
            if sum(subtotals) != total:
                raise ValueError(
                    f"Rekonsiliasi Medokan gagal: {transaction_id}; "
                    f"master={sum(subtotals)}, sumber={total}"
                )
        else:
            reference_subtotals = [to_money(x["reference_price"] * x["quantity"]) for x in items]
            if sum(reference_subtotals) == total:
                subtotals = reference_subtotals
                pricing_method = "STORE_PRICE"
            else:
                weights = [x["reference_price"] * x["quantity"] for x in items]
                subtotals = allocate_revenue(total, weights)
                pricing_method = "STORE_ALLOCATED"

        if sum(subtotals) != total:
            raise ValueError(f"Subtotal tidak sama dengan transaksi: {transaction_id}")
        total_processed += sum(subtotals)

        for item, subtotal in zip(items, subtotals):
            quantity = item["quantity"]
            unit_price = (subtotal / Decimal(quantity)).quantize(
                FOUR_DECIMALS, rounding=ROUND_HALF_UP
            )
            if item["product_type"] == "REGULAR":
                expanded = [{
                    "product_key": item["product_key"],
                    "quantity": quantity,
                    "allocated_revenue": subtotal,
                }]
            elif item["product_type"] == "COMBO":
                combo_key = item["product_key"]
                components = combo_components.get(combo_key)
                if not components:
                    raise ValueError(f"Komponen combo tidak ditemukan: {item['product_name']}")
                component_weights = [
                    get_reference_price(c["product_name"], "REGULAR", channel,
                                        price_master, combo_price_master) * c["quantity"]
                    for c in components
                ]
                component_revenues = allocate_revenue(subtotal, component_weights)
                expanded = [{
                    "product_key": c["product_key"],
                    "quantity": quantity * c["quantity"],
                    "allocated_revenue": revenue,
                } for c, revenue in zip(components, component_revenues)]
            else:
                raise ValueError(f"Tipe produk tidak dikenal: {item['product_type']}")

            fact_item_rows.append({
                "no_transaksi": transaction_id,
                "product_key": item["product_key"],
                "quantity": quantity,
                "item_type": item["product_type"],
                "unit_price": unit_price,
                "subtotal": subtotal,
                "pricing_method": pricing_method,
                "_product_rows": expanded,
            })

    if total_source != total_processed:
        raise ValueError(f"Rekonsiliasi total gagal: sumber={total_source}, hasil={total_processed}")
    if not fact_sales_rows or not fact_item_rows:
        raise ValueError("Tidak ada data untuk membangun fact table.")
    return fact_sales_rows, fact_item_rows, total_source


def main():
    parser = argparse.ArgumentParser(description="ETL fact tables dari mart.stg_transaksi_bersih")
    parser.add_argument("--apply", action="store_true", help="Jalankan rebuild database; default hanya dry-run")
    parser.add_argument("--confirm-rebuild", action="store_true", help="Konfirmasi eksplisit penghapusan isi fact tables")
    args = parser.parse_args()

    if args.apply and not args.confirm_rebuild:
        parser.error("Untuk mengubah database, sertakan --confirm-rebuild juga.")
    if args.confirm_rebuild and not args.apply:
        parser.error("--confirm-rebuild hanya boleh digunakan bersama --apply.")

    print("=" * 68)
    print("PIZZA FUZTA | ETL FACT TABLES FROM MART.STG_TRANSAKSI_BERSIH")
    print("MODE: REBUILD" if args.apply else "MODE: DRY-RUN (TIDAK ADA PERUBAHAN DATABASE)")
    print("=" * 68)

    price_master, combo_price_master = load_price_masters()

    # All DB writes, if requested, are inside one transaction. Any error rolls back.
    with engine.begin() as conn:
        source = pd.read_sql(text("""
            SELECT no_transaksi, waktu_order, waktu_bayar, outlet, produk,
                   jenis_order, kombinasi, sisa_tagihan_rp, total_penjualan_rp,
                   metode_pembayaran, sumber_data
            FROM mart.stg_transaksi_bersih
            ORDER BY waktu_order, no_transaksi
        """), conn)
        if source.empty:
            raise ValueError("mart.stg_transaksi_bersih kosong.")
        if source["no_transaksi"].isna().any() or source["no_transaksi"].astype(str).duplicated().any():
            raise ValueError("no_transaksi kosong atau duplikat pada staging.")

        if args.apply:
            print("Menambahkan anggota dimensi yang belum tersedia...")
            ensure_dimensions(conn)

        dims = read_dimensions(conn)
        fact_sales_rows, fact_item_rows, total_source = build_fact_rows(
            source, dims, price_master, combo_price_master
        )

        expanded_count = sum(len(x["_product_rows"]) for x in fact_item_rows)
        print(f"Transaksi staging     : {len(fact_sales_rows):,}")
        print(f"Baris fact_sales_item : {len(fact_item_rows):,}")
        print(f"Baris fact_product    : {expanded_count:,}")
        print(f"Total omzet           : Rp{total_source:,.2f}")
        print(f"Periode                : {pd.to_datetime(source.waktu_order).min()} s.d. {pd.to_datetime(source.waktu_order).max()}")

        if not args.apply:
            print("\nDRY-RUN BERHASIL. Database tidak diubah.")
            print("Jika hasil dan backup sudah diperiksa, jalankan dengan --apply --confirm-rebuild.")
            return

        print("\nMenghapus isi fact tables lama dalam transaksi...")
        conn.execute(text("DELETE FROM mart.fact_product_sales"))
        conn.execute(text("DELETE FROM mart.fact_sales_item"))
        conn.execute(text("DELETE FROM mart.fact_sales"))

        print("Mengisi mart.fact_sales...")
        conn.execute(text("""
            INSERT INTO mart.fact_sales (
                no_transaksi, date_key, outlet_key, order_key, payment_key,
                waktu_order, waktu_bayar, total_penjualan, sisa_tagihan
            ) VALUES (
                :no_transaksi, :date_key, :outlet_key, :order_key, :payment_key,
                :waktu_order, :waktu_bayar, :total_penjualan, :sisa_tagihan
            )
        """), fact_sales_rows)

        sales_keys = pd.read_sql(text("""
            SELECT sales_key, no_transaksi FROM mart.fact_sales
        """), conn)
        sales_key_map = {str(r.no_transaksi): int(r.sales_key) for r in sales_keys.itertuples(index=False)}

        insert_item_sql = text("""
            INSERT INTO mart.fact_sales_item (
                sales_key, product_key, quantity, item_type,
                unit_price, subtotal, pricing_method
            ) VALUES (
                :sales_key, :product_key, :quantity, :item_type,
                :unit_price, :subtotal, :pricing_method
            ) RETURNING sales_item_key
        """)
        insert_product_sql = text("""
            INSERT INTO mart.fact_product_sales (
                sales_item_key, product_key, quantity, allocated_revenue
            ) VALUES (
                :sales_item_key, :product_key, :quantity, :allocated_revenue
            )
        """)

        print("Mengisi mart.fact_sales_item dan mart.fact_product_sales...")
        product_count = 0
        for item in fact_item_rows:
            sales_item_key = conn.execute(insert_item_sql, {
                "sales_key": sales_key_map[item["no_transaksi"]],
                "product_key": item["product_key"],
                "quantity": item["quantity"],
                "item_type": item["item_type"],
                "unit_price": item["unit_price"],
                "subtotal": item["subtotal"],
                "pricing_method": item["pricing_method"],
            }).scalar_one()
            for product_row in item["_product_rows"]:
                conn.execute(insert_product_sql, {
                    "sales_item_key": sales_item_key,
                    **product_row,
                })
                product_count += 1

        # Reconciliation checks are performed before transaction commit.
        counts = conn.execute(text("""
            SELECT
                (SELECT COUNT(*) FROM mart.fact_sales) AS sales_count,
                (SELECT COUNT(*) FROM mart.fact_sales_item) AS item_count,
                (SELECT COUNT(*) FROM mart.fact_product_sales) AS product_count,
                (SELECT COALESCE(SUM(total_penjualan), 0) FROM mart.fact_sales) AS sales_total,
                (SELECT COALESCE(SUM(subtotal), 0) FROM mart.fact_sales_item) AS item_total,
                (SELECT COALESCE(SUM(allocated_revenue), 0) FROM mart.fact_product_sales) AS product_total
        """)).mappings().one()

        if int(counts["sales_count"]) != len(fact_sales_rows):
            raise ValueError(f"Jumlah fact_sales tidak sesuai: {counts['sales_count']}")
        if int(counts["item_count"]) != len(fact_item_rows):
            raise ValueError(f"Jumlah fact_sales_item tidak sesuai: {counts['item_count']}")
        if int(counts["product_count"]) != product_count:
            raise ValueError(f"Jumlah fact_product_sales tidak sesuai: {counts['product_count']}")
        if to_money(counts["sales_total"]) != total_source:
            raise ValueError("Total omzet fact_sales tidak sesuai staging.")
        if to_money(counts["item_total"]) != total_source:
            raise ValueError("Total subtotal fact_sales_item tidak sesuai staging.")
        if to_money(counts["product_total"]) != total_source:
            raise ValueError("Total allocated_revenue fact_product_sales tidak sesuai staging.")

        print("\nVALIDASI DALAM TRANSAKSI BERHASIL:")
        print(f"fact_sales          : {counts['sales_count']:,}")
        print(f"fact_sales_item     : {counts['item_count']:,}")
        print(f"fact_product_sales  : {counts['product_count']:,}")
        print(f"Omzet ketiga grain  : Rp{total_source:,.2f}")
        print("Transaksi akan di-commit saat blok transaksi selesai.")

    print("\nETL REBUILD BERHASIL. Transaksi database sudah di-commit.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nETL GAGAL: {exc}")
        print("Jika kegagalan terjadi saat --apply, transaksi database otomatis di-rollback.")
        raise
