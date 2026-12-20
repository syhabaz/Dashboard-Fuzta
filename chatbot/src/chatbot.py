
"""
Chatbot Pizza Fuzta
LLM-driven RAG + Tool Calling

Features:
- Role-based access control
- LLM tool selection
- Sales analysis
- Inventory analysis
- Product analysis
- Forecasting BiLSTM
- Sentiment analysis
- Customer information
- Dashboard access
- Fallback response
- Conversation history
"""

import json
import logging
import re

from datetime import date

from src.llm import generate_response
from src.config import LINKS


# ============================================================
# 1. CONFIGURATION
# ============================================================

CHATBOT_NAME = "Pizza Fuzta Assistant"

MAX_TOOL_CALLS = 5

DEFAULT_FORECAST_DAYS = 7
MAX_FORECAST_DAYS = 30

DEFAULT_PRODUCT_LIMIT = 10
MAX_PRODUCT_LIMIT = 50

DEFAULT_COMMENT_LIMIT = 10
MAX_COMMENT_LIMIT = 100

VALID_OUTLETS = [
    "Pizza Fuzta Karah",
    "Pizza Fuzta Medokan"
]

VALID_ROLES = [
    "admin",
    "cashier",
    "customer"
]

logger = logging.getLogger(__name__)


# ============================================================
# 2. TOOL REGISTRY
# ============================================================

TOOL_REGISTRY = {

    "sales_today": {
        "description": (
            "Mengambil informasi penjualan Pizza Fuzta hari ini."
        ),
        "parameters": {
            "branch_name": "Nama outlet jika ingin difilter."
        }
    },

    "sales_month": {
        "description": (
            "Mengambil informasi penjualan Pizza Fuzta bulan ini."
        ),
        "parameters": {
            "branch_name": "Nama outlet jika ingin difilter."
        }
    },

    "branch_sales": {
        "description": (
            "Membandingkan penjualan antar-outlet Pizza Fuzta "
            "secara keseluruhan atau kumulatif."
        ),
        "parameters": {}
    },

    "sales_latest_date": {
        "description": (
            "Mengambil tanggal dan data penjualan terakhir."
        ),
        "parameters": {}
    },

    "stock_status": {
        "description": (
            "Memeriksa stok bahan baku, termasuk kondisi habis, "
            "menipis, dan aman."
        ),
        "parameters": {
            "branch_name": "Nama outlet.",
            "ingredient_name": "Nama bahan baku."
        }
    },

    "stock_summary": {
        "description": (
            "Menghitung jumlah bahan baku berdasarkan kondisi stok."
        ),
        "parameters": {
            "branch_name": "Nama outlet."
        }
    },

    "top_products": {
        "description": (
            "Mengambil daftar produk yang paling sering dibeli."
        ),
        "parameters": {
            "limit": "Jumlah produk yang ingin ditampilkan."
        }
    },

    "rare_products": {
        "description": (
            "Mengambil daftar produk yang paling jarang dibeli."
        ),
        "parameters": {
            "limit": "Jumlah produk yang ingin ditampilkan."
        }
    },

    "best_sellers_month": {
        "description": (
            "Mengambil daftar menu paling laris bulan ini "
            "berdasarkan total kuantitas terjual dari "
            "gabungan outlet Karah dan Medokan."
        ),
        "parameters": {
            "limit": "Jumlah menu yang ingin ditampilkan."
        }
    },

    "forecast": {
        "description": (
            "Memprediksi omzet outlet Pizza Fuzta menggunakan "
            "model BiLSTM dan Random Forest."
        ),
        "parameters": {
            "outlet": "Nama outlet atau null untuk kedua outlet.",
            "n_days": "Jumlah hari yang ingin diprediksi."
        }
    },

    "comment_sentiment_analysis": {
        "description": (
            "Menganalisis sentimen komentar pelanggan Pizza Fuzta "
            "secara keseluruhan atau berdasarkan outlet dan periode. "
            "Mendukung ringkasan sentimen, perbandingan outlet, "
            "tren sentimen, dan daftar komentar."
        ),
        "parameters": {
            "analysis_type": (
                "Jenis analisis: summary, outlet, trend, atau comments."
            ),
            "start_date": "Tanggal awal YYYY-MM-DD atau null.",
            "end_date": "Tanggal akhir YYYY-MM-DD atau null.",
            "outlet_name": "Nama outlet atau null.",
            "period": "Periode tren: day, week, atau month.",
            "sentiment_label": (
                "Kategori komentar: positive, neutral, atau negative."
            ),
            "limit": "Jumlah komentar yang ingin ditampilkan."
        }
    }
}


# ============================================================
# 3. ROLE ACCESS CONTROL
# ============================================================

ROLE_ALLOWED_TOOLS = {

    "admin": list(TOOL_REGISTRY.keys()),

    "cashier": [
        "stock_status",
        "stock_summary",
        "top_products",
        "rare_products",
        "best_sellers_month"
    ],

    "customer": [
        "best_sellers_month"
    ]
}


def normalize_role(user_role):
    """
    Memvalidasi dan menormalisasi role pengguna.
    """

    if not isinstance(user_role, str):
        raise ValueError("Role pengguna harus berupa teks.")

    user_role = user_role.strip().lower()

    if user_role not in VALID_ROLES:
        raise ValueError(
            "Role tidak valid. Gunakan admin, cashier, atau customer."
        )

    return user_role


def get_available_tools(user_role="customer"):
    """
    Mengambil daftar tools berdasarkan role pengguna.
    """

    user_role = normalize_role(user_role)

    allowed_tools = ROLE_ALLOWED_TOOLS[user_role]

    return [
        {
            "name": name,
            "description": tool["description"],
            "parameters": tool["parameters"]
        }
        for name, tool in TOOL_REGISTRY.items()
        if name in allowed_tools
    ]


# ============================================================
# 4. GENERAL VALIDATION HELPERS
# ============================================================

def validate_branch_name(branch_name=None):
    """
    Memvalidasi nama outlet.

    Mendukung:
    - Karah
    - Medokan
    - Pizza Fuzta Karah
    - Pizza Fuzta Medokan
    """

    if branch_name is None:
        return None

    if not isinstance(branch_name, str):
        raise ValueError("Nama outlet harus berupa teks.")

    branch_name = branch_name.strip()

    if not branch_name:
        return None

    if len(branch_name) > 100:
        raise ValueError("Nama outlet terlalu panjang.")

    matches = [
        outlet
        for outlet in VALID_OUTLETS
        if branch_name.lower() in outlet.lower()
    ]

    if len(matches) != 1:
        raise ValueError(
            "Nama outlet tidak valid atau ambigu. "
            "Gunakan Karah atau Medokan."
        )

    return matches[0]


def validate_integer(value, field_name, minimum, maximum):
    """
    Memvalidasi bilangan bulat.
    """

    if isinstance(value, bool):
        raise ValueError(
            f"{field_name} harus berupa bilangan bulat."
        )

    try:

        if isinstance(value, float) and not value.is_integer():
            raise ValueError

        if isinstance(value, str):
            value = value.strip()

        value = int(value)

    except (ValueError, TypeError):
        raise ValueError(
            f"{field_name} harus berupa bilangan bulat."
        ) from None

    if not minimum <= value <= maximum:
        raise ValueError(
            f"{field_name} harus antara {minimum} sampai {maximum}."
        )

    return value


def validate_date_value(value, field_name):
    """
    Memvalidasi tanggal dalam format YYYY-MM-DD.
    """

    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name} harus berupa teks YYYY-MM-DD."
        )

    value = value.strip()

    try:
        parsed = date.fromisoformat(value)

    except ValueError:
        raise ValueError(
            f"Format {field_name} harus YYYY-MM-DD."
        ) from None

    if parsed.isoformat() != value:
        raise ValueError(
            f"Format {field_name} harus YYYY-MM-DD."
        )

    return value


def validate_date_range(start_date=None, end_date=None):
    """
    Memvalidasi rentang tanggal.
    """

    start_date = validate_date_value(
        start_date,
        "start_date"
    )

    end_date = validate_date_value(
        end_date,
        "end_date"
    )

    if start_date and end_date and start_date > end_date:
        raise ValueError(
            "start_date tidak boleh melebihi end_date."
        )

    return start_date, end_date


def validate_parameters(tool_name, parameters):
    """
    Memastikan parameter tool hanya menggunakan
    parameter yang tersedia pada TOOL_REGISTRY.
    """

    if not isinstance(parameters, dict):
        raise ValueError(
            "Parameter tool harus berupa dictionary."
        )

    allowed_parameters = set(
        TOOL_REGISTRY[tool_name]["parameters"].keys()
    )

    unknown_parameters = (
        set(parameters.keys()) - allowed_parameters
    )

    if unknown_parameters:
        raise ValueError(
            "Parameter tidak dikenal untuk "
            f"{tool_name}: {', '.join(sorted(unknown_parameters))}"
        )


# ============================================================
# 5. LLM TOOL SELECTION
# ============================================================

def understand_question(
    user_message,
    history=None,
    user_role="customer"
):
    """
    Memahami pertanyaan pengguna dan menentukan tools
    yang diperlukan menggunakan LLM.
    """

    user_role = normalize_role(user_role)

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("Pertanyaan pengguna tidak boleh kosong.")

    available_tools = get_available_tools(user_role)

    system_instruction = f"""
Kamu adalah sistem pemahaman pertanyaan untuk
Chatbot {CHATBOT_NAME}.

Tugasmu memahami pertanyaan pengguna dan menentukan
tools yang diperlukan.

TOOLS YANG TERSEDIA:
{json.dumps(available_tools, indent=2, ensure_ascii=False)}

ATURAN UMUM:

1. Pahami maksud pertanyaan pengguna.
2. Pilih hanya tools yang relevan.
3. Satu pertanyaan boleh membutuhkan beberapa tools.
4. Jangan memilih tools yang tidak diperlukan.
5. Gunakan hanya nama tools yang tersedia.
6. Jangan mengarang nama tools atau parameter.
7. Jika pertanyaan di luar kemampuan tools, supported false.
8. Jika data atau kemampuan tidak tersedia, supported false.
9. Jangan memilih tool yang tidak tersedia untuk role pengguna.

ATURAN PENJUALAN:

1. Penjualan hari ini menggunakan sales_today.
2. Perbandingan outlet HARI INI menggunakan sales_today
   dengan branch_name null.
3. Penjualan bulan ini menggunakan sales_month.
4. Perbandingan outlet BULAN INI menggunakan sales_month
   dengan branch_name null.
5. Perbandingan penjualan keseluruhan atau kumulatif
   menggunakan branch_sales.
6. Tanggal dan data penjualan terakhir menggunakan sales_latest_date.
7. Jika outlet tidak disebutkan, gunakan branch_name null.
8. Jika outlet disebutkan, gunakan nama outlet valid.
9. Jangan menggunakan data kumulatif untuk menjawab
   pertanyaan harian atau bulanan.

ATURAN INVENTARIS:

1. Kondisi stok, stok habis, stok menipis, dan bahan baku
   menggunakan stock_status.
2. Ringkasan jumlah bahan baku berdasarkan kondisi stok
   menggunakan stock_summary.
3. Jika outlet tidak disebutkan, gunakan branch_name null.
4. Jika bahan baku tidak disebutkan, gunakan ingredient_name null.

ATURAN ANALISIS PRODUK:

1. Produk paling sering dibeli secara umum menggunakan top_products.
2. Produk paling jarang dibeli menggunakan rare_products.
3. Menu paling laris BULAN INI menggunakan best_sellers_month.
4. Jika menyebut bulan ini, jangan menggunakan top_products.
5. Default limit adalah 10.
6. Limit produk harus antara 1 sampai 50.

ATURAN FORECASTING:

1. Prediksi omzet menggunakan forecast.
2. Default n_days adalah 7.
3. n_days harus antara 1 sampai 30.
4. Jika outlet disebutkan, gunakan outlet tersebut.
5. Jika tidak disebutkan, gunakan outlet null.
6. Jika meminta prediksi KEDUA outlet, WAJIB memilih
   forecast dua kali:
   - Pizza Fuzta Karah
   - Pizza Fuzta Medokan
7. Jangan menggunakan outlet null untuk permintaan
   prediksi kedua outlet.

ATURAN ANALISIS SENTIMEN:

1. Ringkasan sentimen menggunakan analysis_type summary.
2. Perbandingan sentimen outlet menggunakan analysis_type outlet.
3. Tren sentimen menggunakan analysis_type trend.
4. Daftar komentar berdasarkan sentimen menggunakan
   analysis_type comments.
5. Periode tren:
   - Harian: day
   - Mingguan: week
   - Bulanan: month
6. Default period adalah day.
7. Default limit komentar adalah 10.
8. Limit komentar harus antara 1 sampai 100.
9. Label komentar:
   - positive
   - neutral
   - negative
10. Jika kategori tidak disebutkan, sentiment_label null.
11. Jika tanggal tidak disebutkan, start_date dan end_date null.
12. Jika outlet tidak disebutkan, outlet_name null.
13. Jika pengguna meminta data sampai hari ini,
    gunakan end_date null.
14. Jangan menggunakan tool analisis produk untuk
    menjawab pertanyaan sentimen.

NAMA OUTLET VALID:

1. Pizza Fuzta Karah
2. Pizza Fuzta Medokan

FORMAT KEPUTUSAN:

Jika didukung:

{{
    "supported": true,
    "tools": [
        {{
            "name": "nama_tool",
            "parameters": {{}}
        }}
    ],
    "reason": "Alasan pemilihan tools"
}}

Jika tidak didukung:

{{
    "supported": false,
    "tools": [],
    "reason": "Alasan tidak dapat menjawab"
}}

Jangan menambahkan Markdown atau teks di luar JSON.
"""

    messages = []

    if history:

        if not isinstance(history, list):
            raise ValueError("History harus berupa list.")

        messages.extend(history[-6:])

    messages.append({
        "role": "user",
        "content": user_message
    })

    result = generate_response(
        messages=messages,
        system_instruction=system_instruction,
        temperature=0,
        max_tokens=1500
    )

    raw_response = result.get("response")

    if not isinstance(raw_response, str) or not raw_response.strip():
        raise ValueError(
            "LLM tidak menghasilkan keputusan."
        )

    raw_response = raw_response.strip()

    # Mendukung respons JSON yang tidak sengaja
    # dibungkus dengan Markdown code fence.
    raw_response = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw_response,
        flags=re.IGNORECASE
    ).strip()

    try:

        decision = json.loads(raw_response)

    except json.JSONDecodeError:
        raise ValueError(
            "LLM menghasilkan format JSON yang tidak valid."
        ) from None

    if not isinstance(decision, dict):
        raise ValueError(
            "Format keputusan LLM tidak valid."
        )

    if not isinstance(decision.get("supported"), bool):
        raise ValueError(
            "Field supported harus berupa boolean."
        )

    if not isinstance(decision.get("tools"), list):
        raise ValueError(
            "Field tools harus berupa list."
        )

    if not isinstance(decision.get("reason"), str):
        raise ValueError(
            "Field reason harus berupa teks."
        )

    if not decision["supported"] and decision["tools"]:
        raise ValueError(
            "Pertanyaan tidak didukung tetapi tools dipilih."
        )

    if decision["supported"] and not decision["tools"]:
        raise ValueError(
            "Pertanyaan didukung tetapi tidak ada tools yang dipilih."
        )

    if len(decision["tools"]) > MAX_TOOL_CALLS:
        raise ValueError(
            f"Maksimal {MAX_TOOL_CALLS} pemanggilan tools."
        )

    allowed_tools = ROLE_ALLOWED_TOOLS[user_role]

    for tool in decision["tools"]:

        if not isinstance(tool, dict):
            raise ValueError("Format tool tidak valid.")

        tool_name = tool.get("name")

        if tool_name not in TOOL_REGISTRY:
            raise ValueError(
                f"LLM memilih tool tidak dikenal: {tool_name}"
            )

        if tool_name not in allowed_tools:
            raise PermissionError(
                f"Role {user_role} tidak memiliki akses "
                f"ke tool {tool_name}."
            )

        parameters = tool.get("parameters")

        validate_parameters(
            tool_name,
            parameters
        )

    return decision


# ============================================================
# 6. TOOL EXECUTOR
# ============================================================

def execute_tool(
    tool_name,
    parameters=None,
    user_role="customer"
):
    """
    Menjalankan satu tool berdasarkan nama dan parameter.
    """

    user_role = normalize_role(user_role)

    if tool_name not in TOOL_REGISTRY:
        raise ValueError(
            f"Tool tidak tersedia: {tool_name}"
        )

    allowed_tools = ROLE_ALLOWED_TOOLS[user_role]

    if tool_name not in allowed_tools:
        raise PermissionError(
            f"Role {user_role} tidak memiliki akses "
            f"untuk menggunakan tool {tool_name}."
        )

    if parameters is None:
        parameters = {}

    validate_parameters(
        tool_name,
        parameters
    )

    from src.rag import retrieve_context

    # --------------------------------------------------------
    # A. SALES
    # --------------------------------------------------------

    if tool_name in ["sales_today", "sales_month"]:

        branch_name = validate_branch_name(
            parameters.get("branch_name")
        )

        return retrieve_context(
            intent=tool_name,
            params={
                "branch_name": branch_name
            }
        )

    elif tool_name in ["branch_sales", "sales_latest_date"]:

        return retrieve_context(
            intent=tool_name
        )

    # --------------------------------------------------------
    # B. INVENTORY
    # --------------------------------------------------------

    elif tool_name == "stock_status":

        branch_name = validate_branch_name(
            parameters.get("branch_name")
        )

        ingredient_name = parameters.get(
            "ingredient_name"
        )

        if ingredient_name is not None:

            if not isinstance(ingredient_name, str):
                raise ValueError(
                    "Nama bahan baku harus berupa teks."
                )

            ingredient_name = ingredient_name.strip()

            if not ingredient_name:
                ingredient_name = None

            elif len(ingredient_name) > 100:
                raise ValueError(
                    "Nama bahan baku terlalu panjang."
                )

        return retrieve_context(
            intent="stock_status",
            params={
                "branch_name": branch_name,
                "ingredient_name": ingredient_name
            }
        )

    elif tool_name == "stock_summary":

        branch_name = validate_branch_name(
            parameters.get("branch_name")
        )

        return retrieve_context(
            intent="stock_summary",
            params={
                "branch_name": branch_name
            }
        )

    # --------------------------------------------------------
    # C. PRODUCT ANALYSIS
    # --------------------------------------------------------

    elif tool_name in [
        "top_products",
        "rare_products",
        "best_sellers_month"
    ]:

        limit = validate_integer(
            parameters.get("limit", DEFAULT_PRODUCT_LIMIT),
            "limit",
            1,
            MAX_PRODUCT_LIMIT
        )

        return retrieve_context(
            intent=tool_name,
            params={
                "limit": limit
            }
        )

    # --------------------------------------------------------
    # D. FORECASTING
    # --------------------------------------------------------

    elif tool_name == "forecast":

        outlet = parameters.get("outlet")

        if outlet is not None:
            outlet = validate_branch_name(outlet)

        n_days = validate_integer(
            parameters.get(
                "n_days",
                DEFAULT_FORECAST_DAYS
            ),
            "n_days",
            1,
            MAX_FORECAST_DAYS
        )

        return retrieve_context(
            intent="forecast",
            params={
                "outlet": outlet,
                "n_days": n_days
            }
        )

    # --------------------------------------------------------
    # E. SENTIMENT ANALYSIS
    # --------------------------------------------------------

    elif tool_name == "comment_sentiment_analysis":

        analysis_type = parameters.get(
            "analysis_type",
            "summary"
        )

        valid_analysis_types = [
            "summary",
            "outlet",
            "trend",
            "comments"
        ]

        if analysis_type not in valid_analysis_types:
            raise ValueError(
                "Jenis analisis sentimen tidak valid."
            )

        start_date, end_date = validate_date_range(
            parameters.get("start_date"),
            parameters.get("end_date")
        )

        outlet_name = validate_branch_name(
            parameters.get("outlet_name")
        )

        sentiment_params = {
            "analysis_type": analysis_type,
            "start_date": start_date,
            "end_date": end_date,
            "outlet_name": outlet_name
        }

        if analysis_type == "trend":

            period = parameters.get(
                "period",
                "day"
            )

            if period not in ["day", "week", "month"]:
                raise ValueError(
                    "Period harus day, week, atau month."
                )

            sentiment_params["period"] = period

        elif analysis_type == "comments":

            sentiment_label = parameters.get(
                "sentiment_label"
            )

            allowed_labels = [
                "positive",
                "neutral",
                "negative"
            ]

            if sentiment_label is not None:

                if not isinstance(sentiment_label, str):
                    raise ValueError(
                        "Kategori sentimen harus berupa teks."
                    )

                sentiment_label = sentiment_label.strip().lower()

                if sentiment_label not in allowed_labels:
                    raise ValueError(
                        "Kategori sentimen tidak valid."
                    )

            limit = validate_integer(
                parameters.get(
                    "limit",
                    DEFAULT_COMMENT_LIMIT
                ),
                "limit",
                1,
                MAX_COMMENT_LIMIT
            )

            sentiment_params["sentiment_label"] = sentiment_label
            sentiment_params["limit"] = limit

        return retrieve_context(
            intent="comment_sentiment_analysis",
            params=sentiment_params
        )

    raise ValueError(
        f"Tool belum memiliki executor: {tool_name}"
    )


# ============================================================
# 7. EXECUTE MULTIPLE TOOLS
# ============================================================

def execute_tools(
    decision,
    user_role="customer"
):
    """
    Menjalankan beberapa tools.

    Jika satu tool gagal, tool lainnya tetap dijalankan.
    """

    user_role = normalize_role(user_role)

    if not isinstance(decision, dict):
        raise ValueError(
            "Decision harus berupa dictionary."
        )

    if not decision.get("supported"):
        return []

    selected_tools = decision.get("tools", [])

    if not isinstance(selected_tools, list):
        raise ValueError(
            "Tools harus berupa list."
        )

    if len(selected_tools) > MAX_TOOL_CALLS:
        raise ValueError(
            f"Maksimal {MAX_TOOL_CALLS} pemanggilan tools."
        )

    results = []

    for index, tool in enumerate(selected_tools, start=1):

        tool_name = tool["name"]
        parameters = tool.get("parameters", {})

        logger.info(
            "Menjalankan tool %s/%s: %s",
            index,
            len(selected_tools),
            tool_name
        )

        try:

            result = execute_tool(
                tool_name=tool_name,
                parameters=parameters,
                user_role=user_role
            )

            results.append({
                "tool": tool_name,
                "parameters": parameters,
                "success": True,
                "result": result
            })

        except Exception as e:

            logger.exception(
                "Tool %s gagal dijalankan.",
                tool_name
            )

            results.append({
                "tool": tool_name,
                "parameters": parameters,
                "success": False,
                "error": str(e)
            })

    return results


# ============================================================
# 8. GENERATE FINAL ANSWER
# ============================================================

def generate_final_answer(
    user_message,
    tool_results,
    history=None
):
    """
    Membuat jawaban akhir berdasarkan hasil tools.

    Hanya menggunakan hasil tool yang berhasil.
    Jika sebagian tool gagal, pengguna diberi tahu.
    """

    if not isinstance(tool_results, list):
        raise ValueError(
            "Tool results harus berupa list."
        )

    successful_results = [
        item
        for item in tool_results
        if item.get("success") is True
    ]

    failed_results = [
        item
        for item in tool_results
        if item.get("success") is False
    ]

    if not successful_results:
        return (
            "Maaf, saya belum berhasil memperoleh "
            "informasi yang diperlukan untuk menjawab "
            "pertanyaan Anda. Silakan coba kembali nanti."
        )

    context_data = []

    for item in successful_results:

        context = item["result"]

        if not isinstance(context, dict):
            raise ValueError(
                "Format hasil RAG tidak valid."
            )

        context_data.append({
            "tool": item["tool"],
            "parameters": item["parameters"],
            "source": context.get("source"),
            "content": context.get("content")
        })

    context_text = json.dumps(
        context_data,
        ensure_ascii=False,
        indent=2,
        default=str
    )

    failed_tool_names = [
        item["tool"]
        for item in failed_results
    ]

    failure_information = (
        ", ".join(failed_tool_names)
        if failed_tool_names
        else "Tidak ada"
    )

    system_instruction = f"""
Kamu adalah {CHATBOT_NAME}, asisten analisis
dan informasi untuk UMKM Pizza Fuzta.

Tugasmu menjawab pertanyaan pengguna berdasarkan
hasil tools yang diberikan.

ATURAN:

1. Gunakan informasi hasil tools sebagai sumber utama.
2. Jangan mengarang angka, fakta, atau hasil analisis.
3. Jika data tidak tersedia, sampaikan dengan jujur.
4. Jika pengguna meminta perbandingan, bandingkan
   seluruh data yang relevan.
5. Jika pengguna meminta analisis, berikan interpretasi
   yang mudah dipahami.
6. Gunakan Bahasa Indonesia yang natural.
7. Format angka uang dalam Rupiah.
8. Jangan menampilkan JSON mentah.
9. Bedakan data aktual dengan hasil prediksi.
10. Jangan menyatakan prediksi sebagai hasil aktual.
11. Jangan mengarang hasil dari tool yang gagal.
12. Jika hanya sebagian tool berhasil, jelaskan bahwa
    jawaban hanya mencakup data yang berhasil diperoleh.
13. Jangan menyebutkan detail teknis internal seperti
    SQL, nama tabel, API key, atau stack trace.
14. Jika data kosong, jelaskan bahwa data belum tersedia.

TOOL YANG GAGAL:
{failure_information}

HASIL TOOLS:
{context_text}
"""

    messages = []

    if history:
        messages.extend(history[-6:])

    messages.append({
        "role": "user",
        "content": user_message
    })

    result = generate_response(
        messages=messages,
        system_instruction=system_instruction,
        temperature=0.3,
        max_tokens=1500
    )

    answer = result.get("response")

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError(
            "LLM tidak menghasilkan jawaban akhir."
        )

    return answer.strip()


# ============================================================
# 9. FALLBACK RESPONSE
# ============================================================

def get_fallback_response(user_role="customer"):
    """
    Memberikan contoh pertanyaan yang sesuai dengan
    kemampuan chatbot dan role pengguna.
    """

    user_role = normalize_role(user_role)

    admin_questions = [
        "Berapa omzet Pizza Fuzta hari ini?",
        "Berapa omzet Pizza Fuzta bulan ini?",
        "Outlet mana yang memiliki penjualan tertinggi?",
        "Bahan baku apa yang memiliki stok paling sedikit?",
        "Bahan baku apa saja yang sudah habis?",
        "Bagaimana kondisi stok bahan baku saat ini?",
        "Apa saja produk yang paling banyak terjual?",
        "Apa saja produk yang paling jarang dibeli pelanggan?",
        "Berapa prediksi omzet Pizza Fuzta besok?",
        "Berapa prediksi omzet kedua outlet untuk 7 hari ke depan?",
        "Bagaimana analisis sentimen pelanggan Pizza Fuzta?",
        "Bagaimana perbandingan sentimen pelanggan kedua outlet?",
        "Tampilkan 10 komentar negatif pelanggan Pizza Fuzta.",
        "Apa menu paling laris bulan ini?",
        "Tampilkan Dashboard Penjualan Pizza Fuzta."
    ]

    cashier_questions = [
        "Bagaimana kondisi stok bahan baku saat ini?",
        "Apa menu paling laris bulan ini?",
        "Bahan baku apa yang memiliki stok paling sedikit?",
        "Bahan baku apa saja yang sudah habis?",
        "Apa saja produk yang paling banyak terjual?",
        "Apa saja produk yang paling jarang dibeli pelanggan?"
    ]

    customer_questions = [
        "Di mana lokasi Pizza Fuzta?",
        "Di mana lokasi outlet Pizza Fuzta Karah?",
        "Di mana lokasi outlet Pizza Fuzta Medokan?",
        "Apakah Pizza Fuzta memiliki dua outlet?",
        "Pizza Fuzta buka jam berapa?",
        "Bagaimana cara melihat daftar menu Pizza Fuzta?",
        "Apa menu yang paling laris di Pizza Fuzta?",
        "Bagaimana cara memberikan komentar atau ulasan untuk Pizza Fuzta?",
        "Di mana link untuk memberikan kritik dan saran?"
    ]

    if user_role == "admin":

        role_label = "Admin"
        questions = admin_questions + customer_questions

    elif user_role == "cashier":

        role_label = "Kasir"
        questions = cashier_questions + customer_questions

    else:

        role_label = "Customer"
        questions = customer_questions

    question_list = "\n".join(
        f"{i + 1}. {question}"
        for i, question in enumerate(questions)
    )

    return (
        "Maaf, saya belum bisa menjawab pertanyaan tersebut.\n\n"
        "Saya sarankan Anda mengetik salah satu pertanyaan berikut "
        f"sebagai {role_label}:\n\n"
        f"{question_list}\n\n"
        "Silakan pilih salah satu pertanyaan atau tanyakan hal lain "
        "yang berkaitan dengan Pizza Fuzta."
    )


# ============================================================
# 10. CUSTOMER INFORMATION
# ============================================================

def get_link(value):
    """
    Mengambil link dari konfigurasi.
    """

    if not isinstance(value, str) or not value.strip():
        return "Link belum tersedia."

    value = value.strip()

    if value.startswith("["):
        return "Link belum tersedia."

    return value


def get_customer_info_response(user_message):
    """
    Menangani pertanyaan informasi pelanggan
    tanpa perlu memanggil LLM.
    """

    if not isinstance(user_message, str):
        return None

    message = user_message.lower().strip()

    if not message:
        return None

    # --------------------------------------------------------
    # A. MENDETEKSI OUTLET
    # --------------------------------------------------------

    outlet = None

    if "karah" in message:
        outlet = "karah"

    elif "medokan" in message:
        outlet = "medokan"

    # --------------------------------------------------------
    # B. INFORMASI JUMLAH OUTLET
    # --------------------------------------------------------

    outlet_count_keywords = [
        "berapa outlet",
        "jumlah outlet",
        "punya berapa cabang",
        "berapa cabang",
        "dua outlet",
        "dua cabang"
    ]

    if any(keyword in message for keyword in outlet_count_keywords):

        return (
            "Pizza Fuzta memiliki dua outlet:\n\n"
            "1. Pizza Fuzta Karah\n"
            "2. Pizza Fuzta Medokan"
        )

    # --------------------------------------------------------
    # C. ALAMAT OUTLET / GOOGLE MAPS
    # --------------------------------------------------------

    address_keywords = [
        "alamat",
        "lokasi",
        "google maps",
        "maps",
        "letak outlet"
    ]

    if any(keyword in message for keyword in address_keywords):

        if outlet:

            outlet_name = outlet.title()

            maps_url = get_link(
                LINKS.get("google_maps", {}).get(outlet)
            )

            return (
                f"Berikut lokasi Pizza Fuzta {outlet_name}:\n"
                f"{maps_url}"
            )

        karah_url = get_link(
            LINKS.get("google_maps", {}).get("karah")
        )

        medokan_url = get_link(
            LINKS.get("google_maps", {}).get("medokan")
        )

        return (
            "Berikut lokasi outlet Pizza Fuzta:\n\n"
            f"1. Pizza Fuzta Karah:\n{karah_url}\n\n"
            f"2. Pizza Fuzta Medokan:\n{medokan_url}"
        )

    # --------------------------------------------------------
    # D. JAM OPERASIONAL
    # --------------------------------------------------------

    hours_keywords = [
        "jam operasional",
        "jam buka",
        "jam tutup",
        "buka jam berapa",
        "tutup jam berapa",
        "operasional"
    ]

    if any(keyword in message for keyword in hours_keywords):

        if outlet:

            outlet_name = outlet.title()

            hours = get_link(
                LINKS.get(
                    "outlet_information", {}
                ).get(
                    outlet, {}
                ).get("opening_hours")
            )

            return (
                f"Jam operasional Pizza Fuzta {outlet_name}:\n"
                f"{hours}"
            )

        karah_hours = get_link(
            LINKS.get(
                "outlet_information", {}
            ).get(
                "karah", {}
            ).get("opening_hours")
        )

        medokan_hours = get_link(
            LINKS.get(
                "outlet_information", {}
            ).get(
                "medokan", {}
            ).get("opening_hours")
        )

        return (
            "Jam operasional Pizza Fuzta:\n\n"
            f"1. Karah: {karah_hours}\n"
            f"2. Medokan: {medokan_hours}"
        )

    # --------------------------------------------------------
    # E. DAFTAR MENU
    # --------------------------------------------------------

    menu_keywords = [
        "daftar menu",
        "lihat menu",
        "menu dan harga",
        "katalog menu",
        "menu pizza",
        "harga menu"
    ]

    if any(keyword in message for keyword in menu_keywords):

        menu_url = get_link(
            LINKS.get("website", {}).get("menu")
        )

        return (
            "Silakan lihat daftar menu dan harga "
            "Pizza Fuzta melalui website berikut:\n"
            f"{menu_url}"
        )

    # --------------------------------------------------------
    # F. KELUHAN / ULASAN
    # --------------------------------------------------------

    review_keywords = [
        "keluhan",
        "komplain",
        "ulasan",
        "review",
        "kritik",
        "saran",
        "memberikan komentar",
        "menulis komentar"
    ]

    if any(keyword in message for keyword in review_keywords):

        review_url = get_link(
            LINKS.get("customer_review", {}).get("url")
        )

        return (
            "Kami sangat menghargai masukan dari pelanggan "
            "Pizza Fuzta.\n\n"
            "Silakan sampaikan keluhan, kritik, atau saran "
            "melalui halaman ulasan berikut:\n"
            f"{review_url}"
        )

    return None


# ============================================================
# 11. DASHBOARD INFORMATION
# ============================================================

def get_dashboard_response(user_message):
    """
    Menangani permintaan akses dashboard.
    """

    message = user_message.lower()

    dashboard_keywords = [
        "dashboard",
        "dasbor"
    ]

    if not any(
        keyword in message
        for keyword in dashboard_keywords
    ):
        return None

    dashboard_url = get_link(
        LINKS.get("dashboard", {}).get("url")
    )

    return (
        "Silakan akses Dashboard Penjualan Pizza Fuzta "
        "melalui tautan berikut:\n"
        f"{dashboard_url}"
    )


# ============================================================
# 12. TOKEN / API ERROR HANDLER
# ============================================================

def is_api_quota_error(error_message):
    """
    Mendeteksi pesan error terkait kuota atau batas penggunaan API.
    """

    message = str(error_message).lower()

    token_errors = [
        "resource_exhausted",
        "quota exceeded",
        "quota_exceeded",
        "insufficient_quota",
        "token quota",
        "rate limit exceeded",
        "rate_limit_exceeded",
        "too many requests",
        "429",
        "billing hard limit"
    ]

    return any(
        error in message
        for error in token_errors
    )


# ============================================================
# 13. MAIN CHAT FUNCTION
# ============================================================

def chat(
    user_message,
    history=None,
    user_role="customer"
):
    """
    Fungsi utama chatbot Pizza Fuzta.

    Return:
    {
        "success": True/False,
        "response": "...",
        "history": [...]
    }
    """

    if history is None:
        history = []

    if not isinstance(history, list):
        return {
            "success": False,
            "response": "Format riwayat percakapan tidak valid.",
            "history": []
        }

    try:

        user_role = normalize_role(user_role)

    except ValueError as e:

        return {
            "success": False,
            "response": str(e),
            "history": history
        }

    if not isinstance(user_message, str) or not user_message.strip():

        return {
            "success": False,
            "response": "Silakan masukkan pertanyaan terlebih dahulu.",
            "history": history
        }

    user_message = user_message.strip()

    try:

        # ----------------------------------------------------
        # A. DASHBOARD REQUEST
        # ----------------------------------------------------

        dashboard_answer = get_dashboard_response(
            user_message
        )

        if dashboard_answer:

            updated_history = history + [
                {
                    "role": "user",
                    "content": user_message
                },
                {
                    "role": "assistant",
                    "content": dashboard_answer
                }
            ]

            return {
                "success": True,
                "response": dashboard_answer,
                "history": updated_history
            }

        # ----------------------------------------------------
        # B. CUSTOMER INFORMATION
        # ----------------------------------------------------

        customer_info_answer = get_customer_info_response(
            user_message
        )

        if customer_info_answer:

            updated_history = history + [
                {
                    "role": "user",
                    "content": user_message
                },
                {
                    "role": "assistant",
                    "content": customer_info_answer
                }
            ]

            return {
                "success": True,
                "response": customer_info_answer,
                "history": updated_history
            }

        # ----------------------------------------------------
        # C. UNDERSTAND QUESTION
        # ----------------------------------------------------

        decision = understand_question(
            user_message=user_message,
            history=history,
            user_role=user_role
        )

        # ----------------------------------------------------
        # D. UNSUPPORTED QUESTION
        # ----------------------------------------------------

        if not decision["supported"]:

            answer = get_fallback_response(
                user_role
            )

            updated_history = history + [
                {
                    "role": "user",
                    "content": user_message
                },
                {
                    "role": "assistant",
                    "content": answer
                }
            ]

            return {
                "success": True,
                "response": answer,
                "history": updated_history
            }

        # ----------------------------------------------------
        # E. EXECUTE TOOLS
        # ----------------------------------------------------

        if not decision["tools"]:
            raise ValueError(
                "Tool Selector tidak memilih tools."
            )

        tool_results = execute_tools(
            decision=decision,
            user_role=user_role
        )

        successful_results = [
            item
            for item in tool_results
            if item.get("success") is True
        ]

        if not successful_results:

            raise RuntimeError(
                "Semua pemanggilan tools gagal."
            )

        # ----------------------------------------------------
        # F. GENERATE FINAL ANSWER
        # ----------------------------------------------------

        answer = generate_final_answer(
            user_message=user_message,
            tool_results=tool_results,
            history=history
        )

        # ----------------------------------------------------
        # G. UPDATE HISTORY
        # ----------------------------------------------------

        updated_history = history + [
            {
                "role": "user",
                "content": user_message
            },
            {
                "role": "assistant",
                "content": answer
            }
        ]

        return {
            "success": True,
            "response": answer,
            "history": updated_history
        }

    except Exception as e:

        logger.exception(
            "Chatbot gagal memproses pertanyaan."
        )

        error_message = str(e)

        # ----------------------------------------------------
        # H. TOKEN / API QUOTA ERROR
        # ----------------------------------------------------

        if is_api_quota_error(error_message):

            answer = (
                "Maaf, kuota penggunaan layanan AI sedang habis "
                "atau mencapai batas penggunaan. "
                "Silakan coba kembali beberapa saat lagi."
            )

        # ----------------------------------------------------
        # I. OTHER SYSTEM ERRORS
        # ----------------------------------------------------

        else:

            answer = (
                "Maaf, sistem sedang mengalami gangguan "
                "dan belum dapat memproses pertanyaan Anda. "
                "Silakan coba kembali beberapa saat lagi."
            )

        return {
            "success": False,
            "response": answer,
            "history": history
        }


# ============================================================
# 14. BASIC TESTING
# ============================================================

if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    print("\n========================================")
    print("TEST CHATBOT PIZZA FUZTA")
    print("========================================")

    # --------------------------------------------------------
    # TEST 1: TOOL REGISTRY
    # --------------------------------------------------------

    print("\n1. TOOL REGISTRY")

    for tool_name in TOOL_REGISTRY:
        print("-", tool_name)

    # --------------------------------------------------------
    # TEST 2: ROLE ACCESS
    # --------------------------------------------------------

    print("\n2. ROLE ACCESS")

    for role in VALID_ROLES:

        print(f"\nRole: {role}")

        tools = get_available_tools(role)

        for tool in tools:
            print("-", tool["name"])

    # --------------------------------------------------------
    # TEST 3: VALIDATION
    # --------------------------------------------------------

    print("\n3. VALIDATION")

    print(
        "Karah:",
        validate_branch_name("Karah")
    )

    print(
        "Medokan:",
        validate_branch_name("Medokan")
    )

    print(
        "Limit:",
        validate_integer(10, "limit", 1, 50)
    )

    print(
        "Tanggal:",
        validate_date_range(
            "2026-12-01",
            "2026-12-15"
        )
    )

    # --------------------------------------------------------
    # TEST 4: FALLBACK
    # --------------------------------------------------------

    print("\n4. FALLBACK CUSTOMER")

    print(
        get_fallback_response("customer")
    )

    # --------------------------------------------------------
    # TEST 5: CUSTOMER INFORMATION
    # --------------------------------------------------------

    print("\n5. CUSTOMER INFORMATION")

    print(
        get_customer_info_response(
            "Ada berapa outlet Pizza Fuzta?"
        )
    )

    # --------------------------------------------------------
    # TEST 6: DASHBOARD
    # --------------------------------------------------------

    print("\n6. DASHBOARD")

    print(
        get_dashboard_response(
            "Tampilkan dashboard penjualan"
        )
    )

    print("\n========================================")
    print("BASIC TEST SELESAI")
    print("========================================")

    print(
        "\nCatatan: Pengujian ini belum memanggil "
        "database, model forecasting, atau API LLM."
    )
