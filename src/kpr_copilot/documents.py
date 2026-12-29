"""Application file document registry, PDF reader, and extraction checks."""

import base64
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .schemas import Appraisal, ApplicationForm, BankStatement, CreditHistory, Document, Payslip

DOCUMENTS = {
    "application_form": ("formulir.pdf", ApplicationForm),
    "payslip": ("slip_gaji.pdf", Payslip),
    "bank_statement": ("mutasi.pdf", BankStatement),
    "credit_history": ("riwayat_kredit.pdf", CreditHistory),
    "appraisal": ("appraisal.pdf", Appraisal),
}


def read_pdf(path: Path) -> bytes | None:
    """Return the file bytes, or None if the file is missing or is not a valid PDF."""
    try:
        data = path.read_bytes()
        if not PdfReader(BytesIO(data)).pages:
            return None
    except (OSError, PdfReadError):
        return None
    return data


def pdf_block(filename: str, data: bytes) -> dict:
    return {
        "type": "file",
        "base64": base64.b64encode(data).decode("ascii"),
        "mime_type": "application/pdf",
        "filename": filename,
    }


def is_trustworthy(document: Document) -> bool:
    if document.readable is False:
        return False
    if not isinstance(document, BankStatement):
        return True
    if document.opening_balance is None or document.closing_balance is None:
        return True
    change = sum(t.amount if t.type == "credit" else -t.amount for t in document.transactions)
    return document.opening_balance + change == document.closing_balance