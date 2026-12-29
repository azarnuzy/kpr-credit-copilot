"""KPR Copilot graph. Ticket 06: review, correction, Decision, and what-if."""

from langgraph.graph import END, START, StateGraph

from .context import Context
from .nodes.assessment import calculate, determine_recommendation
from .nodes.documents import check_documents, prepare, read_document, send_workers
from .nodes.memo import write_memo
from .nodes.review import close_memo, review
from .state import State
from .subgraphs.collateral import collateral_graph
from .subgraphs.credit_history import credit_history_graph
from .subgraphs.income import income_graph


def choose_start(state: State) -> str:
    if state.get("what_if"):
        return "check_documents"
    return "prepare"


def after_memo(state: State) -> str:
    if state.get("what_if"):
        return END
    return "review"


def build_graph(checkpointer=None, store=None):
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("prepare", prepare)
    builder.add_node("read_document", read_document)
    builder.add_node("check_documents", check_documents)
    builder.add_node("income", income_graph)
    builder.add_node("credit_history", credit_history_graph)
    builder.add_node("collateral", collateral_graph)
    builder.add_node("calculate", calculate)
    builder.add_node("determine_recommendation", determine_recommendation)
    builder.add_node("write_memo", write_memo)
    builder.add_node("review", review)
    builder.add_node("close_memo", close_memo)

    builder.add_conditional_edges(
        START, choose_start, {"prepare": "prepare", "check_documents": "check_documents"}
    )
    builder.add_conditional_edges("prepare", send_workers, ["read_document"])
    builder.add_edge("read_document", "check_documents")
    builder.add_edge("check_documents", "income")
    builder.add_edge("check_documents", "credit_history")
    builder.add_edge("check_documents", "collateral")
    builder.add_edge("income", "calculate")
    builder.add_edge("credit_history", "calculate")
    builder.add_edge("collateral", "calculate")
    builder.add_edge("calculate", "determine_recommendation")
    builder.add_edge("determine_recommendation", "write_memo")
    builder.add_conditional_edges(
        "write_memo", after_memo, {"review": "review", END: END}
    )
    builder.add_edge("close_memo", END)

    return builder.compile(checkpointer=checkpointer, store=store)


graph = build_graph()