"""Deliverables B-E. Data figures are computed from the workbook; commercial inputs are labelled assumptions."""
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

from agent import data, logic

F = "/usr/share/fonts/truetype/dejavu/"
for name, file in (("R", "DejaVuSans"), ("B", "DejaVuSans-Bold"), ("I", "DejaVuSans-Oblique")):
    pdfmetrics.registerFont(TTFont(name, F + file + ".ttf"))
registerFontFamily("R", normal="R", bold="B", italic="I", boldItalic="B")
INK, MUTED, ACC, SOFT, LINE = (colors.HexColor(c) for c in ("#1F2937", "#6B7280", "#0F766E", "#E6F4F2", "#D1D5DB"))
def style(name, **kw):
    return ParagraphStyle(name, **{"fontName": "R", "fontSize": 9, "leading": 13, "textColor": INK, **kw})
H1 = style("h1", fontName="B", fontSize=15, leading=20, textColor=ACC, spaceBefore=10, spaceAfter=7)
H2 = style("h2", fontName="B", fontSize=11, leading=15, spaceBefore=8, spaceAfter=4)
P_ = style("p", spaceAfter=5)
BUL = style("b", leftIndent=12, bulletIndent=2, spaceAfter=2)
CELL = style("c", fontSize=7.8, leading=10.4)
HEAD = style("th", fontName="B", fontSize=7.8, leading=10.4, textColor=colors.white)
NOTE = style("n", backColor=SOFT, borderPadding=7, leftIndent=4, rightIndent=4, spaceBefore=5, spaceAfter=11)
W = A4[0] - 36 * mm
story = []
H = lambda t: story.extend([CondPageBreak(60 * mm), Paragraph(t, H1)])
h = lambda t: story.extend([CondPageBreak(30 * mm), Paragraph(t, H2)])
p = lambda t, s=P_: story.append(Paragraph(t, s))
def b(*items):
    story.extend(Paragraph(i, BUL, bulletText="•") for i in items)
def table(rows, widths):
    cells = [[Paragraph(str(c), HEAD if i == 0 else CELL) for c in r] for i, r in enumerate(rows)]
    t = Table(cells, colWidths=[w * W for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (-1, 0), ACC)]))
    story.extend([t, Spacer(1, 7)])

# ------------------------------------------------------------------ facts from the workbook
s = data.load()
n = len(s.retailers)
due = len(logic.call_list(s))
dnc = sum(r["Do_Not_Call_Flag"] == "Yes" for r in s.retailers.values())
aov = st.mean(r["Typical_Order_Value_INR"] for r in s.retailers.values())
oos_hit = sum(bool(logic.recommendations(s, r)["unavailable"]) for r in s.retailers)
cross = []
for rid in s.retailers:
    x = logic.cross_sell(s, rid)
    if x:
        hist = next((r for r in s.history[rid] if r["SKU_ID"] == x["sku_id"]), None)
        qty = logic.suggested_qty(hist, 1, x["stock"]) if hist else min(3, x["stock"])
        cross.append(qty * s.products[x["sku_id"]]["Distributor_Billing_Price_INR"])
cross_n, cross_v = len(cross), st.mean(cross)

# ------------------------------------------------------------------ title
p("Vyapaar Vaani", style("t", fontName="B", fontSize=22, leading=28, textColor=ACC))
p("Solution document: architecture and scale, business logic, business impact, road to production "
  "(Deliverables B to E)", style("st", fontSize=11, leading=16))
p("Marico AI telecalling build challenge. All data is synthetic. December 2026.", style("m", textColor=MUTED))
p("<b>In one line:</b> an AI sales representative that calls a retailer in their language, knows what they usually buy "
  "and what their distributor has in stock, and captures a confirmed, structured order. The language model runs the "
  "conversation; ordinary code enforces stock, price, units and confirmation.", NOTE)
p("<b>Prototype status.</b> Built: data layer, recommendation engine, call tools, conversation loop, browser voice "
  "console and order API. Business rules are covered by automated tests that use a scripted stand-in for the model. "
  "All 19 workbook scenarios pass against the live model (Gemini Flash-Lite free tier) in a scripted-retailer harness, run twice; checks read recorded state, not wording. Tested in text; microphone and speaker quality, latency and per-language speech accuracy are still to be measured.")

# ------------------------------------------------------------------ B
H("B. Product and technology architecture")
def diagram():
    d = Drawing(W, 150)
    def box(x, y, w, title, sub):
        d.add(Rect(x, y, w, 40, rx=5, ry=5, fillColor=SOFT, strokeColor=ACC))
        d.add(String(x + w / 2, y + 25, title, fontName="B", fontSize=7.8, textAnchor="middle", fillColor=INK))
        d.add(String(x + w / 2, y + 11, sub, fontName="R", fontSize=6.5, textAnchor="middle", fillColor=MUTED))
    def arrow(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=INK, strokeWidth=0.8))
        a = math.atan2(y2 - y1, x2 - x1)
        d.add(Polygon([x2, y2, x2 - 5 * math.cos(a - .4), y2 - 5 * math.sin(a - .4),
                       x2 - 5 * math.cos(a + .4), y2 - 5 * math.sin(a + .4)], fillColor=INK))
    w = (W - 45) / 4
    X = [i * (w + 15) for i in range(4)]
    for i, (t, u) in enumerate([("Retailer", "voice or typed"), ("Speech-to-text", "browser speech"),
                                ("Gemini (LLM)", "persona + tool calls"), ("Text-to-speech", "browser voices")]):
        box(X[i], 105, w, t, u)
        if i < 3:
            arrow(X[i] + w, 125, X[i + 1], 125)
    box(X[2], 52, w, "Call tools", "rules enforced here")
    box(X[1], 52, w, "Recommendation", "due, quantity, cross-sell")
    box(X[3], 52, w, "Order and events", "JSON, CSV, REST API")
    box(X[2], 0, w, "Data store", "workbook, in memory")
    arrow(X[2] + w / 2, 105, X[2] + w / 2, 92)
    arrow(X[2], 72, X[1] + w, 72)
    arrow(X[2] + w, 72, X[3], 72)
    arrow(X[2] + w / 2, 52, X[2] + w / 2, 40)
    return d
story.append(diagram())
p("Figure 1. One conversational turn in the prototype.", style("cap", fontSize=7.5, textColor=MUTED, spaceAfter=6))
table([["Component", "Prototype", "Production"],
       ["Voice interface", "One-page browser console with mic, typed fallback and interrupt button", "Telephony (SIP / cloud telephony such as Twilio or an Indian provider) with spoken barge-in"],
       ["Speech-to-text", "Chrome Web Speech API (audio is processed by Google)", "Streaming Indic STT (e.g. Sarvam; Whisper as an alternative), chosen per language on measured accuracy"],
       ["Text-to-speech", "Browser voices; availability varies by language and computer", "Indic neural voices, one persona per language, audio streamed"],
       ["Language model", "Google Gemini Flash-Lite, free tier, with tool use; provider is swappable (Claude also supported)", "A small fast paid model chosen by running the scenario suite across candidates; larger model for hard cases; prompt caching"],
       ["Conversation logic", "Prompt for style and flow; 16 server-side tools for every action", "Same tool contract, versioned and regression-tested"],
       ["Recommendation engine", "Transparent rules on history, stock and preferences", "Rules plus a model learned from accept / reject outcomes"],
       ["Data integration", "Excel workbook; orders and events as files; REST read API", "Distributor management system APIs with live stock and reservation; Postgres; event stream"]],
      [0.2, 0.36, 0.44])
h("Why the rules live in code")
table([["Guarantee", "Enforced by"],
       ["No order above the retailer's own distributor stock", "Quantity check when a line is set and again at confirmation"],
       ["No unconfirmed order", "Confirmation is refused unless the current cart was read back and the retailer replied afterwards"],
       ["No guessed box or case conversion", "Only the selling unit is accepted (litres only for 1-litre packs)"],
       ["No history disclosed to the wrong person", "Context and order tools are locked until identity is confirmed"],
       ["No call to a do-not-call retailer", "The call session cannot be created"],
       ["No action on unclear audio", "Low-confidence turns block order changes and confirmation"]],
      [0.45, 0.55])
p("The model still has to judge two things: whether the person is the right retailer, and whether the reply to the "
  "read-back was a yes. The retailer's words are stored with each order for audit.")
h("Roadmap to 5 lakh outlets called in a day")
p(f"Preferred calling windows in the data span four two-hour slots, with 40% of retailers in 17:00 to 19:00. Assuming "
  f"500,000 completed calls of 2.5 minutes and a 60% connect rate:")
table([["Measure", "Estimate"],
       ["Talk time", "12.5 lakh minutes a day"], ["Dial attempts", "about 8.3 lakh a day"],
       ["Average concurrent calls over 8 hours", "about 2,600"],
       ["Evening peak (40% of calls in 2 hours, including ringing)", "about 5,600; provision for 7,000"],
       ["Model traffic", "about 3,000 crore input tokens a day before caching; needs negotiated capacity"]], [0.55, 0.45])
table([["Stage", "Scale", "Add", "Exit gate"],
       ["1. Pilot", "1 distributor, ~500 calls a day", "Telephony, live stock, human review of every call", "Order accuracy 99%+, complaint rate below human baseline"],
       ["2. State", "~10,000 a day", "Dialler queue, autoscaled stateless voice workers, Postgres, monitoring", "Cost per order and conversion on target"],
       ["3. Region", "~1 lakh a day", "Multiple speech and telephony providers, per-language quality dashboards", "Stable latency at peak; failover tested"],
       ["4. National", "5 lakh a day", "Reserved model capacity, multi-zone deployment, number pools, staggered scheduling", "Peak load test at 7,000 concurrent calls"]],
      [0.13, 0.19, 0.38, 0.30])
b("The prototype serialises turns and holds calls in one process. Production needs stateless workers with call state in a shared store.",
  "Spread the evening peak by offering other slots to retailers who accept them; this is the cheapest capacity saving.")

# ------------------------------------------------------------------ C
H("C. Business logic")
h("When to call")
b("Never call do-not-call retailers.",
  "<b>Due ratio</b> = days since the latest order ÷ the retailer's purchase frequency. A retailer is due at 0.8 or more.",
  "<b>Priority</b> = due ratio (capped at 3) × typical order value × 1.2 if a cross-sell exists × share of usual SKUs in stock.",
  "The preferred window and any requested callback set the time. The prototype shows and records these; automatic dialling is production work.")
p(f"On the data snapshot (20 November 2026), <b>{due} of {n}</b> retailers are due and {dnc} are do-not-call. "
  "Production should also skip retailers with open complaints and those already called that day; the prototype does not yet.")
h("What to recommend")
b("The retailer's own SKUs, ranked by due-ness × monthly quantity × price; lead with the top three.",
  "Only SKUs in stock at their distributor. For an unavailable favourite, offer an in-stock substitute of the same category, preferring the same brand.")
p(f"This matters: <b>{oos_hit} of {n}</b> retailers have at least one usual SKU out of stock at their distributor.")
h("How much to recommend")
p("The median of last order, previous order and average monthly quantity, limited by stock. The retailer's own number "
  "always wins. Quantities above three times the usual are double-checked. Purchase frequency in the data often "
  "disagrees with observed order gaps, so it drives timing, not quantity.")
rid = "R039"
h(f"Worked example: {s.retailers[rid]['Retailer_Name']} ({rid})")
recs = logic.recommendations(s, rid)
table([["Recommendation", "Last", "Suggest", "Stock", "Reason"]] +
      [[i["product"], i["last_qty"], i["suggested_qty"], i["stock"], i["reason"]] for i in recs["replenish"]],
      [0.32, 0.08, 0.1, 0.08, 0.42])
x = logic.cross_sell(s, rid)
if x:
    p(f"Cross-sell: <b>{x['product']}</b> ({x['reason']}).")
rid2 = next(r for r in s.retailers if s.retailers[r]["Do_Not_Call_Flag"] != "Yes" and logic.recommendations(s, r)["unavailable"])
u = logic.recommendations(s, rid2)["unavailable"][0]
h(f"Worked example: out-of-stock favourite ({s.retailers[rid2]['Retailer_Name']}, {rid2})")
p(f"Usual SKU <b>{u['product']}</b> has no stock at the retailer's distributor, so it is never offered as orderable. "
  f"The agent offers in-stock substitutes instead: <b>{', '.join(s.products[k]['Product_Name'] + ' ' + s.products[k]['Pack_Size'] for k in u['alternatives']) or 'none; callback offered'}</b>.")
hh = next(r for r in s.history[rid] if r["SKU_ID"] == recs["replenish"][0]["sku_id"])
h("Worked example: quantities")
p(f"For {recs['replenish'][0]['product']}: last {hh['Last_Order_Quantity_Units']}, previous {hh['Previous_Order_Quantity_Units']}, "
  f"monthly average {hh['Average_Monthly_Quantity_Units']}, so the suggestion is the median, "
  f"<b>{recs['replenish'][0]['suggested_qty']}</b>, limited by stock ({recs['replenish'][0]['stock']}). "
  "If the retailer says '10 boxes', no conversion exists in the data, so the agent asks for the quantity in the selling unit. "
  "If they ask for more than the stock, the agent states what is available and offers that or a callback for the balance.")
h("When to cross-sell")
b("After the retailer's own items, once per call, only if in stock and not already ordered.",
  "From the retailer's recorded opportunity (Saffola Gold, Parachute larger pack, Livon / Set Wet, Saffola Oats).",
  "Not after a complaint, and not to a busy or unwilling retailer.")
h("When to escalate to a human")
table([["Trigger", "Action"],
       ["Asks for a person", "Escalation recorded without argument"],
       ["Complaint about a previous order", "Complaint and escalation recorded; selling pauses"],
       ["Discount, scheme, credit or payment", "No promise made; passed to sales"],
       ["Speech stays unclear", "Escalate rather than guess"],
       ["Out of scope, or the assistant cannot complete a turn", "Representative callback"]], [0.5, 0.5])

# ------------------------------------------------------------------ D
H("D. Business impact assessment")
p("These are <b>projections to test in a pilot, not results</b>. Figures from the workbook are marked (data); "
  "everything else is an assumption to replace with Marico's actuals.")
h("Where the value comes from")
table([["Measure", "Today (typical telecalling)", "With Vyapaar Vaani", "Pilot KPI"],
       ["Retailer engagement", "Limited slots; one language per caller", "Calls in preferred window and language; callbacks never lost", "Connect and completion rate; opt-outs"],
       ["Calling productivity", "Assumed ~50 conversations per person a day", "Bounded by telephony capacity; people handle escalations", "Calls per day; escalation rate"],
       ["Order conversion", "Varies by caller", "Consistent process, due-based timing, stock-valid offers", "Orders per connected call, against a control group"],
       ["Average order value", f"Mean typical order ₹{aov:,.0f} (data)", "One relevant cross-sell per call", "Order value, cross-sell acceptance"],
       ["Assortment penetration", "Missed opportunities", "Recorded opportunity raised every eligible call", "SKUs per retailer per month"],
       ["Cost per order", "Salary-driven", "Usage-driven (table below)", "All-in cost per confirmed order"]],
      [0.18, 0.26, 0.31, 0.25])
h("Average order value: cross-sell scenarios")
p(f"{cross_n} of {n} retailers have an in-stock cross-sell today (data), worth ₹{cross_v:,.0f} on average if accepted "
  "(new SKUs assumed at 3 units). Acceptance rates are assumptions.")
table([["Acceptance", "Added value per order", "Uplift on average order"]] +
      [[f"{a:.0%}", f"₹{cross_n / n * a * cross_v:,.0f}", f"{cross_n / n * a * cross_v / aov:.1%}"] for a in (0.15, 0.25, 0.35)],
      [0.3, 0.35, 0.35])
h("Cost per call")
p("Assumptions: 2.5-minute call; ₹88 per US dollar; telephony ₹0.60 a minute; speech-to-text ₹0.49 a minute and about "
  "1,000 characters of speech at ₹3 (Sarvam published rates as found in December 2026, to be re-checked); hosting "
  "₹0.50; about 60,000 input and 3,000 output tokens per call. The prototype runs on a free tier that is not suitable for production, so paid model cost is illustrated with Claude list prices per million tokens: Sonnet 5.5 $2 in, "
  "$10 out; Haiku 5.5 $0.10 in, $0.50 out. Token counts are estimates, not measurements.")
other = 2.5 * 0.49 + 3.0 + 2.5 * 0.60 + 0.50
usd = lambda i, o: (60000 * i + 3000 * o) / 1e6 * 88
options = [("Sonnet 5.5, no caching", usd(2, 10)),
           ("Sonnet 5.5, ~85% of input cached", (51000 * 0.10 + 9000 * 2.5 + 3000 * 10) / 1e6 * 88),
           ("Haiku 5.5, no caching", usd(0.10, 0.50))]
human = 22000 / (25 * 50)
table([["Option", "Model", "Everything else", "Per call", "Per order at 35% conversion"]] +
      [[k, f"₹{v:.1f}", f"₹{other:.1f}", f"₹{v + other:.1f}", f"₹{(v + other) / 0.35:.0f}"] for k, v in options] +
      [["Human telecaller (₹22,000 a month, 50 calls a day, 25 days)", "-", "-", f"₹{human:.1f} + phone ₹1.5",
        f"₹{(human + 1.5) / 0.35:.0f}"]], [0.38, 0.1, 0.15, 0.17, 0.2])
p("<b>The commercial point:</b> on these assumptions a large model without caching can cost as much as, or more than, "
  "a human call. The case rests on a small fast model (or heavy caching) and on cheaper speech and telephony rates at "
  "volume. This is why the model is a setting and why the pilot must measure cost per confirmed order.", NOTE)
h("Sensitivity: cost per confirmed order")
p("Per-call cost uses the Haiku 5.5 option above; the other drivers are varied one at a time. Cost per order = call cost ÷ conversion.")
call = lambda m: options[2][1] + m * 0.49 + 3.0 + m * 0.60 + 0.5
table([["Case", "Call length", "Conversion", "Cost per call", "Cost per order"]] +
      [[nm, f"{mins} min", f"{cv:.0%}", f"₹{call(mins):.1f}", f"₹{call(mins) / cv:.0f}"]
       for nm, mins, cv in (("Base", 2.5, 0.35), ("Shorter calls", 1.8, 0.35), ("Longer calls", 3.5, 0.35),
                            ("Low conversion", 2.5, 0.20), ("High conversion", 2.5, 0.50))],
      [0.28, 0.16, 0.16, 0.18, 0.22])
p("The 35% conversion rate is a placeholder applied equally to both; it is not a claim that either achieves it. "
  f"At 5 lakh calls a day, a human team at 50 calls a person would need about 10,000 telecallers.")

# ------------------------------------------------------------------ E
H("E. Future roadmap: prototype to production")
table([["Workstream", "What is required"],
       ["Integration", "Distributor management system for live stock, price lists, schemes, credit limits and order submission; stock reservation; case-pack master so boxes can be converted"],
       ["Telephony and voice", "Outbound dialling, answering-machine and busy handling, spoken barge-in, latency under about 1.5 seconds, noisy-shop testing"],
       ["Language quality", "Per-language test sets with real accents and code-mixing; native-speaker review; priority to languages with weak speech support"],
       ["Evaluation", "Run all 19 call scenarios and the surprise cases against the live model on every change; sample real calls for review"],
       ["Compliance and trust", "Recorded consent, TRAI calling and DND rules, AI disclosure, call-recording notice, data protection (DPDP Act), retention limits; legal review before any real call"],
       ["Security", "Authentication and roles on the console and API (the prototype has none and listens only on the local machine), encryption, audit logs"],
       ["Reliability", "Provider fallbacks, human handover during the call, monitoring and alerts, safe stop switch"],
       ["Intelligence", "Learn from outcomes: best call time, quantity suggestions, cross-sell ranking; schemes and seasonality"],
       ["Change management", "Position with sales teams as capacity for routine reorders; people keep complaints, relationships and growth accounts"]],
      [0.22, 0.78])
table([["Horizon", "Milestone"], ["0 to 1 month", "Live-model scenario suite, speech provider bake-off, DMS integration design"],
       ["1 to 3 months", "Consented pilot with one distributor and a human-called control group"],
       ["3 to 6 months", "State rollout in two or three languages if pilot gates are met"],
       ["6 to 12 months", "Regional then national scale, all languages that pass quality gates"]], [0.22, 0.78])

H("Plan alignment: built versus planned")
p("The longer plan documents describe the target stack. This table states what exists in the prototype today, so "
  "the submission does not overclaim.")
table([["Area", "Planned", "In the prototype", "Status"],
       ["Voice", "Streaming voice pipeline (e.g. Pipecat) with spoken barge-in", "Chrome speech recognition and synthesis; interrupt button", "Simplified; roadmap"],
       ["Speech-to-text", "Whisper or Indic provider", "Browser speech; Whisper not integrated", "Roadmap"],
       ["Text-to-speech", "Cloud neural voices", "Browser voices (no billing needed). Cloud TTS usually needs a billing account", "Roadmap"],
       ["LLM", "Free-tier Gemini, provider swappable", "Gemini Flash-Lite and Claude adapters; not yet run live", "Built; 19/19 scenarios pass live"],
       ["Data store", "SQLite", "Workbook in memory; orders and events as JSON / CSV files", "Simplified"],
       ["Tools", "add / update / remove item, recommend, product info", "16 tools, e.g. set_item covers add and update; recommendations are served in context", "Built, names differ"],
       ["Confirmation", "Cart version + idempotency key", "Read-back of the current cart plus a later retailer turn; one order per call", "No idempotency key"],
       ["Stock safety", "Atomic reservation", "Checked at set and at confirm; sold stock applied from records; single process", "Not atomic across sessions"],
       ["Scenario tests", "19 + 6 against the live model", "19 workbook scenarios run live via scripts/live_scenarios.py; the 6 surprise cases map onto CS02-07 and CS09", "Done in text; voice pending"]],
      [0.14, 0.27, 0.4, 0.19])

def footer(c, doc):
    c.setFont("R", 7.5)
    c.setFillColor(MUTED)
    c.drawString(18 * mm, 10 * mm, "Vyapaar Vaani · Solution document")
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")

out = Path(__file__).with_name("Vyapaar_Vaani_Solution.pdf")
SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                  bottomMargin=18 * mm, title="Vyapaar Vaani - Solution document").build(
    story, onFirstPage=footer, onLaterPages=footer)
print("wrote", out.name)
