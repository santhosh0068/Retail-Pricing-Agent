import sqlite3
from strands import tool


DB_PATH = "Pricing.db"


@tool
def check_margin_compliance(
    sku: str,
    proposed_price: float
) -> dict:
    """
    Check whether a proposed price complies
    with minimum margin and maximum discount rules.
    """

    conn = sqlite3.connect(DB_PATH)

    # --------------------------------
    # Get product information
    # --------------------------------

    product = conn.execute(
        """
        SELECT
            product_name,
            cost_price,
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
    cost_price = product[1]
    current_price = product[2]

    # --------------------------------
    # Get pricing rules
    # --------------------------------

    rules = conn.execute(
        """
        SELECT
            minimum_margin,
            maximum_discount
        FROM pricing_rules
        WHERE sku = ?
        """,
        (sku,)
    ).fetchone()

    conn.close()

    if rules is None:

        return {
            "success": False,
            "message": (
                f"No pricing rules found "
                f"for {sku}."
            )
        }

    minimum_margin = rules[0]
    maximum_discount = rules[1]

    # --------------------------------
    # Calculate margin
    # --------------------------------

    if proposed_price <= 0:

        return {
            "success": False,
            "message": "Proposed price must be greater than zero."
        }

    margin_percent = (
        (
            proposed_price
            - cost_price
        )
        / proposed_price
    ) * 100

    # --------------------------------
    # Calculate discount
    # --------------------------------

    discount_percent = (
        (
            current_price
            - proposed_price
        )
        / current_price
    ) * 100

    # --------------------------------
    # Check minimum margin
    # --------------------------------

    margin_compliant = (
        margin_percent >= minimum_margin
    )

    # --------------------------------
    # Check maximum discount
    # --------------------------------

    discount_compliant = (
        discount_percent <= maximum_discount
    )

    # --------------------------------
    # Overall compliance
    # --------------------------------

    compliant = (
        margin_compliant
        and discount_compliant
    )

    # --------------------------------
    # Return result
    # --------------------------------

    return {

        "success": True,

        "sku": sku,

        "product_name":
            product_name,

        "cost_price":
            round(cost_price, 2),

        "current_price":
            round(current_price, 2),

        "proposed_price":
            round(proposed_price, 2),

        "minimum_margin_required":
            round(minimum_margin, 2),

        "actual_margin":
            round(margin_percent, 2),

        "maximum_discount_allowed":
            round(maximum_discount, 2),

        "actual_discount":
            round(discount_percent, 2),

        "margin_compliant":
            margin_compliant,

        "discount_compliant":
            discount_compliant,

        "compliant":
            compliant
    }