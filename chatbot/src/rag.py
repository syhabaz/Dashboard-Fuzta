
import logging

import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

MIN_LIMIT = 1
MAX_LIMIT = 50

DEFAULT_FORECAST_DAYS = 7
MAX_FORECAST_DAYS = 30

VALID_SENTIMENT_TYPES = [
    "summary",
    "outlet",
    "trend",
    "comments"
]

VALID_SENTIMENT_PERIODS = [
    "day",
    "week",
    "month",
    "year"
]

VALID_SENTIMENT_LABELS = [
    "positive",
    "negative",
    "neutral"
]


# ============================================================
# 2. VALIDATION HELPERS
# ============================================================

def validate_params(params=None):
    """
    Memastikan parameter retrieval berupa dictionary.
    """

    if params is None:
        return {}

    if not isinstance(params, dict):
        raise ValueError(
            "Parameter retrieval harus berupa dictionary."
        )

    return params


def validate_limit(limit=10):
    """
    Memvalidasi jumlah data yang ingin ditampilkan.
    """

    if isinstance(limit, bool):
        raise ValueError(
            "limit harus berupa integer."
        )

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise ValueError(
            "limit harus berupa angka integer."
        ) from None

    if not MIN_LIMIT <= limit <= MAX_LIMIT:
        raise ValueError(
            f"limit harus antara {MIN_LIMIT} sampai {MAX_LIMIT}."
        )

    return limit


def validate_forecast_days(n_days=DEFAULT_FORECAST_DAYS):
    """
    Memvalidasi jumlah hari forecasting.
    """

    if isinstance(n_days, bool):
        raise ValueError(
            "n_days harus berupa integer."
        )

    try:
        n_days = int(n_days)
    except (TypeError, ValueError):
        raise ValueError(
            "n_days harus berupa angka integer."
        ) from None

    if not 1 <= n_days <= MAX_FORECAST_DAYS:
        raise ValueError(
            f"n_days harus antara 1 sampai {MAX_FORECAST_DAYS}."
        )

    return n_days


def validate_optional_string(value, parameter_name):
    """
    Memvalidasi parameter string opsional.
    """

    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError(
            f"{parameter_name} harus berupa teks."
        )

    value = value.strip()

    if not value:
        return None

    if len(value) > 150:
        raise ValueError(
            f"{parameter_name} terlalu panjang."
        )

    return value


# ============================================================
# 3. FORMAT DATAFRAME MENJADI KONTEN RAG
# ============================================================

def format_dataframe(df, title=None):
    """
    Mengubah DataFrame menjadi teks agar dapat digunakan
    sebagai konteks oleh LLM.
    """

    if df is None:
        return "Data tidak ditemukan."

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Data yang diberikan harus berupa pandas DataFrame."
        )

    if df.empty:
        return "Data tidak ditemukan."

    result = df.to_string(
        index=False
    )

    if title:
        result = f"{title}\n{result}"

    return result


# ============================================================
# 4. FORMAT DICTIONARY MENJADI KONTEN RAG
# ============================================================

def format_dictionary(data, title=None):
    """
    Mengubah dictionary menjadi teks.
    """

    if data is None or not data:
        return "Informasi tidak ditemukan."

    if not isinstance(data, dict):
        raise TypeError(
            "Data yang diberikan harus berupa dictionary."
        )

    lines = []

    if title:
        lines.append(title)

    for key, value in data.items():
        lines.append(f"{key}: {value}")

    return "\n".join(lines)


# ============================================================
# 5. STRUKTUR HASIL RETRIEVAL
# ============================================================

def create_context(
    intent,
    content,
    source=None
):
    """
    Membuat struktur konteks hasil retrieval.
    """

    if not isinstance(intent, str) or not intent.strip():
        raise ValueError(
            "Intent harus berupa teks."
        )

    if not isinstance(content, str):
        raise ValueError(
            "Content konteks harus berupa teks."
        )

    return {
        "intent": intent,
        "source": source,
        "content": content
    }


# ============================================================
# 6. GABUNGKAN HASIL RETRIEVAL MENJADI KONTEKS LLM
# ============================================================

def combine_context(contexts):
    """
    Menggabungkan beberapa hasil retrieval
    menjadi satu konteks untuk LLM.
    """

    if not contexts:
        return "Tidak ada informasi relevan yang ditemukan."

    if not isinstance(contexts, list):
        raise ValueError(
            "Contexts harus berupa list."
        )

    sections = []

    for index, context in enumerate(contexts, start=1):

        if not isinstance(context, dict):
            raise ValueError(
                f"Context ke-{index} harus berupa dictionary."
            )

        source = context.get("source") or "Sumber tidak diketahui"
        content = context.get("content")

        if not isinstance(content, str):
            raise ValueError(
                f"Content context ke-{index} tidak valid."
            )

        section = (
            f"Sumber: {source}\n"
            f"Informasi:\n{content}"
        )

        sections.append(section)

    return "\n\n".join(sections)


# ============================================================
# 7. RETRIEVAL DATA PIZZA FUZTA
# ============================================================

def retrieve_context(intent, params=None):
    """
    Mengambil data aktual berdasarkan intent pengguna.

    Intent yang didukung:

    SALES:
    - sales_today
    - sales_month
    - branch_sales
    - sales_latest_date

    INVENTORY:
    - stock_status
    - stock_summary

    PRODUCT ANALYSIS:
    - top_products
    - rare_products
    - best_sellers_month

    FORECASTING:
    - forecast

    SENTIMENT ANALYSIS:
    - comment_sentiment_analysis
    """

    params = validate_params(params)

    if not isinstance(intent, str) or not intent.strip():
        raise ValueError(
            "Intent harus berupa teks."
        )

    intent = intent.strip().lower()

    logger.info(
        "Memulai retrieval untuk intent: %s",
        intent
    )

    # ========================================================
    # A. SALES
    # ========================================================

    if intent == "sales_today":

        from src.sales import get_sales_today

        branch_name = validate_optional_string(
            params.get("branch_name"),
            "branch_name"
        )

        df = get_sales_today(
            branch_name=branch_name
        )

        content = format_dataframe(
            df,
            title="Data Penjualan Hari Ini"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Sales"
        )

    elif intent == "sales_month":

        from src.sales import get_sales_month

        branch_name = validate_optional_string(
            params.get("branch_name"),
            "branch_name"
        )

        df = get_sales_month(
            branch_name=branch_name
        )

        content = format_dataframe(
            df,
            title="Data Penjualan Bulan Ini"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Sales"
        )

    elif intent == "branch_sales":

        from src.sales import get_branch_sales

        df = get_branch_sales()

        content = format_dataframe(
            df,
            title="Perbandingan Penjualan Antar Outlet"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Sales"
        )

    elif intent == "sales_latest_date":

        from src.sales import (
            get_latest_sales_date,
            get_sales_latest_date
        )

        latest_date = get_latest_sales_date()

        df = get_sales_latest_date()

        content = (
            f"Tanggal penjualan terakhir: {latest_date}\n\n"
            + format_dataframe(
                df,
                title="Penjualan pada Tanggal Terakhir"
            )
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Sales"
        )

    # ========================================================
    # B. INVENTORY
    # ========================================================

    elif intent == "stock_status":

        from src.inventory import get_stock_status

        branch_name = validate_optional_string(
            params.get("branch_name"),
            "branch_name"
        )

        ingredient_name = validate_optional_string(
            params.get("ingredient_name"),
            "ingredient_name"
        )

        df = get_stock_status(
            branch_name=branch_name,
            ingredient_name=ingredient_name
        )

        content = format_dataframe(
            df,
            title="Status Stok Bahan Baku"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Inventory"
        )

    elif intent == "stock_summary":

        from src.inventory import get_stock_summary

        branch_name = validate_optional_string(
            params.get("branch_name"),
            "branch_name"
        )

        data = get_stock_summary(
            branch_name=branch_name
        )

        content = format_dictionary(
            data,
            title="Ringkasan Stok Bahan Baku"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Inventory"
        )

    # ========================================================
    # C. PRODUCT ANALYSIS
    # ========================================================

    elif intent == "top_products":

        from src.product_analysis import get_top_products

        limit = validate_limit(
            params.get("limit", 10)
        )

        df = get_top_products(
            limit=limit
        )

        content = format_dataframe(
            df,
            title="Menu Paling Banyak Dibeli"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Product Analysis"
        )

    elif intent == "rare_products":

        from src.product_analysis import get_rare_products

        limit = validate_limit(
            params.get("limit", 10)
        )

        df = get_rare_products(
            limit=limit
        )

        content = format_dataframe(
            df,
            title="Menu yang Jarang Dibeli"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Product Analysis"
        )

    elif intent == "best_sellers_month":

        from src.product_analysis import get_best_sellers_month

        limit = validate_limit(
            params.get("limit", 10)
        )

        df = get_best_sellers_month(
            limit=limit
        )

        content = format_dataframe(
            df,
            title="Top Menu Best Seller Bulan Ini"
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Product Analysis"
        )

    # ========================================================
    # D. FORECASTING
    # ========================================================

    elif intent == "forecast":

        from src.sales import get_daily_sales_history
        from src.forecasting import forecast_omzet

        outlet = validate_optional_string(
            params.get("outlet"),
            "outlet"
        )

        n_days = validate_forecast_days(
            params.get(
                "n_days",
                DEFAULT_FORECAST_DAYS
            )
        )

        end_date = params.get("end_date")

        if end_date is not None:
            end_date = validate_optional_string(
                end_date,
                "end_date"
            )

        df_sales = get_daily_sales_history()

        df_forecast, _ = forecast_omzet(
            df_sales=df_sales,
            outlet=outlet,
            n_days=n_days,
            end_date=end_date
        )

        content = format_dataframe(
            df_forecast,
            title=f"Prediksi Omzet untuk {n_days} Hari"
        )

        return create_context(
            intent,
            content,
            source="BiLSTM + Random Forest"
        )

    # ========================================================
    # E. SENTIMENT ANALYSIS
    # ========================================================

    elif intent == "comment_sentiment_analysis":

        from src.sentiment_analysis import (
            get_sentiment_summary,
            get_sentiment_by_outlet,
            get_sentiment_trend,
            get_sentiment_comments
        )

        analysis_type = params.get(
            "analysis_type",
            "summary"
        )

        if not isinstance(analysis_type, str):
            raise ValueError(
                "analysis_type harus berupa teks."
            )

        analysis_type = analysis_type.strip().lower()

        if analysis_type not in VALID_SENTIMENT_TYPES:
            raise ValueError(
                "analysis_type harus summary, outlet, trend, atau comments."
            )

        start_date = params.get("start_date")
        end_date = params.get("end_date")

        outlet_name = validate_optional_string(
            params.get("outlet_name"),
            "outlet_name"
        )

        # Validasi tanggal dilakukan oleh fungsi
        # sentiment_analysis.py jika parameter diberikan.

        if analysis_type == "summary":

            df = get_sentiment_summary(
                start_date=start_date,
                end_date=end_date,
                outlet_name=outlet_name
            )

            title = "Ringkasan Analisis Sentimen Pelanggan"

        elif analysis_type == "outlet":

            df = get_sentiment_by_outlet(
                start_date=start_date,
                end_date=end_date
            )

            title = "Analisis Sentimen Berdasarkan Outlet"

        elif analysis_type == "trend":

            period = params.get(
                "period",
                "day"
            )

            if not isinstance(period, str):
                raise ValueError(
                    "period harus berupa teks."
                )

            period = period.strip().lower()

            if period not in VALID_SENTIMENT_PERIODS:
                raise ValueError(
                    "period harus day, week, month, atau year."
                )

            df = get_sentiment_trend(
                period=period,
                start_date=start_date,
                end_date=end_date,
                outlet_name=outlet_name
            )

            title = "Tren Sentimen Pelanggan"

        elif analysis_type == "comments":

            sentiment_label = params.get(
                "sentiment_label"
            )

            if sentiment_label is not None:

                if not isinstance(sentiment_label, str):
                    raise ValueError(
                        "sentiment_label harus berupa teks."
                    )

                sentiment_label = sentiment_label.strip().lower()

                if sentiment_label not in VALID_SENTIMENT_LABELS:
                    raise ValueError(
                        "sentiment_label harus positive, negative, atau neutral."
                    )

            limit = validate_limit(
                params.get("limit", 10)
            )

            df = get_sentiment_comments(
                sentiment_label=sentiment_label,
                limit=limit,
                start_date=start_date,
                end_date=end_date,
                outlet_name=outlet_name
            )

            title = "Daftar Komentar Pelanggan"

        content = format_dataframe(
            df,
            title=title
        )

        return create_context(
            intent,
            content,
            source="PostgreSQL - Sentiment Analysis"
        )

    # ========================================================
    # F. INTENT TIDAK DIKENAL
    # ========================================================

    else:

        raise ValueError(
            f"Intent tidak dikenal: {intent}"
        )


# ============================================================
# 8. TESTING
# ============================================================

if __name__ == "__main__":

    print("\n========================================")
    print("TEST RAG - PIZZA FUZTA")
    print("========================================")

    # --------------------------------------------------------
    # TEST 1: FORMAT DATAFRAME
    # --------------------------------------------------------

    print("\n1. TEST FORMAT DATAFRAME")

    sample_df = pd.DataFrame({
        "menu": [
            "Pizza Cheese",
            "Pizza Beef"
        ],
        "frekuensi_transaksi": [
            20,
            15
        ]
    })

    print(
        format_dataframe(
            sample_df,
            title="Contoh Data Produk"
        )
    )

    # --------------------------------------------------------
    # TEST 2: FORMAT DICTIONARY
    # --------------------------------------------------------

    print("\n2. TEST FORMAT DICTIONARY")

    sample_data = {
        "total_bahan": 20,
        "aman": 10,
        "menipis": 5,
        "habis": 5
    }

    print(
        format_dictionary(
            sample_data,
            title="Contoh Ringkasan Stok"
        )
    )

    # --------------------------------------------------------
    # TEST 3: CREATE CONTEXT
    # --------------------------------------------------------

    print("\n3. TEST CREATE CONTEXT")

    sample_context = create_context(
        intent="test",
        content="Contoh hasil retrieval.",
        source="Testing"
    )

    print(sample_context)

    # --------------------------------------------------------
    # TEST 4: COMBINE CONTEXT
    # --------------------------------------------------------

    print("\n4. TEST COMBINE CONTEXT")

    combined = combine_context([
        sample_context,
        {
            "intent": "test_2",
            "source": "Testing Kedua",
            "content": "Informasi kedua."
        }
    ])

    print(combined)

    # --------------------------------------------------------
    # TEST 5: VALIDATION
    # --------------------------------------------------------

    print("\n5. TEST VALIDATION")

    print(
        "Limit:",
        validate_limit(10)
    )

    print(
        "Forecast days:",
        validate_forecast_days(7)
    )

    print("\n========================================")
    print("TEST RAG FOUNDATION SELESAI")
    print("========================================")
