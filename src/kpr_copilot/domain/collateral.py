"""Collateral rules: house price compared with appraised value."""

from ..config import Limits
from ..schemas import Appraisal, ApplicationForm, Finding
from .extraction import parse_model


def collateral_findings(extracted: dict, limits: Limits) -> list[dict]:
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    appraisal = parse_model(extracted, "appraisal", Appraisal)
    if application_form is None or appraisal is None or appraisal.market_value <= 0:
        return []
    if application_form.house_price > appraisal.market_value * (1 + limits.collateral_gap):
        return [
            Finding(
                code="INSUFFICIENT_COLLATERAL",
                message=(
                    f"Harga rumah Rp{application_form.house_price:,} lebih dari "
                    f"{limits.collateral_gap:.0%} di atas nilai appraisal "
                    f"Rp{appraisal.market_value:,}."
                ),
                evidence=[
                    f"harga rumah: Rp{application_form.house_price:,}",
                    f"nilai pasar appraisal: Rp{appraisal.market_value:,}",
                ],
                document="appraisal",
            ).model_dump()
        ]
    return []