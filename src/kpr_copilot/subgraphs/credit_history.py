"""Credit history subgraph: existing installments, collectibility, and findings."""

from langgraph.graph import END, START, StateGraph

from ..domain.credit_history import (
    credit_history_findings,
    existing_installments,
    max_collectibility,
)
from ..state import CreditHistoryOutput, CreditHistoryState


def compute_installments(state: CreditHistoryState) -> dict:
    return {
        "existing_installments": existing_installments(state["extracted"]),
        "max_collectibility": max_collectibility(state["extracted"]),
    }


def find_credit_findings(state: CreditHistoryState) -> dict:
    return {"findings": credit_history_findings(state["extracted"])}


def build_credit_history_graph():
    builder = StateGraph(
        CreditHistoryState,
        output_schema=CreditHistoryOutput,
    )
    builder.add_node("compute_installments", compute_installments)
    builder.add_node("find_credit_findings", find_credit_findings)
    builder.add_edge(START, "compute_installments")
    builder.add_edge("compute_installments", "find_credit_findings")
    builder.add_edge("find_credit_findings", END)
    return builder.compile()


credit_history_graph = build_credit_history_graph()