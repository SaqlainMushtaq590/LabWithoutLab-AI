"""Report only the matched classroom term and field, never a rejected draft."""
import re
from core.schemas import MATERIALS

# Match compounds before individual nouns. A paper envelope is not a loose sheet.
# "Watch the pencil" is an instruction, whereas "use a watch" requires equipment.
_ITEMS = {
    "paper_clips": r"paper[ -]?clips?",
    "paper_towels": r"paper[ -]towels?",
    "paper_cups": r"paper[ -]cups?",
    "envelopes": r"(?:paper[ -])?envelopes?",
    "cards": r"(?:(?:paper|index|playing)[ -])?cards?",
    "tissues": r"(?:paper[ -])?(?:tissues?|napkins?)",
    "straws": r"(?:paper[ -])?straws?",
    "boxes": r"(?:cardboard[ -]|paper[ -])?box(?:es)?",
    "notebooks": r"(?:notebooks?|exercise books?|notepads?)",
    "timers": r"(?:stop[ -]?watch(?:es)?|timers?)",
    "watches": r"(?:wrist[ -]?watch(?:es)?|(?<=a )watch|(?<=the )watch|watches)",
    "cups": r"(?:plastic[ -])?cups?",
    "plastic_bottles": r"bottles?", "balloons": r"balloons?", "water_ml": r"water",
    "bowls": r"bowls?", "magnets": r"magnets?", "rulers": r"rulers?", "lamps": r"lamps?",
    "pencils": r"pencils?", "erasers": r"erasers?", "clocks": r"clocks?",
    "calculators": r"calculators?", "pens": r"pens?", "books": r"(?:text)?books?",
    "paper": r"(?:loose paper|paper sheets?|sheets? of paper|piece of paper|paper)",
    "markers": r"markers?", "cardboard": r"cardboard", "stones": r"(?:stones?|pebbles?)",
    "wood_blocks": r"wood(?:en)?[ -]blocks?", "cloth": r"(?:cloths?|fabric)",
    "spoons": r"spoons?", "lids": r"lids?", "balls": r"balls?", "sponges": r"sponges?",
    "leaves": r"(?:leaf|fallen leaves)", "crayons": r"crayons?",
}
_UNSUPPORTED = (
    r"(?:tape|glue|phones?|smartphones?|laptops?|computers?|cameras?|thermometers?|"
    r"rubber bands?|strings?|coins?|flashlights?|torches|torch|mirrors?|nails?|pins?|"
    r"protractors?|sandpaper|spring scales?|force meters?|metre sticks?|meter sticks?)"
)
_TERMS = re.compile(r"\b(?:" + "|".join(f"(?P<{k}>{v})" for k, v in _ITEMS.items())
                    + "|(?P<unsupported>" + _UNSUPPORTED + r"))\b", re.I)


def sections(draft):
    for field, label in (("title", "Title"), ("inquiry", "Investigation question"), ("change", "Variable"),
                         ("keep_same", "Control field"), ("observe", "Observation field"),
                         ("science", "Science explanation"), ("observation", "Expected observation")):
        yield label, getattr(draft, field)
    for label, lines in (("Objective", draft.objectives), ("Step", draft.procedure),
                         ("Precaution", draft.precautions)):
        for n, line in enumerate(lines, 1):
            yield f"{label} {n}", line
    for n, pair in enumerate(draft.questions, 1):
        yield f"Worksheet question {n}", pair.question
        yield f"Worksheet answer {n}", pair.answer


def _description(match, declared):
    """Avoid treating a verb, an existing item used as a marker, or a surface as a new tool."""
    left = match.string[:match.start()].lower()
    right = match.string[match.end():].lower()
    word = match.group().lower()
    if word in {"watch", "watches"}:
        return bool(re.search(r"\b(?:class|teacher|student|group|child|pupil|observer|everyone|partner|team)\s+$", left))
    if word in {"marker", "markers"}:
        ref = re.search(r"\b(pencils?|envelopes?|cards?|crayons?|erasers?|books?|notebooks?)\s+as\s+(?:an?\s+)?(?:(?:start|end|starting|finish|position|reference)\s+)?$", left)
        return bool(ref and ref[1].rstrip("s") + "s" in declared)
    if word == "paper" and "envelopes" in declared:
        return bool(re.match(r"\s+(?:(?:surface|side|texture)\s+)?of (?:the |this |an )?envelope\b", right)
                    or re.search(r"\benvelope(?:['’]s| is made of| made of)\s+$", left))
    return False


def material_issue(draft, declared, available):
    """Check text against the draft first. Stock alone is not permission to use a tool."""
    found = {}
    for section, text in sections(draft):
        for match in _TERMS.finditer(text):
            key = match.lastgroup
            word = match.group().lower()
            if key in declared:
                continue
            if key == "cups" and "paper_cups" in declared and word in ("cup", "cups"):
                continue
            if _description(match, declared):
                continue
            if key == "unsupported":
                reason = "an unsupported item"
            elif key in available:
                reason = "in the inventory but missing from the draft supplies"
            else:
                reason = "outside the confirmed supplies"
            found.setdefault((key, word) if key == "unsupported" else key,
                             f'{section} mentions "{word}", {reason}.')
    if not found:
        return ""
    # Limit feedback size on malformed drafts. No model-provided instructions are echoed.
    items = ", ".join(MATERIALS[k] for k in sorted(declared))
    return " ".join(list(found.values())[:4]) + f" The draft lists only {items}."
