"""Analyst review node and memo closing."""

from copy import deepcopy

from langgraph.types import Command, Overwrite, interrupt

from ..state import State


def review(state: State) -> Command:
    answer = interrupt(
        {
            "memo": state.get("memo", ""),
            "recommendation": state.get("recommendation", ""),
            "extracted": state.get("extracted", {}),
        }
    )
    action = answer.get("action")
    if action == "correct":
        reason = answer.get("reason", "")
        extracted = deepcopy(state.get("extracted", {}))
        history = list(state.get("correction_history", []))
        for item in answer.get("corrections", []):
            document = item["document"]
            field = item["field"]
            value = item["value"]
            data = extracted.get(document) or {}
            old = data.get(field)
            data[field] = value
            extracted[document] = data
            history.append(
                {
                    "document": document,
                    "field": field,
                    "old": old,
                    "new": value,
                    "reason": reason,
                }
            )
        return Command(
            goto="check_documents",
            update={
                "extracted": extracted,
                "correction_history": history,
                "findings": Overwrite([]),
                "decision": None,
            },
        )
    if action == "decide":
        return Command(
            goto="close_memo",
            update={
                "decision": {
                    "decision": answer.get("decision"),
                    "reason": answer.get("reason", ""),
                    "recommendation": state.get("recommendation", ""),
                }
            },
        )
    raise ValueError("action must be 'correct' or 'decide'")


def close_memo(state: State) -> dict:
    decision = state.get("decision") or {}
    memo = state.get("memo", "")
    line = (
        f"\n\nKeputusan Analis: {decision.get('decision', '-')}. "
        f"Alasan: {decision.get('reason', '-')}"
    )
    return {"memo": memo + line}