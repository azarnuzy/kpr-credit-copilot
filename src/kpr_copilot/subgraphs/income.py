"""Income subgraph: compute verified income and income findings."""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from ..context import Context
from ..domain.income import income_findings, verified_income
from ..state import IncomeOutput, IncomeState


def compute_income(state: IncomeState) -> dict:
    return {"income": verified_income(state["extracted"])}


def find_income_findings(state: IncomeState, runtime: Runtime[Context]) -> dict:
    findings = income_findings(
        state["extracted"], state.get("income"), runtime.context.limits
    )
    return {"findings": findings}


def build_income_graph():
    builder = StateGraph(
        IncomeState,
        output_schema=IncomeOutput,
        context_schema=Context,
    )
    builder.add_node("compute_income", compute_income)
    builder.add_node("find_income_findings", find_income_findings)
    builder.add_edge(START, "compute_income")
    builder.add_edge("compute_income", "find_income_findings")
    builder.add_edge("find_income_findings", END)
    return builder.compile()


income_graph = build_income_graph()