#python -m pip install -r requirements.txt
# python -m streamlit run dashboard/app.py

import streamlit as st
import pandas as pd
import numpy as np
import json
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go
import textwrap
import os
import sys
import socket
import subprocess
import time
from dotenv import load_dotenv

PR_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PR_DIR) not in sys.path:
    sys.path.insert(0, str(PR_DIR))

load_dotenv(PROJECT_ROOT / ".env")

from config.database import engine
from clustering_service import load_staging, build_clustering

# ==========================================
# 1. KONFIGURASI HALAMAN
# ==========================================

st.set_page_config(
    page_title="Pizza Fuzta | Owner Dashboard",
    page_icon="🍕",
    layout="wide"
)

# ==========================================
# 2. PATH ASET STATIS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

# ==========================================
# 3. FUNGSI LOAD DATA TRANSAKSI
# ==========================================

@st.cache_data(ttl=300)
def load_data():

    query = """
        WITH detail_produk AS (
            SELECT
                i.sales_key,

                JSON_AGG(
                    p.product_name
                    ORDER BY i.sales_item_key
                )::TEXT AS produk,

                JSON_AGG(
                    i.quantity
                    ORDER BY i.sales_item_key
                )::TEXT AS kombinasi

            FROM mart.fact_sales_item i

            JOIN mart.dim_product p
                ON i.product_key = p.product_key

            GROUP BY i.sales_key
        )

        SELECT
            f.sales_key,
            f.no_transaksi,
            f.waktu_order,
            f.waktu_bayar,

            o.outlet_name AS outlet,

            dp.produk,

            CASE
                WHEN LOWER(TRIM(ord.order_type)) = 'grab'
                    THEN 'Ojek Online - Grab'
                WHEN LOWER(TRIM(ord.order_type)) = 'gofood'
                    THEN 'Ojek Online - GoFood'
                WHEN LOWER(TRIM(ord.order_type)) IN ('shopee food', 'shopeefood')
                    THEN 'Ojek Online - Shopee Food'
                ELSE ord.order_type
            END AS jenis_order,

            f.sisa_tagihan,
            f.total_penjualan,

            pay.payment_method AS metode_pembayaran,

            dp.kombinasi

        FROM mart.fact_sales f

        JOIN mart.dim_outlet o
            ON f.outlet_key = o.outlet_key

        JOIN mart.dim_order ord
            ON f.order_key = ord.order_key

        JOIN mart.dim_payment pay
            ON f.payment_key = pay.payment_key

        LEFT JOIN detail_produk dp
            ON f.sales_key = dp.sales_key

        ORDER BY f.waktu_order;
    """

    df = pd.read_sql_query(query, engine)

    # Samakan nama kolom dengan dashboard lama
    df = df.rename(columns={
        "no_transaksi": "No Transaksi",
        "waktu_order": "Waktu Order",
        "waktu_bayar": "Waktu Bayar",
        "outlet": "Outlet",
        "produk": "Produk",
        "jenis_order": "Jenis Order",
        "sisa_tagihan": "Sisa Tagihan (Rp.)",
        "total_penjualan": "Total Penjualan (Rp)",
        "metode_pembayaran": "Metode Pembayaran",
        "kombinasi": "Kombinasi"
    })

    # Pastikan kolom waktu bertipe datetime
    date_columns = ["Waktu Order", "Waktu Bayar"]

    for col in date_columns:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    # Kolom turunan tanggal
    df["Tanggal"] = df["Waktu Order"].dt.date

    df["Bulan"] = (
        df["Waktu Order"]
        .dt.to_period("M")
        .astype(str)
    )

    df["Tahun"] = df["Waktu Order"].dt.year

    # Parsing array JSON dari PostgreSQL
    def parse_json_array(value):
        if value is None or pd.isna(value):
            return []

        try:
            result = json.loads(value) if isinstance(value, str) else value
            return result if isinstance(result, list) else []
        except (ValueError, TypeError):
            return []

    df["List Produk"] = df["Produk"].apply(parse_json_array)
    df["List Kuantitas"] = df["Kombinasi"].apply(parse_json_array)

    # Validasi kesesuaian produk dan kuantitas
    df["Jumlah Produk"] = df["List Produk"].str.len()

    df["Jumlah Elemen Kombinasi"] = (
        df["List Kuantitas"].str.len()
    )

    df["Validasi Produk"] = (
        df["Jumlah Produk"]
        == df["Jumlah Elemen Kombinasi"]
    )

    return df

# ==========================================
# 4. FUNGSI LOAD DETAIL PENJUALAN PRODUK
# ==========================================

@st.cache_data(ttl=300)
def load_detail_produk():
    """
    Mengambil penjualan pada level produk komponen dari Data Mart.
    Revenue menggunakan allocated_revenue yang sudah dihitung saat
    proses pembentukan fact_product_sales.
    """

    query = """
        SELECT
            ps.sales_item_key,
            i.sales_key,
            p.product_name,
            p.product_size,
            p.product_type,
            ps.quantity,
            ps.allocated_revenue
        FROM mart.fact_product_sales ps
        JOIN mart.fact_sales_item i
            ON ps.sales_item_key = i.sales_item_key
        JOIN mart.dim_product p
            ON ps.product_key = p.product_key
    """

    detail = pd.read_sql_query(query, engine)

    # Tambahkan ukuran hanya jika belum tercantum pada nama produk.
    # Contoh: "Super Supreme M" + ukuran "M" tetap menjadi "Super Supreme M".
    def buat_nama_produk(row):
        nama = str(row["product_name"]).strip()
        ukuran = row["product_size"]

        if pd.isna(ukuran) or not str(ukuran).strip():
            return nama

        ukuran = str(ukuran).strip()
        nama_normal = " ".join(nama.split()).casefold()
        ukuran_normal = ukuran.casefold()

        # Menangani kode ukuran maupun nama ukuran lengkap.
        kode_ukuran = {
            "small": "s",
            "medium": "m",
            "large": "l"
        }.get(ukuran_normal, ukuran_normal)

        akhiran_nama = nama_normal.split()[-1] if nama_normal else ""

        if akhiran_nama in {ukuran_normal, kode_ukuran}:
            return " ".join(nama.split())

        return f"{nama} {ukuran}"

    detail["Produk Analisis"] = detail.apply(
        buat_nama_produk,
        axis=1
    )

    detail = detail.rename(columns={
        "quantity": "Qty Analisis",
        "allocated_revenue": "Pendapatan Analisis",
        "product_type": "Jenis Produk Analisis"
    })

    detail["Qty Analisis"] = pd.to_numeric(
        detail["Qty Analisis"], errors="coerce"
    )
    detail["Pendapatan Analisis"] = pd.to_numeric(
        detail["Pendapatan Analisis"], errors="coerce"
    )

    return detail


def buat_detail_produk(data, detail_produk):
    """
    Memfilter detail fact_product_sales sesuai transaksi yang aktif
    pada filter dashboard.
    """

    if data.empty or detail_produk.empty:
        return detail_produk.iloc[0:0].copy()

    sales_keys = data["sales_key"].dropna().unique()

    return detail_produk[
        detail_produk["sales_key"].isin(sales_keys)
    ].copy()


# ==========================================
# 7. MEMUAT DATA
# ==========================================

try:
    df = load_data()
    df_produk_mart = load_detail_produk()

    # ==========================================
    # HEADER DASHBOARD
    # ==========================================

    logo_path = BASE_DIR / "assets" / "logo.png"

    col_logo, col_title = st.columns([0.13, 0.87])

    with col_logo:
        if logo_path.exists():
            st.image(str(logo_path), width=200)

    with col_title:
        st.subheader("Owner Dashboard")

    st.caption(
        "Dashboard monitoring penjualan "
        "dan performa bisnis Pizza Fuzta."
    )

    st.success("Dataset berhasil dimuat!")

    # KODE DASHBOARD SELANJUTNYA TETAP DI SINI


    # ==========================================
    # 8. GLOBAL FILTER
    # ==========================================

    st.divider()
    st.subheader("Filter Dashboard")

    # Tanggal acuan simulasi:
    # Menggunakan tanggal terakhir pada dataset
    tanggal_acuan = df["Waktu Order"].max().normalize()

    # Layout tiga filter
    col_filter1, col_filter2, col_filter3 = st.columns(3)

    with col_filter1:
        jenis_order = st.selectbox(
            "Jenis Order",
            [
                "Semua",
                "Offline",
                "Ojek Online",
                "Grab",
                "GoFood",
                "ShopeeFood"
            ],
            index=0
        )

    with col_filter2:
        outlet = st.selectbox(
            "Outlet",
            [
                "Semua (Global)",
                "Karah",
                "Medokan"
            ],
            index=0
        )

    with col_filter3:
        mode_periode = st.selectbox(
    "Periode",
    [
        "Harian",
        "Bulanan",
        "Tahunan",
        "Semua Waktu"
    ],
    index=1,
    key="mode_periode"
    )

    # ==========================================
    # 9. FILTER JENIS ORDER
    # ==========================================

    filtered_df = df.copy()

    if jenis_order == "Offline":

        filtered_df = filtered_df[
            filtered_df["Jenis Order"].isin(
                ["Bungkus", "Lainnya", "Free Table"]
            )
        ]

    elif jenis_order == "Ojek Online":

        filtered_df = filtered_df[
            filtered_df["Jenis Order"].str.startswith(
                "Ojek Online -",
                na=False
            )
        ]

    elif jenis_order == "Grab":

        filtered_df = filtered_df[
            filtered_df["Jenis Order"] == "Ojek Online - Grab"
        ]

    elif jenis_order == "GoFood":

        filtered_df = filtered_df[
            filtered_df["Jenis Order"] == "Ojek Online - GoFood"
        ]

    elif jenis_order == "ShopeeFood":

        filtered_df = filtered_df[
            filtered_df["Jenis Order"] == "Ojek Online - Shopee Food"
        ]


    # ==========================================
    # 10. FILTER OUTLET
    # ==========================================

    if outlet == "Karah":

        filtered_df = filtered_df[
            filtered_df["Outlet"] == "Pizza Fuzta Karah"
        ]

    elif outlet == "Medokan":

        filtered_df = filtered_df[
            filtered_df["Outlet"] == "Pizza Fuzta Medokan"
        ]

    # Simpan data setelah filter outlet dan jenis order, tetapi sebelum filter periode
    df_filter_dasar = filtered_df.copy()


    # ==========================================
    # 11. FILTER PERIODE
    # ==========================================

    tanggal_min = df["Waktu Order"].min().date()
    tanggal_max = df["Waktu Order"].max().date()

    nama_bulan = [
        "Januari", "Februari", "Maret",
        "April", "Mei", "Juni",
        "Juli", "Agustus", "September",
        "Oktober", "November", "Desember"
    ]

    # ==========================================
    # A. MODE HARIAN
    # ==========================================

    if mode_periode == "Harian":

        st.markdown("#### Pilih Rentang Tanggal")

        col_start, col_end = st.columns(2)

        with col_start:
            tanggal_mulai = st.date_input(
                "Tanggal Mulai",
                value=max(
                    tanggal_min,
                    tanggal_max - pd.Timedelta(days=0)
                ),
                min_value=tanggal_min,
                max_value=tanggal_max,
                format="DD/MM/YYYY",
                key="tanggal_mulai"
            )

        with col_end:
            tanggal_akhir = st.date_input(
                "Tanggal Akhir",
                value=tanggal_max,
                min_value=tanggal_min,
                max_value=tanggal_max,
                format="DD/MM/YYYY",
                key="tanggal_akhir"
            )

        if tanggal_mulai > tanggal_akhir:
            st.error(
                "Tanggal mulai tidak boleh melebihi tanggal akhir."
            )
            st.stop()

        filtered_df = filtered_df[
            (filtered_df["Waktu Order"].dt.date >= tanggal_mulai)
            &
            (filtered_df["Waktu Order"].dt.date <= tanggal_akhir)
        ].copy()

        jumlah_hari = (
            tanggal_akhir - tanggal_mulai
        ).days + 1

        granularitas_grafik = (
            "Harian" if jumlah_hari > 1
            else "Jenis Order"
        )

        label_periode = (
            f"{tanggal_mulai.strftime('%d %b %Y')} - "
            f"{tanggal_akhir.strftime('%d %b %Y')}"
        )

    # ==========================================
    # B. MODE BULANAN
    # ==========================================

    elif mode_periode == "Bulanan":

        st.markdown("#### Pilih Tahun dan Bulan")

        daftar_tahun = sorted(
            df["Waktu Order"]
            .dt.year
            .dropna()
            .unique()
            .astype(int)
            .tolist()
        )

        tahun_terpilih = st.selectbox(
            "Pilih Tahun",
            options=daftar_tahun,
            index=len(daftar_tahun) - 1,
            key="pilih_tahun_bulanan"
        )

        data_tahun = df[
            df["Waktu Order"].dt.year == tahun_terpilih
        ]

        daftar_bulan_tersedia = sorted(
            data_tahun["Waktu Order"]
            .dt.month
            .dropna()
            .unique()
            .astype(int)
            .tolist()
        )

        opsi_bulan = {
            nama_bulan[bulan - 1]: bulan
            for bulan in daftar_bulan_tersedia
        }

        bulan_default = [
            nama_bulan[daftar_bulan_tersedia[-1] - 1]
        ]

        bulan_terpilih = st.multiselect(
            "Pilih Satu atau Beberapa Bulan",
            options=list(opsi_bulan.keys()),
            default=bulan_default,
            key=f"pilih_bulan_{tahun_terpilih}",
            placeholder="Pilih bulan..."
        )

        if not bulan_terpilih:
            st.warning("Silakan pilih minimal satu bulan.")
            st.stop()

        nomor_bulan_terpilih = [
            opsi_bulan[bulan]
            for bulan in bulan_terpilih
        ]

        filtered_df = filtered_df[
            (
                filtered_df["Waktu Order"].dt.year
                == tahun_terpilih
            )
            &
            (
                filtered_df["Waktu Order"].dt.month
                .isin(nomor_bulan_terpilih)
            )
        ].copy()

        granularitas_grafik = "Bulanan"

        bulan_terurut = sorted(
            bulan_terpilih,
            key=lambda x: opsi_bulan[x]
        )

        label_periode = (
            f"{', '.join(bulan_terurut)} {tahun_terpilih}"
        )

    # ==========================================
    # C. MODE TAHUNAN
    # ==========================================

    elif mode_periode == "Tahunan":

        st.markdown("#### Pilih Tahun")

        daftar_tahun = sorted(
            df["Waktu Order"]
            .dt.year
            .dropna()
            .unique()
            .astype(int)
            .tolist()
        )

        tahun_terakhir = max(daftar_tahun)

        tahun_terpilih = st.multiselect(
            "Pilih Satu atau Beberapa Tahun",
            options=daftar_tahun,
            default=[tahun_terakhir],
            format_func=lambda x: str(x),
            key="pilih_tahun_tahunan",
            placeholder="Pilih tahun..."
        )

        if not tahun_terpilih:
            st.warning("Silakan pilih minimal satu tahun.")
            st.stop()

        filtered_df = filtered_df[
            filtered_df["Waktu Order"].dt.year
            .isin(tahun_terpilih)
        ].copy()

        granularitas_grafik = "Tahunan"

        label_periode = ", ".join(
            map(str, sorted(tahun_terpilih))
        )
    # ==========================================
    # D. MODE SEMUA WAKTU
    # ==========================================

    elif mode_periode == "Semua Waktu":
        filtered_df = filtered_df.copy()
        granularitas_grafik = "Bulanan"

        label_periode = (
            f"{tanggal_min.strftime('%d %b %Y')} - "
            f"{tanggal_max.strftime('%d %b %Y')}"
        )

    # ==========================================
    # DATA DETAIL PRODUK UNTUK ANALISIS
    # ==========================================

    df_detail_produk = buat_detail_produk(
        filtered_df,
        df_produk_mart
    )

    # ==========================================
    # ==========================================
    # TABS DASHBOARD
    # ==========================================
    tab_ventas, tab_clusters, tab_chatbot, tab_forecast, tab_sentimen = st.tabs(["📊 Ringkasan Penjualan", "🍕 Pengelompokan Produk", "🤖 Chatbot", "📈 Forecasting", "💬 Sentiment Analysis"])

    with tab_ventas:
        # 8. DATA DISTRIBUSI PENDAPATAN BERDASARKAN KANAL
        # ==========================================

        # Salin data asli agar tidak terpengaruh filter Jenis Order
        df_kanal = df.copy()

        # Terapkan filter outlet
        if outlet == "Karah":
            df_kanal = df_kanal[
                df_kanal["Outlet"] == "Pizza Fuzta Karah"
            ]

        elif outlet == "Medokan":
            df_kanal = df_kanal[
                df_kanal["Outlet"] == "Pizza Fuzta Medokan"
            ]

        # Terapkan filter periode
        if mode_periode == "Harian":
            df_kanal = df_kanal[
                (df_kanal["Waktu Order"].dt.date >= tanggal_mulai)
                & (df_kanal["Waktu Order"].dt.date <= tanggal_akhir)
            ]

        elif mode_periode == "Bulanan":
            df_kanal = df_kanal[
                (df_kanal["Waktu Order"].dt.year == tahun_terpilih)
                & (df_kanal["Waktu Order"].dt.month.isin(nomor_bulan_terpilih))
            ]

        elif mode_periode == "Tahunan":
            df_kanal = df_kanal[
                df_kanal["Waktu Order"].dt.year.isin(tahun_terpilih)
            ]

        # Kelompokkan jenis order menjadi kanal penjualan
        def kelompokkan_kanal(jenis):
            if jenis in ["Bungkus", "Lainnya", "Free Table"]:
                return "Offline"
            elif jenis == "Ojek Online - Grab":
                return "Grab"
            elif jenis == "Ojek Online - GoFood":
                return "GoFood"
            elif jenis == "Ojek Online - Shopee Food":
                return "ShopeeFood"
            else:
                return "Lainnya"

        df_kanal["Kanal"] = df_kanal["Jenis Order"].apply(
            kelompokkan_kanal
        )

        # Hitung total pendapatan per kanal
        pendapatan_kanal = (
            df_kanal.groupby("Kanal")["Total Penjualan (Rp)"]
            .sum()
            .reindex(
                ["Offline", "Grab", "GoFood", "ShopeeFood"],
                fill_value=0
            )
        )

        # Hitung persentase kontribusi
        total_pendapatan_kanal = pendapatan_kanal.sum()

        if total_pendapatan_kanal > 0:
            persentase_kanal = (
                pendapatan_kanal / total_pendapatan_kanal * 100
            )
        else:
            persentase_kanal = pendapatan_kanal * 0

        # ==========================================
        # 9. INFORMASI PERIODE AKTIF
        # ==========================================

        st.caption(
            f"Periode: {label_periode} "
            f"| Granularitas: {granularitas_grafik}"
        )

        # ==========================================================
        # 10. HITUNG KPI PERIODE AKTIF
        # ==========================================================

        total_pendapatan = filtered_df[
            "Total Penjualan (Rp)"
        ].sum()

        total_transaksi = (
            filtered_df[
                ["Outlet", "No Transaksi"]
            ]
            .dropna(subset=["No Transaksi"])
            .drop_duplicates()
            .shape[0]
        )

        # ==========================================================
        # 11. PERIODE PEMBANDING
        # ==========================================================

        tanggal_pembanding_mulai = None
        tanggal_pembanding_akhir = None

        if mode_periode == "Harian":

            durasi = (tanggal_akhir - tanggal_mulai).days + 1

            tanggal_pembanding_akhir = (
                pd.Timestamp(tanggal_mulai) - pd.Timedelta(days=1)
            ).date()

            tanggal_pembanding_mulai = (
                tanggal_pembanding_akhir
                - pd.Timedelta(days=durasi - 1)
            )

        elif mode_periode == "Bulanan":

            jumlah_bulan = len(nomor_bulan_terpilih)

            bulan_pertama = pd.Timestamp(
                tahun_terpilih,
                min(nomor_bulan_terpilih),
                1
            )

            tanggal_pembanding_akhir = (
                bulan_pertama - pd.Timedelta(days=1)
            ).date()

            tanggal_pembanding_mulai = (
                bulan_pertama.to_period("M") - jumlah_bulan
            ).start_time.date()

        elif mode_periode == "Tahunan":

            jumlah_tahun = len(tahun_terpilih)

            tahun_pertama = min(tahun_terpilih)

            tanggal_pembanding_mulai = pd.Timestamp(
                tahun_pertama - jumlah_tahun, 1, 1
            ).date()

            tanggal_pembanding_akhir = pd.Timestamp(
                tahun_pertama - 1, 12, 31
            ).date()


        # Semua Waktu tidak menggunakan perbandingan periode
        # karena tidak ada rentang pembanding yang ditentukan

        df_pembanding = pd.DataFrame()

        if tanggal_pembanding_mulai is not None:

            df_pembanding = df_filter_dasar[
                (
                    df_filter_dasar["Waktu Order"].dt.date
                    >= tanggal_pembanding_mulai
                )
                &
                (
                    df_filter_dasar["Waktu Order"].dt.date
                    <= tanggal_pembanding_akhir
                )
            ].copy()


        # ==========================================================
        # 10. HITUNG PERUBAHAN KPI
        # ==========================================================

        def hitung_total_transaksi(data):

            return (
                data[["Outlet", "No Transaksi"]]
                .dropna(subset=["No Transaksi"])
                .drop_duplicates()
                .shape[0]
            )


        def hitung_persentase(sekarang, sebelumnya):

            if sebelumnya is None or sebelumnya <= 0:
                return None

            return (
                (sekarang - sebelumnya)
                / sebelumnya
            ) * 100


        total_pendapatan_sebelumnya = (
            df_pembanding["Total Penjualan (Rp)"].sum()
            if not df_pembanding.empty
            else None
        )

        total_transaksi_sebelumnya = (
            hitung_total_transaksi(df_pembanding)
            if not df_pembanding.empty
            else None
        )

        persen_pendapatan = hitung_persentase(
            total_pendapatan,
            total_pendapatan_sebelumnya
        )

        persen_transaksi = hitung_persentase(
            total_transaksi,
            total_transaksi_sebelumnya
        )


        # ==========================================
        # 12. RINGKASAN PENJUALAN (KPI CARDS)
        # ==========================================

        st.divider()

        # Format Rupiah
        def format_rupiah(value):
            return f"Rp {value:,.0f}".replace(",", ".")


        # ==========================================
        # 13. CUSTOM CSS KPI
        # ==========================================

        st.markdown("""
        <style>
        .kpi-card {
            padding: 22px;
            border-radius: 15px;
            min-height: 175px;
        }

        .kpi-revenue {
            background-color: #FCE9E5;
            color: #8F3026;
        }

        .kpi-orders {
            background-color: #FFF1D6;
            color: #72501C;
        }

        .kpi-label {
            font-size: 14px;
            font-weight: 500;
            opacity: 0.8;
        }

        .kpi-value {
            font-size: 29px;
            font-weight: 750;
            margin-top: 12px;
        }

        .kpi-change {
            margin-top: 12px;
        }

        .kpi-change-badge {
            display: inline-block;
            padding: 4px 9px;
            border-radius: 8px;
            font-size: 15px;
            font-weight: 750;
            line-height: 1.3;
        }

        .kpi-change-up {
            color: #16834A;
            background-color: #DDF5E6;
        }

        .kpi-change-down {
            color: #B93832;
            background-color: #FCE1DE;
        }

        .kpi-change-neutral {
            color: #6B625D;
            background-color: #F0ECE8;
        }

        .kpi-description {
        font-size: 12px;
        opacity: 0.75;
        margin-top: 5px;
        }

        </style>
        """, unsafe_allow_html=True)


    
        # ==========================================
        # 14. TAMPILKAN KPI
        # ==========================================

        st.markdown("### Ringkasan Penjualan")

        col1, col2 = st.columns(2)


        # ------------------------------------------
        # Format indikator perubahan
        # ------------------------------------------

        def format_perubahan(nilai):

            if nilai is None:
                return (
                    "—",
                    "kpi-change-neutral",
                    "Tidak ada data pembanding"
                )

            if nilai > 0:
                return (
                    f"↑ {nilai:.1f}%",
                    "kpi-change-up",
                    "Naik dibanding periode sebelumnya"
                )

            elif nilai < 0:
                return (
                    f"↓ {abs(nilai):.1f}%",
                    "kpi-change-down",
                    "Turun dibanding periode sebelumnya"
                )

            else:
                return (
                    "0,0%",
                    "kpi-change-neutral",
                    "Tidak ada perubahan"
                )


        teks_pendapatan, warna_pendapatan, keterangan_pendapatan = (
            format_perubahan(persen_pendapatan)
        )

        teks_transaksi, warna_transaksi, keterangan_transaksi = (
            format_perubahan(persen_transaksi)
        )

        with col1:

            html_pendapatan = f"""
            <div class="kpi-card kpi-revenue">
                <div class="kpi-label">💰 Total Pendapatan</div>
                <div class="kpi-value">{format_rupiah(total_pendapatan)}</div>
                <div class="kpi-change">
                    <span class="kpi-change-badge {warna_pendapatan}">
                        {teks_pendapatan}
                    </span>
                </div>
                <div class="kpi-description">
                    {keterangan_pendapatan}
                </div>
            </div>
            """

            st.markdown(
                textwrap.dedent(html_pendapatan),
                unsafe_allow_html=True
            )


        with col2:

            html_transaksi = f"""
            <div class="kpi-card kpi-orders">
                <div class="kpi-label">🛍️ Total Pesanan</div>
                <div class="kpi-value">{total_transaksi:,}</div>
                <div class="kpi-change">
                    <span class="kpi-change-badge {warna_transaksi}">
                        {teks_transaksi}
                    </span>
                </div>
                <div class="kpi-description">
                    {keterangan_transaksi}
                </div>
            </div>
            """

            st.markdown(
                textwrap.dedent(html_transaksi),
                unsafe_allow_html=True
            )


        # ==========================================
        # 12. DISTRIBUSI PENDAPATAN BERDASARKAN KANAL
        # ==========================================

        st.divider()
        st.subheader("Distribusi Pendapatan berdasarkan Kanal")

        st.caption(
            "Persentase kontribusi setiap kanal terhadap total pendapatan "
            "pada periode dan outlet yang dipilih."
        )

        if total_pendapatan_kanal <= 0:

            st.info("Belum ada data pendapatan untuk ditampilkan.")

        else:

        
            warna_kanal = {
                "Offline": "#C94C3B",
                "Grab": "#F2B84B",
                "GoFood": "#D98252",
                "ShopeeFood": "#8C9B75"
            }

            html_kanal = """
            <div style="
                background: #FFFFFF;
                border: 1px solid #F0E5DB;
                border-radius: 16px;
                padding: 22px;
                font-family: Arial, sans-serif;
                box-sizing: border-box;
            ">
            """

            for kanal in ["Offline", "Grab", "GoFood", "ShopeeFood"]:

                nominal = pendapatan_kanal[kanal]
                persen = persentase_kanal[kanal]

                nominal_format = (
                    f"Rp {nominal:,.0f}".replace(",", ".")
                )

                html_kanal += f"""
                <div style="
                    margin-bottom: 20px;
                    font-family: Arial, sans-serif;
                ">

                    <div style="
                        display: flex;
                        justify-content: space-between;
                        align-items: center;
                        margin-bottom: 8px;
                    ">
                        <span style="
                            font-size: 14px;
                            font-weight: 600;
                            color: #302B28;
                        ">
                            {kanal}
                        </span>

                        <span style="
                            font-size: 14px;
                            font-weight: 700;
                            color: #302B28;
                        ">
                            {persen:.0f}%
                        </span>
                    </div>

                    <div style="
                        width: 100%;
                        height: 10px;
                        background: #F1E9E1;
                        border-radius: 20px;
                        overflow: hidden;
                    ">
                        <div style="
                            width: {persen:.2f}%;
                            height: 100%;
                            background: {warna_kanal[kanal]};
                            border-radius: 20px;
                        "></div>
                    </div>

                    <div style="
                        font-size: 12px;
                        color: #82766E;
                        margin-top: 6px;
                    ">
                        {nominal_format}
                    </div>

                </div>
                """

            html_kanal += "</div>"

            st.components.v1.html(
                html_kanal,
                height=390,
                scrolling=False
            )

        # ==========================================================
        # 15. VISUALISASI PENDAPATAN
        # ==========================================================

        st.subheader("Tren Pendapatan")

        if filtered_df.empty:
            st.info("Tidak ada data transaksi pada periode yang dipilih.")

        else:
            # Pastikan tanggal terbaca sebagai datetime
            df_grafik = filtered_df.copy()
            df_grafik["Waktu Order"] = pd.to_datetime(
                df_grafik["Waktu Order"],
                errors="coerce"
            )

            df_grafik = df_grafik.dropna(subset=["Waktu Order"])

            # Catatan kualitas data berdasarkan hasil EDA
            if outlet == "Medokan":

                periode_dummy_mulai = pd.Timestamp("2026-08-01")
                periode_dummy_akhir = pd.Timestamp("2026-10-31 23:59:59")

                ada_periode_dummy = (
                    (df_grafik["Waktu Order"] >= periode_dummy_mulai)
                    & (df_grafik["Waktu Order"] <= periode_dummy_akhir)
                ).any()

                if ada_periode_dummy:
                    st.warning(
                        "Catatan EDA: Seluruh catatan penjualan Medokan "
                        "pada Agustus–Oktober 2026 berstatus Dummy. "
                        "Tren pada periode tersebut belum dapat dianggap "
                        "sebagai gambaran kinerja aktual."
                    )

            # ------------------------------------------------------
            # A. HARIAN
            # ------------------------------------------------------

            if mode_periode == "Harian":

                jumlah_hari = (
                    tanggal_akhir - tanggal_mulai
                ).days + 1

                if jumlah_hari == 1:

                    # Kategorikan kanal penjualan
                    df_kanal = df_grafik.copy()

                    df_kanal["Kanal"] = df_kanal["Jenis Order"].apply(
                        lambda x:
                            "Offline" if x in ["Bungkus", "Lainnya", "Free Table"]
                            else "Grab" if x == "Ojek Online - Grab"
                            else "GoFood" if x == "Ojek Online - GoFood"
                            else "ShopeeFood" if x == "Ojek Online - Shopee Food"
                            else "Lainnya"
                    )

                    data_grafik = (
                        df_kanal.groupby("Kanal")["Total Penjualan (Rp)"]
                        .sum()
                        .reset_index()
                    )

                    data_grafik = data_grafik[
                        data_grafik["Total Penjualan (Rp)"] > 0
                    ]

                    fig = px.pie(
                        data_grafik,
                        names="Kanal",
                        values="Total Penjualan (Rp)",
                        hole=0.60,
                        title="Distribusi Pendapatan berdasarkan Kanal"
                    )

                    fig.update_traces(
                        textposition="inside",
                        textinfo="percent+label",
                        hovertemplate=(
                            "Kanal: %{label}<br>"
                            "Pendapatan: Rp %{value:,.0f}<br>"
                            "Kontribusi: %{percent}"
                            "<extra></extra>"
                        )
                    )

                    fig.update_layout(
                        height=420,
                        template="plotly_white",
                        showlegend=True,
                        colorway=[
                            warna_kanal["Offline"],
                            warna_kanal["Grab"],
                            warna_kanal["GoFood"],
                            warna_kanal["ShopeeFood"]
                        ]
                    )

                else:

                    # Pendapatan per tanggal
                    data_grafik = (
                        df_grafik
                        .groupby(df_grafik["Waktu Order"].dt.date)
                        ["Total Penjualan (Rp)"]
                        .sum()
                        .reset_index()
                    )

                    data_grafik.columns = ["Tanggal", "Pendapatan"]
                    data_grafik = data_grafik.sort_values("Tanggal")

                    fig = go.Figure()

                    fig.add_trace(
                        go.Scatter(
                            x=data_grafik["Tanggal"],
                            y=data_grafik["Pendapatan"],
                            mode="lines+markers",
                            name="Pendapatan",
                            line=dict(
                            color="#C94C3B",
                            width=3
                        ),
                        marker=dict(
                            color="#F2B84B",
                            size=7
                        ),
                            hovertemplate=(
                                "Tanggal: %{x|%d %b %Y}<br>"
                                "Pendapatan: Rp %{y:,.0f}"
                                "<extra></extra>"
                            )
                        )
                    )

                    fig.update_layout(
                        title="Tren Pendapatan Harian",
                        xaxis_title="Tanggal",
                        yaxis_title="Pendapatan (Rp)",
                        hovermode="x unified",
                        height=420,
                        template="plotly_white"
                    )
            # ------------------------------------------------------
            # B. BULANAN — BAR + LINE CHART
            # ------------------------------------------------------

            elif mode_periode == "Bulanan":

                data_grafik = (
                    df_grafik
                    .groupby(df_grafik["Waktu Order"].dt.to_period("M"))
                    ["Total Penjualan (Rp)"]
                    .sum()
                    .reset_index()
                )

                data_grafik.columns = ["Periode", "Pendapatan"]

                # Urutkan periode dari bulan tertua ke terbaru
                data_grafik = data_grafik.sort_values("Periode")

                data_grafik["Label Bulan"] = (
                    data_grafik["Periode"].dt.strftime("%b %Y")
                )

                # Konversi ke juta rupiah untuk visualisasi
                data_grafik["Pendapatan_Jt"] = (
                    data_grafik["Pendapatan"] / 1_000_000
                )

                # Warna bertahap dari bulan tertua ke terbaru
                jumlah_bulan = len(data_grafik)

                warna_gradasi = px.colors.sample_colorscale(
                    ["#F8D9D3", "#F2B84B", "#C94C3B", "#795548"],
                    [
                        i / max(jumlah_bulan - 1, 1)
                        for i in range(jumlah_bulan)
                    ]
                )

                # Identifikasi pendapatan tertinggi
                indeks_tertinggi = data_grafik["Pendapatan_Jt"].idxmax()

                data_grafik["Penanda"] = [
                    "⭐" if idx == indeks_tertinggi else ""
                    for idx in data_grafik.index
                ]

                fig = go.Figure()

                # BAR CHART
                fig.add_trace(
                    go.Bar(
                        x=data_grafik["Label Bulan"],
                        y=data_grafik["Pendapatan_Jt"],
                        marker_color=warna_gradasi,
                        text=[
                            f"{nilai:.1f} Jt. {bintang}"
                            for nilai, bintang in zip(
                                data_grafik["Pendapatan_Jt"],
                                data_grafik["Penanda"]
                            )
                        ],
                        textposition="outside",
                        name="Pendapatan",
                        hovertemplate=(
                            "Bulan: %{x}<br>"
                            "Pendapatan: Rp %{customdata:,.0f}"
                            "<extra></extra>"
                        ),
                        customdata=data_grafik["Pendapatan"]
                    )
                )

                # LINE CHART DI ATAS BATANG
                fig.add_trace(
                    go.Scatter(
                        x=data_grafik["Label Bulan"],
                        y=data_grafik["Pendapatan_Jt"],
                        mode="lines+markers",
                        name="Tren Pendapatan",
                        line=dict(
                            color="#795548",
                            width=2.5
                        ),
                        marker=dict(
                            color="#FFFFFF",
                            size=8,
                            line=dict(
                                color="#795548",
                                width=2
                            )
                        ),
                        hovertemplate=(
                            "Bulan: %{x}<br>"
                            "Tren: %{y:.2f} Jt."
                            "<extra></extra>"
                        )
                    )
                )

                fig.update_layout(
                    title="Tren Pendapatan Bulanan",
                    xaxis_title="Bulan",
                    yaxis_title="Pendapatan (Rp. Jt.)",
                    height=460,
                    template="plotly_white",
                    hovermode="x unified",
                    legend=dict(
                        orientation="h",
                        yanchor="bottom",
                        y=1.02,
                        xanchor="right",
                        x=1
                    ),
                    margin=dict(
                        t=105,
                        b=45
                    )
                )

                fig.update_yaxes(
                    ticksuffix=" Jt.",
                    rangemode="tozero"
                )

            # ------------------------------------------------------
            # C. SEMUA WAKTU — LINE CHART
            # ------------------------------------------------------

            elif mode_periode == "Semua Waktu":

                data_grafik = (
                    df_grafik
                    .groupby(df_grafik["Waktu Order"].dt.to_period("M"))
                    ["Total Penjualan (Rp)"]
                    .sum()
                    .reset_index()
                )

                data_grafik.columns = ["Periode", "Pendapatan"]
                data_grafik["Periode"] = (
                    data_grafik["Periode"].dt.to_timestamp()
                )

                fig = go.Figure()

                fig.add_trace(
                    go.Scatter(
                        x=data_grafik["Periode"],
                        y=data_grafik["Pendapatan"],
                        mode="lines+markers",
                        name="Pendapatan",
                        line=dict(
                        color="#C94C3B",
                        width=3,
                        shape="spline"
                    ),
                    marker=dict(
                        color="#F2B84B",
                        size=7
                    ),
                        hovertemplate=(
                            "Bulan: %{x|%b %Y}<br>"
                            "Pendapatan: Rp %{y:,.0f}"
                            "<extra></extra>"
                        )
                    )
                )

                fig.update_layout(
                    title="Tren Pendapatan Sepanjang Waktu",
                    xaxis_title="Bulan",
                    yaxis_title="Pendapatan (Rp)",
                    hovermode="x unified",
                    height=420,
                    template="plotly_white"
                )

            # ------------------------------------------------------
            # D. TAHUNAN — BAR CHART
            # ------------------------------------------------------
            elif mode_periode == "Tahunan":

                data_grafik = (
                    df_grafik
                    .groupby(df_grafik["Waktu Order"].dt.year)
                    ["Total Penjualan (Rp)"]
                    .sum()
                    .reset_index()
                )

                data_grafik.columns = ["Tahun", "Pendapatan"]

                data_grafik["Tahun"] = (
                    data_grafik["Tahun"].astype(str)
                )

                fig = px.bar(
                    data_grafik,
                    x="Tahun",
                    y="Pendapatan",
                    text="Pendapatan",
                    title="Pendapatan per Tahun"
                )

                fig.update_traces(
                    marker_color="#C94C3B",
                    texttemplate="Rp %{y:,.0f}",
                    textposition="outside",
                    hovertemplate=(
                        "Tahun: %{x}<br>"
                        "Pendapatan: Rp %{y:,.0f}"
                        "<extra></extra>"
                    )
                )

                fig.update_layout(
                    xaxis_title="Tahun",
                    yaxis_title="Pendapatan (Rp)",
                    height=420,
                    template="plotly_white"
                )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.caption(
            f"Outlet: {outlet} | "
            f"Jenis Order: {jenis_order} | "
            f"Periode: {label_periode}"
        )


        # ==========================================
        # ANALISIS KATEGORI PRODUK PER OUTLET
        # ==========================================

        st.divider()
        st.subheader("Distribusi Kategori Produk")

        st.caption(
            "Proporsi kuantitas produk berdasarkan kategori "
            "pada masing-masing outlet."
        )

        # Ambil data produk asli, bukan hasil ekspansi kombo
        df_kategori = filtered_df[
            filtered_df["List Produk"].map(len)
            == filtered_df["List Kuantitas"].map(len)
        ][
            ["Outlet", "List Produk", "List Kuantitas"]
        ].copy()

        if not df_kategori.empty:

            # Pecah daftar produk dan kuantitas menjadi baris
            items_kategori = df_kategori.explode(
                ["List Produk", "List Kuantitas"]
            )

            items_kategori = items_kategori.rename(
                columns={
                    "List Produk": "Produk",
                    "List Kuantitas": "Qty"
                }
            )

            items_kategori["Produk"] = (
                items_kategori["Produk"]
                .astype(str)
                .str.strip()
                .str.lower()
            )

            items_kategori["Qty"] = pd.to_numeric(
                items_kategori["Qty"],
                errors="coerce"
            )

            items_kategori = items_kategori.dropna(
                subset=["Qty"]
            )

            # Klasifikasi kategori mengikuti notebook EDA
            def kategori_produk(p):

                if p.startswith("kombo"):
                    return "Kombo"

                if p.startswith("burger"):
                    return "Burger"

                if any(k in p for k in [
                    "air mineral", "teh", "tebs", "fruit tea",
                    "golda", "lemon tea", "coffee", "cool ",
                    "frutti", "fruties", "kopi"
                ]):
                    return "Minuman"

                if any(k in p for k in [
                    "roti", "snack", "cookies", "crunchy",
                    "mochi", "kacang", "kokomi", "usus", "grosir"
                ]):
                    return "Snack / Roti / Dessert"
           
                if any(k in p for k in [
                    "add on", "addon", "extra"
                ]):
                    return "Add-on / Extra"

                return "Pizza"

            items_kategori["Kategori"] = (
                items_kategori["Produk"]
                .apply(kategori_produk)
            )

            # Hitung kuantitas per outlet dan kategori
            data_kategori = (
                items_kategori
                .pivot_table(
                    index="Outlet",
                    columns="Kategori",
                    values="Qty",
                    aggfunc="sum",
                    fill_value=0
                )
            )

            # Konversi menjadi persentase
            data_kategori_persen = (
                data_kategori.div(
                    data_kategori.sum(axis=1),
                    axis=0
                ) * 100
            )

            # Ubah format menjadi long untuk Plotly
            data_kategori_plot = (
                data_kategori_persen
                .reset_index()
                .melt(
                    id_vars="Outlet",
                    var_name="Kategori",
                    value_name="Persentase"
                )
            )

            # Urutan kategori
            urutan_kategori = [
                "Pizza",
                "Minuman",
                "Kombo",
                "Burger",
                "Snack / Roti / Dessert",
                "Add-on / Extra"
            ]

            kategori_tersedia = [
                k for k in urutan_kategori
                if k in data_kategori_persen.columns
            ]

            # Warna kategori
            warna_kategori = {
                "Pizza": "#C94C3B",
                "Minuman": "#F2B84B",
                "Kombo": "#D98252",
                "Burger": "#8C9B75",
                "Snack / Roti / Dessert": "#795548",
                "Add-on / Extra": "#B7A18A"
            }

            # Label hanya ditampilkan untuk proporsi >= 5%
            data_kategori_plot["Label"] = (
                data_kategori_plot["Persentase"]
                .apply(
                    lambda x: f"{x:.1f}%" if x >= 5 else ""
                )
            )

            fig_kategori = px.bar(
                data_kategori_plot,
                x="Persentase",
                y="Outlet",
                color="Kategori",
                orientation="h",
                text="Label",
                barmode="stack",
                category_orders={
                    "Kategori": kategori_tersedia,
                    "Outlet": [
                        "Pizza Fuzta Karah",
                        "Pizza Fuzta Medokan"
                    ]
                },
                color_discrete_map=warna_kategori
            )

            fig_kategori.update_traces(
                textposition="inside",
                insidetextanchor="middle",
                hovertemplate=(
                    "Outlet: %{y}<br>"
                    "Kategori: %{fullData.name}<br>"
                    "Proporsi: %{x:.1f}%"
                    "<extra></extra>"
                )
            )

            fig_kategori.update_layout(
                xaxis_title="Proporsi Kuantitas (%)",
                yaxis_title="",
                xaxis=dict(
                    range=[0, 100],
                    ticksuffix="%"
                ),
                height=300,
                template="plotly_white",
                legend_title_text="Kategori",
                margin=dict(t=30, b=40)
            )

            st.plotly_chart(
                fig_kategori,
                use_container_width=True
            )

        else:
            st.info(
                "Tidak ada data produk untuk kategori yang dipilih."
            )


        # ==========================================
        # DISTRIBUSI UKURAN PIZZA PER OUTLET
        # ==========================================

        st.divider()
        st.subheader("Distribusi Ukuran Pizza")

        st.caption(
            "Proporsi kuantitas pizza berdasarkan ukuran "
            "Small, Medium, dan Large pada masing-masing outlet."
        )

        # Ambil data produk asli
        df_ukuran = filtered_df[
            filtered_df["List Produk"].map(len)
            == filtered_df["List Kuantitas"].map(len)
        ][
            ["Outlet", "List Produk", "List Kuantitas"]
        ].copy()

        if not df_ukuran.empty:

            # Pecah produk dan kuantitas
            items_ukuran = df_ukuran.explode(
                ["List Produk", "List Kuantitas"]
            )

            items_ukuran = items_ukuran.rename(
                columns={
                    "List Produk": "Produk",
                    "List Kuantitas": "Qty"
                }
            )

            items_ukuran["Produk"] = (
                items_ukuran["Produk"]
                .astype(str)
                .str.strip()
                .str.lower()
            )

            items_ukuran["Qty"] = pd.to_numeric(
                items_ukuran["Qty"],
                errors="coerce"
            )

            items_ukuran = items_ukuran.dropna(
                subset=["Qty"]
            )

            # Identifikasi produk pizza berdasarkan kategori EDA
            items_ukuran["Kategori"] = (
                items_ukuran["Produk"]
                .apply(kategori_produk)
            )

            # Ambil ukuran S, M, L hanya untuk produk pizza
            items_ukuran["Ukuran"] = np.where(
                (
                    (items_ukuran["Kategori"] == "Pizza")
                    &
                    (items_ukuran["Produk"].str.contains(
                        r"\s(?:s|m|l)$",
                        regex=True
                    ))
                ),
                items_ukuran["Produk"].str[-1].str.upper(),
                None
            )

            data_ukuran = (
                items_ukuran
                .dropna(subset=["Ukuran"])
                .pivot_table(
                    index="Outlet",
                    columns="Ukuran",
                    values="Qty",
                    aggfunc="sum",
                    fill_value=0
                )
                .reindex(columns=["S", "M", "L"], fill_value=0)
            )

            if not data_ukuran.empty:

                # Hitung persentase berdasarkan total pizza berukuran S/M/L
                data_ukuran_persen = (
                    data_ukuran.div(
                        data_ukuran.sum(axis=1),
                        axis=0
                    ) * 100
                )

                data_ukuran_plot = (
                    data_ukuran_persen
                    .reset_index()
                    .melt(
                        id_vars="Outlet",
                        var_name="Ukuran",
                        value_name="Persentase"
                    )
                )

                data_ukuran_plot["Label"] = (
                    data_ukuran_plot["Persentase"]
                    .apply(
                        lambda x: f"{x:.1f}%" if x >= 5 else ""
                    )
                )

                warna_ukuran = {
                    "S": "#F2B84B",
                    "M": "#E98245",
                    "L": "#C94C3B"
                }

                fig_ukuran = px.bar(
                    data_ukuran_plot,
                    x="Persentase",
                    y="Outlet",
                    color="Ukuran",
                    orientation="h",
                    text="Label",
                    barmode="stack",
                    category_orders={
                        "Ukuran": ["S", "M", "L"],
                        "Outlet": [
                            "Pizza Fuzta Karah",
                            "Pizza Fuzta Medokan"
                        ]
                    },
                    color_discrete_map=warna_ukuran
                )

                fig_ukuran.update_traces(
                    textposition="inside",
                    insidetextanchor="middle",
                    hovertemplate=(
                        "Outlet: %{y}<br>"
                        "Ukuran: %{fullData.name}<br>"
                        "Proporsi: %{x:.1f}%"
                        "<extra></extra>"
                    )
                )

                fig_ukuran.update_layout(
                    xaxis_title="Proporsi Kuantitas (%)",
                    yaxis_title="",
                    xaxis=dict(
                        range=[0, 100],
                        ticksuffix="%"
                    ),
                    height=300,
                    template="plotly_white",
                    legend_title_text="Ukuran Pizza",
                    margin=dict(t=30, b=40)
                )

                st.plotly_chart(
                    fig_ukuran,
                    use_container_width=True
                )

            else:
                st.info(
                    "Tidak ada data ukuran pizza untuk ditampilkan."
                )

        else:
            st.info(
                "Tidak ada data produk untuk ditampilkan."
            )

        # ==========================================
        # TOP 5 PRODUK BERDASARKAN KUANTITAS
        # ==========================================

        st.divider()

        col_judul_top5, col_pilihan_top5 = st.columns(
            [0.75, 0.25],
            vertical_alignment="center"
        )

        with col_judul_top5:
            st.subheader("Top 5 Produk")

        with col_pilihan_top5:
            pilihan_top5 = st.selectbox(
                "Metrik",
                ["Kuantitas", "Pendapatan"],
                label_visibility="collapsed",
                key="pilihan_top5"
            )

    
        # ==========================================
        # TOP 5 PRODUK DINAMIS
        # ==========================================

        if pilihan_top5 == "Kuantitas":

            kolom_nilai = "Qty Analisis"

            judul_grafik = (
                "5 Produk dengan Kuantitas Penjualan Tertinggi"
            )

            label_sumbu = "Total Kuantitas Terjual"

            format_teks = "%{x:,.0f}"

            format_hover = (
                "Produk: %{y}<br>"
                "Kuantitas: %{x:,.0f} unit"
                "<extra></extra>"
            )

            data_top5 = (
                df_detail_produk
                .groupby("Produk Analisis")[kolom_nilai]
                .sum()
                .reset_index()
            )

        else:

            kolom_nilai = "Pendapatan Analisis"

            judul_grafik = (
                "5 Produk dengan Estimasi Pendapatan Tertinggi"
            )

            label_sumbu = "Estimasi Pendapatan (Rp)"

            format_teks = "Rp %{x:,.0f}"

            format_hover = (
                "Produk: %{y}<br>"
                "Estimasi Pendapatan: Rp %{x:,.0f}"
                "<extra></extra>"
            )

            data_top5 = (
                df_detail_produk
                .dropna(subset=[kolom_nilai])
                .groupby("Produk Analisis")[kolom_nilai]
                .sum()
                .reset_index()
            )

        if data_top5.empty:

            st.info("Belum ada data produk untuk ditampilkan.")

        else:

            data_top5 = (
                data_top5
                .sort_values(
                    kolom_nilai,
                    ascending=False
                )
                .head(5)
            )

            data_top5["Nama Produk"] = (
                data_top5["Produk Analisis"].str.title()
            )

            fig_top5 = px.bar(
                data_top5.sort_values(
                    kolom_nilai,
                    ascending=True
                ),
                x=kolom_nilai,
                y="Nama Produk",
                orientation="h",
                text=kolom_nilai,
                title=judul_grafik
            )

            warna_top5 = [
        "#795548",   # Cokelat
        "#8C9B75",  # Hijau
        "#F2B84B",  # Kuning
        "#E98245",  # Oranye
        "#C94C3B"  # Merah
        ]

            fig_top5.update_traces(
                marker_color=warna_top5,
                texttemplate=format_teks,
                textposition="outside",
                hovertemplate=format_hover
            )

            # Memberikan ruang untuk label nilai di ujung batang
            nilai_maksimum = data_top5[kolom_nilai].max()

            fig_top5.update_xaxes(
                range=[0, nilai_maksimum * 1.25]
            )

            fig_top5.update_layout(
                xaxis_title=label_sumbu,
                yaxis_title="",
                height=420,
                template="plotly_white"
            )

            st.plotly_chart(
                fig_top5,
                use_container_width=True
            )


    with tab_clusters:
        st.subheader("Pengelompokan Produk")
        st.caption("Lihat kelompok produk dan tindakan sederhana yang bisa dipertimbangkan.")

        try: 
            df_stage, df_harga_stage, df_combo_stage = load_staging(engine)
            df_stage["Waktu Order"] = pd.to_datetime(
                df_stage["Waktu Order"], errors="coerce"
            )

            order_stage = (
                df_stage["Jenis Order"]
                .fillna("")
                .astype(str)
                .str.strip()
                .str.lower()
            )

            # Filter jenis order
            if jenis_order == "Offline":
                df_stage = df_stage[
                    order_stage.isin(["bungkus", "lainnya", "free table"])
                ].copy()

            elif jenis_order == "Ojek Online":
                df_stage = df_stage[
                    order_stage.str.startswith("ojek online")
                    | order_stage.isin(["grab", "gofood", "shopee food", "shopeefood"])
                ].copy()

            elif jenis_order == "Grab":
                df_stage = df_stage[
                    order_stage.isin(["grab", "ojek online - grab"])
                ].copy()

            elif jenis_order == "GoFood":
                df_stage = df_stage[
                    order_stage.isin(["gofood", "ojek online - gofood"])
                ].copy()

            elif jenis_order == "ShopeeFood":
                df_stage = df_stage[
                    order_stage.isin([
                        "shopee food",
                        "shopeefood",
                        "ojek online - shopee food"
                    ])
                ].copy()

            # Filter outlet
            if outlet == "Karah":
                df_stage = df_stage[
                    df_stage["Outlet"].astype(str).str.contains(
                        "Karah", case=False, na=False
                    )
                ].copy()

            elif outlet == "Medokan":
                df_stage = df_stage[
                    df_stage["Outlet"].astype(str).str.contains(
                        "Medokan", case=False, na=False
                    )
                ].copy()

            # Filter periode clustering mengikuti periode dashboard
            if mode_periode == "Harian":
                df_stage = df_stage[
                    (df_stage["Waktu Order"].dt.date >= tanggal_mulai)
                    & (df_stage["Waktu Order"].dt.date <= tanggal_akhir)
                ].copy()

            elif mode_periode == "Bulanan":
                df_stage = df_stage[
                    (df_stage["Waktu Order"].dt.year == int(tahun_terpilih))
                    & (df_stage["Waktu Order"].dt.month.isin(nomor_bulan_terpilih))
                ].copy()

            elif mode_periode == "Tahunan":
                df_stage = df_stage[
                    df_stage["Waktu Order"].dt.year.isin(tahun_terpilih)
                ].copy()

            # Mode Semua: tidak ada filter tanggal tambahan
            # Pastikan data yang masuk hanya periode terpilih
            df_stage = df_stage.dropna(subset=["Waktu Order"]).copy()

            # Data aktual dan dummy diperlakukan sama untuk pengujian
            df_stage = df_stage.copy()

            if df_stage.empty:
                st.warning("Belum ada transaksi pada pilihan filter ini. Coba pilih periode atau outlet lain.")
            else:
                with st.spinner("Sedang membaca pola penjualan produk..."):
                    hasil_cluster, pesan_cluster = build_clustering(df_stage, df_harga_stage, df_combo_stage)

                if pesan_cluster:
                    st.warning(pesan_cluster)
                elif hasil_cluster is not None:
                    fit_cluster = hasil_cluster["fit"].copy()
                    hasil_produk = hasil_cluster["hasil"].copy()
                    total_produk = len(fit_cluster)
                    total_ikut = len(hasil_produk)
                    total_kelompok = int(hasil_cluster["k"])
                    total_belum = int((fit_cluster["ikut_klaster"] == 0).sum())

                    st.markdown("#### Ringkasan")
                    k1, k2, k3 = st.columns(3)
                    k1.metric("Total produk", f"{total_produk}")
                    k2.metric("Produk dalam kelompok", f"{total_ikut}")
                    k3.metric("Kelompok produk", f"{total_kelompok}")
                    st.caption(
                        f"Periode transaksi: {df_stage['Waktu Order'].min():%d %b %Y} – "
                        f"{df_stage['Waktu Order'].max():%d %b %Y}"
                    )

                    st.markdown("#### Jumlah produk di setiap kelompok")
                    dist = (
                        hasil_produk.groupby("nama_kelompok")
                        .size().reset_index(name="Jumlah Produk")
                        .sort_values("Jumlah Produk", ascending=True)
                    )
                    
                    fig_dist = px.bar(
                        dist,
                        x="Jumlah Produk",
                        y="nama_kelompok",
                        orientation="h",
                        text="Jumlah Produk",
                        color="nama_kelompok",
                        color_discrete_map={
                            "Penjualan Relatif Tinggi": "#D97843",
                            "Penjualan Relatif Rendah": "#4C9F70",
                            "Dominan Pesanan Online": "#4285C5",
                            "Sering Dibeli Sendiri": "#A78BFA",
                            "Banyak Terjual Lewat Paket": "#D65D8A",
                            "Menunjukkan Kenaikan": "#E6B84A"
                        }
                    )

                    fig_dist.update_layout(
                        showlegend=False, xaxis_title="Jumlah produk",
                        yaxis_title="", height=max(250, 48 * len(dist)),
                        margin=dict(l=10, r=20, t=10, b=10),
                        template="plotly_dark"
                    )
                    fig_dist.update_traces(textposition="outside", cliponaxis=False)
                    st.plotly_chart(fig_dist, use_container_width=True)

                    st.markdown("#### Kenali kelompok produk")
                    jumlah_kolom = min(3, total_kelompok)
                    kartu = st.columns(jumlah_kolom)
                    for idx, (cluster_id, part) in enumerate(hasil_produk.groupby("kelompok", sort=True)):
                        with kartu[idx % jumlah_kolom]:
                            st.markdown(f"**{part['nama_kelompok'].iloc[0]}**")
                            st.metric("Jumlah produk", len(part))
                      
                            # Top 5 produk berdasarkan jumlah terjual
                            top_produk = (
                                part[["qty_total"]]
                                .sort_values("qty_total", ascending=False)
                                .head(5)
                                .reset_index()
                            )

                            top_produk.columns = ["Nama Produk", "Jumlah Terjual"]

                            st.caption("Top 5 produk")
                            st.dataframe(
                                top_produk,
                                use_container_width=True,
                                hide_index=True
                            )
                            nama = str(part["nama_kelompok"].iloc[0]).lower()
                            if "tinggi" in nama:
                                penjelasan = "Produk yang banyak terjual. Jaga ketersediaan stoknya."
                            elif "paket" in nama or "kombo" in nama:
                                penjelasan = "Produk yang sering terjual melalui paket. Evaluasi paket yang memuat produk ini."
                            elif "online" in nama:
                                penjelasan = "Produk yang banyak dipesan secara online. Pastikan tampilannya menarik di aplikasi."
                            elif "sendiri" in nama:
                                penjelasan = "Produk yang sering dibeli satuan. Pertahankan kualitas dan ketersediaannya."
                            elif "kenaikan" in nama or "meningkat" in nama:
                                penjelasan = "Penjualannya menunjukkan kenaikan. Pantau agar stok tetap cukup."
                            else:
                                penjelasan = "Penjualannya relatif lebih sedikit. Tinjau kembali menu dan minat pelanggan."
                            st.caption(penjelasan)

                    st.markdown("#### Saran yang bisa dilakukan")
                    nama_kelompok = hasil_produk["nama_kelompok"].astype(str).str.lower()
                    aksi = []
                    if nama_kelompok.str.contains("tinggi").any():
                        aksi.append(("Jaga ketersediaan", "Periksa stok produk yang paling banyak terjual."))
                    if nama_kelompok.str.contains("paket|kombo").any():
                        aksi.append(("Evaluasi paket", "Tinjau paket yang paling sering dibeli dan kesesuaian harganya."))
                    if nama_kelompok.str.contains("rendah").any():
                        aksi.append(("Tinjau produk", "Periksa kembali produk yang penjualannya relatif rendah."))
                    if nama_kelompok.str.contains("kenaikan|meningkat").any():
                        aksi.append(("Pantau kenaikan", "Perhatikan apakah kenaikan penjualan berlangsung konsisten."))
                    if not aksi:
                        aksi.append(("Pantau penjualan", "Periksa kembali perkembangan penjualan setiap kelompok secara berkala."))
                    for judul, uraian in aksi:
                        st.markdown(f"- **{judul}:** {uraian}")

                    st.markdown("#### Daftar produk")
                    cari = st.text_input("Cari nama produk", key="cari_produk_cluster")
                    opsi_kelompok = ["Semua kelompok"] + sorted(hasil_produk["nama_kelompok"].dropna().unique().tolist())
                    filter_kelompok = st.selectbox("Tampilkan", opsi_kelompok, key="filter_kelompok_cluster")
                    tabel = hasil_produk.copy()
                    tabel.index = tabel.index.astype(str)
                    tabel.index.name = "Nama Produk"
                    if cari.strip():
                        tabel = tabel[tabel.index.str.contains(cari.strip(), case=False, na=False)]
                    if filter_kelompok != "Semua kelompok":
                        tabel = tabel[tabel["nama_kelompok"] == filter_kelompok]
                    tabel_tampil = tabel.reset_index().rename(columns={
                        "nama_kelompok": "Kelompok produk",
                        "qty_total": "Jumlah terjual"
                    })
                    st.dataframe(
                        tabel_tampil[["Nama Produk", "Kelompok produk", "Jumlah terjual"]],
                        use_container_width=True, hide_index=True
                    )

                    if total_belum:
                        with st.expander(f"Mengapa {total_belum} produk belum masuk kelompok?"):
                            belum = fit_cluster[fit_cluster["ikut_klaster"] == 0].copy()
                            belum.index = belum.index.astype(str)
                            belum.index.name = "Nama Produk"
                            belum_tampil = belum.reset_index().rename(columns={
                                "qty_total": "Jumlah terjual",
                                "hari_terjual": "Hari terjual",
                                "alasan_dikecualikan": "Alasan"
                            })
                            st.caption("Produk ini belum memiliki cukup riwayat penjualan untuk dikenali polanya. Ini bukan berarti produknya buruk.")
                            st.dataframe(
                                belum_tampil[["Nama Produk", "Jumlah terjual", "Hari terjual", "Alasan"]],
                                use_container_width=True, hide_index=True
                            )
        except Exception as err_cluster:
            st.error(f"Pengelompokan produk belum dapat ditampilkan: {err_cluster}")
            st.caption("Pastikan tabel sumber transaksi dan harga tersedia serta dapat diakses.")


    # ==========================================================
    # TAB 3 — CHATBOT OWNER
    # ==========================================================
    with tab_chatbot:
        st.markdown("## 🤖 Pizza Fuzta Assistant")
        st.caption("Asisten bisnis untuk membantu Owner memahami performa dan operasional Pizza Fuzta.")
        st.markdown("""<style>
        .chat-hero{background:linear-gradient(120deg,#fff4f1,#fff9f4);border:1px solid #f4d8d1;border-radius:18px;padding:22px;margin:8px 0 18px 0}
        .chat-chip{background:#fff;border:1px solid #f0d9d2;border-radius:12px;padding:12px 14px;color:#73352d;font-size:13px}
        </style>""", unsafe_allow_html=True)
        st.markdown('<div class="chat-hero"><h3>Halo, Owner! 👋</h3><p>Saya Pizza Fuzta Assistant. Tanyakan informasi penjualan, stok, menu, atau insight bisnis Anda.</p><small>● Asisten siap digunakan jika endpoint API sudah dikonfigurasi.</small></div>', unsafe_allow_html=True)
        suggestions = ["Bagaimana perkembangan penjualan bulan ini?", "Apakah stok bahan baku masih aman?", "Menu apa yang paling sering dibeli?", "Outlet mana dengan penjualan tertinggi?"]
        scols = st.columns(4)
        for i, question in enumerate(suggestions):
            with scols[i]:
                if st.button(question, key=f"chat_suggestion_{i}", use_container_width=True):
                    st.session_state.pf_chat_input = question
        if "pf_chat_history" not in st.session_state:
            st.session_state.pf_chat_history = []
        for msg in st.session_state.pf_chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        prompt = st.chat_input("Tanyakan apa saja tentang bisnis Pizza Fuzta...")
        if st.session_state.get("pf_chat_input"):
            prompt = st.session_state.pop("pf_chat_input")
        if prompt:
            st.session_state.pf_chat_history.append({"role":"user","content":prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            api_url = os.getenv("CHATBOT_API_URL", "http://127.0.0.1:8000").strip()
            api_key = os.getenv("CHATBOT_API_KEY", "").strip()
            if not api_key:
                answer = "CHATBOT_API_KEY belum diisi pada file .env utama."
            else:
                try:
                    import requests
                    # Jalankan FastAPI otomatis jika belum aktif (lokal).
                    parsed = __import__("urllib.parse", fromlist=["urlparse"]).urlparse(api_url)
                    api_host = parsed.hostname or "127.0.0.1"
                    api_port = parsed.port or 8000
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                        api_running = sock.connect_ex((api_host, api_port)) == 0
                    if not api_running and api_host in {"127.0.0.1", "localhost"}:
                        log_path = PROJECT_ROOT / "chatbot" / "chatbot_api.log"
                        log_file = open(log_path, "a", encoding="utf-8")
                        subprocess.Popen(
                            [sys.executable, "-m", "uvicorn", "app.api:app", "--host", api_host, "--port", str(api_port)],
                            cwd=str(PROJECT_ROOT / "chatbot"),
                            stdout=log_file, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                        )
                        for _ in range(30):
                            time.sleep(0.5)
                            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                                if sock.connect_ex((api_host, api_port)) == 0:
                                    break
                    with st.spinner("Pizza Fuzta Assistant sedang berpikir..."):
                        response = requests.post(
                            api_url.rstrip("/") + "/chat",
                            headers={"X-API-Key": api_key},
                            json={"message": prompt, "history": st.session_state.pf_chat_history[:-1]},
                            timeout=90
                        )
                        response.raise_for_status()
                        payload = response.json()
                        answer = payload.get("response", "Maaf, belum ada jawaban dari chatbot.")
                except Exception as err:
                    answer = f"Chatbot belum dapat dihubungi: {err}. Periksa chatbot_api.log."
            st.session_state.pf_chat_history.append({"role":"assistant","content":answer})
            with st.chat_message("assistant"):
                st.markdown(answer)
        if st.button("Bersihkan percakapan", key="clear_pf_chat"):
            st.session_state.pf_chat_history = []
            st.rerun()

    # ==========================================================
    # TAB 4 — FORECASTING BiLSTM
    # ==========================================================
    with tab_forecast:
        st.markdown("## 📈 Forecasting Penjualan")
        st.caption("Prediksi omzet harian menggunakan model BiLSTM yang telah dilatih untuk masing-masing outlet.")
        fc_days = st.select_slider("Horizon prediksi", options=[7, 14, 21, 30], value=7, key="pf_fc_days")
        try:
            from pathlib import Path as _Path
            import sys as _sys
            _forecast_src = str(BASE_DIR / "forecasting_engine")
            if _forecast_src not in _sys.path:
                _sys.path.insert(0, _forecast_src)
            from src.forecasting import forecast_omzet
            with st.spinner("Memuat model dan menghitung prediksi..."):
                q_fc = """
                    SELECT DATE(order_time) AS tanggal, outlet,
                           SUM(total_sales) AS total_sales
                    FROM mart.vw_chatbot_transactions
                    WHERE order_time IS NOT NULL
                    GROUP BY DATE(order_time), outlet
                    ORDER BY outlet, tanggal
                """
                with engine.connect() as conn:
                    df_fc_source = pd.read_sql_query(q_fc, conn)
                df_fc_source["tanggal"] = pd.to_datetime(df_fc_source["tanggal"], errors="coerce")
                df_fc_source["total_sales"] = pd.to_numeric(df_fc_source["total_sales"], errors="coerce")
                df_fc_source = df_fc_source.dropna(subset=["tanggal", "total_sales"])
                if df_fc_source.empty:
                    st.warning("Data transaksi_real belum tersedia untuk forecasting.")
                else:
                    fc, imputed = forecast_omzet(df_fc_source, n_days=int(fc_days))
                    fc["tanggal"] = pd.to_datetime(fc["tanggal"])
                    for outlet_name in ["Pizza Fuzta Karah", "Pizza Fuzta Medokan"]:
                        part = fc[fc["outlet"] == outlet_name].copy()
                        if part.empty:
                            continue
                        total = float(part["forecast_total_sales"].sum())
                        average = float(part["forecast_total_sales"].mean())
                        st.markdown(f"### {outlet_name}")
                        m1, m2 = st.columns(2)
                        m1.metric("Rata-rata prediksi / hari", format_rupiah(average))
                        m2.metric(f"Total prediksi {fc_days} hari", format_rupiah(total))
                        fig_fc = go.Figure()
                        hist = df_fc_source[df_fc_source["outlet"] == outlet_name].sort_values("tanggal").tail(30)
                        fig_fc.add_trace(go.Scatter(x=hist["tanggal"], y=hist["total_sales"], mode="lines+markers", name="Aktual", line=dict(color="#3478D4", width=3)))
                        fig_fc.add_trace(go.Scatter(x=part["tanggal"], y=part["forecast_total_sales"], mode="lines+markers", name="Prediksi BiLSTM", line=dict(color="#D94B45", width=3, dash="dash")))
                        fig_fc.update_layout(height=360, margin=dict(l=10,r=10,t=25,b=10), template="plotly_white", yaxis_title="Omzet (Rp)", xaxis_title="Tanggal", legend=dict(orientation="h",y=1.12))
                        st.plotly_chart(fig_fc, use_container_width=True)
                    with st.expander("Lihat tabel hasil prediksi"):
                        tampil_fc = fc.copy()
                        tampil_fc["forecast_total_sales"] = tampil_fc["forecast_total_sales"].map(format_rupiah)
                        st.dataframe(tampil_fc.rename(columns={"tanggal":"Tanggal","outlet":"Outlet","forecast_total_sales":"Prediksi Omzet"}), use_container_width=True, hide_index=True)
                    st.caption("Model menggunakan data historis per outlet. Nilai prediksi bukan omzet aktual.")
        except Exception as err_fc:
            st.error(f"Forecasting belum dapat ditampilkan: {err_fc}")
            st.info("Pastikan folder forecasting_engine/models tersedia dan dependensi TensorFlow telah terpasang.")

    # ==========================================================
    # TAB 5 — SENTIMENT ANALYSIS
    # ==========================================================
    with tab_sentimen:
        st.markdown("## 💬 Analisis Sentimen Pelanggan")
        st.caption("Ringkasan sentimen dari ulasan pelanggan Pizza Fuzta.")
        try:
            q_sent = """
                SELECT cc.comment_id, cc.comment_text, cc.comment_date,
                       cc.outlet_name, cs.sentiment_label, cs.confidence
                FROM mart.customer_comments cc
                JOIN mart.comment_sentiment cs ON cs.comment_id = cc.comment_id
                WHERE cc.comment_date IS NOT NULL
                ORDER BY cc.comment_date DESC
            """
            with engine.connect() as conn:
                df_sent = pd.read_sql_query(q_sent, conn)
            if df_sent.empty:
                st.info("Belum ada hasil analisis sentimen di tabel comment_sentiment. Jalankan worker sentiment terlebih dahulu agar ulasan diproses model.")
            else:
                df_sent["comment_date"] = pd.to_datetime(df_sent["comment_date"], errors="coerce")
                labels = {"positive":"Positif", "neutral":"Netral", "negative":"Negatif", "positif":"Positif", "netral":"Netral", "negatif":"Negatif"}
                df_sent["Sentimen"] = df_sent["sentiment_label"].astype(str).str.lower().map(labels).fillna(df_sent["sentiment_label"].astype(str).str.title())
                s1, s2 = st.columns(2)
                with s1:
                    dmin = df_sent["comment_date"].min().date()
                    dmax = df_sent["comment_date"].max().date()
                    date_range = st.date_input("Rentang tanggal ulasan", value=(dmin,dmax), min_value=dmin, max_value=dmax, key="pf_sent_dates")
                with s2:
                    outlets = ["Semua outlet"] + sorted(df_sent["outlet_name"].dropna().astype(str).unique().tolist())
                    sent_outlet = st.selectbox("Outlet", outlets, key="pf_sent_outlet")
                filtered_sent = df_sent.copy()
                if isinstance(date_range, (tuple,list)) and len(date_range)==2:
                    filtered_sent = filtered_sent[(filtered_sent["comment_date"].dt.date >= date_range[0]) & (filtered_sent["comment_date"].dt.date <= date_range[1])]
                if sent_outlet != "Semua outlet":
                    filtered_sent = filtered_sent[filtered_sent["outlet_name"] == sent_outlet]
                counts = filtered_sent["Sentimen"].value_counts()
                total_comments = len(filtered_sent)
                positive = int(counts.get("Positif",0)); neutral = int(counts.get("Netral",0)); negative = int(counts.get("Negatif",0))
                pct = lambda n: (n/total_comments*100) if total_comments else 0
                k1,k2,k3,k4 = st.columns(4)
                k1.metric("Total ulasan", f"{total_comments:,}".replace(",","."))
                k2.metric("Positif", f"{pct(positive):.1f}%", f"{positive} ulasan")
                k3.metric("Netral", f"{pct(neutral):.1f}%", f"{neutral} ulasan")
                k4.metric("Negatif", f"{pct(negative):.1f}%", f"{negative} ulasan")
                left,right = st.columns([1,1])
                with left:
                    df_pie = pd.DataFrame({"Sentimen": ["Positif", "Netral", "Negatif"], "Jumlah": [positive, neutral, negative]})
                    pie = px.pie(df_pie, names="Sentimen", values="Jumlah", hole=0.58, color="Sentimen", color_discrete_map={"Positif": "#42B883", "Netral": "#F2B84B", "Negatif": "#E45B68"})
                    pie.update_layout(height=330, margin=dict(l=5,r=5,t=15,b=5), showlegend=True)
                    st.plotly_chart(pie, use_container_width=True)
                with right:
                    dist = pd.DataFrame({"Sentimen":["Positif","Netral","Negatif"],"Jumlah":[positive,neutral,negative]})
                    bar = px.bar(dist,x="Sentimen",y="Jumlah",color="Sentimen",text="Jumlah",color_discrete_map={"Positif":"#42B883","Netral":"#F2B84B","Negatif":"#E45B68"})
                    bar.update_layout(height=330,showlegend=False,template="plotly_white",margin=dict(l=5,r=5,t=15,b=5))
                    st.plotly_chart(bar,use_container_width=True)
                def top_terms(frame, sentiment, n=5):
                    subset=frame[frame["Sentimen"]==sentiment].copy()
                    if subset.empty: return subset
                    subset["comment_text"]=subset["comment_text"].fillna("").astype(str)
                    return subset.sort_values("confidence",ascending=False).head(n)
                poscol,negcol=st.columns(2)
                with poscol:
                    st.markdown("#### 👍 Contoh ulasan positif")
                    for _,row in top_terms(filtered_sent,"Positif").iterrows():
                        st.success(str(row["comment_text"])[:260])
                with negcol:
                    st.markdown("#### 👎 Contoh ulasan negatif")
                    for _,row in top_terms(filtered_sent,"Negatif").iterrows():
                        st.error(str(row["comment_text"])[:260])
                with st.expander("Lihat seluruh data sentimen"):
                    st.dataframe(filtered_sent[["comment_date","outlet_name","comment_text","Sentimen","confidence"]].rename(columns={"comment_date":"Tanggal","outlet_name":"Outlet","comment_text":"Ulasan","confidence":"Confidence"}), use_container_width=True, hide_index=True)
                st.caption("Dashboard menampilkan hasil prediksi yang sudah tersimpan di tabel comment_sentiment oleh model ensemble.")
        except Exception as err_sent:
            st.error(f"Data sentimen belum dapat dimuat: {err_sent}")
            st.info("Pastikan tabel mart.customer_comments dan mart.comment_sentiment tersedia.")

except Exception as e:
    st.error(f"Terjadi kesalahan: {e}")
