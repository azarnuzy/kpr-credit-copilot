"""Document nodes: prepare, send workers, read one document, and check documents."""

from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime
from langgraph.types import Overwrite, Send

from ..context import Context
from ..documents import DOCUMENTS, is_trustworthy, pdf_block, read_pdf
from ..llm import get_llm
from ..prompts import EXTRACTION_PROMPT
from ..schemas import Finding
from ..state import State, WorkerState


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


def send_workers(state: State) -> list[Send]:
    return [
        Send(
            "read_document",
            {"application_dir": state["application_dir"], "document": name},
        )
        for name in DOCUMENTS
    ]


def read_document(state: WorkerState, runtime: Runtime[Context]) -> dict:
    name = state["document"]
    filename, schema = DOCUMENTS[name]
    data = read_pdf(Path(state["application_dir"]) / filename)
    if data is None:
        return {"extracted": {name: None}}

    llm = get_llm(runtime.context.llm)
    result = llm.with_structured_output(schema).invoke(
        [
            SystemMessage(content=EXTRACTION_PROMPT),
            HumanMessage(content=[pdf_block(filename, data)]),
        ]
    )
    if not is_trustworthy(result):
        return {"extracted": {name: None}}
    return {"extracted": {name: result.model_dump()}}


def check_documents(state: State) -> dict:
    extracted = state.get("extracted", {})
    findings = []
    for name, (filename, _) in DOCUMENTS.items():
        if not extracted.get(name):
            findings.append(
                Finding(
                    code="MISSING_DOCUMENT",
                    message=f"Dokumen {filename} tidak ada atau tidak terbaca.",
                    evidence=[filename],
                    document=name,
                ).model_dump()
            )
    return {"findings": findings}