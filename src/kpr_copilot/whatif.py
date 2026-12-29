"""What-if branch: recalculate in a new thread from an existing checkpoint."""

import uuid
from copy import deepcopy

from .context import Context


def what_if(graph, config, *, tenor_months=None, down_payment=None, context=None) -> dict:
    snapshot = graph.get_state(config).values
    extracted = deepcopy(snapshot.get("extracted") or {})
    application_form = dict(extracted.get("application_form") or {})
    if not application_form and (tenor_months is not None or down_payment is not None):
        raise ValueError("Formulir tidak tersedia di checkpoint ini")

    if tenor_months is not None:
        application_form["tenor_months"] = tenor_months
    if down_payment is not None:
        loan_amount = application_form["house_price"] - down_payment
        if loan_amount < 0:
            raise ValueError("Uang muka lebih besar dari harga rumah")
        application_form["loan_amount"] = loan_amount
    extracted["application_form"] = application_form

    branch_config = {"configurable": {"thread_id": f"what-if-{uuid.uuid4()}"}}
    branch_input = {
        "what_if": True,
        "extracted": extracted,
        "income": None,
        "mortgage_installment": None,
        "existing_installments": 0,
        "max_collectibility": 0,
        "dsr": None,
        "ltv": None,
        "findings": [],
        "recommendation": "",
        "memo": "",
        "decision": None,
        "correction_history": [],
        "applied_rules": [],
    }
    graph.invoke(branch_input, branch_config, context=context or Context())
    return graph.get_state(branch_config).values