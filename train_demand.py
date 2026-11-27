import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "Pricing.db"
MODEL_PATH = BASE_DIR / "demand_model.json"
SKU_MAPPING_PATH = BASE_DIR / "sku_mapping.csv"


def load_data():
    conn = sqlite3.connect(DB_PATH)

    query = """
    SELECT
        s.date,
        s.sku,
        s.units_sold,
        s.selling_price,
        s.promotion,
        COALESCE(AVG(c.price), s.selling_price) AS competitor_price
    FROM sales_history s
    LEFT JOIN competitor_prices c
        ON s.sku = c.sku
        AND s.date = c.date
    GROUP BY
        s.date,
        s.sku,
        s.units_sold,
        s.selling_price,
        s.promotion
    ORDER BY s.sku, s.date
    """

    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


def create_features(df):
    df["date"] = pd.to_datetime(df["date"])

    df = df.sort_values(
        ["sku", "date"]
    ).reset_index(drop=True)

    df["day_of_week"] = df["date"].dt.dayofweek
    df["month"] = df["date"].dt.month
    df["day_of_month"] = df["date"].dt.day
    df["week_of_year"] = (
        df["date"].dt.isocalendar().week.astype(int)
    )

    df["price_difference"] = (
        df["selling_price"] - df["competitor_price"]
    )

    df["lag_1"] = (
        df.groupby("sku")["units_sold"].shift(1)
    )

    df["lag_7"] = (
        df.groupby("sku")["units_sold"].shift(7)
    )

    df["lag_14"] = (
        df.groupby("sku")["units_sold"].shift(14)
    )

    df["rolling_7"] = (
        df.groupby("sku")["units_sold"]
        .transform(
            lambda x: x.rolling(
                7, min_periods=1
            ).mean()
        )
    )

    df["rolling_14"] = (
        df.groupby("sku")["units_sold"]
        .transform(
            lambda x: x.rolling(
                14, min_periods=1
            ).mean()
        )
    )

    df["rolling_30"] = (
        df.groupby("sku")["units_sold"]
        .transform(
            lambda x: x.rolling(
                30, min_periods=1
            ).mean()
        )
    )

    df = df.dropna(
        subset=["lag_1", "lag_7", "lag_14"]
    )

    return df


def train_model():
    print("Loading data...")

    df = load_data()

    print(f"Raw rows: {len(df)}")

    if df.empty:
        raise ValueError(
            "No data found in sales_history."
        )

    df = create_features(df)

    print(
        f"Rows after feature engineering: {len(df)}"
    )

    print("\nRows per SKU:")
    print(df["sku"].value_counts())

    if len(df) < 2:
        raise ValueError(
            "Not enough rows available after feature engineering."
        )

    sku_values = sorted(df["sku"].unique())

    sku_mapping = pd.DataFrame({
        "sku": sku_values,
        "sku_code": range(len(sku_values))
    })

    sku_mapping.to_csv(
        SKU_MAPPING_PATH,
        index=False
    )

    sku_to_code = dict(
        zip(
            sku_mapping["sku"],
            sku_mapping["sku_code"]
        )
    )

    df["sku_code"] = df["sku"].map(sku_to_code)

    features = [
        "sku_code",
        "selling_price",
        "competitor_price",
        "promotion",
        "price_difference",
        "day_of_week",
        "month",
        "day_of_month",
        "week_of_year",
        "lag_1",
        "lag_7",
        "lag_14",
        "rolling_7",
        "rolling_14",
        "rolling_30"
    ]

    target = "units_sold"

    df = df.sort_values(
        "date"
    ).reset_index(drop=True)

    split_index = int(len(df) * 0.8)

    if split_index <= 0:
        raise ValueError(
            "Training dataset is empty."
        )

    if split_index >= len(df):
        raise ValueError(
            "Test dataset is empty."
        )

    train_df = df.iloc[:split_index]
    test_df = df.iloc[split_index:]

    X_train = train_df[features]
    y_train = train_df[target]

    X_test = test_df[features]
    y_test = test_df[target]

    print("\nDataset split:")
    print(f"Total rows: {len(df)}")
    print(f"Training rows: {len(X_train)}")
    print(f"Testing rows: {len(X_test)}")

    print("\nTraining XGBoost...")

    model = XGBRegressor(
        n_estimators=500,
        learning_rate=0.05,
        max_depth=6,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="reg:squarederror",
        random_state=42
    )

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    mae = mean_absolute_error(
        y_test,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_test,
            predictions
        )
    )

    print("\nModel Evaluation:")
    print(f"MAE:  {mae:.2f}")
    print(f"RMSE: {rmse:.2f}")

    model.save_model(MODEL_PATH)

    print("\nModel saved to:")
    print(MODEL_PATH)

    print("\nSKU mapping saved to:")
    print(SKU_MAPPING_PATH)


if __name__ == "__main__":
    train_model()