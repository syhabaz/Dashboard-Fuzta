
# ============================================================
# FORECASTING PIZZA FUZTA
# RANDOM FOREST IMPUTATION + BiLSTM FORECASTING
# ============================================================

from pathlib import Path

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
# 2. LOAD MODEL DAN SCALER
# ============================================================

def load_artifacts():

    required_files = [
        "bilstm_pizza_fuzta_karah.keras",
        "bilstm_pizza_fuzta_medokan.keras",
        "scaler_pizza_fuzta_karah.pkl",
        "scaler_pizza_fuzta_medokan.pkl",
        "random_forest_karah.pkl",
        "random_forest_medokan.pkl"
    ]

    missing_files = [
        filename
        for filename in required_files
        if not (MODEL_DIR / filename).exists()
    ]

    if missing_files:
        raise FileNotFoundError(
            f"File model tidak ditemukan: {missing_files}"
        )

    artifacts = {

        # BiLSTM Karah
        "model_karah": load_model(
            MODEL_DIR / "bilstm_pizza_fuzta_karah.keras",
            compile=False
        ),

        # BiLSTM Medokan
        "model_medokan": load_model(
            MODEL_DIR / "bilstm_pizza_fuzta_medokan.keras",
            compile=False
        ),

        # Scaler Karah
        "scaler_karah": joblib.load(
            MODEL_DIR / "scaler_pizza_fuzta_karah.pkl"
        ),

        # Scaler Medokan
        "scaler_medokan": joblib.load(
            MODEL_DIR / "scaler_pizza_fuzta_medokan.pkl"
        ),

        # Random Forest utama Karah
        "rf_karah": joblib.load(
            MODEL_DIR / "random_forest_karah.pkl"
        ),

        # Random Forest utama Medokan
        "rf_medokan": joblib.load(
            MODEL_DIR / "random_forest_medokan.pkl"
        )
    }

    return artifacts


ARTIFACTS = load_artifacts()


# ============================================================
# 3. KONFIGURASI MODEL
# ============================================================

MODEL_CONFIG = {

    "Pizza Fuzta Karah": {

        "bilstm": ARTIFACTS["model_karah"],

        "scaler": ARTIFACTS["scaler_karah"],

        "rf": ARTIFACTS["rf_karah"],

        "window": 28

    },

    "Pizza Fuzta Medokan": {

        "bilstm": ARTIFACTS["model_medokan"],

        "scaler": ARTIFACTS["scaler_medokan"],

        "rf": ARTIFACTS["rf_medokan"],

        "window": 7

    }

}


# ============================================================
# 4. FITUR RANDOM FOREST UTAMA
# ============================================================

def create_rf_features(history, tanggal):

    tanggal = pd.Timestamp(tanggal)

    history = np.asarray(
        history,
        dtype=float
    )

    features = {

        "day_of_week": tanggal.dayofweek,

        "day": tanggal.day,

        "month": tanggal.month,

        "day_of_year": tanggal.dayofyear,

        "week_of_year": int(
            tanggal.isocalendar().week
        ),

        "lag_1": history[-1],

        "lag_7": history[-7],

        "lag_14": history[-14],

        "lag_28": history[-28],

        "rolling_mean_7": np.mean(
            history[-7:]
        ),

        "rolling_mean_28": np.mean(
            history[-28:]
        )

    }

    return pd.DataFrame([features])


# ============================================================
# 5. FITUR RANDOM FOREST FALLBACK
# ============================================================

def create_fallback_features(tanggal, start_date):

    tanggal = pd.Timestamp(tanggal)

    start_date = pd.Timestamp(start_date)

    features = {

        "day_of_week": tanggal.dayofweek,

        "day": tanggal.day,

        "month": tanggal.month,

        "day_of_year": tanggal.dayofyear,

        "week_of_year": int(
            tanggal.isocalendar().week
        ),

        "year": tanggal.year,

        "day_number": (
            tanggal - start_date
        ).days

    }

    return features


# ============================================================
# 6. RANDOM FOREST FALLBACK
# ============================================================

def train_fallback_model(data, original_mask):

    # Hanya gunakan data aktual asli
    training_data = data.loc[original_mask].copy()

    if len(training_data) < 2:

        raise ValueError(
            "Data aktual tidak cukup untuk melatih "
            "Random Forest fallback."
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
# 7. IMPUTASI RANDOM FOREST
# ============================================================

def impute_sales(
    df_sales,
    outlet,
    end_date=None
):

    if outlet not in MODEL_CONFIG:

        raise ValueError(
            f"Outlet tidak dikenal: {outlet}"
        )

    config = MODEL_CONFIG[outlet]

    rf_model = config["rf"]

    # --------------------------------------------------------
    # FILTER DATA OUTLET
    # --------------------------------------------------------

    required_columns = {
        "tanggal",
        "outlet",
        "total_sales"
    }

    if not required_columns.issubset(df_sales.columns):

        raise ValueError(
            f"Kolom wajib: {required_columns}"
        )

    data = df_sales[
        df_sales["outlet"] == outlet
    ].copy()

    if data.empty:

        raise ValueError(
            f"Data {outlet} tidak ditemukan."
        )

    data["tanggal"] = pd.to_datetime(
        data["tanggal"],
        errors="coerce"
    )

    data["total_sales"] = pd.to_numeric(
        data["total_sales"],
        errors="coerce"
    )

    data = data.dropna(
        subset=["tanggal"]
    )

    # --------------------------------------------------------
    # AGREGASI TANGGAL DUPLIKAT
    # --------------------------------------------------------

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
    # TENTUKAN TANGGAL AKHIR
    # --------------------------------------------------------

    last_actual_date = data["tanggal"].max()

    if end_date is None:

        end_date = pd.Timestamp.today().normalize()

    else:

        end_date = pd.Timestamp(
            end_date
        ).normalize()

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
    # SIMPAN MASK DATA ASLI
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

        if pd.notna(
            data.at[tanggal, "total_sales"]
        ):

            continue

        # Ambil 28 hari sebelum tanggal kosong
        previous_dates = pd.date_range(

            end=tanggal - pd.Timedelta(days=1),

            periods=28,

            freq="D"

        )

        history = data.reindex(
            previous_dates
        )["total_sales"]

        # RF utama hanya bekerja jika seluruh
        # histori 28 hari tersedia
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
                0,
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

            data.at[
                tanggal,
                "total_sales"
            ] = max(
                0,
                float(prediction)
            )

            data.at[
                tanggal,
                "imputation_method"
            ] = "Random Forest fallback"

    # --------------------------------------------------------
    # VALIDASI IMPUTASI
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

    result = data.reset_index()

    return result


# ============================================================
# 8. FORECASTING BiLSTM
# ============================================================

def forecast_omzet(
    df_sales,
    outlet=None,
    n_days=7,
    end_date=None
):

    if not isinstance(n_days, int) or n_days < 1:

        raise ValueError(
            "n_days harus berupa integer positif."
        )

    if outlet is not None and outlet not in MODEL_CONFIG:

        raise ValueError(
            f"Outlet tidak dikenal: {outlet}"
        )

    selected_outlets = (

        [outlet]

        if outlet is not None

        else list(MODEL_CONFIG.keys())

    )

    forecast_results = []

    imputed_results = []

    # --------------------------------------------------------
    # LOOP SETIAP OUTLET
    # --------------------------------------------------------

    for outlet_name in selected_outlets:

        config = MODEL_CONFIG[outlet_name]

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
                f"window {window}."
            )

        values = data[
            "total_sales"
        ].astype(float).values.reshape(-1, 1)

        # Pastikan tanggal berurutan
        if not data["tanggal"].diff().dropna().eq(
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

            prediction_original = scaler.inverse_transform(
                prediction_scaled.reshape(-1, 1)
            )[0, 0]

            prediction_original = max(
                0,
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

            # Masukkan hasil prediksi ke sequence
            sequence = np.vstack([

                sequence[1:],

                prediction_scaled.reshape(1, 1)

            ])

    # --------------------------------------------------------
    # GABUNGKAN HASIL
    # --------------------------------------------------------

    df_forecast = pd.DataFrame(
        forecast_results
    )

    df_sales_imputed = pd.concat(
        imputed_results,
        ignore_index=True
    )

    return df_forecast, df_sales_imputed


# ============================================================
# 9. INFORMASI MODULE
# ============================================================

print("Forecasting module berhasil dimuat.")

print("Project directory:", BASE_DIR)

print("Model directory:", MODEL_DIR)
