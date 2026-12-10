"""Turn what a retailer says into SKU candidates. Ambiguity is returned, never resolved silently."""
import re

# Spoken / Devanagari forms -> catalogue words
ALIASES = {
    "पैराशूट": "parachute", "सफोला": "saffola", "निहार": "nihar", "लिवॉन": "livon", "सेट वेट": "set wet",
    "nariyal tel": "coconut oil", "nariyal": "coconut", "नारियल": "coconut", "tel": "oil", "तेल": "oil",
    "गोल्ड": "gold", "ओट्स": "oats", "jai": "oats", "shahad": "honey", "शहद": "honey",
    "jasmin": "jasmine", "aloevera": "aloe vera", "setwet": "set wet", "deo": "deodorant",
    "लीटर": "litre", "liter": "litre", "ltr": "litre", "किलो": "kg", "kilo": "kg", "ग्राम": "g",
    "gram": "g", "एमएल": "ml",
}
BRANDS = ["parachute", "saffola", "nihar", "livon", "set wet"]
NAME_WORDS = ["advansed", "jasmine", "aloe", "vera", "gold", "active", "masala", "oats", "honey", "peanut",
              "butter", "serum", "gel", "deodorant", "cream", "coconut"]


def normalise(text: str) -> str:
    t = f" {text.lower()} "
    for k, v in sorted(ALIASES.items(), key=lambda kv: -len(kv[0])):
        # whole-word for latin aliases so "tel" does not match inside "hotel"
        t = re.sub(rf"(?<![a-z]){re.escape(k)}(?![a-z])", v, t) if k.isascii() else t.replace(k, v)
    return t


def pack_value(pack: str) -> tuple[float, str]:
    num, unit = pack.split()
    num = float(num)
    if unit == "litre":
        return num * 1000, "ml"
    if unit == "kg":
        return num * 1000, "g"
    return num, unit


def search(products: dict, query: str) -> list[dict]:
    t = normalise(query)
    found = list(products.values())
    brands = [b for b in BRANDS if b in t]
    if brands:
        found = [p for p in found if p["Brand"].lower() in brands]
    words = [w for w in NAME_WORDS if re.search(rf"\b{w}\b", t)]
    for w in words:
        narrowed = [p for p in found if w in f"{p['Product_Name']} {p['Category']}".lower()]
        found = narrowed or found
    if re.search(r"\boil\b", t):
        found = [p for p in found if "oil" in p["Category"].lower()] or found
    size = re.search(r"(\d+(?:\.\d+)?)\s*(ml|litre|kg|g)\b", t)
    if size:
        want = pack_value(f"{size[1]} {size[2]}")
        found = [p for p in found if pack_value(p["Pack_Size"]) == want]
    elif re.search(r"small|chh?ot[aei]|छोट", t):
        found = [p for p in found if pack_value(p["Pack_Size"])[0] <= 200]
    elif re.search(r"big|large|bad[aei]\b|बड़", t):
        found = [p for p in found if pack_value(p["Pack_Size"])[0] >= 500]
    if not brands and not words and not size and "oil" not in t:
        return []
    return found
