"""Teacher entry and optional photo estimates. Never infer a volume from a photo."""
import io
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from PIL import Image, ImageOps

from core.catalog import CATALOG
from core.schemas import MATERIALS, TeacherRequest


def sample_for(topic, students):
    """Enough example stock for any one matching activity, in groups of up to five."""
    groups = (students + 4) // 5
    counts = dict.fromkeys(MATERIALS, 0)
    for item in CATALOG.values():
        if item["topic"] == topic:
            for key, amount in item["materials"].items():
                counts[key] = max(counts[key], amount * groups)
    return counts


# Compact labels keep both numeric columns accessible on a phone.
_LABELS = {
    "plastic_bottles": "Flexible plastic bottles", "cups": "Clear plastic cups",
    "bowls": "Plastic bowls", "water_ml": "Clean water (mL)",
    "wood_blocks": "Wood blocks", "magnets": "Classroom magnets",
}


def inventory_table(items):
    frame = pd.DataFrame([
        {"id": key, "Material": _LABELS.get(key, label), "Available": items.get(key, 0),
         "Unit price (PKR)": None}
        for key, label in MATERIALS.items()
    ])
    return frame.astype({"Unit price (PKR)": float})


def make_request(edited, grade, topic, students, duration, budget, restrictions):
    quantities, prices = {}, {}
    for row in edited.to_dict("records"):
        key = row["id"]
        value = row["Available"]
        if pd.isna(value) or not float(value).is_integer():
            raise ValueError("Each count must be a whole number.")
        quantities[key] = int(value)
        price = row["Unit price (PKR)"]
        if key != "water_ml" and pd.notna(price):
            prices[key] = str(price)
    return TeacherRequest(grade=grade, topic=topic, students=students, duration=duration,
                          budget=budget, materials=quantities, prices=prices,
                          restrictions=restrictions)


def prepare_photo(data):
    """Limit size, apply orientation and create a JPEG without the original metadata."""
    if not 0 < len(data) <= 5 * 1024 * 1024:
        raise ValueError("Choose an image up to 5 MB.")
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as image:
        if image.width * image.height > 20_000_000 or getattr(image, "is_animated", False):
            raise ValueError("Use a single photo up to 20 megapixels.")
        image.thumbnail((1500, 1500))
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        rgb.info.clear()
        output = io.BytesIO()
        rgb.save(output, "JPEG", quality=88)
        return output.getvalue()


# Broad detections stay visible for the teacher, but only clear matches enter the table.
_ALIASES = {
    "plastic_bottles": ("plastic bottle", "plastic water bottle", "water bottle"),
    "balloons": ("balloon", "latex balloon"),
    "cups": ("cup", "plastic cup", "clear cup", "small clear cup", "small plastic cup", "clear plastic cup"),
    "bowls": ("bowl", "plastic bowl"),
    "paper_towels": ("paper towel", "paper towel sheet"),
    "wood_blocks": ("wood block", "wooden block"),
    "stones": ("stone", "smooth stone", "pebble"),
    "magnets": ("magnet", "classroom magnet"),
    "paper_clips": ("paper clip", "paperclip", "steel paper clip"),
    "pencils": ("pencil", "wooden pencil"),
}
_LOOKUP = {name + suffix: key for key, names in _ALIASES.items()
           for name in names for suffix in ("", "s")}
_LOOKUP.update({label.lower(): key for key, label in MATERIALS.items() if key != "water_ml"})


def match_detections(items):
    counts, other = {}, []
    for item in items:
        name = " ".join(item.name.lower().replace("_", " ").split())
        key = _LOOKUP.get(name)
        match = re.fullmatch(r"(?:about\s+|approximately\s+|~\s*)?(\d{1,5})(?:\s*(?:pieces?|pcs?|items?|units?))?",
                             str(item.quantity).strip(), re.I)
        if key and not match:
            units = {"plastic_bottles": "bottles?", "cups": "cups?", "bowls": "bowls?",
                     "balloons": "balloons?", "pencils": "pencils?", "paper_towels": "sheets?"}
            if key in units:
                match = re.fullmatch(r"(\d{1,5})\s+" + units[key], str(item.quantity).strip(), re.I)
        if key and match and 0 < int(match[1]) <= 100000 - counts.get(key, 0):
            counts[key] = counts.get(key, 0) + int(match[1])
        else:
            other.append(f"{item.name[:90]} ({str(item.quantity)[:40]})")
    return counts, other


def identify_photo(jpeg):
    from agents.vision_agent import detect_materials_from_image
    with TemporaryDirectory() as folder:
        path = Path(folder) / "materials.jpg"
        path.write_bytes(jpeg)
        result = detect_materials_from_image(str(path))
    counts, other = match_detections(result.materials)
    return counts, other, result.notes[:500]
