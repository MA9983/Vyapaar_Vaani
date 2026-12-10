"""One phone call: the tools the model may use, with every business rule enforced here, not in the prompt."""
import uuid

from . import catalogue, logic
from .data import AS_OF, Store
from .records import Records, now

COUNT_UNITS = {"piece", "pieces", "pc", "pcs", "unit", "units", "pack", "packs", "bottle", "bottles",
               "packet", "packets", "sachet", "sachets", "jar", "jars"}
LITRE_UNITS = {"litre", "litres", "liter", "liters", "l", "ltr"}


class CallSession:
    def __init__(self, store: Store, records: Records, retailer_id: str):
        retailer = store.retailers[retailer_id]
        if retailer["Do_Not_Call_Flag"] == "Yes":
            raise PermissionError(f"{retailer_id} is marked do-not-call; no call may be placed")
        self.store, self.records = store, records
        self.rid, self.retailer = retailer_id, retailer
        self.call_id = f"CALL-{uuid.uuid4().hex[:8]}"
        self.verified = False
        self.cart: dict[str, dict] = {}   # sku_id -> {qty, source}
        self.version = 0                  # bumps on every cart change
        self.read_back = None             # (cart version, retailer turn) of the last read-back
        self.turn = 0                     # retailer turns heard so far
        self.low_confidence = False
        self.last_utterance = ""
        self.cross_sell_offered = None
        self.order = None
        self.events: list[dict] = []
        self.outcome = None

    # ---------------------------------------------------------------- plumbing
    def heard(self, text: str, confidence: float = 1.0) -> None:
        """Called by the channel (not the model) for every retailer turn."""
        self.turn += 1
        self.last_utterance = text
        self.low_confidence = confidence < 0.6

    def call(self, name: str, args: dict) -> dict:
        """Dispatch a tool call from the model. Errors come back as data the agent can explain."""
        if name not in TOOL_NAMES:
            return {"error": f"unknown tool {name}"}
        try:
            return getattr(self, name)(**args)
        except (TypeError, ValueError, KeyError) as exc:
            return {"error": f"invalid arguments: {exc}"}

    def _event(self, kind: str, **details) -> dict:
        event = {"type": kind, "at": now(), "call_id": self.call_id, "retailer_id": self.rid,
                 "distributor_id": self.retailer["Distributor_ID"], **details}
        self.events.append(event)
        self.records.add_event(event)
        return {"ok": True, "recorded": kind}

    def _gate(self) -> dict | None:
        if self.outcome:
            return {"error": "the call has ended"}
        if not self.verified:
            return {"error": "confirm you are speaking to the right shop first (verify_identity)"}
        return None

    def _product(self, sku_id: str) -> dict:
        p = self.store.products[sku_id]
        return {"sku_id": sku_id, "product": logic.label(p), "selling_unit": p["Selling_Unit"],
                "billing_price_inr": p["Distributor_Billing_Price_INR"], "mrp_inr": p["MRP_INR"],
                "stock_units": self.store.stock_for(self.rid, sku_id)}

    def cart_view(self) -> dict:
        lines = []
        for sku, item in self.cart.items():
            p = self._product(sku)
            lines.append({"sku_id": sku, "product": p["product"], "qty_units": item["qty"],
                          "unit": p["selling_unit"], "unit_price_inr": p["billing_price_inr"],
                          "line_value_inr": item["qty"] * p["billing_price_inr"], "source": item["source"]})
        return {"lines": lines, "order_value_inr": sum(x["line_value_inr"] for x in lines),
                "status": "CONFIRMED" if self.order else "DRAFT" if lines else "EMPTY"}

    # ---------------------------------------------------------------- identity and discovery
    def verify_identity(self, is_correct_retailer: bool) -> dict:
        if self.outcome:
            return {"error": "the call has ended"}
        self.verified = bool(is_correct_retailer)
        if not self.verified:
            self._event("wrong_person")
            return {"ok": True, "instruction": "Disclose nothing about the shop. Apologise and end the call."}
        return {"ok": True, "context": self.get_retailer_context()}

    def get_retailer_context(self) -> dict:
        if blocked := self._gate():
            return blocked
        recs = logic.recommendations(self.store, self.rid)
        keep = ("sku_id", "product", "last_qty", "suggested_qty", "stock", "reason")
        return {"replenish": [{k: i[k] for k in keep} for i in recs["replenish"]],
                "usually_bought_but_out_of_stock": [
                    {"sku_id": i["sku_id"], "product": i["product"],
                     "alternatives": [self._product(a) for a in i["alternatives"]]}
                    for i in recs["unavailable"][:3]],
                "all_usual_skus": [{"sku_id": h["SKU_ID"], "last_qty": h["Last_Order_Quantity_Units"],
                                    "product": logic.label(self.store.products[h["SKU_ID"]])}
                                   for h in self.store.history[self.rid]]}

    def search_products(self, query: str) -> dict:
        found = [self._product(p["SKU_ID"]) for p in catalogue.search(self.store.products, query)]
        note = ("No match. Ask the retailer to say the product again." if not found else
                "Several products match. Ask which one; do not pick for them." if len(found) > 1 else "One match.")
        return {"matches": found, "note": note}

    def check_stock(self, sku_id: str) -> dict:
        p = self._product(sku_id)
        if not p["stock_units"]:
            p["alternatives"] = self.suggest_alternatives(sku_id)["alternatives"]
        return p

    def suggest_alternatives(self, sku_id: str) -> dict:
        return {"alternatives": [self._product(a) for a in logic.alternatives(self.store, self.rid, sku_id)]}

    def suggest_cross_sell(self) -> dict:
        if blocked := self._gate():
            return blocked
        if self.cross_sell_offered:
            return {"suggestion": None, "note": "Already offered once this call. Do not offer another."}
        if not self.cart:
            return {"suggestion": None, "note": "Take the retailer's own order first."}
        if any(e["type"] == "complaint" for e in self.events):
            return {"suggestion": None, "note": "A complaint is open. Do not sell extra."}
        pick = logic.cross_sell(self.store, self.rid, set(self.cart))
        if pick:
            self.cross_sell_offered = pick["sku_id"]
        return {"suggestion": pick}

    # ---------------------------------------------------------------- order
    def set_item(self, sku_id: str, quantity: int, unit: str, retailer_gave_exact_number: bool = True) -> dict:
        if blocked := self._gate():
            return blocked
        if not retailer_gave_exact_number:
            return {"error": "never choose a quantity for the retailer; ask them for the number"}
        if self.order:
            return {"error": "order already confirmed; escalate changes to a representative"}
        if self.low_confidence:
            return {"error": "speech was unclear on this turn; repeat the product and number and ask to confirm"}
        p = self._product(sku_id)
        word = unit.strip().lower()
        one_litre = self.store.products[sku_id]["Pack_Size"] == "1 litre"
        if word not in COUNT_UNITS and not (word in LITRE_UNITS and one_litre):
            return {"error": f"cannot convert '{unit}' for {p['product']}; there is no box or case conversion. "
                             f"Ask how many {p['selling_unit']} units they want."}
        if isinstance(quantity, bool) or int(quantity) != quantity or quantity <= 0:
            return {"error": "quantity must be a positive whole number; ask the retailer for the number"}
        quantity = int(quantity)
        if quantity > p["stock_units"]:
            extra = {} if p["stock_units"] else {"alternatives": self.suggest_alternatives(sku_id)["alternatives"]}
            return {"error": "not enough stock at the retailer's distributor", "requested": quantity,
                    "available_units": p["stock_units"], **extra}
        source = "cross_sell" if sku_id == self.cross_sell_offered else "retailer_request"
        self.cart[sku_id] = {"qty": quantity, "source": source}
        self.version += 1
        result = {"ok": True, "cart": self.cart_view()}
        usual = next((h["Average_Monthly_Quantity_Units"] for h in self.store.history[self.rid]
                      if h["SKU_ID"] == sku_id), None)
        if usual and quantity > 3 * usual:
            result["warning"] = f"{quantity} is far above their usual {usual}; double-check the number"
        return result

    def remove_item(self, sku_id: str) -> dict:
        if blocked := self._gate():
            return blocked
        if self.order:
            return {"error": "order already confirmed; escalate changes to a representative"}
        if self.cart.pop(sku_id, None) is None:
            return {"error": f"{sku_id} is not in the cart"}
        self.version += 1
        return {"ok": True, "cart": self.cart_view()}

    def get_order_summary(self) -> dict:
        if blocked := self._gate():
            return blocked
        if not self.cart:
            return {"error": "the cart is empty"}
        self.read_back = (self.version, self.turn)
        return {**self.cart_view(),
                "instruction": "Read every line and the total aloud, ask whether to place it, then wait."}

    def confirm_order(self) -> dict:
        if blocked := self._gate():
            return blocked
        if self.order:
            return {"error": "this order is already confirmed", "order_id": self.order["order_id"]}
        if not self.cart:
            return {"error": "the cart is empty"}
        if not self.read_back or self.read_back[0] != self.version:
            return {"error": "the current cart has not been read back; call get_order_summary and read it out"}
        if self.turn <= self.read_back[1]:
            return {"error": "the retailer has not answered the read-back yet; ask and wait"}
        if self.low_confidence:
            return {"error": "the answer was unclear; ask again for a clear yes or no"}
        for sku, item in self.cart.items():     # stock may have moved since the line was added
            if item["qty"] > self.store.stock_for(self.rid, sku):
                return {"error": "stock changed", "sku_id": sku,
                        "available_units": self.store.stock_for(self.rid, sku)}
        view = self.cart_view()
        self.order = self.records.save_order({
            "call_id": self.call_id, "retailer_id": self.rid, "retailer_name": self.retailer["Retailer_Name"],
            "distributor_id": self.retailer["Distributor_ID"], "language": self.retailer["Preferred_Language"],
            "lines": view["lines"], "order_value_inr": view["order_value_inr"],
            "price_basis": "Distributor_Billing_Price_INR", "confirmation_status": "CONFIRMED",
            "confirmed_at": now(), "confirmation_utterance": self.last_utterance,
            "stock_snapshot_date": AS_OF.isoformat()})
        for sku, item in self.cart.items():
            self.store.stock[(self.retailer["Distributor_ID"], sku)] -= item["qty"]
        return {"ok": True, "order_id": self.order["order_id"], "order_value_inr": view["order_value_inr"]}

    # ---------------------------------------------------------------- exceptions
    def schedule_callback(self, when: str, reason: str) -> dict:
        return self._event("callback", when=when, reason=reason)

    def log_complaint(self, details: str) -> dict:
        self._event("complaint", details=details)
        return self._event("escalation", reason="complaint", details=details)

    def escalate_to_human(self, reason: str, details: str = "") -> dict:
        return self._event("escalation", reason=reason, details=details)

    def set_do_not_call(self) -> dict:
        self.retailer["Do_Not_Call_Flag"] = "Yes"
        return self._event("do_not_call")

    def log_market_insight(self, insight: str) -> dict:
        return self._event("market_insight", insight=insight)

    def end_call(self, outcome: str) -> dict:
        if self.outcome:
            return {"error": "the call has already ended"}
        if self.order:
            outcome = "ordered"
        elif outcome == "ordered":
            return {"error": "no confirmed order exists; confirm it first or choose another outcome"}
        self.outcome = outcome
        self._event("call_ended", outcome=outcome, order_id=self.order and self.order["order_id"])
        return {"ok": True, "outcome": outcome}


def _tool(name: str, description: str, **props) -> dict:
    optional = {k for k, v in props.items() if v.pop("optional", False)}
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "additionalProperties": False,
                             "required": [k for k in props if k not in optional]}}


def _s(description: str, **extra) -> dict:
    return {"type": "string", "description": description, **extra}


TOOLS = [
    _tool("verify_identity", "Call once the person says whether they are the named shop. Returns the shop's "
          "buying context when true. Nothing about their history may be said before this succeeds.",
          is_correct_retailer={"type": "boolean"}),
    _tool("get_retailer_context", "Replenishment suggestions, out-of-stock usual items and usual SKUs."),
    _tool("search_products", "Find SKUs from what the retailer said, e.g. 'Parachute small bottle'. "
          "Use it whenever a product is named, before adding it.", query=_s("Words the retailer used")),
    _tool("check_stock", "Stock, billing price and MRP of one SKU at this retailer's distributor.",
          sku_id=_s("e.g. P001")),
    _tool("suggest_alternatives", "In-stock substitutes for a SKU.", sku_id=_s("e.g. P006")),
    _tool("suggest_cross_sell", "The single cross-sell suggestion for this call. Use after the retailer's own "
          "items are in the cart and before the read-back."),
    _tool("set_item", "Add a SKU to the order, or change its quantity (the new total, not an addition). Only "
          "with a number the retailer actually said or explicitly accepted.",
          sku_id=_s("e.g. P001"), quantity={"type": "integer"},
          unit=_s("The unit word the retailer used: piece, litre, box, carton... Pass 'box' if they said box."),
          retailer_gave_exact_number={"type": "boolean", "description": "True only if the retailer said this exact "
              "number or clearly accepted the number you proposed. False if they were vague ('a few more', "
              "'as usual', 'a bit extra') and you worked the number out yourself."}),
    _tool("remove_item", "Remove a SKU from the order.", sku_id=_s("e.g. P001")),
    _tool("get_order_summary", "Current order and total. Required before confirming, and again after any change."),
    _tool("confirm_order", "Place the order. Only after you read the summary aloud and the retailer then "
          "clearly said yes."),
    _tool("schedule_callback", "Record that the retailer wants to be called later.",
          when=_s("Time as the retailer said it, e.g. 'today after 17:00'"), reason=_s("Why")),
    _tool("log_complaint", "Record a complaint (wrong quantity, damage, delay). Also raises an escalation.",
          details=_s("What went wrong, in English")),
    _tool("escalate_to_human", "Hand over to a sales representative.",
          reason=_s("Category", enum=["asked_for_human", "discount_or_scheme", "payment_or_credit",
                                      "unclear_speech", "out_of_scope", "stock_follow_up"]),
          details={**_s("What the representative needs to know, in English"), "optional": True}),
    _tool("set_do_not_call", "The retailer asked not to be called again."),
    _tool("log_market_insight", "Record competitor activity or demand signals.", insight=_s("In English")),
    _tool("end_call", "Close the call. Use when the conversation is over, after saying goodbye.",
          outcome=_s("Result", enum=["ordered", "no_order", "callback", "escalated", "do_not_call",
                                     "wrong_person"])),
]
TOOL_NAMES = {t["name"] for t in TOOLS}
