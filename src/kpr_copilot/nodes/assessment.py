"""Assessment nodes: calculate DSR/LTV and determine recommendation."""

from langgraph.runtime import Runtime

from ..context import Context
from ..domain.formulas import annuity_installment, compute_dsr
from ..schemas import ApplicationForm
from ..state import State


def calculate(state: State) -> dict:
    data = state.get("extracted", {}).get("application_form")
    if not data:
        return {"mortgage_installment": None, "dsr": None, "ltv": None}
    application_form = ApplicationForm.model_validate(data)
    mortgage_installment = annuity_installment(
        application_form.loan_amount,
        application_form.annual_rate,
        application_form.tenor_months,
    )
    existing_installments = application_form.stated_other_installments
    dsr = compute_dsr(
        existing_installments,
        mortgage_installment,
        application_form.stated_net_salary,
    )
    return {
        "income": application_form.stated_net_salary,
        "mortgage_installment": mortgage_installment,
        "existing_installments": existing_installments,
        "dsr": dsr,
        "ltv": None,
    }


def determine_recommendation(state: State, runtime: Runtime[Context]) -> dict:
    if not state.get("extracted", {}).get("application_form"):
        return {"recommendation": "needs_data"}
    limits = runtime.context.limits
    dsr = state.get("dsr")
    ltv = state.get("ltv")
    max_collectibility = state.get("max_collectibility", 0)
    if (
        (dsr is not None and dsr > limits.max_dsr)
        or (ltv is not None and ltv > limits.max_ltv)
        or max_collectibility >= 3
    ):
        return {"recommendation": "not_eligible"}
    if state.get("findings"):
        return {"recommendation": "needs_data"}
    return {"recommendation": "eligible"}