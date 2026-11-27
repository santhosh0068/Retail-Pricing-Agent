import sqlite3
from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END

from agent.demand_agent import demand_agent
from agent.competitor_agent import competitor_agent
from agent.margin_agent import margin_agent
from agent.price_recommondation_agent import calculate_price_recommendation
from tools.demand_forecasting import predict_future_demand


class PricingState(TypedDict, total=False):
    sku: str
    current_price: float
    proposed_price: float
    competitor_price: float
    cost_price: float
    minimum_margin: float
    days: int
    promotion: int

    demand_result: Any
    competitive_result: Any
    margin_result: Any
    demand_results: list

    recommendation: Any


def get_pricing_rules(sku):
    con = sqlite3.connect("Pricing.db")

    row = con.execute("""
        SELECT
            p.cost_price,
            p.current_price,
            r.minimum_margin
        FROM products p
        JOIN pricing_rules r
            ON p.sku = r.sku
        WHERE p.sku = ?
    """, (sku,)).fetchone()

    con.close()

    if not row:
        raise ValueError(f"{sku} not found")

    return {
        "cost_price": float(row[0]),
        "current_price": float(row[1]),
        "minimum_margin": float(row[2])
    }


def demand_node(state):
    result = predict_future_demand(
        sku=state["sku"],
        selling_price=state["proposed_price"],
        competitor_price=state["competitor_price"],
        days=state["days"],
        promotion=state["promotion"]
    )

    if not result["success"]:
        raise ValueError(
            result.get("error", "Demand forecast failed")
        )

    demand_results = [
        {
            "price": result["selling_price"],
            "expected_demand": result["future_average_demand"]
        }
    ]

    return {
        "demand_result": result,
        "demand_results": demand_results
    }


def competitive_node(state):
    result = competitor_agent(
        f"Analyze competitor pricing for {state['sku']} "
        f"at proposed price ${state['proposed_price']}."
    )
    return {"competitive_result": result}


def margin_node(state):
    result = margin_agent(
        f"""
        Check margin compliance for SKU {state["sku"]}.
        Proposed price: ${state["proposed_price"]}.
        Use the margin compliance tool.
        Return the minimum margin, actual margin,
        and whether the price is compliant.
        """
    )
    return {"margin_result": result}


def recommendation_node(state):
    recommendation = calculate_price_recommendation(
        sku=state["sku"],
        current_price=state["current_price"],
        cost_price=state["cost_price"],
        minimum_margin=state["minimum_margin"],
        demand_results=state["demand_results"],
        competitor_price=state["competitor_price"]
    )

    return {
        "recommendation": recommendation
    }


def build_pricing_graph():

    workflow = StateGraph(PricingState)

    workflow.add_node("demand", demand_node)
    workflow.add_node("competitive", competitive_node)
    workflow.add_node("margin", margin_node)
    workflow.add_node("recommendation", recommendation_node)

    workflow.add_edge(START, "demand")
    workflow.add_edge("demand", "competitive")
    workflow.add_edge("competitive", "margin")
    workflow.add_edge("margin", "recommendation")
    workflow.add_edge("recommendation", END)

    return workflow.compile()


pricing_workflow = build_pricing_graph()


def run_pricing_workflow(
    sku,
    current_price,
    proposed_price,
    competitor_price,
    days=7,
    promotion=0
):

    rules = get_pricing_rules(sku)

    initial_state = {
        "sku": sku,
        "current_price": current_price,
        "proposed_price": proposed_price,
        "competitor_price": competitor_price,
        "cost_price": rules["cost_price"],
        "minimum_margin": rules["minimum_margin"],
        "days": days,
        "promotion": promotion
    }

    return pricing_workflow.invoke(initial_state)