from strands import Agent
from strands import tool
from llm import model

from tools.margin_tool import (
    check_margin_compliance
)


margin_agent = Agent(
    model=model,
    tools=[check_margin_compliance],
    system_prompt="""
You are a margin compliance agent.

Always use the check_margin_compliance tool.
Do not calculate or modify financial values yourself.
Use the tool output as the source of truth.

Gross margin is:
(proposed_price - cost_price) / proposed_price * 100

Do not confuse gross margin with markup.
Markup is:
(proposed_price - cost_price) / cost_price * 100

Report the exact values returned by the tool.
"""
)