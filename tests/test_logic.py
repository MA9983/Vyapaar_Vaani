import pytest

from agent import catalogue, data, logic


@pytest.fixture(scope="module")
def s():
    return data.load()


def test_loads_all_records(s):
    assert (len(s.retailers), len(s.products), len(s.stock), len(s.scenarios)) == (100, 20, 200, 19)


def test_call_list_skips_do_not_call(s):
    ids = {p["retailer_id"] for p in logic.call_list(s)}
    assert ids and not any(s.retailers[i]["Do_Not_Call_Flag"] == "Yes" for i in ids)


def test_recommendations_never_exceed_own_distributor_stock(s):
    for rid in s.retailers:
        for item in logic.recommendations(s, rid)["replenish"]:
            assert 0 < item["suggested_qty"] <= s.stock_for(rid, item["sku_id"])


def test_unavailable_items_offer_only_in_stock_alternatives(s):
    for rid in s.retailers:
        for item in logic.recommendations(s, rid)["unavailable"]:
            assert all(s.stock_for(rid, a) > 0 for a in item["alternatives"])


def test_cross_sell_is_in_stock_and_not_in_cart(s):
    for rid in s.retailers:
        first = logic.cross_sell(s, rid)
        if first:
            assert s.stock_for(rid, first["sku_id"]) > 0
            second = logic.cross_sell(s, rid, {first["sku_id"]})
            assert not second or second["sku_id"] != first["sku_id"]


@pytest.mark.parametrize("said,expected", [
    ("Parachute 500 ml", {"P001"}),
    ("पैराशूट 200 एमएल नारियल तेल", {"P002", "P004", "P005"}),
    ("Saffola Gold", {"P006", "P007"}),
    ("saffola gold 5 liter", {"P007"}),
    ("Parachute small bottle", {"P002", "P004", "P005", "P016"}),
    ("nihar 500 ml", {"P018"}),
    ("kuch bhi bhej do", set()),
])
def test_search(s, said, expected):
    assert {p["SKU_ID"] for p in catalogue.search(s.products, said)} == expected
