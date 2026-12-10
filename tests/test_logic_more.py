"""Business rules: quantity formula, priority, call list, alternatives, catalogue helpers."""
import pytest

from agent import data, logic
from agent.catalogue import normalise, pack_value, search


@pytest.fixture(scope="module")
def s():
    return data.load()


H = lambda last, prev, avg: {"Last_Order_Quantity_Units": last, "Previous_Order_Quantity_Units": prev,
                              "Average_Monthly_Quantity_Units": avg}


@pytest.mark.parametrize("h,moq,stock,want", [
    (H(14, 11, 17), 1, 129, 14),      # median
    (H(21, 6, 6), 1, 100, 6),         # median resists one big order
    (H(50, 50, 50), 1, 30, 30),       # capped by stock
    (H(2, 2, 2), 6, 100, 6),          # raised to MOQ
    (H(10, 10, 10), 12, 5, 0),        # stock below MOQ: not orderable
    (H(10, 10, 10), 1, 0, 0),         # no stock
])
def test_suggested_qty(h, moq, stock, want):
    assert logic.suggested_qty(h, moq, stock) == want


def test_pack_value():
    assert pack_value("1 litre") == (1000, "ml") and pack_value("1 kg") == (1000, "g")
    assert pack_value("500 ml") == (500.0, "ml") and pack_value("340 g") == (340.0, "g")


def test_normalise_whole_word_aliases():
    assert "oil" in normalise("tel").split()
    assert "hotel" in normalise("hotel") and "hoil" not in normalise("hotel")
    assert "parachute" in normalise("पैराशूट")


def test_search_returns_nothing_for_junk_and_everything_ambiguous_is_listed(s):
    assert search(s.products, "") == [] and search(s.products, "xyzzy") == []
    assert len(search(s.products, "parachute")) > 1
    assert all(p["Brand"] == "Parachute" for p in search(s.products, "parachute"))


def test_call_list_sorted_excludes_dnc_and_not_due(s):
    cl = logic.call_list(s)
    assert [p["score"] for p in cl] == sorted((p["score"] for p in cl), reverse=True)
    assert all(p["due"] and not p["do_not_call"] and p["due_ratio"] >= logic.DUE_THRESHOLD for p in cl)
    assert not {"R001", "R025", "R082"} & {p["retailer_id"] for p in cl}


def test_priority_for_dnc_is_zero(s):
    p = logic.priority(s, "R001")
    assert p["do_not_call"] and not p["due"] and p["score"] == 0


def test_priority_threshold_boundary(s):
    rid = "R039"
    r = s.retailers[rid]
    orig = r["Purchase_Frequency_Days"]
    days = min(h["Days_Since_Last_Order"] for h in s.history[rid])
    r["Purchase_Frequency_Days"] = days / 0.79     # ratio just under threshold
    assert not logic.priority(s, rid)["due"]
    r["Purchase_Frequency_Days"] = days / 0.8
    assert logic.priority(s, rid)["due"]
    r["Purchase_Frequency_Days"] = orig


def test_cross_sell_not_offered_if_already_in_cart(s):
    x = logic.cross_sell(s, "R039")
    assert x and logic.cross_sell(s, "R039", {x["sku_id"]}) != x


def test_alternatives_same_category_never_self(s):
    for k in s.products:
        alts = logic.alternatives(s, "R039", k)
        assert k not in alts and len(alts) <= 2
        assert all(s.products[a]["Category"] == s.products[k]["Category"] for a in alts)
