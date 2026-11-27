from strands import Agent, tool

@tool
def calculate_price_recommendation(
    sku: str,
    current_price: float,
    cost_price: float,
    minimum_margin: float,
    demand_results: list,
    competitor_price: float
) -> dict:
    """
    Calculate the best price based on:
    - Expected demand
    - Expected profit
    - Minimum margin
    - Competitor price
    """

    if current_price <= 0:
        return {
            "success": False,
            "error": "Current price must be greater than 0."
        }

    if cost_price <= 0:
        return {
            "success": False,
            "error": "Cost price must be greater than 0."
        }

    if minimum_margin < 0 or minimum_margin >= 100:
        return {
            "success": False,
            "error": "Minimum margin must be between 0 and 100."
        }

    if not demand_results:
        return {
            "success": False,
            "error": "No demand forecast results available."
        }

    candidates = []

    for item in demand_results:
        price = float(item["price"])
        demand = float(item["expected_demand"])

        gross_margin = ((price - cost_price) / price) * 100
        margin_compliant = gross_margin >= minimum_margin
        expected_revenue = price * demand
        expected_profit = (price - cost_price) * demand

        if competitor_price > 0:
            competitive_price_index = price / competitor_price
        else:
            competitive_price_index = None

        candidates.append({
            "price": price,
            "expected_demand": demand,
            "gross_margin": round(gross_margin, 2),
            "margin_compliant": margin_compliant,
            "expected_revenue": round(expected_revenue, 2),
            "expected_profit": round(expected_profit, 2),
            "competitive_price_index": (
                round(competitive_price_index, 3)
                if competitive_price_index is not None
                else None
            )
        })

    compliant_candidates = [
        item for item in candidates
        if item["margin_compliant"]
    ]

    if not compliant_candidates:
        return {
            "success": True,
            "sku": sku,
            "recommendation": "NO_CHANGE",
            "message": (
                "No candidate price satisfies "
                "the minimum margin requirement."
            ),
            "current_price": current_price,
            "minimum_margin": minimum_margin,
            "candidates": candidates
        }

    best_price = max(
        compliant_candidates,
        key=lambda x: x["expected_profit"]
    )

    recommended_price = best_price["price"]

    if recommended_price < current_price:
        action = "DECREASE"
    elif recommended_price > current_price:
        action = "INCREASE"
    else:
        action = "NO_CHANGE"

    return {
        "success": True,
        "sku": sku,
        "current_price": current_price,
        "recommended_price": recommended_price,
        "action": action,
        "expected_demand": best_price["expected_demand"],
        "expected_revenue": best_price["expected_revenue"],
        "expected_profit": best_price["expected_profit"],
        "gross_margin": best_price["gross_margin"],
        "minimum_margin": minimum_margin,
        "margin_compliant": best_price["margin_compliant"],
        "competitor_price": competitor_price,
        "competitive_price_index": best_price["competitive_price_index"],
        "candidates": candidates
    }

price_recommendation_agent = Agent(
    name="price_recommendation_agent",
    tools=[calculate_price_recommendation],
    system_prompt="""
You are a Retail Price Recommendation Agent.

Your job is to analyze the results produced by:

1. Demand Forecasting Agent
2. Competitive Intelligence Agent
3. Margin Compliance Agent

Your responsibility is to provide the final pricing recommendation.

IMPORTANT BUSINESS RULES:

1. Never recommend a price that violates
   the minimum margin.

2. Margin compliance is a HARD constraint.

3. Expected profit is the primary optimization
   objective.

4. Consider competitor pricing when explaining
   the recommendation.

5. Do not invent demand values.

6. Do not invent competitor prices.

7. Do not override a margin compliance failure.

8. Use the calculate_price_recommendation tool
   for price calculations.

9. The workflow/orchestrator controls the execution
   of agents. You do not control the workflow.

Your final answer should clearly explain:

- Current price
- Recommended price
- Price action
- Expected demand
- Competitor price
- Competitive price index
- Gross margin
- Minimum margin
- Margin compliance
- Expected revenue
- Expected profit
- Reason for recommendation

Make the recommendation explainable to a
Head of Merchandising or Category Director.
"""
)