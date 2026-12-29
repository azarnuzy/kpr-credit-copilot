"""KPR Copilot graph. Ticket 01: one application form becomes DSR, LTV, and Credit Memo."""

from langgraph.graph import END, START, StateGraph

from .context import Context
from .nodes.assessment import calculate, determine_recommendation
from .nodes.documents import check_documents, prepare, read_application_form
from .nodes.memo import write_memo
from .state import State


def build_graph(checkpointer=None, store=None):
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("prepare", prepare)
    builder.add_node("read_application_form", read_application_form)
    builder.add_node("check_documents", check_documents)
    builder.add_node("calculate", calculate)
    builder.add_node("determine_recommendation", determine_recommendation)
    builder.add_node("write_memo", write_memo)

    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", "read_application_form")
    builder.add_edge("read_application_form", "check_documents")
    builder.add_edge("check_documents", "calculate")
    builder.add_edge("calculate", "determine_recommendation")
    builder.add_edge("determine_recommendation", "write_memo")
    builder.add_edge("write_memo", END)

    return builder.compile(checkpointer=checkpointer, store=store)


graph = build_graph()