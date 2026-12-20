"""Count each classroom item once, with compatible units in a common scale."""
from collections import defaultdict
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RequiredMaterial(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", allow_inf_nan=False)
    name: str = Field(min_length=2)
    quantity: float = Field(gt=0)
    unit: str = Field(default="pieces", min_length=1)


def normalize_text(text):
    return " ".join(text.lower().split())


def unit_scale(unit):
    """Return (base unit, number of base units per input unit)."""
    unit = normalize_text(unit)
    if unit in {"pcs", "pc", "piece", "pieces"}:
        return "pieces", 1
    if unit in {"l", "liter", "liters", "litre", "litres"}:
        return "ml", 1000
    if unit == "kg":
        return "g", 1000
    return {"cup": "cups", "packet": "packets"}.get(unit, unit), 1


def calculate_resources(experiment, required_materials):
    available = defaultdict(Decimal)
    needed = defaultdict(Decimal)
    labels = {}
    names = set()
    for material in experiment.materials:
        unit, factor = unit_scale(material.unit)
        name = normalize_text(material.name)
        names.add(name)
        available[name, unit] += Decimal(str(material.quantity)) * factor

    for raw in required_materials:
        row = RequiredMaterial.model_validate(raw)
        unit, factor = unit_scale(row.unit)
        key = normalize_text(row.name), unit
        labels.setdefault(key, row.name)
        needed[key] += Decimal(str(row.quantity)) * factor

    items, shortages, mismatches = [], [], []
    for key, amount in needed.items():
        name = labels[key]
        have = available.get(key)
        if have is None and key[0] in names:
            mismatches.append(name)
            status, missing = "unit_mismatch", None
        else:
            have = have or Decimal(0)
            missing = max(0, amount - have)
            status = ("shortage" if have else "missing") if missing else "sufficient"
            if missing:
                shortages.append(name)
        items.append(dict(name=name, unit=key[1], required=float(amount),
                          available=None if have is None else float(have),
                          shortage=None if missing is None else float(missing), status=status))
    return dict(items=items, is_feasible=not shortages and not mismatches,
                shortages=shortages, unit_mismatches=mismatches)
