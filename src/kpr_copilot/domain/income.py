"""Income rules: salary inflow, verified income, and findings."""

from ..config import Limits
from ..schemas import ApplicationForm, BankStatement, Finding, Payslip
from .extraction import parse_model


def salary_inflow_per_month(statement: BankStatement) -> int | None:
    salaries = [
        transaction.amount
        for transaction in statement.transactions
        if transaction.type == "credit"
        and "GAJI" in transaction.description.upper()
    ]
    if not salaries:
        return None
    months = {
        transaction.date[:7]
        for transaction in statement.transactions
        if transaction.date
    }
    month_count = len(months) or 1
    return round(sum(salaries) / month_count)


def verified_income(extracted: dict) -> int | None:
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    payslip = parse_model(extracted, "payslip", Payslip)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    payslip_salary = payslip.net_salary if payslip else None
    statement_salary = salary_inflow_per_month(statement) if statement else None
    if payslip_salary is not None and statement_salary is not None:
        return min(payslip_salary, statement_salary)
    if payslip_salary is not None:
        return payslip_salary
    if statement_salary is not None:
        return statement_salary
    return application_form.stated_net_salary if application_form else None


def income_findings(extracted: dict, income: int | None, limits: Limits) -> list[dict]:
    payslip = parse_model(extracted, "payslip", Payslip)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    findings = []

    if payslip and statement:
        statement_salary = salary_inflow_per_month(statement)
        if statement_salary is not None and payslip.net_salary > 0:
            gap = abs(payslip.net_salary - statement_salary) / payslip.net_salary
            if gap > limits.salary_gap:
                findings.append(
                    Finding(
                        code="SALARY_MISMATCH",
                        message=(
                            f"Gaji bersih di slip (Rp{payslip.net_salary:,}) berbeda {gap:.1%} "
                            f"dari gaji masuk di mutasi (Rp{statement_salary:,})."
                        ),
                        evidence=[
                            f"slip gaji: Rp{payslip.net_salary:,}",
                            f"mutasi rata-rata gaji masuk: Rp{statement_salary:,}",
                        ],
                        document="payslip",
                    ).model_dump()
                )

    salary_base = payslip.net_salary if payslip else income
    if statement and salary_base and salary_base > 0:
        deposit_limit = limits.deposit_ratio * salary_base
        for transaction in statement.transactions:
            if transaction.type != "credit" or "GAJI" in transaction.description.upper():
                continue
            if transaction.amount > deposit_limit:
                findings.append(
                    Finding(
                        code="UNUSUAL_DEPOSIT",
                        message=(
                            f"Setoran bukan gaji pada {transaction.date} sebesar Rp{transaction.amount:,} "
                            f"melebihi {limits.deposit_ratio:.0%} dari gaji."
                        ),
                        evidence=[
                            f"{transaction.date} {transaction.description}: Rp{transaction.amount:,}",
                            f"gaji acuan: Rp{salary_base:,}",
                        ],
                        document="bank_statement",
                    ).model_dump()
                )

    return findings