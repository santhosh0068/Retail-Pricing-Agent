
import sqlite3
from pathlib import Path
from datetime import date, timedelta
import pandas as pd
import streamlit as st
from tools.demand_forecasting import predict_future_demand

DB = Path(__file__).resolve().parent / "Pricing.db"
st.set_page_config(page_title="Retail Pricing Dashboard", page_icon="💰", layout="wide")
st.title("💰 Retail Pricing Dashboard")

def query(sql, params=()):
    with sqlite3.connect(DB) as conn:
        return pd.read_sql_query(sql, conn, params=params)

def find_col(table, options):
    cols = query(f"PRAGMA table_info({table})")["name"].tolist()
    return next((c for c in options if c in cols), None)

# Product details
products = query("SELECT * FROM products")
sku_col = find_col("products", ["sku", "SKU", "product_sku"])
price_col = find_col("products", ["current_price", "selling_price", "price"])
cost_col = find_col("products", ["cost_price", "unit_cost", "cost"])
name_col = find_col("products", ["product_name", "name"])

if products.empty or not all([sku_col, price_col, cost_col]):
    st.error("Check products table columns.")
    st.stop()

sku = st.selectbox("Select Product", products[sku_col].astype(str).tolist())
product = products[products[sku_col].astype(str) == sku].iloc[0]
current_price = float(product[price_col])
cost_price = float(product[cost_col])
st.subheader(f"{product[name_col] if name_col else sku} ({sku})")

# Sales history
sales_sku = find_col("sales_history", ["sku", "SKU", "product_sku"])
date_col = find_col("sales_history", ["date", "sale_date"])
units_col = find_col("sales_history", ["units_sold", "quantity", "units"])

if not all([sales_sku, date_col, units_col]):
    st.error("Check sales_history table columns.")
    st.stop()

sales = query(
    f'SELECT "{date_col}", "{units_col}" FROM sales_history WHERE "{sales_sku}"=?',
    (sku,)
)
if sales.empty:
    st.error(f"No sales history found for {sku}.")
    st.stop()

sales[date_col] = pd.to_datetime(sales[date_col], errors="coerce").dt.date
sales[units_col] = pd.to_numeric(sales[units_col], errors="coerce")
sales = sales.dropna(subset=[date_col, units_col])

# Yesterday and last seven completed days
today = date.today()
yesterday = today - timedelta(days=1)
week_start = today - timedelta(days=7)

yesterday_units = sales.loc[sales[date_col] == yesterday, units_col].sum()
last_week_units = sales.loc[
    (sales[date_col] >= week_start) & (sales[date_col] < today), units_col
].sum()

st.subheader("Sales Overview")
a, b = st.columns(2)
a.metric("Yesterday's Units Sold", int(yesterday_units))
b.metric("Last 7 Days' Units Sold", int(last_week_units))

# Competitor price
comp_sku = find_col("competitor_prices", ["sku", "SKU", "product_sku"])
comp_price_col = find_col("competitor_prices", ["price", "competitor_price"])
comp_date_col = find_col("competitor_prices", ["date", "price_date"])

if not comp_sku or not comp_price_col:
    st.error("Check competitor_prices table columns.")
    st.stop()

comp_sql = f'SELECT "{comp_price_col}" FROM competitor_prices WHERE "{comp_sku}"=?'
if comp_date_col:
    comp_sql += f' ORDER BY "{comp_date_col}" DESC'

comp = query(comp_sql, (sku,))
comp[comp_price_col] = pd.to_numeric(comp[comp_price_col], errors="coerce")
comp = comp.dropna(subset=[comp_price_col])
if comp.empty:
    st.error(f"No competitor price found for {sku}.")
    st.stop()
competitor_price = float(comp.iloc[0][comp_price_col])

# Minimum margin rule from database
rule_sku = find_col("pricing_rules", ["sku", "SKU", "product_sku"])
margin_col = find_col("pricing_rules", [
    "minimum_margin", "min_margin", "min_margin_pct",
    "minimum_margin_pct", "minimum_margin_percent"
])

if not margin_col:
    st.error("Minimum margin column not found in pricing_rules.")
    st.stop()

rules = query("SELECT * FROM pricing_rules")
if rule_sku:
    rules = rules[rules[rule_sku].astype(str) == sku]
if rules.empty:
    st.error(f"No pricing rule found for {sku}.")
    st.stop()

minimum_margin = pd.to_numeric(pd.Series([rules.iloc[0][margin_col]]), errors="coerce").iloc[0]
if pd.isna(minimum_margin):
    st.error("Minimum margin value in database is invalid.")
    st.stop()
minimum_margin = float(minimum_margin)
if 0 < minimum_margin < 1:
    minimum_margin *= 100

# Price slider
st.subheader("Pricing Controls")
proposed_price = st.slider(
    "Change Price",
    min_value=round(current_price * 0.90, 2),
    max_value=round(current_price * 1.20, 2),
    value=round(current_price, 2),
    step=0.01
)

# Seven-day demand forecast
try:
    forecast = predict_future_demand(
        sku=sku,
        selling_price=proposed_price,
        competitor_price=competitor_price,
        days=7,
        promotion=0
    )
except Exception as e:
    st.error(f"Forecast failed: {e}")
    st.stop()

if not isinstance(forecast, dict) or forecast.get("success") is False:
    st.error(f"Invalid forecast result: {forecast}")
    st.stop()

daily_demand = forecast.get("future_average_demand")
if daily_demand is None and forecast.get("predictions"):
    predictions = forecast["predictions"]
    daily_demand = sum(float(p["predicted_units"]) for p in predictions) / len(predictions)
if daily_demand is None:
    st.error(f"Could not extract demand from forecast: {forecast}")
    st.stop()

forecast_units = max(0, float(daily_demand) * 7)

# Demand trend and influencing factors
historical_demand = float(forecast.get("historical_7_day_average", 0))
future_demand = float(forecast.get("future_average_demand", daily_demand))
demand_trend = forecast.get("demand_trend", "UNKNOWN").upper()

demand_change = future_demand - historical_demand
change_pct = (
    (demand_change / historical_demand) * 100
    if historical_demand > 0 else 0
)

st.subheader("Demand Trend Analysis")

a, b, c = st.columns(3)
a.metric("Historical Daily Demand", f"{historical_demand:.2f} units")
b.metric("Forecast Daily Demand", f"{future_demand:.2f} units",
         delta=f"{demand_change:+.2f} units/day")
c.metric("Demand Change", f"{change_pct:+.2f}%")

if demand_trend == "INCREASING":
    st.success("Demand is expected to increase.")
elif demand_trend == "DECREASING":
    st.warning("Demand is expected to decrease.")
else:
    st.info(f"Demand trend: {demand_trend}")

st.subheader("Factors Used in the Forecast")
factor_data = pd.DataFrame({
    "Factor": ["Proposed selling price", "Competitor price", "Promotion"],
    "Value": [f"${proposed_price:.2f}", f"${competitor_price:.2f}", "No promotion"]
})
st.dataframe(factor_data, hide_index=True, use_container_width=True)

st.caption(
    "The forecast uses the inputs supplied to your model. "
    "These inputs are not necessarily the proven causes of the demand change."
)
# Calculate changed-price results
gross_margin = (proposed_price - cost_price) / proposed_price * 100 if proposed_price > 0 else 0
revenue = proposed_price * forecast_units
profit = (proposed_price - cost_price) * forecast_units
margin_ok = gross_margin >= minimum_margin
price_index = proposed_price / competitor_price if competitor_price > 0 else 0

# Results
st.subheader("Pricing Results")
a, b, c, d = st.columns(4)
a.metric("Current Price", f"${current_price:.2f}")
b.metric("Changed Price", f"${proposed_price:.2f}", f"{proposed_price-current_price:+.2f}")
c.metric("Competitor Price", f"${competitor_price:.2f}")
d.metric("Minimum Margin Rule", f"{minimum_margin:.2f}%")

a, b, c, d = st.columns(4)
a.metric("Gross Margin", f"{gross_margin:.2f}%", f"{gross_margin-minimum_margin:+.2f}% vs minimum")
b.metric("Forecast Units (7 days)", f"{forecast_units:.1f}")
c.metric("Expected Revenue", f"${revenue:,.2f}")
d.metric("Expected Profit", f"${profit:,.2f}")

st.metric("Competitive Price Index", f"{price_index:.3f}")
if margin_ok:
    st.success("Margin Compliance: PASS")
else:
    st.error(f"Margin Compliance: FAIL — gross margin {gross_margin:.2f}% is below the database minimum of {minimum_margin:.2f}%.")

# Historical sales chart
st.subheader("Historical Sales")
daily_sales = sales.groupby(date_col)[units_col].sum().sort_index()
st.line_chart(daily_sales)