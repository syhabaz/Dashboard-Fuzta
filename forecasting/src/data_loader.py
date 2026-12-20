
import pandas as pd
from sqlalchemy import text

from src.database import engine


def get_daily_sales_history(
    start_date=None,
    end_date=None,
    branch_name=None
):

    query = text("""
        SELECT
            DATE(order_time) AS tanggal,
            outlet,
            SUM(total_sales) AS total_sales,
            COUNT(*) AS jumlah_transaksi
        FROM mart.vw_chatbot_transactions
        WHERE order_time IS NOT NULL

          AND (
              CAST(:start_date AS DATE) IS NULL
              OR DATE(order_time) >= CAST(:start_date AS DATE)
          )

          AND (
              CAST(:end_date AS DATE) IS NULL
              OR DATE(order_time) <= CAST(:end_date AS DATE)
          )

          AND (
              :branch_name IS NULL
              OR outlet ILIKE :branch_name
          )

        GROUP BY
            DATE(order_time),
            outlet

        ORDER BY
            outlet,
            tanggal;
    """)

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "branch_name": (
            f"%{branch_name}%"
            if branch_name else None
        )
    }

    with engine.connect() as conn:
        df = pd.read_sql(
            query,
            conn,
            params=params
        )

    if not df.empty:
        df["tanggal"] = pd.to_datetime(df["tanggal"])

    return df
