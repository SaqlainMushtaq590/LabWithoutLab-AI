
import re
KNOWN_UNITS = {
    "pieces", "piece", "pcs", "g", "kg", "ml", "l", "litre", "litres",
    "liter", "liters", "cup", "cups", "tbsp", "tsp", "packet", "packets",
}

# "6 clear plastic bottles" -> pehle number, phir baaqi text
_NUMBER_FIRST = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+(.+?)\s*$")


def _parse_string(text):
    """Ek string ko dict banao. Na ban sake to None."""
    match = _NUMBER_FIRST.match(text)
    if not match:
        return None  # number se shuru nahi hui (jaise "a pinch of salt")

    quantity = float(match.group(1))
    if quantity <= 0:
        return None

    words = match.group(2).split()
    unit = "pieces"  # default, jaise RequiredMaterial mein hai
    if len(words) > 1 and words[0].lower() in KNOWN_UNITS:
        unit = words[0].lower()
        words = words[1:]

    elif len(words) == 1 and words[0].lower() in KNOWN_UNITS - {"cup", "cups", "packet", "packets"}:
        return None
    # "2 cups of water" -> "of" hata do
    if words and words[0].lower() == "of":
        words = words[1:]

    name = " ".join(words).strip()
    if len(name) < 2:
        return None

    return {"name": name, "quantity": quantity, "unit": unit}


def normalize_required_materials(items):
    """
    items: list jisme string ya dict ho sakta hai.
    Wapas deta hai: {"materials": [dict, ...], "unparsed": [original item as text, ...]}
    """
    materials = []
    unparsed = []

    for item in items or []:
        if isinstance(item, dict):
            # Structured format: sirf zaroori keys check karo, baaqi validation resources.py karega
            if item.get("name") and item.get("quantity") is not None:
                materials.append({
                    "name": item["name"],
                    "quantity": item["quantity"],
                    "unit": item.get("unit") or "pieces",
                })
            else:
                unparsed.append(str(item))
        elif isinstance(item, str):
            parsed = _parse_string(item)
            if parsed is None:
                unparsed.append(item)
            else:
                materials.append(parsed)
        else:
            unparsed.append(str(item))

    return {"materials": materials, "unparsed": unparsed}