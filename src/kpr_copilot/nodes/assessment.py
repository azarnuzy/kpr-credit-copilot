"""Assessment nodes: calculate DSR/LTV and determine recommendation."""

from langgraph.runtime import Runtime

from ..context import Context
from ..domain.formulas import annuity_installment, compute_dsr, compute_ltv
from ..schemas import Appraisal, ApplicationForm
from ..state import State


def calculate(state: State) -> dict:
    extracted = state.get("extracted", {})
    data = extracted.get("application_form")
    if not data:
        return {"mortgage_installment": None, "dsr": None, "ltv": None}
    application_form = ApplicationForm.model_validate(data)
    mortgage_installment = annuity_installment(
        application_form.loan_amount,
        application_form.annual_rate,
        application_form.tenor_months,
    )
    existing_installments = application_form.stated_other_installments
    income = application_form.stated_net_salary
    dsr = compute_dsr(existing_installments, mortgage_installment, income)
    ltv = None
    appraisal_data = extracted.get("appraisal")
    if appraisal_data:
        appraisal = Appraisal.model_validate(appraisal_data)
        ltv = compute_ltv(application_form.loan_amount, appraisal.market_value)
    return {
        "income": income,
        "mortgage_installment": mortgage_installment,
        "existing_installments": existing_installments,
        "dsr": dsr,
        "ltv": ltv,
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