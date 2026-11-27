import json,sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "Pricing.db"
JSON_PATH = BASE_DIR / "pricing_data.json"


con=sqlite3.connect(DB_PATH)
cursor=con.cursor()
cursor.execute("PRAGMA foreign_keys = ON")
##PRODUCT TABLE
cursor.execute("""
CREATE TABLE IF NOT EXISTS products (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    brand TEXT NOT NULL,
    cost_price REAL NOT NULL,
    current_price REAL NOT NULL
)
""")
##SALES_HISTORY TABLE
cursor.execute("""
CREATE TABLE IF NOT EXISTS sales_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    sku TEXT NOT NULL,
    units_sold INTEGER NOT NULL,
    selling_price REAL NOT NULL,
    promotion INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (sku) REFERENCES products(sku)
)
""")
## COMPETITOR PRICING TABLE
cursor.execute("""
CREATE TABLE IF NOT EXISTS competitor_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    sku TEXT NOT NULL,
    competitor TEXT NOT NULL,
    price REAL NOT NULL,
    FOREIGN KEY (sku) REFERENCES products(sku)
)
""")
##INVENTORY TABLE
cursor.execute("""
CREATE TABLE IF NOT EXISTS inventory (
    sku TEXT PRIMARY KEY,
    stock_quantity INTEGER NOT NULL,
    reorder_level INTEGER NOT NULL,
    FOREIGN KEY (sku) REFERENCES products(sku)
)
""")
##PRICING_RULE TABLE
cursor.execute("""
CREATE TABLE IF NOT EXISTS pricing_rules (
    sku TEXT PRIMARY KEY,
    minimum_margin REAL NOT NULL,
    maximum_discount REAL NOT NULL,
    FOREIGN KEY (sku) REFERENCES products(sku)
)
""")

##PROMOTION TABLE
cursor.execute("""
CREATE TABLE IF NOT EXISTS promotions (
    promotion_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    discount_percent REAL NOT NULL,
    FOREIGN KEY (sku) REFERENCES products(sku)
)
""")


##LOAD DATA FROM JSON FILE
with open(JSON_PATH) as f:
    data = json.load(f)
 
for table in ["promotions", "pricing_rules", "inventory",
              "competitor_prices", "sales_history", "products"]:
    cursor.execute(f"DELETE FROM {table}")
 
for table in ["products", "sales_history", "competitor_prices",
              "inventory", "pricing_rules", "promotions"]:
    rows = data[table]
    cols = list(rows[0].keys())
    cursor.executemany(
        f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
        [tuple(r[c] for c in cols) for r in rows],
    )
 
con.commit()
 
for table in ["products", "sales_history", "competitor_prices",
              "inventory", "pricing_rules", "promotions"]:
    count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table:<18} {count:>5} rows")
 
con.close()