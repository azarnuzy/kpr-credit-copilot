"""Collateral subgraph: house price compared with appraised value."""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from ..context import Context
from ..domain.collateral import collateral_findings
from ..state import CollateralOutput, CollateralState


def find_collateral_findings(
    state: CollateralState, runtime: Runtime[Context]
) -> dict:
    findings = collateral_findings(state["extracted"], runtime.context.limits)
    return {"findings": findings}


def build_collateral_graph():
    builder = StateGraph(
        CollateralState,
        output_schema=CollateralOutput,
        context_schema=Context,
    )
    builder.add_node("find_collateral_findings", find_collateral_findings)
    builder.add_edge(START, "find_collateral_findings")
    builder.add_edge("find_collateral_findings", END)
    return builder.compile()


collateral_graph = build_collateral_graph()