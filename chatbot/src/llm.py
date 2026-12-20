
import os
import logging
from pathlib import Path

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env", override=False)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "qwen/qwen3.8-27b"
)

OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL",
    "nvidia/nemotron-3.5-lightning:free"
)

ENABLE_GROQ = (
    os.getenv("ENABLE_GROQ", "true").strip().lower() == "true"
)

ENABLE_OPENROUTER = (
    os.getenv("ENABLE_OPENROUTER", "true").strip().lower() == "true"
)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

REQUEST_TIMEOUT = 90


# ============================================================
# 2. LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# ============================================================
# 3. INITIALIZE CLIENTS
# ============================================================

gemini_client = None
groq_client = None

if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(
            api_key=GEMINI_API_KEY
        )
    except Exception:
        logger.exception("Gagal menginisialisasi Gemini client.")

if GROQ_API_KEY and ENABLE_GROQ:
    try:
        groq_client = Groq(
            api_key=GROQ_API_KEY
        )
    except Exception:
        logger.exception("Gagal menginisialisasi Groq client.")


# ============================================================
# 4. PREPARE MESSAGES
# ============================================================

def prepare_messages(messages, system_instruction=None):
    """
    Menyiapkan pesan dalam format OpenAI-compatible.

    Input:
    - String
    - List of dictionaries dengan role dan content
    """

    if isinstance(messages, str):
        messages = [
            {
                "role": "user",
                "content": messages
            }
        ]

    if not isinstance(messages, list) or not messages:
        raise ValueError(
            "Messages harus berupa string atau list yang tidak kosong."
        )

    normalized = []

    for index, message in enumerate(messages):

        if not isinstance(message, dict):
            raise ValueError(
                f"Message ke-{index} harus berupa dictionary."
            )

        role = message.get("role")
        content = message.get("content")

        if role not in ["system", "user", "assistant"]:
            raise ValueError(
                f"Role tidak valid pada message ke-{index}: {role}"
            )

        if not isinstance(content, str) or not content.strip():
            raise ValueError(
                f"Content pada message ke-{index} harus berupa teks."
            )

        normalized.append({
            "role": role,
            "content": content.strip()
        })

    if system_instruction:

        if not isinstance(system_instruction, str):
            raise ValueError(
                "System instruction harus berupa string."
            )

        if system_instruction.strip():

            normalized.insert(
                0,
                {
                    "role": "system",
                    "content": system_instruction.strip()
                }
            )

    return normalized


# ============================================================
# 5. GEMINI PROVIDER
# ============================================================

def generate_gemini(messages, temperature, max_tokens):

    if not gemini_client:
        raise RuntimeError(
            "Gemini tidak aktif atau API key belum tersedia."
        )

    system_instruction = "\n".join(
        message["content"]
        for message in messages
        if message["role"] == "system"
    )

    conversation = []

    for message in messages:

        if message["role"] == "system":
            continue

        role = (
            "Pengguna"
            if message["role"] == "user"
            else "Asisten"
        )

        conversation.append(
            f"{role}: {message['content']}"
        )

    if not conversation:
        raise ValueError(
            "Tidak ada pesan percakapan untuk dikirim ke Gemini."
        )

    prompt = "\n\n".join(conversation)

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction or None,
            temperature=temperature,
            max_output_tokens=max_tokens
        )
    )

    answer = response.text

    if not answer or not answer.strip():
        raise RuntimeError(
            "Gemini menghasilkan jawaban kosong."
        )

    if response.candidates:
        candidate = response.candidates[0]

        logger.info(
            "Gemini finish reason: %s",
            candidate.finish_reason
        )

        logger.info(
            "Gemini usage metadata: %s",
            response.usage_metadata
        )

    return answer.strip()


# ============================================================
# 6. GROQ PROVIDER
# ============================================================

def generate_groq(messages, temperature, max_tokens):

    if not groq_client:
        raise RuntimeError(
            "Groq tidak aktif atau API key belum tersedia."
        )

    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens
    )

    if not response.choices:
        raise RuntimeError(
            "Groq tidak mengembalikan pilihan jawaban."
        )

    answer = response.choices[0].message.content

    if not answer or not answer.strip():
        raise RuntimeError(
            "Groq menghasilkan jawaban kosong."
        )

    return answer.strip()


# ============================================================
# 7. OPENROUTER PROVIDER
# ============================================================

def generate_openrouter(messages, temperature, max_tokens):

    if not OPENROUTER_API_KEY or not ENABLE_OPENROUTER:
        raise RuntimeError(
            "OpenRouter tidak aktif atau API key belum tersedia."
        )

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens
    }

    try:

        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )

        if not response.ok:

            try:
                error_detail = response.json()
            except ValueError:
                error_detail = response.text[:1000]

            raise RuntimeError(
                f"HTTP {response.status_code}: {error_detail}"
            )

        result = response.json()

    except requests.exceptions.Timeout:
        raise RuntimeError(
            "OpenRouter mengalami timeout."
        ) from None

    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Tidak dapat terhubung ke server OpenRouter."
        ) from None

    choices = result.get("choices", [])

    if not choices:
        raise RuntimeError(
            f"OpenRouter tidak mengembalikan choices: {result}"
        )

    message = choices[0].get("message", {})
    answer = message.get("content")

    if isinstance(answer, list):
        answer = "".join(
            item.get("text", "")
            for item in answer
            if isinstance(item, dict)
        )

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError(
            "OpenRouter menghasilkan jawaban kosong. "
            f"Finish reason: {choices[0].get('finish_reason')}"
        )

    return answer.strip()


# ============================================================
# 8. MAIN LLM FUNCTION WITH AUTOMATIC FAILOVER
# ============================================================

def generate_response(
    messages,
    system_instruction=None,
    temperature=0.3,
    max_tokens=1000
):
    """
    Generate jawaban dengan urutan:

    1. Gemini
    2. Groq
    3. OpenRouter

    Jika provider gagal, sistem mencoba provider berikutnya.

    Return:
    {
        "success": True,
        "provider": "...",
        "model": "...",
        "response": "..."
    }
    """

    if not isinstance(temperature, (int, float)):
        raise ValueError("Temperature harus berupa angka.")

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature harus berada pada rentang 0-2.")

    if not isinstance(max_tokens, int) or max_tokens <= 0:
        raise ValueError("max_tokens harus berupa integer positif.")

    prepared_messages = prepare_messages(
        messages=messages,
        system_instruction=system_instruction
    )

    providers = [
        {
            "name": "Gemini",
            "model": GEMINI_MODEL,
            "enabled": bool(gemini_client),
            "function": generate_gemini
        },
        {
            "name": "Groq",
            "model": GROQ_MODEL,
            "enabled": bool(groq_client),
            "function": generate_groq
        },
        {
            "name": "OpenRouter",
            "model": OPENROUTER_MODEL,
            "enabled": (
                bool(OPENROUTER_API_KEY)
                and ENABLE_OPENROUTER
            ),
            "function": generate_openrouter
        }
    ]

    errors = []

    for provider in providers:

        if not provider["enabled"]:

            logger.warning(
                "%s dilewati: provider tidak aktif.",
                provider["name"]
            )

            continue

        logger.info(
            "Mencoba provider: %s | Model: %s",
            provider["name"],
            provider["model"]
        )

        try:

            answer = provider["function"](
                messages=prepared_messages,
                temperature=temperature,
                max_tokens=max_tokens
            )

            logger.info(
                "Berhasil menggunakan provider: %s",
                provider["name"]
            )

            return {
                "success": True,
                "provider": provider["name"],
                "model": provider["model"],
                "response": answer
            }

        except Exception as e:

            error_message = str(e)

            logger.exception(
                "%s gagal: %s",
                provider["name"],
                error_message
            )

            errors.append({
                "provider": provider["name"],
                "error": error_message
            })

            logger.warning(
                "Beralih ke provider berikutnya."
            )

    # ========================================================
    # SEMUA PROVIDER GAGAL
    # ========================================================

    logger.error(
        "Seluruh provider AI tidak tersedia. Detail: %s",
        errors
    )

    raise RuntimeError(
        "Maaf, seluruh layanan AI sedang tidak tersedia. "
        "Silakan coba kembali beberapa saat lagi."
    ) from None


# ============================================================
# 9. PROVIDER STATUS
# ============================================================

def get_provider_status():

    return {
        "gemini": {
            "enabled": bool(gemini_client),
            "model": GEMINI_MODEL
        },
        "groq": {
            "enabled": bool(groq_client),
            "model": GROQ_MODEL
        },
        "openrouter": {
            "enabled": (
                bool(OPENROUTER_API_KEY)
                and ENABLE_OPENROUTER
            ),
            "model": OPENROUTER_MODEL
        }
    }


# ============================================================
# 10. TESTING
# ============================================================

if __name__ == "__main__":

    print("\n=== STATUS PROVIDER AI ===")

    status = get_provider_status()

    for provider, information in status.items():

        print(f"\nProvider : {provider.upper()}")
        print(f"Enabled  : {information['enabled']}")
        print(f"Model    : {information['model']}")

    print("\n=== TEST GENERATE RESPONSE ===")

    try:

        result = generate_response(
            messages="Sebutkan dua manfaat chatbot untuk UMKM.",
            temperature=0.3,
            max_tokens=300
        )

        print("\nSTATUS   : BERHASIL")
        print(f"PROVIDER : {result['provider']}")
        print(f"MODEL    : {result['model']}")
        print(f"JAWABAN  :\n{result['response']}")

    except Exception as e:

        print("\nSTATUS : GAGAL")
        print(f"ERROR  : {e}")
