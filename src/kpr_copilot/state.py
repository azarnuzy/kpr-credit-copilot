"""Graph state schemas and reducers."""

import operator
from typing import Annotated, TypedDict

from langgraph.graph import MessagesState


def merge_dicts(left: dict, right: dict) -> dict:
    return {**(left or {}), **(right or {})}


class State(TypedDict, total=False):
    application_dir: str
    what_if: bool
    extracted: Annotated[dict, merge_dicts]
    income: int | None
    mortgage_installment: int | None
    existing_installments: int
    max_collectibility: int
    dsr: float | None
    ltv: float | None
    findings: Annotated[list, operator.add]
    recommendation: str
    memo: str
    decision: dict | None
    correction_history: list
    applied_rules: list[str]


class WorkerState(TypedDict):
    application_dir: str
    document: str


class IncomeState(TypedDict):
    extracted: dict
    income: int | None
    findings: list


class IncomeOutput(TypedDict):
    income: int | None
    findings: list


class CreditHistoryState(TypedDict):
    extracted: dict
    existing_installments: int
    max_collectibility: int
    findings: list


class CreditHistoryOutput(TypedDict):
    existing_installments: int
    max_collectibility: int
    findings: list


class CollateralState(TypedDict):
    extracted: dict
    findings: list


class CollateralOutput(TypedDict):
    findings: list


class QAState(MessagesState):
    result: dict
    summary: str