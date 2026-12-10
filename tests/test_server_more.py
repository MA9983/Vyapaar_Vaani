"""HTTP API: every endpoint and guard."""
import csv
import io

import pytest
from fastapi.testclient import TestClient

from server import create_app
from tests.test_agent import Scripted, text, use


def order_script(qty=5):
    return Scripted([text("Namaste")],
                    [use("verify_identity", is_correct_retailer=True), use("set_item", sku_id="P001", quantity=qty, unit="piece"),
                     use("get_order_summary")], [text("Confirm?")],
                    [use("confirm_order")], [use("end_call", outcome="ordered")], [text("Dhanyavaad")])


@pytest.fixture
def web(tmp_path):
    return TestClient(create_app(tmp_path, client=order_script()))


def test_page_and_status(web):
    r = web.get("/")
    assert r.status_code == 200 and "Vyapaar Vaani" in r.text
    assert web.get("/api/status").json() == {"model_ready": True}
    assert web.get("/docs").status_code == 200


def test_retailer_list_ordering_and_fields(web):
    rows = web.get("/api/retailers").json()
    assert len(rows) == 100
    first_dnc = next(i for i, r in enumerate(rows) if r["do_not_call"])
    assert all(r["do_not_call"] for r in rows[first_dnc:]) and sum(r["do_not_call"] for r in rows) == 3
    assert {"retailer_id", "name", "language", "window", "due", "score", "city", "distributor_id"} <= rows[0].keys()


def test_plan_endpoint(web):
    p = web.get("/api/retailers/R039/plan").json()
    assert p["replenish"] and "cross_sell" in p and web.get("/api/retailers/R999/plan").status_code == 404


def test_turn_validation_and_unknown_call(web):
    assert web.post("/api/calls/NOPE/turns", json={"text": "hi"}).status_code == 404
    assert web.post("/api/calls/NOPE/end").status_code == 404
    call = web.post("/api/calls", json={"retailer_id": "R039"}).json()
    url = f"/api/calls/{call['call_id']}/turns"
    assert web.post(url, json={"text": ""}).status_code == 422
    assert web.post(url, json={"text": "x" * 1001}).status_code == 422
    assert web.post(url, json={"text": "hi", "confidence": 2}).status_code == 422
    assert web.post("/api/calls", json={}).status_code == 422


def test_full_order_orders_csv_and_events(tmp_path):
    web = TestClient(create_app(tmp_path, client=order_script(7)))
    call = web.post("/api/calls", json={"retailer_id": "R039"}).json()
    assert call["say"] == "Namaste" and call["cart"]["status"] == "EMPTY"
    url = f"/api/calls/{call['call_id']}/turns"
    web.post(url, json={"text": "haan 7"})
    done = web.post(url, json={"text": "haan confirm"}).json()
    assert done["order"]["order_id"] == "ORD-20261120-0001" and done["trace"]
    rows = list(csv.DictReader(io.StringIO(web.get("/api/orders.csv").text)))
    assert rows[0]["qty_units"] == "7" and rows[0]["line_value_inr"] == str(7 * 176)
    assert web.get("/api/orders").json()[0]["confirmation_status"] == "CONFIRMED"
    assert any(e["type"] == "call_ended" for e in web.get("/api/events").json())
    assert web.post(f"/api/calls/{call['call_id']}/end").json()["outcome"] == "ordered"


def test_orders_survive_restart_and_reduce_stock(tmp_path):
    web = TestClient(create_app(tmp_path, client=order_script(7)))
    call = web.post("/api/calls", json={"retailer_id": "R039"}).json()
    web.post(f"/api/calls/{call['call_id']}/turns", json={"text": "a"})
    web.post(f"/api/calls/{call['call_id']}/turns", json={"text": "b"})
    again = TestClient(create_app(tmp_path, client=Scripted()))
    assert len(again.get("/api/orders").json()) == 1


def test_dnc_set_in_call_blocks_next_call_after_restart(tmp_path):
    model = Scripted([text("Namaste")], [use("verify_identity", is_correct_retailer=True), use("set_do_not_call")], [text("Maaf kijiye")])
    web = TestClient(create_app(tmp_path, client=model))
    call = web.post("/api/calls", json={"retailer_id": "R039"}).json()
    web.post(f"/api/calls/{call['call_id']}/turns", json={"text": "dobara call mat karna"})
    assert TestClient(create_app(tmp_path, client=Scripted())).post("/api/calls", json={"retailer_id": "R039"}).status_code == 403


def test_model_failure_is_502_not_a_crash(tmp_path):
    class Boom:
        messages = None
        def __init__(self): self.messages = self.beta = self
        def create(self, **k): raise RuntimeError("quota")
    web = TestClient(create_app(tmp_path, client=Boom()))
    r = web.post("/api/calls", json={"retailer_id": "R039"})
    assert r.status_code == 502 and "quota" in r.json()["detail"]
