"""Order and event persistence."""
import json

from agent import data
from agent.records import Records, now


def test_order_ids_are_sequential_and_files_are_json(tmp_path):
    r = Records(tmp_path)
    a = r.save_order({"retailer_id": "R039", "distributor_id": "D004", "lines": []})
    b = r.save_order({"retailer_id": "R039", "distributor_id": "D004", "lines": []})
    assert (a["order_id"], b["order_id"]) == ("ORD-20261120-0001", "ORD-20261120-0002")
    assert json.loads((tmp_path / "orders" / "ORD-20261120-0001.json").read_text())["retailer_id"] == "R039"
    assert [o["order_id"] for o in r.orders()] == [a["order_id"], b["order_id"]]


def test_events_append_and_survive_reload(tmp_path):
    r = Records(tmp_path)
    r.add_event({"type": "callback", "text": "बाद में"})
    r.add_event({"type": "complaint"})
    assert [e["type"] for e in Records(tmp_path).events()] == ["callback", "complaint"]
    assert Records(tmp_path).events()[0]["text"] == "बाद में"


def test_empty_records(tmp_path):
    r = Records(tmp_path / "fresh")
    assert r.orders() == [] and r.events() == []


def test_apply_restores_dnc_and_sold_stock(tmp_path):
    r = Records(tmp_path)
    s = data.load()
    before = s.stock[("D004", "P001")]
    r.add_event({"type": "do_not_call", "retailer_id": "R039"})
    r.save_order({"distributor_id": "D004", "lines": [{"sku_id": "P001", "qty_units": 5}]})
    r.apply(s)
    assert s.retailers["R039"]["Do_Not_Call_Flag"] == "Yes" and s.stock[("D004", "P001")] == before - 5


def test_apply_never_makes_stock_negative(tmp_path):
    r = Records(tmp_path)
    s = data.load()
    r.save_order({"distributor_id": "D004", "lines": [{"sku_id": "P001", "qty_units": 10**9}]})
    r.apply(s)
    assert s.stock[("D004", "P001")] == 0


def test_now_uses_simulation_date():
    assert now().startswith("2026-11-20T")
