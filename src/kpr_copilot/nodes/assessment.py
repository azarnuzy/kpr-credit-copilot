"""Assessment nodes: calculate DSR/LTV and determine recommendation."""

from langgraph.runtime import Runtime

from ..context import Context
from ..domain.extraction import parse_model
from ..domain.formulas import annuity_installment, compute_dsr, compute_ltv
from ..schemas import Appraisal, ApplicationForm
from ..state import State


def calculate(state: State) -> dict:
    extracted = state.get("extracted", {})
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    if application_form is None:
        return {"mortgage_installment": None, "dsr": None, "ltv": None}
    mortgage_installment = annuity_installment(
        application_form.loan_amount,
        application_form.annual_rate,
        application_form.tenor_months,
    )
    appraisal = parse_model(extracted, "appraisal", Appraisal)
    market_value = appraisal.market_value if appraisal else None
    ltv = compute_ltv(application_form.loan_amount, market_value)
    dsr = compute_dsr(
        state.get("existing_installments", 0),
        mortgage_installment,
        state.get("income"),
    )
    return {"mortgage_installment": mortgage_installment, "dsr": dsr, "ltv": ltv}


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