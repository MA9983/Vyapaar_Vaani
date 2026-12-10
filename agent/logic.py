"""Deliverable C: when to call, what and how much to recommend, when to cross-sell."""
from .catalogue import pack_value
from .data import Store

DUE_THRESHOLD = 0.8
CROSS_SELL_SKUS = {
    "Saffola Gold replenishment": ["P006", "P007"],
    "Parachute 200 ml to 500 ml trade-up": ["P001"],
    "Livon / Set Wet personal care cross-sell": ["P012", "P013", "P014", "P015"],
    "Saffola Oats cross-sell": ["P009", "P010", "P011"],
}


def label(p: dict) -> str:
    return f"{p['Product_Name']} {p['Pack_Size']}"


def suggested_qty(h: dict, moq: int, stock: int) -> int:
    """Typical order: median of last, previous and monthly average, capped by stock. 0 if unavailable.

    Purchase_Frequency_Days is per retailer, not per SKU, and often disagrees with the observed
    order gaps, so it drives timing only, never quantity.
    """
    if stock < moq:
        return 0
    typical = sorted([h["Last_Order_Quantity_Units"], h["Previous_Order_Quantity_Units"],
                      h["Average_Monthly_Quantity_Units"]])[1]
    return min(max(typical, moq), stock)


def alternatives(s: Store, retailer_id: str, sku_id: str, limit: int = 2) -> list[str]:
    """In-stock substitutes: same category, preferring same brand, then bought before, then closest pack."""
    base = s.products[sku_id]
    bought = {h["SKU_ID"] for h in s.history[retailer_id]}
    options = [k for k, p in s.products.items()
               if k != sku_id and p["Category"] == base["Category"] and s.stock_for(retailer_id, k) > 0]
    size = pack_value(base["Pack_Size"])[0]
    options.sort(key=lambda k: (s.products[k]["Brand"] != base["Brand"], k not in bought,
                                abs(pack_value(s.products[k]["Pack_Size"])[0] - size)))
    return options[:limit]


def recommendations(s: Store, retailer_id: str, limit: int = 3) -> dict:
    """Replenishment picks (in stock) and usual SKUs that are currently unavailable."""
    freq = s.retailers[retailer_id]["Purchase_Frequency_Days"]
    picks, unavailable = [], []
    for h in s.history[retailer_id]:
        p = s.products[h["SKU_ID"]]
        stock = s.stock_for(retailer_id, p["SKU_ID"])
        due = h["Days_Since_Last_Order"] / freq
        score = min(due, 2.0) * h["Average_Monthly_Quantity_Units"] * p["Distributor_Billing_Price_INR"]
        item = {"sku_id": p["SKU_ID"], "product": label(p), "last_qty": h["Last_Order_Quantity_Units"],
                "days_since": h["Days_Since_Last_Order"], "stock": stock, "score": round(score),
                "suggested_qty": suggested_qty(h, p["MOQ_Units"], stock),
                "reason": f"bought {h['Days_Since_Last_Order']} days ago against a {freq}-day cycle"}
        if stock:
            picks.append(item)
        else:
            item["alternatives"] = alternatives(s, retailer_id, p["SKU_ID"])
            unavailable.append(item)
    picks.sort(key=lambda i: -i["score"])
    unavailable.sort(key=lambda i: -i["score"])
    return {"replenish": picks[:limit], "unavailable": unavailable}


def cross_sell(s: Store, retailer_id: str, in_cart: set[str] = frozenset()) -> dict | None:
    """At most one suggestion, only if relevant, in stock and not already ordered."""
    r = s.retailers[retailer_id]
    opportunity = r["Cross_Sell_Opportunity"]
    bought = {h["SKU_ID"]: h for h in s.history[retailer_id]}
    if opportunity.startswith("Parachute 200 ml") and "P002" not in bought:
        return None
    options = [k for k in CROSS_SELL_SKUS.get(opportunity, [])
               if k not in in_cart and s.stock_for(retailer_id, k) > 0]
    if not options:
        return None
    preferred = r["Preferred_Brands"]
    options.sort(key=lambda k: (k not in bought, s.products[k]["Brand"] not in preferred))
    sku = options[0]
    why = (f"{opportunity}; bought before" if sku in bought else
           f"{opportunity}; not yet in their assortment")
    return {"sku_id": sku, "product": label(s.products[sku]), "stock": s.stock_for(retailer_id, sku),
            "reason": why}


def priority(s: Store, retailer_id: str) -> dict:
    r = s.retailers[retailer_id]
    rows = s.history[retailer_id]
    due = min(h["Days_Since_Last_Order"] for h in rows) / r["Purchase_Frequency_Days"]
    ready = sum(s.stock_for(retailer_id, h["SKU_ID"]) > 0 for h in rows) / len(rows)
    bonus = 1.2 if r["Cross_Sell_Opportunity"] in CROSS_SELL_SKUS else 1.0
    dnc = r["Do_Not_Call_Flag"] == "Yes"
    return {"retailer_id": retailer_id, "name": r["Retailer_Name"], "language": r["Preferred_Language"],
            "window": r["Preferred_Calling_Window"], "due_ratio": round(due, 2), "do_not_call": dnc,
            "due": not dnc and due >= DUE_THRESHOLD,
            "score": 0 if dnc else round(min(due, 3.0) * r["Typical_Order_Value_INR"] * bonus * ready)}


def call_list(s: Store) -> list[dict]:
    """Retailers due for a call, highest value first. Do-not-call retailers never appear."""
    return sorted((p for p in (priority(s, r) for r in s.retailers) if p["due"]), key=lambda p: -p["score"])
