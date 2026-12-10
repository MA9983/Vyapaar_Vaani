"""Every one of the 16 tools, including the error paths."""
import pytest

from agent import data
from agent.records import Records
from agent.session import TOOL_NAMES, TOOLS, CallSession


@pytest.fixture
def c(tmp_path):
    s = CallSession(data.load(), Records(tmp_path), "R039")
    s.heard("haan")
    s.verify_identity(True)
    return s


def test_tool_schemas_match_methods():
    assert len(TOOLS) == 16 == len(TOOL_NAMES)
    for t in TOOLS:
        assert callable(getattr(CallSession, t["name"]))
        assert t["input_schema"]["additionalProperties"] is False and t["description"]


def test_unknown_tool_and_bad_arguments_return_errors_not_exceptions(c):
    assert "unknown tool" in c.call("drop_tables", {})["error"]
    assert "invalid arguments" in c.call("set_item", {"sku_id": "P001"})["error"]
    assert "invalid arguments" in c.call("set_item", {"sku_id": "ZZZ", "quantity": 1, "unit": "piece"})["error"]
    assert "invalid arguments" in c.call("set_item", {"sku_id": "P001", "quantity": "many", "unit": "piece"})["error"]


def test_verify_identity_true_returns_context_false_discloses_nothing(c):
    ctx = c.get_retailer_context()
    assert ctx["replenish"] and ctx["all_usual_skus"]
    c2 = CallSession(c.store, c.records, "R004")
    out = c2.verify_identity(False)
    assert "Disclose nothing" in out["instruction"] and "context" not in out
    assert [e["type"] for e in c2.events] == ["wrong_person"]


def test_search_and_stock_tools(c):
    assert c.search_products("xyzzy")["matches"] == []
    assert len(c.search_products("parachute")["matches"]) > 1
    one = c.search_products("Saffola Oats 1 kg")["matches"]
    assert len(one) == 1 and c.check_stock(one[0]["sku_id"])["stock_units"] == one[0]["stock_units"]
    assert c.suggest_alternatives("P010")["alternatives"] is not None


def test_check_stock_of_out_of_stock_sku_lists_alternatives(c):
    c.store.stock[("D004", "P010")] = 0
    out = c.check_stock("P010")
    assert out["stock_units"] == 0 and out["alternatives"]


@pytest.mark.parametrize("qty", [0, -3, 2.5, True])
def test_invalid_quantities_rejected(c, qty):
    assert "error" in c.set_item("P010", qty, "piece")
    assert not c.cart


def test_moq_not_blocking_and_valid_line_added(c):
    out = c.set_item("P010", 5, "piece")
    assert out["ok"] and out["cart"]["lines"][0]["line_value_inr"] == 5 * 280 and out["cart"]["status"] == "DRAFT"


def test_far_above_usual_quantity_warns_but_is_allowed(c):
    usual = next(h["Average_Monthly_Quantity_Units"] for h in c.store.history["R039"] if h["SKU_ID"] == "P010")
    out = c.set_item("P010", 3 * usual + 1, "piece")
    assert out["ok"] and "double-check" in out["warning"]


def test_remove_item(c):
    assert "error" in c.remove_item("P010")
    c.set_item("P010", 5, "piece")
    v = c.version
    assert c.remove_item("P010")["cart"]["status"] == "EMPTY" and c.version == v + 1


def test_summary_requires_cart(c):
    assert "empty" in c.get_order_summary()["error"]
    assert "empty" in c.confirm_order()["error"]


def test_cannot_confirm_without_read_back_or_after_cart_change(c):
    c.set_item("P010", 5, "piece")
    assert "not been read back" in c.confirm_order()["error"]
    c.get_order_summary()
    c.heard("haan")
    c.set_item("P010", 6, "piece")            # change after read-back invalidates it
    assert "not been read back" in c.confirm_order()["error"]


def test_low_confidence_answer_cannot_confirm(c):
    c.set_item("P010", 5, "piece")
    c.get_order_summary()
    c.heard("haan?", 0.3)
    assert "unclear" in c.confirm_order()["error"]
    c.heard("haan", 0.9)
    assert c.confirm_order()["ok"]


def test_stock_change_before_confirmation_blocks_oversell(c):
    c.set_item("P010", 20, "piece")
    c.get_order_summary()
    c.heard("haan")
    c.store.stock[("D004", "P010")] = 10
    out = c.confirm_order()
    assert out["error"] == "stock changed" and out["available_units"] == 10
    assert not c.records.orders()


def test_confirmed_order_record_and_stock_deduction(c):
    before = c.store.stock_for("R039", "P010")
    c.set_item("P010", 5, "piece")
    c.get_order_summary()
    c.heard("haan confirm")
    out = c.confirm_order()
    o = c.records.orders()[0]
    assert out["order_id"] == o["order_id"] and o["confirmation_utterance"] == "haan confirm"
    assert {"retailer_id", "distributor_id", "lines", "order_value_inr", "confirmation_status",
            "confirmed_at", "price_basis"} <= o.keys()
    assert c.store.stock_for("R039", "P010") == before - 5


def test_second_confirm_and_later_edits_do_not_duplicate_or_change_order(c):
    c.set_item("P010", 5, "piece")
    c.get_order_summary()
    c.heard("haan")
    c.confirm_order()
    assert "already confirmed" in c.confirm_order()["error"]
    assert "error" in c.set_item("P010", 9, "piece") and "error" in c.remove_item("P010")
    assert len(c.records.orders()) == 1


def test_cross_sell_rules(c):
    assert "first" in c.suggest_cross_sell()["note"]            # nothing in cart yet
    c.set_item("P010", 5, "piece")
    first = c.suggest_cross_sell()
    assert first["suggestion"] and "Already offered" in c.suggest_cross_sell()["note"]


def test_no_cross_sell_after_complaint(c):
    c.set_item("P010", 5, "piece")
    c.log_complaint("wrong quantity")
    assert "complaint" in c.suggest_cross_sell()["note"]


def test_cross_sell_line_is_marked_as_cross_sell(c):
    c.set_item("P010", 5, "piece")
    sku = c.suggest_cross_sell()["suggestion"]["sku_id"]
    assert c.set_item(sku, 1, "piece")["cart"]["lines"][-1]["source"] == "cross_sell"


def test_exception_tools_write_typed_events(c):
    c.schedule_callback("after 5 PM", "busy")
    c.log_complaint("short delivery")
    c.escalate_to_human("wants_human")
    c.log_market_insight("competitor 20% off")
    assert [e["type"] for e in c.events[-5:]] == ["callback", "complaint", "escalation", "escalation", "market_insight"]
    assert all(e["retailer_id"] == "R039" and e["distributor_id"] == "D004" and e["call_id"] == c.call_id
               for e in c.events)
    assert [e["type"] for e in c.records.events()][-5:] == [e["type"] for e in c.events[-5:]]


def test_do_not_call_flag_and_persistence(c, tmp_path):
    c.set_do_not_call()
    assert c.retailer["Do_Not_Call_Flag"] == "Yes"
    fresh = Records(tmp_path).apply(data.load())
    with pytest.raises(PermissionError):
        CallSession(fresh, Records(tmp_path), "R039")


def test_end_call_outcomes(c):
    assert "no confirmed order" in c.end_call("ordered")["error"]
    assert c.end_call("callback")["outcome"] == "callback"
    assert "already ended" in c.end_call("no_order")["error"]
    assert "ended" in c.set_item("P010", 1, "piece")["error"]
    assert "ended" in c.verify_identity(True)["error"]


def test_ended_call_after_order_reports_ordered(c):
    c.set_item("P010", 5, "piece")
    c.get_order_summary()
    c.heard("haan")
    c.confirm_order()
    assert c.end_call("no_order")["outcome"] == "ordered"


def test_model_cannot_pick_a_quantity_for_a_vague_request(c):
    out = c.call("set_item", {"sku_id": "P010", "quantity": 16, "unit": "piece", "retailer_gave_exact_number": False})
    assert "ask them for the number" in out["error"] and not c.cart and c.version == 0
    assert c.call("set_item", {"sku_id": "P010", "quantity": 16, "unit": "piece",
                               "retailer_gave_exact_number": True})["ok"]


def test_set_item_flag_is_required_in_the_model_facing_schema():
    t = next(x for x in TOOLS if x["name"] == "set_item")
    assert "retailer_gave_exact_number" in t["input_schema"]["required"]
