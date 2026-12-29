"""Credit history rules: existing installments, collectibility, and findings."""

from ..schemas import ApplicationForm, BankStatement, CreditHistory, Facility, Finding, Transaction
from .extraction import parse_model


def installment_transactions(statement: BankStatement) -> list[Transaction]:
    result = {}
    for transaction in statement.transactions:
        description = transaction.description.upper()
        if transaction.type == "debit" and (
            "ANGSURAN" in description or "CICILAN" in description
        ):
            key = (description.strip(), transaction.amount)
            if key not in result:
                result[key] = transaction
    return list(result.values())


def active_facilities(history: CreditHistory) -> list[Facility]:
    return [facility for facility in history.facilities if facility.status == "active"]


def hidden_installments(
    statement: BankStatement, history: CreditHistory
) -> list[Transaction]:
    active = active_facilities(history)
    result = []
    for transaction in installment_transactions(statement):
        matched = any(
            facility.monthly_installment > 0
            and abs(facility.monthly_installment - transaction.amount)
            <= 0.01 * facility.monthly_installment
            for facility in active
        )
        if not matched:
            result.append(transaction)
    return result


def existing_installments(extracted: dict) -> int:
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    history = parse_model(extracted, "credit_history", CreditHistory)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    if history is None:
        return application_form.stated_other_installments if application_form else 0
    total = sum(facility.monthly_installment for facility in active_facilities(history))
    if statement is not None:
        total += sum(
            transaction.amount for transaction in hidden_installments(statement, history)
        )
    return total


def max_collectibility(extracted: dict) -> int:
    history = parse_model(extracted, "credit_history", CreditHistory)
    if history is None or not history.facilities:
        return 0
    return max(facility.collectibility for facility in history.facilities)


def credit_history_findings(extracted: dict) -> list[dict]:
    history = parse_model(extracted, "credit_history", CreditHistory)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    findings = []

    if history is not None:
        for facility in history.facilities:
            if facility.collectibility >= 2:
                findings.append(
                    Finding(
                        code="ARREARS",
                        message=f"Fasilitas {facility.lender} memiliki kolektibilitas {facility.collectibility}.",
                        evidence=[
                            f"{facility.lender}: kolektibilitas {facility.collectibility}, "
                            f"cicilan Rp{facility.monthly_installment:,}, status {facility.status}"
                        ],
                        document="credit_history",
                    ).model_dump()
                )

    if history is not None and statement is not None:
        for transaction in hidden_installments(statement, history):
            findings.append(
                Finding(
                    code="HIDDEN_INSTALLMENT",
                    message=(
                        f"Cicilan pada {transaction.date} ({transaction.description}) sebesar Rp{transaction.amount:,} "
                        "tidak ada di Riwayat Kredit."
                    ),
                    evidence=[
                        f"{transaction.date} {transaction.description}: Rp{transaction.amount:,}"
                    ],
                    document="bank_statement",
                ).model_dump()
            )

    return findings