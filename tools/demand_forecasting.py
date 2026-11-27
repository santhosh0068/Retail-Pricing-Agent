import sqlite3
from pathlib import Path

import pandas as pd
from xgboost import XGBRegressor
from strands import tool


# --------------------------------------------------
# Paths
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "Pricing.db"
MODEL_PATH = BASE_DIR / "demand_model.json"
SKU_MAPPING_PATH = BASE_DIR / "sku_mapping.csv"


# --------------------------------------------------
# Demand Forecasting Tool
# --------------------------------------------------

@tool
def predict_future_demand(
    sku: str,
    selling_price: float,
    competitor_price: float,
    days: int = 7,
    promotion: int = 0
) -> dict:
    """
    Predict future demand for a SKU using the trained XGBoost model.

    Args:
        sku: Product SKU.
        selling_price: Proposed selling price.
        competitor_price: Current competitor price.
        days: Number of future days to forecast.
        promotion: 1 if promotion is active, otherwise 0.
    """

    # ----------------------------------------------
    # Validate input
    # ----------------------------------------------

    if days <= 0:
        return {
            "success": False,
            "message": "days must be greater than zero."
        }

    if selling_price <= 0:
        return {
            "success": False,
            "message": "selling_price must be greater than zero."
        }

    if competitor_price <= 0:
        return {
            "success": False,
            "message": "competitor_price must be greater than zero."
        }

    # ----------------------------------------------
    # Check model
    # ----------------------------------------------

    if not MODEL_PATH.exists():
        return {
            "success": False,
            "message": "demand_model.json not found."
        }

    if not SKU_MAPPING_PATH.exists():
        return {
            "success": False,
            "message": "sku_mapping.csv not found."
        }

    # ----------------------------------------------
    # Load XGBoost model
    # ----------------------------------------------

    model = XGBRegressor()
    model.load_model(str(MODEL_PATH))

    # ----------------------------------------------
    # Load SKU mapping
    # ----------------------------------------------

    sku_mapping = pd.read_csv(SKU_MAPPING_PATH)

    sku_row = sku_mapping[
        sku_mapping["sku"] == sku
    ]

    if sku_row.empty:
        return {
            "success": False,
            "message": f"{sku} not found in SKU mapping."
        }

    sku_code = int(
        sku_row.iloc[0]["sku_code"]
    )

    # ----------------------------------------------
    # Load sales history
    # ----------------------------------------------

    if not DB_PATH.exists():
        return {
            "success": False,
            "message": "Pricing.db not found."
        }

    conn = sqlite3.connect(DB_PATH)

    query = """
        SELECT date, units_sold
        FROM sales_history
        WHERE sku = ?
        ORDER BY date
    """

    df = pd.read_sql_query(
        query,
        conn,
        params=(sku,)
    )

    conn.close()

    if df.empty:
        return {
            "success": False,
            "message": f"No sales history found for {sku}."
        }

    if len(df) < 30:
        return {
            "success": False,
            "message": (
                f"Not enough historical data for {sku}. "
                f"At least 30 records are required."
            )
        }

    # ----------------------------------------------
    # Prepare history
    # ----------------------------------------------

    df["date"] = pd.to_datetime(df["date"])

    history = df[
        ["date", "units_sold"]
    ].copy()

    last_date = history["date"].max()

    predictions = []

    # ----------------------------------------------
    # Future prediction
    # ----------------------------------------------

    for i in range(1, days + 1):

        future_date = (
            last_date +
            pd.Timedelta(days=i)
        )

        units = history["units_sold"]

        # Lag features
        lag_1 = units.iloc[-1]
        lag_7 = units.iloc[-7]
        lag_14 = units.iloc[-14:]

        lag_14_value = lag_14.iloc[0]

        # Rolling features
        rolling_7 = units.iloc[-7:].mean()

        rolling_14 = units.iloc[-14:].mean()

        rolling_30 = units.iloc[-30:].mean()

        # Price difference
        price_difference = (
            selling_price -
            competitor_price
        )

        # ------------------------------------------
        # Create model input
        # ------------------------------------------

        X_future = pd.DataFrame([
            {
                "sku_code": sku_code,
                "selling_price": selling_price,
                "competitor_price": competitor_price,
                "promotion": promotion,
                "price_difference": price_difference,
                "day_of_week": future_date.dayofweek,
                "month": future_date.month,
                "day_of_month": future_date.day,
                "week_of_year": int(
                    future_date.isocalendar().week
                ),
                "lag_1": lag_1,
                "lag_7": lag_7,
                "lag_14": lag_14_value,
                "rolling_7": rolling_7,
                "rolling_14": rolling_14,
                "rolling_30": rolling_30
            }
        ])

        # ------------------------------------------
        # Predict
        # ------------------------------------------

        prediction = model.predict(
            X_future
        )[0]

        prediction = max(
            0,
            float(prediction)
        )

        prediction = round(
            prediction,
            2
        )

        predictions.append(
            {
                "date": future_date.strftime(
                    "%Y-%m-%d"
                ),
                "predicted_units": prediction
            }
        )

        # Add prediction to history so the
        # next day can use it as lag data.
        history.loc[
            len(history)
        ] = [
            future_date,
            prediction
        ]

    # ----------------------------------------------
    # Calculate averages
    # ----------------------------------------------

    historical_average = (
        history["units_sold"]
        .iloc[:-days]
        .tail(7)
        .mean()
    )

    future_average = (
        sum(
            item["predicted_units"]
            for item in predictions
        )
        / len(predictions)
    )

    # ----------------------------------------------
    # Determine trend
    # ----------------------------------------------

    if future_average > historical_average * 1.05:
        trend = "INCREASING"

    elif future_average < historical_average * 0.95:
        trend = "DECREASING"

    else:
        trend = "STABLE"

    # ----------------------------------------------
    # Return result
    # ----------------------------------------------

    return {
        "success": True,
        "sku": sku,
        "forecast_days": days,
        "selling_price": round(
            selling_price,
            2
        ),
        "competitor_price": round(
            competitor_price,
            2
        ),
        "promotion": promotion,
        "historical_7_day_average": round(
            float(historical_average),
            2
        ),
        "future_average_demand": round(
            float(future_average),
            2
        ),
        "demand_trend": trend,
        "predictions": predictions
    }