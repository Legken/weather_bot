NEUTRAL_FAMILIES = {"black", "white", "gray", "beige", "brown"}


COLOR_RULES = [
    {"family": "red", "hue": 0, "keywords": ["крас", "бордов", "алый", "вишнев", "red", "burgundy", "maroon"]},
    {"family": "orange", "hue": 30, "keywords": ["оранж", "коралл", "персик", "orange", "coral", "peach"]},
    {"family": "yellow", "hue": 55, "keywords": ["желт", "горчич", "лимон", "yellow", "mustard"]},
    {"family": "green", "hue": 120, "keywords": ["зелен", "олив", "салат", "изумруд", "хаки", "green", "olive", "khaki"]},
    {"family": "cyan", "hue": 180, "keywords": ["бирюз", "мят", "циан", "teal", "turquoise", "mint", "cyan"]},
    {"family": "blue", "hue": 220, "keywords": ["син", "голуб", "джинс", "blue", "navy", "azure"]},
    {"family": "purple", "hue": 275, "keywords": ["фиолет", "сирен", "лаванд", "purple", "violet", "lilac"]},
    {"family": "pink", "hue": 330, "keywords": ["розов", "фукс", "pink", "fuchsia"]},
    {"family": "brown", "hue": 28, "keywords": ["корич", "шоколад", "терракот", "brown", "camel"]},
    {"family": "beige", "hue": 40, "keywords": ["беж", "крем", "молоч", "ivory", "beige", "cream"]},
    {"family": "gray", "hue": None, "keywords": ["сер", "графит", "gray", "grey", "silver"]},
    {"family": "black", "hue": None, "keywords": ["черн", "black"]},
    {"family": "white", "hue": None, "keywords": ["бел", "white"]},
]


def detect_color_profile(color_text):
    if not color_text:
        return {"family": "unknown", "hue": None, "source": "unknown"}

    normalized = color_text.casefold().strip()
    for rule in COLOR_RULES:
        if any(keyword.casefold() in normalized for keyword in rule["keywords"]):
            return {
                "family": rule["family"],
                "hue": rule["hue"],
                "source": normalized,
            }

    return {"family": "unknown", "hue": None, "source": normalized}


def hue_distance(first_hue, second_hue):
    if first_hue is None or second_hue is None:
        return None
    raw_distance = abs(first_hue - second_hue) % 360
    return min(raw_distance, 360 - raw_distance)


def color_pair_score(first_item, second_item):
    first_family = first_item.get("color_family")
    second_family = second_item.get("color_family")
    first_hue = first_item.get("color_hue")
    second_hue = second_item.get("color_hue")

    if first_family in NEUTRAL_FAMILIES or second_family in NEUTRAL_FAMILIES:
        return 0.9

    if first_family == "unknown" or second_family == "unknown":
        return 0.45

    distance = hue_distance(first_hue, second_hue)
    if distance is None:
        return 0.45

    if distance <= 20:
        return 1.0
    if 20 < distance <= 55:
        return 0.92
    if 100 <= distance <= 140:
        return 0.88
    if 145 <= distance <= 175:
        return 0.82
    if 60 <= distance <= 95:
        return 0.6
    return 0.35


def average_color_score(candidate, chosen_items):
    comparable_items = [item for item in chosen_items if item]
    if not comparable_items:
        return 0.75

    scores = [color_pair_score(candidate, item) for item in comparable_items]
    return sum(scores) / len(scores)
