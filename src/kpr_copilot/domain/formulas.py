"""Deterministic calculators: annuity, DSR, and LTV."""

def annuity_installment(loan_amount: int, annual_rate: float, tenor_months: int) -> int:
    if tenor_months <= 0:
        raise ValueError("tenor_months must be greater than 0")
    monthly_rate = annual_rate / 12
    if monthly_rate == 0:
        return round(loan_amount / tenor_months)
    factor = (1 + monthly_rate) ** tenor_months
    return round(loan_amount * monthly_rate * factor / (factor - 1))


def compute_dsr(
    existing_installments: int,
    mortgage_installment: int,
    income: int | None,
) -> float | None:
    if not income or income <= 0:
        return None
    return round((existing_installments + mortgage_installment) / income, 4)


def compute_ltv(loan_amount: int, market_value: int | None) -> float | None:
    if not market_value or market_value <= 0:
        return None
    return round(loan_amount / market_value, 4)