import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
import matplotlib.pyplot as plt
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
FIGURE_DIR = BASE_DIR / "outputs" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)


def plot_forecast(df_forecast, outlet):

    forecast = df_forecast[
        df_forecast["outlet"] == outlet
    ].copy()

    forecast["tanggal"] = pd.to_datetime(
        forecast["tanggal"]
    )

    forecast = forecast.sort_values("tanggal")

    plt.figure(figsize=(12, 5))

    plt.plot(
        forecast["tanggal"],
        forecast["forecast_total_sales"],
        marker="o",
        linewidth=2
    )

    plt.title(f"Prediksi Omzet 7 Hari - {outlet}")
    plt.xlabel("Tanggal")
    plt.ylabel("Prediksi Omzet (Rp)")
    plt.grid(alpha=0.3)
    plt.xticks(rotation=45)

    plt.tight_layout()

    filename = (
        outlet.lower().replace(" ", "_")
        + "_forecast.png"
    )

    plt.savefig(
        FIGURE_DIR / filename,
        dpi=300,
        bbox_inches="tight"
    )

    plt.show()
    plt.close()
