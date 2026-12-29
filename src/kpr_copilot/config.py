"""Business limits and thresholds. All numbers are examples, not bank policy."""

from dataclasses import dataclass


@dataclass
class Limits:
    max_dsr: float = 0.40
    max_ltv: float = 0.90
    salary_gap: float = 0.05
    deposit_ratio: float = 0.5
    collateral_gap: float = 0.10