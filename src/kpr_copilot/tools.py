"""Tools for the question-answering graph: calculations and evidence reading."""

import json
from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from .domain.formulas import (
    annuity_installment,
    compute_dsr as compute_dsr_pure,
    compute_ltv as compute_ltv_pure,
)


@tool
def calculate_installment(loan_amount: int, annual_rate: float, tenor_months: int) -> int:
    """Calculate the monthly KPR installment with annuity interest. annual_rate is a fraction, e.g. 0.085."""
    return annuity_installment(loan_amount, annual_rate, tenor_months)


@tool
def calculate_dsr(
    existing_installments: int, mortgage_installment: int, income: int
) -> float | None:
    """Calculate DSR from existing installments, the KPR installment, and monthly income."""
    return compute_dsr_pure(existing_installments, mortgage_installment, income)


@tool
def calculate_ltv(loan_amount: int, market_value: int) -> float | None:
    """Calculate LTV from the loan amount and the house market value."""
    return compute_ltv_pure(loan_amount, market_value)


@tool
def read_evidence(part: str, state: Annotated[dict, InjectedState]) -> str:
    """Read evidence from the application result. part: numbers, findings, memo, extraction,
    or a document name: application_form, payslip, bank_statement, credit_history, appraisal."""
    result = state.get("result") or {}
    if part == "numbers":
        data = {
            key: result.get(key)
            for key in (
                "income",
                "mortgage_installment",
                "existing_installments",
                "dsr",
                "ltv",
                "recommendation",
                "decision",
                "applied_rules",
            )
        }
    elif part == "findings":
        data = result.get("findings", [])
    elif part == "memo":
        data = result.get("memo", "")
    elif part == "extraction":
        data = result.get("extracted", {})
    elif part in (
        "application_form",
        "payslip",
        "bank_statement",
        "credit_history",
        "appraisal",
    ):
        data = (result.get("extracted") or {}).get(part)
    else:
        return (
            "Bagian tidak dikenal. Pilih: numbers, findings, memo, extraction, "
            "application_form, payslip, bank_statement, credit_history, appraisal."
        )
    return json.dumps(data, ensure_ascii=False, default=str)


TOOLS = [calculate_installment, calculate_dsr, calculate_ltv, read_evidence]