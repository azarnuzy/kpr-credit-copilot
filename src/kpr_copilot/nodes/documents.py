"""Document nodes: prepare, read application form, and check documents."""

import json
from pathlib import Path

from langgraph.types import Overwrite
from pydantic import ValidationError

from ..schemas import ApplicationForm, Finding
from ..state import State


def prepare(state: State) -> dict:
    return {
        "extracted": {},
        "income": None,
        "mortgage_installment": None,
        "existing_installments": 0,
        "max_collectibility": 0,
        "dsr": None,
        "ltv": None,
        "findings": Overwrite([]),
        "recommendation": "",
        "memo": "",
        "decision": None,
        "correction_history": [],
        "applied_rules": [],
    }


def read_application_form(state: State) -> dict:
    path = Path(state["application_dir"]) / "formulir.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        application_form = ApplicationForm.model_validate(data)
    except (OSError, json.JSONDecodeError, ValidationError):
        return {"extracted": {"application_form": None}}
    return {"extracted": {"application_form": application_form.model_dump()}}


def check_documents(state: State) -> dict:
    if state.get("extracted", {}).get("application_form"):
        return {"findings": []}
    finding = Finding(
        code="MISSING_DOCUMENT",
        message="Formulir pengajuan tidak ada atau tidak terbaca.",
        evidence=["formulir.json"],
        document="application_form",
    )
    return {"findings": [finding.model_dump()]}