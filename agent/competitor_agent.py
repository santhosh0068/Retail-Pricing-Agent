from strands import Agent
from strands import tool
from llm import model
from tools.competitor_tool import analyze_competitor_prices


competitor_agent = Agent(
    model=model,
    tools=[analyze_competitor_prices],
    system_prompt="""
    You are a Competitive Intelligence Agent
    for a retail pricing system.

    Always use the analyze_competitor_prices tool
    when analyzing a SKU.

    Do not invent competitor prices.

    Explain:
    - Our current price
    - Competitor prices
    - Average competitor price
    - Competitive Price Index
    - Percentage difference
    - Price position

    Be concise.
    """
)
