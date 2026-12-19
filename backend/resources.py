from collections import defaultdict

from pydantic import BaseModel, ConfigDict, Field


class RequiredMaterial(BaseModel):
    """
    Experiment ko kya chahiye (AI ya adapter se aata hai).

    quantity PURI CLASS ka total hai (per-group nahi).
    Group-based quantity baad ka feature hai: wahan required quantities ko
    groups se multiply karke isi module ko dena kafi hoga.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str = Field(min_length=2)
    quantity: float = Field(gt=0)
    unit: str = Field(default="pieces", min_length=1)


def normalize_text(text):
    """
    Naam/unit ko compare karne ke liye saaf karta hai.

    - lowercase
    - aage peeche ke spaces hataata hai
    - andar ke extra spaces ek bana deta hai ("Clear   Bottle" -> "clear bottle")

    LIMITATIONS (abhi jaan boojh kar simple rakha hai):
    - Fuzzy matching nahi hai: "Battery" aur "Batteries" alag maane jayenge.
    - Plural/singular handle nahi hota: "bottle" aur "bottles" alag hain.
    - Spelling ki ghalti ya Urdu/English naam ka farq pakda nahi jata.
    - Unit bhi isi tarah compare hota hai: "piece" aur "pieces" alag units
      hain, isliye unit_mismatch aayega.
    """
    return " ".join(text.lower().split())


def calculate_resources(experiment, required_materials):
    """
    Teacher ke paas jo materials hain unka experiment ki zaroorat se muqabla karta hai.

    Input:
        experiment          : ExperimentRequest (backend/schemas.py),
                              experiment.materials = teacher ke paas kya hai
        required_materials  : list of dict, jaise
                              [{"name": "Battery", "quantity": 8, "unit": "pieces"}]

    Output: dictionary jisme
        items            : har required material ka hisaab
                           (name, unit, required, available, shortage, status)
        is_feasible      : True sirf tab jab HAR item "sufficient" ho
        shortages        : un materials ke naam jinki kami hai ya bilkul nahi hain
        unit_mismatches  : un materials ke naam jinki unit alag hai (compare nahi hua)

    status ki 4 qismein:
        "sufficient"    : kaafi hai
        "shortage"      : kuch hai lekin kam hai
        "missing"       : bilkul nahi hai
        "unit_mismatch" : naam mila lekin unit alag hai, isliye compare nahi kiya
    """

    # Step 1: teacher ke materials ko (naam, unit) key se jama karo.
    # Agar teacher ne same naam aur unit 2 baar likha to quantities jod di jati hain.
    available_by_key = defaultdict(float)
    available_names = set()

    for material in experiment.materials:
        name_key = normalize_text(material.name)
        unit_key = normalize_text(material.unit)

        available_by_key[(name_key, unit_key)] += material.quantity
        available_names.add(name_key)

    items = []
    shortages = []
    unit_mismatches = []

    # Step 2: har required material ko check karo.
    for raw in required_materials:
        # Galat format (quantity <= 0, extra field, etc.) par yahin saaf error aayega.
        required = RequiredMaterial.model_validate(raw)

        name_key = normalize_text(required.name)
        unit_key = normalize_text(required.unit)
        needed = round(required.quantity, 2)

        if (name_key, unit_key) in available_by_key:
            # Naam bhi match, unit bhi match: ab quantity compare karo.
            have = round(available_by_key[(name_key, unit_key)], 2)

            if have >= needed:
                status = "sufficient"
                shortage = 0.0
            else:
                status = "shortage"
                shortage = round(needed - have, 2)
                shortages.append(required.name)

        elif name_key in available_names:
            # Naam mila lekin unit alag hai (jaise ml vs liters).
            # Different units ke numbers compare nahi ho sakte, isliye None.
            have = None
            shortage = None
            status = "unit_mismatch"
            unit_mismatches.append(required.name)

        else:
            # Teacher ke paas ye cheez hai hi nahi.
            have = 0.0
            shortage = needed
            status = "missing"
            shortages.append(required.name)

        items.append({
            "name": required.name,
            "unit": required.unit,
            "required": needed,
            "available": have,
            "shortage": shortage,
            "status": status,
        })

    return {
        "items": items,
        # Unit mismatch ko chupke se feasible nahi maanna: har item sufficient ho.
        "is_feasible": all(item["status"] == "sufficient" for item in items),
        "shortages": shortages,
        "unit_mismatches": unit_mismatches,
    }