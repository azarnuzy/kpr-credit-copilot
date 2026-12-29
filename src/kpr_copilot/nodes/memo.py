"""Write memo node: send number summary to the LLM."""

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from ..context import Context
from ..llm import get_llm
from ..prompts import MEMO_PROMPT
from ..state import State


def write_memo(state: State, runtime: Runtime[Context]) -> dict:
    llm = get_llm(runtime.context.llm)
    summary = {
        "extracted": state.get("extracted", {}),
        "income": state.get("income"),
        "mortgage_installment": state.get("mortgage_installment"),
        "existing_installments": state.get("existing_installments"),
        "dsr": state.get("dsr"),
        "ltv": state.get("ltv"),
        "findings": state.get("findings", []),
        "recommendation": state.get("recommendation"),
    }
    messages = [
        SystemMessage(content=MEMO_PROMPT),
        HumanMessage(content=json.dumps(summary, ensure_ascii=False, default=str)),
    ]
    answer = llm.invoke(messages)
    return {"memo": answer.content}