"""Workbook loading and whole-dataset invariants (every retailer, not just samples)."""
from datetime import date

import pytest

from agent import data, logic
from agent.records import Records
from agent.session import CallSession


@pytest.fixture(scope="module")
def s():
    return data.load()


def test_sheet_sizes(s):
    assert (len(s.retailers), len(s.products), len(s.stock), len(s.scenarios)) == (100, 20, 200, 19)
    assert sum(len(v) for v in s.history.values()) == 1000
    assert data.AS_OF == date(2026, 11, 20)


def test_every_retailer_has_history_and_distributor_stock(s):
    for rid, r in s.retailers.items():
        assert s.history[rid], rid
        assert all((r["Distributor_ID"], k) in s.stock for k in s.products), rid


def test_stock_is_read_from_the_retailers_own_distributor(s):
    rid = "R039"
    dist = s.retailers[rid]["Distributor_ID"]
    assert s.stock_for(rid, "P001") == s.stock[(dist, "P001")]
    assert s.stock_for(rid, "NOPE") == 0


def test_quality_report_flags_known_readme_mismatch(s):
    report = "\n".join(data.quality_report(s))
    assert "README states 100 inventory rows; found 200" in report
    assert "README states 20 scenarios; found 19" in report
    assert "R001" in report and "R025" in report and "R082" in report
    assert "days-since does not match" not in report and "unknown SKU" not in report


def test_exactly_three_do_not_call(s):
    assert sorted(r for r, v in s.retailers.items() if v["Do_Not_Call_Flag"] == "Yes") == ["R001", "R025", "R082"]


def test_ten_languages(s):
    assert len({r["Preferred_Language"] for r in s.retailers.values()}) == 10


def test_every_retailers_plan_respects_stock_and_moq(s):
    for rid in s.retailers:
        plan = logic.recommendations(s, rid)
        assert len(plan["replenish"]) <= 3
        for i in plan["replenish"]:
            moq = s.products[i["sku_id"]]["MOQ_Units"]
            assert 0 < i["stock"] and i["suggested_qty"] <= i["stock"] and i["suggested_qty"] >= min(moq, i["stock"])
        for i in plan["unavailable"]:
            assert s.stock_for(rid, i["sku_id"]) == 0
            assert all(s.stock_for(rid, a) > 0 for a in i["alternatives"])


def test_every_cross_sell_is_in_stock(s):
    for rid in s.retailers:
        x = logic.cross_sell(s, rid)
        if x:
            assert s.stock_for(rid, x["sku_id"]) > 0


def test_every_non_dnc_retailer_can_start_a_call_and_dnc_cannot(s, tmp_path):
    for rid, r in s.retailers.items():
        if r["Do_Not_Call_Flag"] == "Yes":
            with pytest.raises(PermissionError):
                CallSession(data.load(), Records(tmp_path), rid)
        else:
            c = CallSession(s, Records(tmp_path), rid)
            c.heard("haan")
            assert "context" in c.verify_identity(True)
