from fastapi.testclient import TestClient

from server import create_app
from tests.test_agent import Scripted, text, use


def test_call_flow_over_http(tmp_path):
    model = Scripted(
        [text("Namaste")],
        [use("verify_identity", is_correct_retailer=True), use("set_item", sku_id="P001", quantity=5, unit="piece"),
         use("get_order_summary")], [text("Confirm?")],
        [use("confirm_order")], [use("end_call", outcome="ordered")], [text("Dhanyavaad")],
    )
    http = TestClient(create_app(tmp_path, client=model))
    call = http.post("/api/calls", json={"retailer_id": "R039"}).json()
    url = f"/api/calls/{call['call_id']}/turns"
    assert http.post(url, json={"text": "haan, 5 bottle"}).json()["cart"]["status"] == "DRAFT"
    done = http.post(url, json={"text": "haan"}).json()
    assert done["order"]["order_value_inr"] == 880 and done["outcome"] == "ordered"
    assert "P001,5,176,880,CONFIRMED" in http.get("/api/orders.csv").text
    assert http.post(url, json={"text": "ek aur"}).status_code == 409


def test_guards(tmp_path):
    http = TestClient(create_app(tmp_path, client=Scripted()))
    assert http.post("/api/calls", json={"retailer_id": "R001"}).status_code == 403
    assert http.post("/api/calls", json={"retailer_id": "R999"}).status_code == 404
    assert len(http.get("/api/retailers").json()) == 100


def test_hang_up_never_creates_an_order(tmp_path):
    model = Scripted([text("Namaste")],
                     [use("verify_identity", is_correct_retailer=True),
                      use("set_item", sku_id="P001", quantity=5, unit="piece")], [text("Aur?")])
    http = TestClient(create_app(tmp_path, client=model))
    call = http.post("/api/calls", json={"retailer_id": "R039"}).json()
    http.post(f"/api/calls/{call['call_id']}/turns", json={"text": "haan 5"})
    assert http.post(f"/api/calls/{call['call_id']}/end").json()["outcome"] == "no_order"
    assert http.get("/api/orders").json() == []
