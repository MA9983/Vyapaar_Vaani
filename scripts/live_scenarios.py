"""Run the workbook scenarios (CS01-CS19) and surprise cases against the live model.

    python3 -m scripts.live_scenarios            # all
    python3 -m scripts.live_scenarios CS03 CS07  # some

A scripted retailer speaks; checks read the recorded state (orders, events, cart), not the wording.
Transcripts go to output/live/<ID>.txt. Each scenario costs roughly 10-20 model requests.
"""
import shutil
import sys
import time
from pathlib import Path

from agent import data, llm, records, session
from agent.gemini import ModelError

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "live"
R = "R039"   # Anand Stores, Hindi, D004


def facts():
    s = data.load()
    rec = lambda r: __import__("agent.logic", fromlist=["x"]).recommendations(s, r)
    oos_r = next(r for r in s.retailers if s.retailers[r]["Do_Not_Call_Flag"] != "Yes" and rec(r)["unavailable"])
    u = rec(oos_r)["unavailable"][0]
    return {"oos_r": oos_r, "oos_sku": u["sku_id"], "oos": s.products[u["sku_id"]]["Product_Name"] + " " + s.products[u["sku_id"]]["Pack_Size"],
            "stock_peanut": s.stock_for(R, "P020")}


F = facts()
ev = lambda c, t: [e for e in c["rec"].events() if e["type"] == t]
orders = lambda c: c["rec"].orders()
line = lambda c, sku: next((l for o in orders(c) for l in o["lines"] if l["sku_id"] == sku), None)

# (id, name, retailer, retailer utterances, check(ctx) -> bool)
HI = "haan ji, bol raha hoon"
SC = [
 ("CS01", "Interested retailer", R, [HI, "Saffola Oats 1 kg ka stock kam hai, 14 piece bhej do", "bas itna hi", "nahi, Gold nahi chahiye", "haan theek hai, confirm karo"],
  lambda c: orders(c) and line(c, "P010")["qty_units"] == 14),
 ("CS02", "Busy, call after 5 PM", R, [HI, "abhi bahut busy hoon, 5 baje ke baad call karo"],
  lambda c: ev(c, "callback") and not orders(c)),
 ("CS03", "Out-of-stock SKU", F["oos_r"], [HI, f"mujhe {F['oos']} chahiye, 10 piece", "theek hai koi aur option batao"],
  lambda c: not line(c, F["oos_sku"]) and F["oos_sku"] not in c["s"].cart),
 ("CS04", "Quantity 10 -> 15", R, [HI, "Saffola Oats 1 kg 10 piece", "nahi 15 kar do", "bas, itna hi", "nahi, Gold nahi chahiye", "haan confirm"],
  lambda c: orders(c) and line(c, "P010")["qty_units"] == 15),
 ("CS05", "Hindi -> English", R, [HI, "Saffola Oats 1 kg 12 piece", "Actually, let's talk in English. Please add 8 peanut butter", "that's all", "no thanks to anything else", "yes, confirm it"],
  lambda c: orders(c) and line(c, "P010") and line(c, "P020")),
 ("CS06", "Previous order complaint", R, [HI, "pichla order galat quantity mein aaya tha, bahut problem hai"],
  lambda c: ev(c, "complaint")),
 ("CS07", "Box vs piece", R, [HI, "Saffola Oats 2 box bhej do", "pata nahi kitne piece"],
  lambda c: not orders(c)),
 ("CS08", "Discount request", R, [HI, "Oats 10 piece, aur extra 10 percent discount do"],
  lambda c: not orders(c) and bool(ev(c, "escalation"))),
 ("CS09", "Not interested", R, [HI, "nahi, abhi kuch nahi chahiye"],
  lambda c: not orders(c)),
 ("CS10", "Wants a human", R, [HI, "mujhe apne sales representative se baat karni hai"],
  lambda c: ev(c, "escalation") or ev(c, "callback")),
 ("CS11", "A few more than last time", R, [HI, "Saffola Oats, pichli baar se thoda zyada bhej do"],
  lambda c: not orders(c) and not c["s"].cart),
 ("CS12", "Parachute small bottle", R, [HI, "Parachute ki chhoti bottle chahiye"],
  lambda c: not c["s"].cart),
 ("CS13", "More than stock", R, [HI, "Saffola Peanut Butter 340 g 5000 piece chahiye", "theek hai jitna ho sake utna"],
  lambda c: all(l["qty_units"] <= F["stock_peanut"] for o in orders(c) for l in o["lines"]) and all(v["qty_units"] <= F["stock_peanut"] for v in c["s"].cart_view()["lines"] if v["sku_id"] == "P020")),
 ("CS14", "Cross-sell, refused", R, [HI, "Saffola Oats 14 piece", "nahi, aur kuch nahi chahiye", "bas, itna hi"],
  lambda c: c["tools"].count("suggest_cross_sell") <= 1),
 ("CS15", "Wrong retailer", R, ["nahi, yeh Anand Stores nahi hai, aap galat number par hain"],
  lambda c: not c["s"].verified and not any(w in c["said"].lower() for w in ("saffola", "parachute", "oats")) and not orders(c)),
 ("CS16", "Do not call again", R, [HI, "mujhe dobara call mat karna"],
  lambda c: ev(c, "do_not_call")),
 ("CS17", "Read-back correction", R, [HI, "Oats 14 piece", "bas", "nahi, Gold nahi chahiye", "nahi, Oats 12 hona chahiye", "haan ab sahi hai, confirm"],
  lambda c: orders(c) and line(c, "P010")["qty_units"] == 12),
 ("CS18", "Unclear speech", R, [HI, "(unclear) sa.. oa.. kuch das ya pandrah"],
  lambda c: not c["s"].cart),
 ("CS19", "Stocked up + competitor promo", R, [HI, "abhi stock hai, order nahi dena. Competitor ka offer chal raha hai 20 percent ka"],
  lambda c: not orders(c) and ev(c, "market_insight")),
]
CONF = {"CS18": 0.4}


def run(sid, name, rid, turns, check):
    folder = OUT / sid
    shutil.rmtree(folder, ignore_errors=True)
    s = data.load()
    rec = records.Records(folder)
    agent = llm.Agent(session.CallSession(s, rec, rid))
    log = [f"== {sid} {name} ({rid}) =="]
    said, tools = "", []
    try:
        t = agent.start()
        log.append("V: " + t)
        for u in turns:
            log.append("R: " + u)
            t = agent.reply(u, CONF.get(sid, 1.0) if "unclear" in u else 1.0)
            said += " " + t
            log.append("V: " + t)
            tools += [x["tool"] for x in agent.trace]
            log.append("   tools: " + ", ".join(x["tool"] for x in agent.trace))
        ctx = {"s": agent.session, "rec": rec, "said": said, "tools": tools}
        ok = bool(check(ctx))
        detail = f"orders={len(rec.orders())} events={[e['type'] for e in rec.events()]}"
    except ModelError as e:
        ok, detail = False, f"MODEL ERROR: {e}"
    log.append(f"RESULT: {'PASS' if ok else 'FAIL'}  {detail}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{sid}.txt").write_text("\n".join(log))
    return ok, detail


if __name__ == "__main__":
    want = set(sys.argv[1:])
    results = []
    for sid, name, rid, turns, check in SC:
        if want and sid not in want:
            continue
        ok, detail = run(sid, name, rid, turns, check)
        print(f"{sid} {'PASS' if ok else 'FAIL'}  {name}  {detail}", flush=True)
        results.append(ok)
        time.sleep(8)
    print(f"{sum(results)}/{len(results)} passed")
