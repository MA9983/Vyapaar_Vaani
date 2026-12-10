"""The tool loop, driven by a scripted stand-in for the model (no API key needed).

Replays the brief's Part D sample conversation. It tests the plumbing, not the model's language ability.
"""
from types import SimpleNamespace as NS

from agent import data
from agent.llm import Agent
from agent.records import Records
from agent.session import CallSession


def text(t):
    return NS(type="text", text=t)


def use(name, **inp):
    return NS(type="tool_use", id=f"tu_{name}_{len(str(inp))}", name=name, input=inp)


class Scripted:
    def __init__(self, *turns):
        self.turns = list(turns)
        self.messages = self.beta = self
        self.beta.messages = self

    def create(self, **kwargs):
        blocks = self.turns.pop(0)
        stop = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
        return NS(content=blocks, stop_reason=stop)


def test_part_d_conversation_produces_structured_order(tmp_path):
    store, records = data.load(), Records(tmp_path)
    session = CallSession(store, records, "R004")
    dist = session.retailer["Distributor_ID"]
    for sku in ("P001", "P002", "P006"):
        store.stock[(dist, sku)] = 100

    model = Scripted(
        [text("Namaste!")],
        [use("verify_identity", is_correct_retailer=True)], [text("कितना चाहिए?")],
        [use("set_item", sku_id="P001", quantity=15, unit="piece"),
         use("set_item", sku_id="P002", quantity=10, unit="piece")], [text("Saffola Gold भी?")],
        [use("set_item", sku_id="P006", quantity=10, unit="litre")],
        [use("get_order_summary")], [text("Order confirm कर दूँ?")],
        [use("confirm_order")], [use("end_call", outcome="ordered")], [text("धन्यवाद!")],
    )
    agent = Agent(session, client=model)
    agent.start()
    for said in ("हाँ बताइए", "500 ml के 15 और 200 ml के 10", "हाँ, 10 litre भेज देना", "हाँ, confirm कर दीजिए"):
        agent.reply(said)

    order = records.orders()[0]
    assert (order["retailer_id"], order["distributor_id"]) == ("R004", dist)
    assert [(x["sku_id"], x["qty_units"]) for x in order["lines"]] == [("P001", 15), ("P002", 10), ("P006", 10)]
    assert order["order_value_inr"] == 15 * 176 + 10 * 84 + 10 * 168
    assert order["confirmation_status"] == "CONFIRMED" and session.outcome == "ordered"
