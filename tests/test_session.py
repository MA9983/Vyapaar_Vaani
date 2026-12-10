"""Business rules that must hold no matter what the model does."""
import pytest

from agent import data
from agent.records import Records
from agent.session import CallSession


@pytest.fixture
def env(tmp_path):
    return data.load(), Records(tmp_path)


def call(env, rid="R004", verified=True):
    s = CallSession(*env, rid)
    s.heard("haan")
    if verified:
        s.verify_identity(True)
    return s


def stocked(s, minimum=20):
    return next(k for k in s.store.products if s.store.stock_for(s.rid, k) >= minimum)


def test_do_not_call_retailer_cannot_be_called(env):
    with pytest.raises(PermissionError):
        CallSession(*env, "R001")


def test_nothing_disclosed_or_ordered_before_identity(env):
    s = call(env, verified=False)
    assert "error" in s.get_retailer_context()
    assert "error" in s.set_item("P001", 1, "piece")
    s.verify_identity(False)
    assert "error" in s.get_retailer_context()


def test_quantity_change_then_confirm_uses_latest(env):
    s = call(env)
    sku = stocked(s)
    s.set_item(sku, 10, "piece")
    s.get_order_summary()
    s.heard("nahi, 15 kar do")
    s.set_item(sku, 15, "piece")
    s.heard("haan")
    assert "error" in s.confirm_order(), "changed cart must be read back again"
    s.get_order_summary()
    s.heard("haan, confirm kar dijiye")
    assert s.confirm_order()["ok"]
    assert env[1].orders()[0]["lines"][0]["qty_units"] == 15


def test_cannot_confirm_in_same_turn_as_read_back(env):
    s = call(env)
    s.set_item(stocked(s), 2, "piece")
    s.get_order_summary()
    assert "error" in s.confirm_order()
    assert not env[1].orders()


def test_boxes_are_not_converted(env):
    s = call(env)
    assert "error" in s.set_item(stocked(s), 2, "box")
    assert not s.cart


def test_litres_only_map_to_one_litre_packs(env):
    s = call(env)
    s.store.stock[(s.retailer["Distributor_ID"], "P006")] = 50
    s.store.stock[(s.retailer["Distributor_ID"], "P007")] = 50
    assert s.set_item("P006", 10, "litre")["ok"]
    assert "error" in s.set_item("P007", 10, "litre")


def test_never_more_than_stock(env):
    s = call(env)
    sku = stocked(s)
    have = s.store.stock_for(s.rid, sku)
    result = s.set_item(sku, have + 1, "piece")
    assert result["available_units"] == have and not s.cart


def test_unclear_speech_blocks_changes(env):
    s = call(env)
    s.heard("... das ... bottle", confidence=0.3)
    assert "error" in s.set_item(stocked(s), 10, "piece")


def test_cross_sell_offered_at_most_once(env):
    s = call(env)
    s.set_item(stocked(s), 2, "piece")
    s.suggest_cross_sell()
    assert s.suggest_cross_sell()["suggestion"] is None


def test_no_ordered_outcome_without_order(env):
    s = call(env)
    assert "error" in s.end_call("ordered")
    assert s.end_call("no_order")["ok"]
    assert "error" in s.set_item("P001", 1, "piece")
    assert not env[1].orders()


def test_events_and_do_not_call_persist(env):
    s = call(env)
    s.log_complaint("short supply last time")
    s.schedule_callback("after 5 PM", "busy")
    s.set_do_not_call()
    assert {e["type"] for e in env[1].events()} == {"complaint", "escalation", "callback", "do_not_call"}
    assert env[1].apply(data.load()).retailers["R004"]["Do_Not_Call_Flag"] == "Yes"
