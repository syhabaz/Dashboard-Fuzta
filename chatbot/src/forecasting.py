
# ============================================================
# FORECASTING PIZZA FUZTA
# RANDOM FOREST IMPUTATION + BiLSTM FORECASTING
# ============================================================

from pathlib import Path
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from tensorflow.keras.models import load_model


# ============================================================
# 1. PATH PROJECT
# ============================================================

# Struktur:
# pizza-fuzta-chatbot/
#   models/
#   src/
#       forecasting.py

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


# ============================================================
# 2. KONFIGURASI MODEL
# ============================================================

MODEL_FILES = {
    "Pizza Fuzta Karah": {
        "bilstm": "bilstm_pizza_fuzta_karah.keras",
        "scaler": "scaler_pizza_fuzta_karah.pkl",
        "rf": "random_forest_karah.pkl",
        "window": 28
    },
    "Pizza Fuzta Medokan": {
        "bilstm": "bilstm_pizza_fuzta_medokan.keras",
        "scaler": "scaler_pizza_fuzta_medokan.pkl",
        "rf": "random_forest_medokan.pkl",
        "window": 7
    }
}


# ============================================================
# 3. LOAD MODEL DAN SCALER
# ============================================================

@lru_cache(maxsize=1)
def load_artifacts():

    required_files = []

    for config in MODEL_FILES.values():
        required_files.extend([
            config["bilstm"],
            config["scaler"],
            config["rf"]
        ])

    missing_files = [
        filename
        for filename in required_files
        if not (MODEL_DIR / filename).is_file()
    ]

    if missing_files:
        raise FileNotFoundError(
            "File model tidak ditemukan di folder models:\n"
            + "\n".join(missing_files)
        )

    artifacts = {}

    try:
        for outlet, config in MODEL_FILES.items():

            if outlet == "Pizza Fuzta Karah":
                key = "karah"
            else:
                key = "medokan"

            artifacts[f"model_{key}"] = load_model(
                MODEL_DIR / config["bilstm"],
                compile=False
            )

            artifacts[f"scaler_{key}"] = joblib.load(
                MODEL_DIR / config["scaler"]
            )

            artifacts[f"rf_{key}"] = joblib.load(
                MODEL_DIR / config["rf"]
            )

    except Exception as e:
        raise RuntimeError(
            f"Gagal memuat model forecasting: {e}"
        ) from e

    return artifacts


# ============================================================
# 4. MODEL CONFIGURATION
# ============================================================

def get_model_config():

    artifacts = load_artifacts()

    return {
        "Pizza Fuzta Karah": {
            "bilstm": artifacts["model_karah"],
            "scaler": artifacts["scaler_karah"],
            "rf": artifacts["rf_karah"],
            "window": 28
        },

        "Pizza Fuzta Medokan": {
            "bilstm": artifacts["model_medokan"],
            "scaler": artifacts["scaler_medokan"],
            "rf": artifacts["rf_medokan"],
            "window": 7
        }
    }


# ============================================================
# 5. FITUR RANDOM FOREST UTAMA
# ============================================================

def create_rf_features(history, tanggal):

    tanggal = pd.Timestamp(tanggal)

    history = np.asarray(
        history,
        dtype=float
    )

    if len(history) < 28:
        raise ValueError(
            "History minimal harus 28 hari."
        )

    if not np.isfinite(history).all():
        raise ValueError(
            "History mengandung nilai NaN atau infinity."
        )

    features = {
        "day_of_week": tanggal.dayofweek,
        "day": tanggal.day,
        "month": tanggal.month,
        "day_of_year": tanggal.dayofyear,
        "week_of_year": int(tanggal.isocalendar().week),

        "lag_1": history[-1],
        "lag_7": history[-7],
        "lag_14": history[-14],
        "lag_28": history[-28],

        "rolling_mean_7": np.mean(history[-7:]),
        "rolling_mean_28": np.mean(history[-28:])
    }

    return pd.DataFrame([features])


# ============================================================
# 6. FITUR RANDOM FOREST FALLBACK
# ============================================================

def create_fallback_features(tanggal, start_date):

    tanggal = pd.Timestamp(tanggal)
    start_date = pd.Timestamp(start_date)

    return {
        "day_of_week": tanggal.dayofweek,
        "day": tanggal.day,
        "month": tanggal.month,
        "day_of_year": tanggal.dayofyear,
        "week_of_year": int(tanggal.isocalendar().week),
        "year": tanggal.year,
        "day_number": (tanggal - start_date).days
    }


# ============================================================
# 7. TRAIN RANDOM FOREST FALLBACK
# ============================================================

def train_fallback_model(data, original_mask):

    # Hanya gunakan data omzet aktual asli.
    # Data hasil imputasi tidak digunakan sebagai target training.

    training_data = data.loc[original_mask].copy()

    if len(training_data) < 5:
        raise ValueError(
            "Data aktual tidak cukup untuk melatih "
            "Random Forest fallback. Minimal 5 data aktual."
        )

    start_date = data.index.min()

    X_train = pd.DataFrame([
        create_fallback_features(
            tanggal,
            start_date
        )
        for tanggal in training_data.index
    ])

    y_train = training_data["total_sales"].values

    if not np.isfinite(y_train).all():
        raise ValueError(
            "Target training Random Forest mengandung "
            "nilai tidak valid."
        )

    fallback_model = RandomForestRegressor(
        n_estimators=300,
        max_depth=10,
        min_samples_split=5,
        min_samples_leaf=2,
        max_features=0.8,
        random_state=42,
        n_jobs=-1
    )

    fallback_model.fit(
        X_train,
        y_train
    )

    return fallback_model


# ============================================================
# 8. IMPUTASI RANDOM FOREST
# ============================================================

def impute_sales(
    df_sales,
    outlet,
    end_date=None
):

    # --------------------------------------------------------
    # VALIDASI OUTLET
    # --------------------------------------------------------

    if outlet not in MODEL_FILES:
        raise ValueError(
            f"Outlet tidak dikenal: {outlet}"
        )

    # --------------------------------------------------------
    # VALIDASI INPUT
    # --------------------------------------------------------

    if not isinstance(df_sales, pd.DataFrame):
        raise TypeError(
            "df_sales harus berupa pandas DataFrame."
        )

    required_columns = {
        "tanggal",
        "outlet",
        "total_sales"
    }

    missing_columns = required_columns - set(df_sales.columns)

    if missing_columns:
        raise ValueError(
            f"Kolom wajib tidak ditemukan: {missing_columns}"
        )

    # --------------------------------------------------------
    # LOAD RANDOM FOREST SESUAI OUTLET
    # --------------------------------------------------------

    config = get_model_config()[outlet]
    rf_model = config["rf"]

    # --------------------------------------------------------
    # FILTER DATA OUTLET
    # --------------------------------------------------------

    data = df_sales.loc[
        df_sales["outlet"] == outlet,
        ["tanggal", "outlet", "total_sales"]
    ].copy()

    if data.empty:
        raise ValueError(
            f"Data untuk {outlet} tidak ditemukan."
        )

    # --------------------------------------------------------
    # KONVERSI TIPE DATA
    # --------------------------------------------------------

    data["tanggal"] = pd.to_datetime(
        data["tanggal"],
        errors="coerce"
    )

    data["total_sales"] = pd.to_numeric(
        data["total_sales"],
        errors="coerce"
    )

    # Buang tanggal yang tidak valid.
    data = data.dropna(
        subset=["tanggal"]
    )

    if data.empty:
        raise ValueError(
            f"Tidak ada tanggal valid untuk {outlet}."
        )

    # Hilangkan informasi timezone jika ada,
    # agar seluruh tanggal konsisten.
    if data["tanggal"].dt.tz is not None:
        data["tanggal"] = (
            data["tanggal"].dt.tz_localize(None)
        )

    data["tanggal"] = data["tanggal"].dt.normalize()

    # --------------------------------------------------------
    # AGREGASI TANGGAL DUPLIKAT
    # --------------------------------------------------------

    # Jika ada beberapa transaksi omzet pada tanggal yang sama,
    # jumlahkan total_sales pada tanggal tersebut.
    #
    # min_count=1 memastikan seluruh nilai NaN
    # tidak berubah menjadi nol.

    data = (
        data.groupby(
            "tanggal",
            as_index=False
        )
        .agg({
            "total_sales": lambda x: x.sum(min_count=1)
        })
        .sort_values("tanggal")
    )

    # --------------------------------------------------------
    # VALIDASI NILAI OMZET
    # --------------------------------------------------------

    valid_values = data["total_sales"].dropna()

    if not np.isfinite(valid_values).all():
        raise ValueError(
            f"Data omzet {outlet} mengandung infinity."
        )

    if (valid_values < 0).any():
        raise ValueError(
            f"Data omzet {outlet} mengandung nilai negatif."
        )

    # --------------------------------------------------------
    # TENTUKAN TANGGAL AKHIR
    # --------------------------------------------------------

    last_actual_date = data["tanggal"].max()

    if end_date is None:
        end_date = pd.Timestamp.today().normalize()

    else:
        end_date = pd.to_datetime(
            end_date,
            errors="raise"
        )

        end_date = pd.Timestamp(end_date).normalize()

        if end_date.tz is not None:
            end_date = end_date.tz_localize(None)

    if end_date < last_actual_date:
        raise ValueError(
            "end_date tidak boleh sebelum tanggal "
            "terakhir data."
        )

    # --------------------------------------------------------
    # LENGKAPI KALENDER HARIAN
    # --------------------------------------------------------

    full_dates = pd.date_range(
        start=data["tanggal"].min(),
        end=end_date,
        freq="D"
    )

    data = (
        data.set_index("tanggal")
        .reindex(full_dates)
    )

    data.index.name = "tanggal"

    data["outlet"] = outlet

    # --------------------------------------------------------
    # SIMPAN MASK DATA AKTUAL ASLI
    # --------------------------------------------------------

    original_mask = data["total_sales"].notna().copy()

    data["imputation_method"] = np.where(
        original_mask,
        "Original",
        None
    )

    # --------------------------------------------------------
    # TAHAP 1: RANDOM FOREST UTAMA
    # --------------------------------------------------------

    for tanggal in data.index:

        # Lewati data yang sudah tersedia.
        if pd.notna(data.at[tanggal, "total_sales"]):
            continue

        # Ambil 28 hari sebelum tanggal kosong.
        previous_dates = pd.date_range(
            end=tanggal - pd.Timedelta(days=1),
            periods=28,
            freq="D"
        )

        history = data.reindex(
            previous_dates
        )["total_sales"]

        # Random Forest utama membutuhkan
        # seluruh histori 28 hari tersedia.
        if history.isna().any():
            continue

        X_test = create_rf_features(
            history.values,
            tanggal
        )

        prediction = rf_model.predict(
            X_test
        )[0]

        if np.isfinite(prediction):

            data.at[
                tanggal,
                "total_sales"
            ] = max(
                0.0,
                float(prediction)
            )

            data.at[
                tanggal,
                "imputation_method"
            ] = "Random Forest utama"

    # --------------------------------------------------------
    # TAHAP 2: RANDOM FOREST FALLBACK
    # --------------------------------------------------------

    remaining_missing = data["total_sales"].isna()

    if remaining_missing.any():

        fallback_model = train_fallback_model(
            data,
            original_mask
        )

        missing_dates = data.index[
            remaining_missing
        ]

        start_date = data.index.min()

        X_fallback = pd.DataFrame([
            create_fallback_features(
                tanggal,
                start_date
            )
            for tanggal in missing_dates
        ])

        predictions = fallback_model.predict(
            X_fallback
        )

        for tanggal, prediction in zip(
            missing_dates,
            predictions
        ):

            if not np.isfinite(prediction):
                raise ValueError(
                    f"Prediksi imputasi tidak valid pada {tanggal}."
                )

            data.at[
                tanggal,
                "total_sales"
            ] = max(
                0.0,
                float(prediction)
            )

            data.at[
                tanggal,
                "imputation_method"
            ] = "Random Forest fallback"

    # --------------------------------------------------------
    # VALIDASI HASIL IMPUTASI
    # --------------------------------------------------------

    if data["total_sales"].isna().any():
        raise ValueError(
            f"Imputasi {outlet} gagal. "
            "Masih terdapat missing value."
        )

    if not np.isfinite(
        data["total_sales"].values
    ).all():
        raise ValueError(
            f"Terdapat nilai tidak valid pada {outlet}."
        )

    if (data["total_sales"] < 0).any():
        raise ValueError(
            f"Terdapat omzet negatif pada {outlet}."
        )

    result = data.reset_index()

    return result


# ============================================================
# 9. FORECASTING BiLSTM
# ============================================================

def forecast_omzet(
    df_sales,
    outlet=None,
    n_days=7,
    end_date=None
):

    # --------------------------------------------------------
    # VALIDASI PARAMETER
    # --------------------------------------------------------

    if (
        isinstance(n_days, bool)
        or not isinstance(n_days, int)
        or n_days < 1
    ):
        raise ValueError(
            "n_days harus berupa integer positif."
        )

    if outlet is not None and outlet not in MODEL_FILES:
        raise ValueError(
            f"Outlet tidak dikenal: {outlet}"
        )

    if not isinstance(df_sales, pd.DataFrame):
        raise TypeError(
            "df_sales harus berupa pandas DataFrame."
        )

    # --------------------------------------------------------
    # TENTUKAN OUTLET
    # --------------------------------------------------------

    selected_outlets = (
        [outlet]
        if outlet is not None
        else list(MODEL_FILES.keys())
    )

    # Load model satu kali untuk seluruh proses.
    model_configs = get_model_config()

    forecast_results = []
    imputed_results = []

    # ========================================================
    # LOOP SETIAP OUTLET
    # ========================================================

    for outlet_name in selected_outlets:

        config = model_configs[outlet_name]

        model = config["bilstm"]
        scaler = config["scaler"]
        window = config["window"]

        # ----------------------------------------------------
        # IMPUTASI SEBELUM FORECASTING
        # ----------------------------------------------------

        data = impute_sales(
            df_sales=df_sales,
            outlet=outlet_name,
            end_date=end_date
        )

        imputed_results.append(data)

        # ----------------------------------------------------
        # VALIDASI DATA
        # ----------------------------------------------------

        if len(data) < window:
            raise ValueError(
                f"Data {outlet_name} kurang dari "
                f"window {window} hari."
            )

        values = (
            data["total_sales"]
            .astype(float)
            .values
            .reshape(-1, 1)
        )

        if not np.isfinite(values).all():
            raise ValueError(
                f"Data input BiLSTM {outlet_name} "
                "mengandung nilai tidak valid."
            )

        # Pastikan tanggal berurutan.
        date_diff = data["tanggal"].diff().dropna()

        if not date_diff.eq(
            pd.Timedelta(days=1)
        ).all():
            raise ValueError(
                f"Data tanggal {outlet_name} "
                "tidak berurutan."
            )

        # ----------------------------------------------------
        # NORMALISASI WINDOW TERAKHIR
        # ----------------------------------------------------

        sequence = scaler.transform(
            values[-window:]
        )

        if sequence.shape != (window, 1):
            raise ValueError(
                f"Shape sequence {outlet_name} tidak sesuai. "
                f"Shape saat ini: {sequence.shape}"
            )

        last_date = data["tanggal"].max()

        # ----------------------------------------------------
        # RECURSIVE FORECASTING
        # ----------------------------------------------------

        for day in range(1, n_days + 1):

            X_input = sequence.reshape(
                1,
                window,
                1
            )

            prediction_scaled = model.predict(
                X_input,
                verbose=0
            )

            prediction_scaled = np.asarray(
                prediction_scaled
            )

            if prediction_scaled.size != 1:
                raise ValueError(
                    f"Output model {outlet_name} "
                    "harus menghasilkan satu nilai."
                )

            if not np.isfinite(prediction_scaled).all():
                raise ValueError(
                    f"Prediksi BiLSTM {outlet_name} "
                    "menghasilkan NaN atau infinity."
                )

            prediction_scaled_value = float(
                prediction_scaled.reshape(-1)[0]
            )

            prediction_original = scaler.inverse_transform(
                np.array([
                    [prediction_scaled_value]
                ])
            )[0, 0]

            if not np.isfinite(prediction_original):
                raise ValueError(
                    f"Hasil inverse scaling {outlet_name} "
                    "tidak valid."
                )

            prediction_original = max(
                0.0,
                float(prediction_original)
            )

            forecast_date = (
                last_date
                + pd.Timedelta(days=day)
            )

            forecast_results.append({
                "tanggal": forecast_date,
                "outlet": outlet_name,
                "forecast_total_sales": prediction_original
            })

            # Masukkan prediksi ke sequence
            # untuk forecasting hari berikutnya.

            sequence = np.vstack([
                sequence[1:],
                np.array([[prediction_scaled_value]])
            ])

    # ========================================================
    # GABUNGKAN HASIL FORECASTING
    # ========================================================

    df_forecast = pd.DataFrame(
        forecast_results,
        columns=[
            "tanggal",
            "outlet",
            "forecast_total_sales"
        ]
    )

    df_sales_imputed = pd.concat(
        imputed_results,
        ignore_index=True
    )

    return df_forecast, df_sales_imputed


# ============================================================
# 10. INFORMASI MODULE
# ============================================================

print("Forecasting module berhasil dimuat.")
print("Project directory:", BASE_DIR)
print("Model directory:", MODEL_DIR)
