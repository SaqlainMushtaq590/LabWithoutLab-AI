"""Confirmed, low-risk classroom supplies for original activities.

Names from an image never become commands, material IDs or executable prompts.
Only the teacher's confirmed table goes into the planning request.
"""
EXTRA = {
    "notebooks": ("Notebooks", "notebook", "exercise book", "spiral notebook", "writing pad", "notepad"),
    "books": ("Books", "book", "textbook"),
    "paper": ("Loose paper sheets", "paper", "sheet of paper", "sheets of paper", "paper sheet", "printer paper", "a4 paper", "white paper", "paper sheets"),
    "envelopes": ("Envelopes", "envelope", "paper envelope"),
    "paper_cups": ("Empty paper cups", "paper cup", "disposable paper cup", "paper coffee cup", "empty paper cup"),
    "clocks": ("Clocks", "clock", "analog clock", "analogue clock", "wall clock", "table clock"),
    "watches": ("Wristwatches", "watch", "wristwatch", "wrist watch", "watches", "wristwatches"),
    "timers": ("Timers", "timer", "stopwatch", "stopwatches", "digital timer"),
    "calculators": ("Calculators", "calculator", "pocket calculator"),
    "lamps": ("Cool LED desk lamps", "desk lamp", "led lamp", "table lamp", "led desk lamp", "lamp"),
    "rulers": ("Rulers", "ruler", "plastic ruler", "wooden ruler", "measuring ruler"),
    "erasers": ("Erasers", "eraser", "pencil eraser"),
    "pens": ("Capped pens", "pen", "ballpoint pen", "capped pen"),
    "markers": ("Capped markers", "marker", "marker pen", "capped marker", "highlighter"),
    "cards": ("Paper cards", "card", "index card", "paper card", "playing card", "flash card"),
    "cardboard": ("Cardboard sheets", "cardboard", "cardboard sheet", "piece of cardboard"),
    "boxes": ("Cardboard boxes", "cardboard box", "cardboard boxes", "paper box", "paper boxes"),
    "tissues": ("Paper tissues", "tissue", "paper tissue", "napkin", "paper napkin"),
    "cloth": ("Cloth pieces", "cloth", "cotton cloth", "fabric", "handkerchief", "cloth piece"),
    "spoons": ("Plastic spoons", "plastic spoon"),
    "lids": ("Large plastic lids", "plastic lid", "large plastic lid"),
    "balls": ("Soft foam balls", "foam ball", "soft ball", "sponge ball"),
    "sponges": ("Clean sponges", "sponge", "clean sponge"),
    "leaves": ("Fallen leaves", "leaf", "leaves", "fallen leaf", "fallen leaves"),
    "straws": ("Paper straws", "paper straw"),
    "crayons": ("Crayons", "crayon", "wax crayon"),
}
# Key sets describe which materials can support each science concept, not fixed lessons.
TIME = {"clocks", "timers", "watches"}
FLAT = {"paper", "cards", "notebooks", "books", "envelopes", "cardboard", "cloth"}
ROLL = {"pencils", "pens", "markers", "balls", "plastic_bottles"}
WRITE = {"pencils", "pens", "markers", "crayons"}
RECORD = {"paper", "cards", "notebooks", "envelopes"}
LIGHT = {"paper", "cardboard", "envelopes", "books", "pencils", "pens", "paper_cups", "cards", "notebooks"}
FLOAT = {"wood_blocks", "stones", "sponges", "plastic_bottles", "lids", "spoons"}
# Each entry has alternatives. Each tuple requires a distinct item from every set.
TOPIC_NEEDS = {
    "Friction and motion": [(FLAT, ROLL | {"erasers", "wood_blocks", "sponges"})],
    "Measurement and length": [({"rulers", "pencils", "crayons", "straws"}, FLAT | {"pens", "cards", "books", "boxes", "erasers"})],
    "Light and shadows": [({"lamps"}, LIGHT)],
    "Measuring time": [(TIME, WRITE | RECORD | {"calculators", "cards", "erasers", "balls"})],
    "Balance and stability": [({"rulers", "books", "notebooks", "cardboard", "cards"}, {"pencils", "pens", "erasers", "wood_blocks", "boxes", "paper_cups"})],
    "Materials and their properties": [(FLAT | WRITE | {"erasers", "sponges", "straws", "leaves", "paper_cups", "cups", "wood_blocks", "spoons", "plastic_bottles", "lids"},)],
    "Paper structures": [({"paper", "cards", "cardboard", "envelopes"},)],
    "Data and variation": [(WRITE, RECORD), ({"calculators"}, TIME)],
    "Air pressure": [({"cups"}, {"water_ml"}, {"bowls"}), ({"plastic_bottles"}, {"balloons"})],
    "Density and buoyancy": [({"water_ml"}, {"bowls"}, FLOAT)],
    "Magnetism": [({"magnets"}, {"paper_clips", "wood_blocks", "plastic_bottles", "pencils", "erasers"})],
    "Absorption": [({"water_ml"}, {"bowls", "cups"}, {"cloth", "tissues", "paper_towels", "sponges", "paper"})],
    "Rolling and sliding": [(ROLL, {"erasers", "books", "notebooks", "wood_blocks", "boxes", "cardboard"})],
    "Patterns in nature": [({"leaves"},)],
}
RESTRICTED = {"latex": {"balloons", "erasers"}, "water": {"water_ml"}, "magnets": {"magnets"}}


def _match(parts, keys):
    if not parts:
        return ()
    for key in sorted(parts[0] & keys):
        rest = _match(parts[1:], keys - {key})
        if rest is not None:
            return (key,) + rest
    return None


def supports(topic, keys):
    return next((match for parts in TOPIC_NEEDS.get(topic, [])
                 if (match := _match(parts, set(keys))) is not None), ())


def permitted(counts, restrictions):
    blocked = {k for r in restrictions for k in RESTRICTED[r]}
    keys = {k for k, v in counts.items() if v > 0 and k not in blocked}
    return keys


def suggestions(counts, restrictions=(), ranked=()):
    keys = permitted(counts, restrictions)
    order = list(dict.fromkeys([t for t in ranked if t in TOPIC_NEEDS] + list(TOPIC_NEEDS)))
    return {t: match for t in order if (match := supports(t, keys))}
