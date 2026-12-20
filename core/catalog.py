"""Shared loader. The form can start before the first data PR is merged."""
from pathlib import Path
import json
from .schemas import MATERIALS, TOPICS, Worksheet

DATA = Path(__file__).resolve().parents[1]/"data"/"experiments.json"

def load_catalog(path=DATA):
    if not path.exists():
        return {}
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records,list):
        raise ValueError("Experiments must be a JSON array.")
    found = {}
    for row in records:
        key = row["id"]
        if not key or key in found or row["topic"] not in TOPICS:
            raise ValueError(f"Duplicate ID or unknown topic in {key}")
        for field in ("title", "grades", "materials", "objectives", "procedure", "science",
                      "observation", "precautions", "source_name", "source_url"):
            if not row[field]:
                raise ValueError(f"Missing {field} in {key}")
        if not row["source_url"].startswith("https://") or any(not 5 <= g <= 10 for g in row["grades"]):
            raise ValueError(f"Check source link or grades in {key}")
        if set(row["tags"]) - {"water","latex","magnets"}:
            raise ValueError(f"Unsupported restriction in {key}")
        if not 0 < row["minutes"] <= 120:
            raise ValueError(f"Check minutes in {key}")
        for name,qty in row["materials"].items():
            if name not in MATERIALS or type(qty) is not int or qty < 1:
                raise ValueError(f"Check material {name} in {key}")
        for field in ("objectives", "procedure", "precautions"):
            if not isinstance(row[field], list) or not all(isinstance(v, str) and v.strip() for v in row[field]):
                raise ValueError(f"Invalid {field} in {key}")
        for material, tag in {"balloons":"latex", "water_ml":"water", "magnets":"magnets"}.items():
            if material in row["materials"] and tag not in row["tags"]:
                raise ValueError(f"Missing {tag} tag in {key}")
        Worksheet(questions=row["questions"])
        found[key] = row
    return found

CATALOG = load_catalog()
