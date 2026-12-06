"""Single source of truth for converting printed monetary values to INR crore."""
from __future__ import annotations

import math
import re

UNIT_TO_CRORE = {
    "crore": 1.0,
    "lakh": 0.01,
    "million": 0.1,
    "billion": 100.0,
    "thousand": 0.0001,
    "rupee": 0.0000001,
}


def normalise_printed_unit(printed_unit: str) -> str:
    """Map an explicitly printed INR scale to a canonical scale.

    Currency and scale are parsed from the printed label; USD/foreign currency
    and ambiguous multi-scale labels are rejected.
    """
    raw = str(printed_unit or "").strip().casefold()
    if not raw:
        raise ValueError("Printed unit is required.")
    if re.search(r"\b(usd|us\$|eur|gbp|dollar|euro|pound)\b", raw):
        raise ValueError(f"Non-INR currency is outside the approved reporting scope: {printed_unit!r}")
    tokens = re.findall(r"[a-z]+", raw)
    scale_aliases = {
        "crore": {"crore", "crores", "cr"},
        "lakh": {"lakh", "lakhs", "lac", "lacs"},
        "million": {"million", "millions", "mn"},
        "billion": {"billion", "billions", "bn"},
        "thousand": {"thousand", "thousands", "k"},
    }
    matches = [
        scale for scale, aliases in scale_aliases.items()
        if any(token in aliases for token in tokens)
    ]
    if len(matches) > 1:
        raise ValueError(f"Ambiguous printed unit contains multiple scales: {printed_unit!r}")
    if matches:
        return matches[0]
    if "inr" in tokens or "rupee" in tokens or "rupees" in tokens or "rs" in tokens or "₹" in raw:
        return "rupee"
    raise ValueError(f"Unrecognised printed unit {printed_unit!r}; add an explicit mapping.")


def to_inr_crore(value, printed_unit: str) -> float:
    if value is None:
        raise ValueError("Cannot convert a null monetary value.")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid monetary value: {value!r}") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"Monetary value must be finite, received {value!r}.")
    canonical_unit = normalise_printed_unit(printed_unit)
    return numeric * UNIT_TO_CRORE[canonical_unit]
