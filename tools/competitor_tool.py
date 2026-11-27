import sqlite3
from strands import tool



DB_PATH = "Pricing.db"


@tool
def analyze_competitor_prices(sku: str) -> dict:
    """
    Analyze our product price against competitor prices.
    """
    conn = sqlite3.connect(DB_PATH)
    product = conn.execute(
        """
        SELECT
            product_name,
            current_price
        FROM products
        WHERE sku = ?
        """,
        (sku,)
    ).fetchone()

    if product is None:
        conn.close()

        return {
            "success": False,
            "message": f"SKU {sku} not found."
        }

    product_name = product[0]
    our_price = product[1]

    
    competitors = conn.execute(
        """
        SELECT
            competitor,
            price
        FROM competitor_prices
        WHERE sku = ?
        AND date = (
            SELECT MAX(date)
            FROM competitor_prices
            WHERE sku = ?
        )
        """,
        (sku, sku)
    ).fetchall()

    conn.close()

    if not competitors:

        return {
            "success": False,
            "message": (
                f"No competitor pricing found "
                f"for {sku}."
            )
        }

    competitor_prices = [
        row[1]
        for row in competitors
    ]

    average_competitor_price = (
        sum(competitor_prices)
        / len(competitor_prices)
    )


    competitive_price_index = (
        our_price
        / average_competitor_price
    )


    price_difference_percent = (
        (
            our_price
            - average_competitor_price
        )
        / average_competitor_price
    ) * 100

   

    if price_difference_percent > 5:

        position = "ABOVE_COMPETITORS"

    elif price_difference_percent < -5:

        position = "BELOW_COMPETITORS"

    else:

        position = "COMPETITIVE"

    
    return {

        "success": True,

        "sku": sku,

        "product_name":
            product_name,

        "our_price":
            round(our_price, 2),

        "competitors": [
            {
                "competitor": row[0],
                "price": round(row[1], 2)
            }
            for row in competitors
        ],

        "average_competitor_price":
            round(
                average_competitor_price,
                2
            ),

        "competitive_price_index":
            round(
                competitive_price_index,
                4
            ),

        "price_difference_percent":
            round(
                price_difference_percent,
                2
            ),

        "price_position":
            position
    }