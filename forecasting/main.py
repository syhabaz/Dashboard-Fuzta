
import pandas as pd

from src.database import test_connection
from src.data_loader import get_daily_sales_history
from src.forecasting import forecast_omzet
from src.visualization import plot_forecast


def main():

    print("=" * 70)
    print("PIZZA FUZTA - FORECASTING SYSTEM")
    print("=" * 70)

    # 1. DATABASE CONNECTION
    print("\n[1] Memeriksa koneksi database...")

    connection = test_connection()

    if not connection["status"]:
        raise ConnectionError(
            f"Koneksi database gagal: {connection['error']}"
        )

    print("Database:", connection["database"])
    print("Status: Connected")

    # 2. LOAD DATA
    print("\n[2] Mengambil data penjualan...")

    df_sales = get_daily_sales_history()

    if df_sales.empty:
        raise ValueError("Data penjualan tidak ditemukan.")

    print("Jumlah data:", len(df_sales))
    print("Outlet:", df_sales["outlet"].unique())

    # 3. FORECASTING
    print("\n[3] Menjalankan forecasting 7 hari...")

    df_forecast, df_sales_imputed = forecast_omzet(
        df_sales=df_sales,
        n_days=7
    )

    # 4. DISPLAY PREDICTIONS
    print("\n[4] HASIL PREDIKSI OMZET 7 HARI")
    print("=" * 70)

    df_karah = df_forecast[
        df_forecast["outlet"] == "Pizza Fuzta Karah"
    ][["tanggal", "forecast_total_sales"]].reset_index(drop=True)

    df_medokan = df_forecast[
        df_forecast["outlet"] == "Pizza Fuzta Medokan"
    ][["tanggal", "forecast_total_sales"]].reset_index(drop=True)

    df_comparison = pd.concat(
        [
            df_karah.rename(columns={
                "tanggal": "Tanggal Karah",
                "forecast_total_sales": "Prediksi Karah (Rp)"
            }),
            df_medokan.rename(columns={
                "tanggal": "Tanggal Medokan",
                "forecast_total_sales": "Prediksi Medokan (Rp)"
            })
        ],
        axis=1
    )

    print(
        df_comparison.to_string(
            index=False,
            formatters={
                "Prediksi Karah (Rp)": "{:,.2f}".format,
                "Prediksi Medokan (Rp)": "{:,.2f}".format
            }
        )
    )

    # 5. VISUALIZATION
    print("\n[5] Membuat grafik prediksi...")

    plot_forecast(
        df_forecast,
        "Pizza Fuzta Karah"
    )

    plot_forecast(
        df_forecast,
        "Pizza Fuzta Medokan"
    )

    print("\n" + "=" * 70)
    print("FORECASTING SELESAI")
    print("=" * 70)


if __name__ == "__main__":
    main()
