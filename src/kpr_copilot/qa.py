"""Question-answering ReAct graph about the Credit Memo and its evidence."""

import json

from langchain_core.messages import HumanMessage, RemoveMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.runtime import Runtime

from .context import Context
from .llm import get_llm
from .prompts import QA_PROMPT, SUMMARY_PROMPT
from .state import QAState
from .tools import TOOLS

SUMMARIZE_AT_TOKENS = 8_000
KEEP_TOKENS = 3_000


def cut_index(messages: list) -> int:
    """Index of the first message to keep: a HumanMessage, or 0.

    Keeps the newest turns that fit KEEP_TOKENS, and always the last turn.
    """
    keep = 0
    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            if keep and count_tokens_approximately(messages[index:]) > KEEP_TOKENS:
                break
            keep = index
    return keep


def call_model(state: QAState, runtime: Runtime[Context]) -> dict:
    llm = get_llm(runtime.context.llm).bind_tools(TOOLS)
    result = state.get("result") or {}
    summary = {
        key: result.get(key)
        for key in ("recommendation", "dsr", "ltv", "decision", "applied_rules")
    }
    system = QA_PROMPT + "\n\nRingkasan hasil: " + json.dumps(
        summary, ensure_ascii=False, default=str
    )
    note = state.get("summary")
    if note:
        system += "\n\nRingkasan percakapan sebelumnya: " + note
    answer = llm.invoke([SystemMessage(content=system)] + list(state.get("messages", [])))
    return {"messages": [answer]}


def next_step(state: QAState) -> str:
    messages = state.get("messages", [])
    if messages and messages[-1].tool_calls:
        return "tools"
    if count_tokens_approximately(messages) > SUMMARIZE_AT_TOKENS and cut_index(messages):
        return "summarize"
    return END


def summarize(state: QAState, runtime: Runtime[Context]) -> dict:
    llm = get_llm(runtime.context.llm)
    note = state.get("summary", "")
    if note:
        instruction = (
            f"Ini ringkasan percakapan sejauh ini: {note}\n\n"
            "Perpanjang ringkasan dengan pesan baru di atas:"
        )
    else:
        instruction = "Buat ringkasan singkat percakapan di atas:"
    history = state["messages"]
    old = history[: cut_index(history)]
    messages = (
        [SystemMessage(content=SUMMARY_PROMPT)]
        + old
        + [HumanMessage(content=instruction)]
    )
    answer = llm.invoke(messages)
    delete = [RemoveMessage(id=m.id) for m in old]
    return {"summary": answer.content, "messages": delete}


def build_qa_graph(checkpointer=None):
    builder = StateGraph(QAState, context_schema=Context)
    builder.add_node("call_model", call_model)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_node("summarize", summarize)
    builder.add_edge(START, "call_model")
    builder.add_conditional_edges("call_model", next_step, ["tools", "summarize", END])
    builder.add_edge("tools", "call_model")
    builder.add_edge("summarize", END)
    return builder.compile(checkpointer=checkpointer)


qa_graph = build_qa_graph()