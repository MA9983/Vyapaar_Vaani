import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
                                Table, TableStyle, PageBreak, CondPageBreak, KeepTogether, Preformatted)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon

OUT = sys.argv[1]
F = "/usr/share/fonts/truetype/noto/"
D="/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("NS", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("NSB", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("NSI", D + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("Mono", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("NS", normal="NS", bold="NSB", italic="NSI", boldItalic="NSB")

INK = colors.HexColor("#1F2937")
MUTED = colors.HexColor("#6B7280")
ACCENT = colors.HexColor("#0F766E")
ACCENT_L = colors.HexColor("#E6F4F2")
LINE = colors.HexColor("#D1D5DB")
WARN_L = colors.HexColor("#FEF3C7")

ss = {}
ss["h1"] = ParagraphStyle("h1", fontName="NSB", fontSize=17, leading=22, textColor=ACCENT, spaceBefore=4, spaceAfter=8)
ss["h2"] = ParagraphStyle("h2", fontName="NSB", fontSize=12.5, leading=16, textColor=INK, spaceBefore=10, spaceAfter=5)
ss["h3"] = ParagraphStyle("h3", fontName="NSB", fontSize=10.5, leading=14, textColor=INK, spaceBefore=6, spaceAfter=3)
ss["p"] = ParagraphStyle("p", fontName="NS", fontSize=9, leading=13.2, textColor=INK, spaceAfter=5)
ss["small"] = ParagraphStyle("small", fontName="NS", fontSize=7.8, leading=10.6, textColor=INK)
ss["smallb"] = ParagraphStyle("smallb", parent=ss["small"], fontName="NSB")
ss["th"] = ParagraphStyle("th", fontName="NSB", fontSize=7.8, leading=10.4, textColor=colors.white)
ss["muted"] = ParagraphStyle("muted", fontName="NS", fontSize=8.5, leading=12, textColor=MUTED)
ss["bul"] = ParagraphStyle("bul", parent=ss["p"], leftIndent=12, bulletIndent=2, spaceAfter=2.5)
ss["code"] = ParagraphStyle("code", fontName="Mono", fontSize=7.6, leading=10, textColor=INK,
                            backColor=colors.HexColor("#F3F4F6"), borderPadding=6, leftIndent=4, rightIndent=4)
ss["callout"] = ParagraphStyle("callout", parent=ss["p"], backColor=ACCENT_L, borderPadding=7,
                               leftIndent=4, rightIndent=4, spaceBefore=4, spaceAfter=10)
ss["warn"] = ParagraphStyle("warn", parent=ss["callout"], backColor=WARN_L)

story = []
P = lambda t, s="p": story.append(Paragraph(t, ss[s]))
def B(items):
    for t in items:
        story.append(Paragraph(t, ss["bul"], bulletText="•"))
def T(rows, widths, head=True, zebra=True):
    data = []
    for i, r in enumerate(rows):
        st = ss["th"] if (head and i == 0) else ss["small"]
        data.append([c if not isinstance(c, str) else Paragraph(c, st) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    cmds = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if head:
        cmds.append(("BACKGROUND", (0, 0), (-1, 0), ACCENT))
    if zebra:
        for i in range(1 if head else 0, len(rows)):
            if i % 2 == 0:
                cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F9FAFB")))
    t.setStyle(TableStyle(cmds))
    story.append(t)
    story.append(Spacer(1, 7))

W = A4[0] - 36 * mm  # content width

# ------------------------------------------------------------------ cover
story.append(Spacer(1, 55 * mm))
story.append(Paragraph("Vyapaar Vaani",
                       ParagraphStyle("t", fontName="NSB", fontSize=24, leading=30, textColor=ACCENT)))
story.append(Spacer(1, 4))
story.append(Paragraph("AI-powered General Trade telecalling agent: problem statement, architecture and plan",
                       ParagraphStyle("st", fontName="NS", fontSize=13, leading=18, textColor=INK)))
story.append(Spacer(1, 10))
story.append(Paragraph("Marico Candidate Build Challenge  ·  Planning document  ·  8 December 2026", ss["muted"]))
story.append(Spacer(1, 30 * mm))
T([["What this document covers", ""],
   ["1. Problem statement", "Business context, the challenge and what success looks like"],
   ["2. Requirements traceability", "Every capability, deliverable and test scenario from the brief, mapped to how it is met"],
   ["3. Data understanding", "The synthetic workbook, its quirks and the assumptions taken"],
   ["4. Architecture", "Layers, tech stack, agent tools, order state machine and guardrails"],
   ["5. Business logic", "When to call, what and how much to recommend, when to cross-sell and escalate"],
   ["6. Scenario coverage", "All 19 workbook scenarios and 6 surprise scenarios"],
   ["7. Phase-wise plan", "Eight phases from data layer to demo, with exit criteria"],
   ["8. Scale, risks and decisions", "Path to 5 lakh calls a day, risks, decisions needed"]],
  [55 * mm, W - 55 * mm])
story.append(PageBreak())

# ------------------------------------------------------------------ 1 problem
P("1. Problem statement", "h1")
P("1.1 Business context", "h2")
P("Marico's General Trade channel depends on salespeople and telecallers who phone retailers (kirana stores, "
  "provision stores, general stores, mini-marts) to understand stock needs, discuss products and take replenishment "
  "orders. The current process has structural limits:")
B(["A human telecaller can reach only a limited number of retailers a day.",
   "Retailers are often unavailable when called.",
   "Conversations are transactional, with little room for personalised recommendations.",
   "Regional languages make a standard calling script hard to use.",
   "Cross-sell and assortment-expansion opportunities are missed.",
   "Productivity and order conversion vary across teams and markets."])
P("1.2 The challenge", "h2")
P("Build a <b>working prototype of an AI voice agent</b> that independently calls a General Trade retailer, understands "
  "their requirements, recommends relevant Marico products and captures a confirmed order through a natural voice "
  "conversation. It must feel like a capable sales representative who knows the shop, not an IVR menu. The agent must "
  "produce a structured order that a distributor order-management system can consume.")
P("The brief stresses that the bigger goal is a <b>scalable, intelligent and personalised sales channel</b>, not just "
  "automated dialling. The north-star scale is <b>5 lakh outlets called in a day</b>.", "callout")
P("1.3 What success looks like", "h2")
T([["Dimension", "Success means"],
   ["Functional", "An end-to-end call works live: greet, identify, personalise, recommend, capture, read back, confirm, and output a structured order."],
   ["Reliability", "The agent never exceeds distributor stock, never invents a discount, never guesses a unit or quantity, and never creates an unconfirmed order."],
   ["Conversation", "Natural, short turns in the retailer's language; handles interruptions and mid-call language switches."],
   ["Business", "Recommendations and quantities are grounded in purchase history, preferences and stock; cross-sell is relevant and not pushy."],
   ["Explainability", "Every decision (call priority, recommendation, escalation) is traceable to a rule and a data field."],
   ["Scale", "A credible architecture and cost model for 5 lakh calls a day."]],
  [32 * mm, W - 32 * mm])
P("1.4 How the solution will be evaluated", "h2")
T([["Evaluation parameter", "Weight", "Where this plan addresses it"],
   ["Working prototype and functional completeness", "25%", "Phases 2, 4, 5 (agent, voice, integration)"],
   ["Conversation quality and naturalness", "20%", "Phase 4 (voice, latency, barge-in), prompt design in Phase 2"],
   ["Business logic and personalisation", "20%", "Phase 1 (recommendation engine), Section 5"],
   ["Technical architecture and integration", "15%", "Section 4, Phase 5 (order API), Deliverable B"],
   ["Exception handling and reliability", "10%", "Phase 3 (scenario harness), guardrails in Section 4.6"],
   ["Commercial thinking and scalability", "10%", "Phase 6 (impact model, 5 lakh roadmap)"]],
  [72 * mm, 16 * mm, W - 88 * mm])
P("The brief warns that a visually impressive interface will not compensate for a non-functional agent. The plan "
  "therefore builds and tests the agent's logic before any interface polish.", "warn")
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 2 traceability
P("2. Requirements traceability", "h1")
P("Every requirement in the brief is listed below with the mechanism that satisfies it and the phase that builds it. "
  "This table doubles as the final acceptance checklist.")
P("2.1 Agent capabilities (Part B mission and Section 4 functional requirements)", "h2")
T([["#", "Requirement", "How it is met", "Phase"],
   ["1", "Initiate an outbound conversation", "Call scheduler picks due retailers; \"Start call\" in the call console (or a consented test number) begins the call with a personalised greeting.", "1, 4"],
   ["2", "Identify retailer and establish context", "Retailer is known from the dialled record; agent confirms identity (\"Sharma Traders, Jaipur?\") before revealing any history. Wrong person: no data disclosed.", "2"],
   ["3", "Preferred language", "Opens in Preferred_Language; language detection on every turn; switches mid-call while keeping order state.", "2, 4"],
   ["4", "Understand stock and replenishment needs", "Asks about shelf stock; maps answers to due-for-replenishment SKUs from history.", "1, 2"],
   ["5", "Recommend from purchase history", "Recommendation engine ranks SKUs by replenishment due-ness and value; agent cites last order quantities.", "1"],
   ["6", "Product, pricing, pack-size questions", "get_product_info tool over Product_Master; quotes billing price, MRP as reference.", "2"],
   ["7", "Colloquial quantities", "LLM parses (\"ek darjan\", \"10 litre\", \"same as last time\"); a deterministic unit validator converts or asks to clarify.", "2"],
   ["8", "Cross-sell and upsell", "One contextual suggestion per call from Cross_Sell_Opportunity and preferred brands, only if in stock.", "1, 2"],
   ["9", "Capture and summarise order", "Server-side order cart, updated by tools only; summary generated from the cart, not from LLM memory.", "2"],
   ["10", "Explicit confirmation", "Order can move to CONFIRMED only after full read-back and an explicit \"yes\" on the latest version.", "2"],
   ["11", "Structured order record", "JSON order (and CSV export) with retailer, distributor, SKU lines, quantities, value, status, timestamp; POST /orders API.", "5"],
   ["12", "Escalate when it cannot handle", "escalate_to_human tool with reason codes; callback task created; logged in the ops dashboard.", "2, 3"]],
  [9 * mm, 40 * mm, W - 63 * mm, 14 * mm])
P("2.2 Deliverables (Section 5)", "h2")
T([["Deliverable", "Content", "Phase"],
   ["A. Working prototype", "Voice agent with an interactive one-page console: call controls, live transcript, live order cart, recommendations, structured order output and ops tab", "1–5, 7"],
   ["B. Product and technology architecture", "Voice interface, STT, TTS, LLM, conversation logic, recommendation engine, data integration; roadmap to 5 lakh outlets a day", "6"],
   ["C. Business logic", "When to call, what to recommend, how much, when to cross-sell, when to escalate (Section 5 of this document, expanded)", "1, 6"],
   ["D. Business impact assessment", "Retailer engagement, calling productivity, order conversion, average order value, assortment penetration, cost per order: baseline vs AI, with a simulated-portfolio model", "6"],
   ["E. Future roadmap", "Prototype to production: integrations, compliance, MLOps, pilots, rollout", "6"]],
  [45 * mm, W - 60 * mm, 15 * mm])
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 3 data
P("3. Data understanding", "h1")
P("The synthetic workbook has seven sheets that link through Retailer_ID, SKU_ID and Distributor_ID.")
T([["Sheet", "Rows", "Key fields", "Used for"],
   ["Retailer_Master", "100", "Name, city, state, language, outlet type, segment, Distributor_ID", "Identification, greeting, language, distributor mapping"],
   ["Product_Master", "20", "Brand, name, pack size, MRP, Distributor_Billing_Price, selling unit, MOQ", "Catalogue, SKU matching, pricing"],
   ["Purchase_History", "1,000", "Last/previous order qty, average monthly qty, days since last order", "Personalisation, recommendation, suggested quantity"],
   ["Distributor_Inventory", "200", "Available_Stock_Units, Stock_Status (10 distributors × 20 SKUs)", "Stock validation and caps"],
   ["Retailer_Preferences", "100", "Calling window, preferred brands, purchase frequency, typical order value, cross-sell opportunity, do-not-call", "Call scheduling, cross-sell, compliance"],
   ["Call_Scenarios", "19", "Scenario, setup, expected behaviour, pass criteria", "Automated test suite"]],
  [34 * mm, 12 * mm, 62 * mm, W - 108 * mm])
P("3.1 Data observations and quirks", "h2")
P("The brief explicitly tests the ability to work with imperfect, interconnected data. Findings from profiling the workbook:")
T([["Observation", "Treatment"],
   ["README says 100 inventory rows and 20 scenarios; the sheets contain 200 rows and 19 scenarios.", "Trust the sheets; report the discrepancy. Add surprise scenarios from Part E to the test suite."],
   ["All Days_Since_Last_Order values resolve to the same date (Order_Date + days = 20 Nov 2026), which also matches inventory Last_Updated.", "Use 20 Nov 2026 as the simulation \"as-of\" date for every calculation."],
   ["\"Rural / Semi-urban\" appears as a Retailer_Segment next to Low / Medium / High, including for metro stores.", "Treat it as a separate segment; do not infer a size tier from it."],
   ["No box-to-piece or case-pack conversion exists anywhere.", "Agent never converts boxes; it asks for pieces (scenario CS07)."],
   ["Saffola Gold is stocked as 1 L and 5 L packs; README says \"10 litres = 10 units\" of 1 L packs.", "Default \"10 litre\" to 10 × 1 L, but confirm the pack aloud when the retailer also buys 5 L."],
   ["16 distributor-SKU pairs are out of stock; 43 are low stock (1–15 units).", "Never offer out-of-stock SKUs; cap quantities at available stock."],
   ["3 retailers carry Do_Not_Call = Yes (for example R001, the retailer in the sample dialogue).", "Scheduler excludes them; the demo uses a consenting test retailer instead, and shows the DNC block as a feature."],
   ["Ten languages, including Odia and Assamese, where speech-model support is thinner.", "Verify STT/TTS coverage in Phase 0; fall back to Hindi or English with a disclosed limitation."],
   ["Stock is a static snapshot; there is no reservation between concurrent calls.", "Prototype decrements a local copy on confirmation; production uses a live distributor stock API (roadmap)."]],
  [W * 0.52, W * 0.48])
P("3.2 Assumptions", "h2")
B(["Quantities are in sellable units (Selling_Unit); MOQ is 1 for every SKU.",
   "Order value = Σ quantity × Distributor_Billing_Price_INR. MRP is shown only for reference.",
   "No discounts, schemes or credit terms are available to the agent; any such request is captured and escalated.",
   "Contacts are synthetic (TEST-xxxx). No real outbound calling; the demo uses a browser call or a consented test number.",
   "Purchase_History holds one row per retailer-SKU (10 SKUs per retailer), giving the retailer's current assortment."])
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 4 architecture
P("4. Solution architecture", "h1")
P("<b>Core design principle:</b> the LLM owns the <i>conversation</i>; deterministic code owns the <i>facts and rules</i>. "
  "Stock, price, SKU resolution, unit validation and the order cart live in tools the model must call and cannot "
  "override. This is what makes the agent reliable under live, unseen scenarios.", "callout")

def arch_diagram():
    d = Drawing(W, 300)
    def box(x, y, w, h, title, sub="", fill=ACCENT_L, stroke=ACCENT):
        d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=0.9))
        d.add(String(x + w / 2, y + h - 13, title, fontName="NSB", fontSize=8.2, textAnchor="middle", fillColor=INK))
        for i, s in enumerate(sub.split("\n") if sub else []):
            d.add(String(x + w / 2, y + h - 25 - i * 10, s, fontName="NS", fontSize=7, textAnchor="middle", fillColor=MUTED))
    def arrow(x1, y1, x2, y2, label=""):
        d.add(Line(x1, y1, x2, y2, strokeColor=INK, strokeWidth=0.8))
        import math
        a = math.atan2(y2 - y1, x2 - x1); L = 5
        d.add(Polygon([x2, y2, x2 - L * math.cos(a - 0.4), y2 - L * math.sin(a - 0.4),
                       x2 - L * math.cos(a + 0.4), y2 - L * math.sin(a + 0.4)], fillColor=INK, strokeColor=INK))
        if label:
            d.add(String((x1 + x2) / 2 + 3, (y1 + y2) / 2 + 2, label, fontName="NS", fontSize=6.5, fillColor=MUTED))
    # layer bands
    bands = [(250, "1  Channel"), (178, "2  Voice"), (96, "3  Agent"), (8, "4  Data")]
    for y, name in bands:
        d.add(String(0, y + 30, name, fontName="NSB", fontSize=7.5, fillColor=ACCENT))
    X0 = 70; cw = W - X0
    # channel
    box(X0, 250, 120, 42, "Retailer", "browser mic / test phone")
    box(X0 + 140, 250, 140, 42, "Transport", "WebRTC / WebSocket;\ntelephony later")
    box(X0 + 300, 250, cw - 300, 42, "Call scheduler", "priority, window, DNC")
    arrow(X0 + 120, 271, X0 + 140, 271)
    # voice
    box(X0, 178, 105, 50, "VAD + barge-in", "detect speech,\ninterrupt TTS")
    box(X0 + 120, 178, 110, 50, "Speech-to-text", "Indic STT,\nlanguage ID, confidence")
    box(X0 + 245, 178, cw - 245, 50, "Text-to-speech", "voice per language,\nstreamed playback")
    arrow(X0 + 210, 250, X0 + 175, 228)
    arrow(X0 + 300, 228, X0 + 250, 250)
    arrow(X0 + 105, 203, X0 + 120, 203)
    # brain
    box(X0, 96, 150, 60, "LLM conversation agent", "persona + language rules,\ntool calling, short turns")
    box(X0 + 165, 96, 130, 60, "Tool layer (deterministic)", "SKU resolver, unit validator,\nstock check, pricing")
    box(X0 + 310, 96, cw - 310, 60, "Order state machine", "cart, read-back,\nconfirmation gate")
    arrow(X0 + 175, 178, X0 + 75, 156, "text + lang")
    arrow(X0 + 120, 156, X0 + 300, 178, "reply")
    arrow(X0 + 150, 126, X0 + 165, 126)
    arrow(X0 + 295, 126, X0 + 310, 126)
    # data
    box(X0, 8, 120, 66, "Recommendation engine", "due SKUs, suggested qty,\ncross-sell pick")
    box(X0 + 135, 8, 110, 66, "Data store", "SQLite loaded from\nthe Excel workbook")
    box(X0 + 260, 8, cw - 260, 66, "Order & events API", "orders JSON / CSV,\ncallbacks, complaints,\nDNC, insights, dashboard")
    arrow(X0 + 60, 74, X0 + 60, 96)
    arrow(X0 + 230, 96, X0 + 190, 74)
    arrow(X0 + 360, 96, X0 + 360, 74)
    arrow(X0 + 120, 41, X0 + 135, 41)
    return d
story.append(arch_diagram())
story.append(Paragraph("Figure 1. Four-layer architecture. Arrows show the main flow of a conversational turn.", ss["muted"]))
story.append(Spacer(1, 6))

P("4.1 Layers", "h2")
T([["Layer", "Responsibility"],
   ["1. Channel", "Starts outbound calls in the retailer's preferred window, skips do-not-call retailers, carries audio. Prototype: browser call console. Production: SIP telephony via an Indian CPaaS provider."],
   ["2. Voice pipeline", "Streams audio in, detects end of speech, transcribes with language ID and confidence, speaks replies with low latency, and stops talking when the retailer interrupts (barge-in)."],
   ["3. Agent brain", "LLM holds the conversation and decides which tool to call; tools enforce business rules; the order state machine is the single source of truth for the order."],
   ["4. Data & integration", "Workbook data in SQLite, recommendation engine, order and event APIs, ops dashboard; the seam where a real DMS/ERP plugs in later."]],
  [32 * mm, W - 32 * mm])
story.append(CondPageBreak(70 * mm))

P("4.2 Technology stack (recommended)", "h2")
T([["Component", "Recommended choice", "Why / alternative"],
   ["Language", "Python 3.11", "Strong AI/voice ecosystem; brief allows any stack."],
   ["Voice orchestration", "Pipecat (open-source) pipeline", "Handles VAD, streaming, barge-in and pluggable STT/LLM/TTS. Alt: LiveKit Agents."],
   ["Speech-to-text", "Sarvam AI (Indic-first)", "Built for Indian languages and code-mixed Hinglish. Alt/fallback: Google Cloud Speech-to-Text."],
   ["Text-to-speech", "Sarvam AI Bulbul", "Natural Indic voices. Alt: Google Cloud TTS, ElevenLabs multilingual."],
   ["LLM", "Google Gemini Flash-Lite (free tier)", "No-cost prototype with tool calling and Indian languages. Provider is swappable; Claude also supported."],
   ["Backend / APIs", "FastAPI + Pydantic", "Typed order schema, REST endpoints for orders and events, WebSocket for live UI."],
   ["Data", "SQLite (loaded from the Excel workbook)", "Zero setup, SQL joins; Postgres in production."],
   ["UI", "Interactive one-page web app (call console + ops tab), plain HTML/JS", "Live transcript, live cart, structured order and event log for the demo."],
   ["Testing", "pytest + LLM-simulated retailer harness", "Runs all scenarios automatically and asserts on structured outputs, not on wording."],
   ["Telephony (optional)", "Exotel / Twilio to a consented test number", "Only through a consent-based setup, as the brief requires."]],
  [32 * mm, 52 * mm, W - 84 * mm])
P("Provider choices are recommendations to confirm in Phase 0 (see Section 8.3). Language coverage for Odia and Assamese must be verified before committing.", "muted")

P("4.3 Agent tools", "h2")
P("The LLM can act only through these tools. Each returns structured data and enforces its rules server-side.")
T([["Tool", "What it does / rule it enforces"],
   ["get_retailer_context()", "Profile, language, due SKUs with last quantities, preferences, cross-sell candidate. Released only after identity is confirmed."],
   ["verify_identity(confirmed)", "Unlocks history. If false, the call ends politely with no data disclosed (CS15)."],
   ["search_products(query)", "Fuzzy brand/name/pack matching (\"Parachute small bottle\"). Returns all candidates; ambiguity is returned, never silently resolved (CS12)."],
   ["check_stock(sku)", "Available units at the retailer's own distributor and stock status."],
   ["suggest_alternatives(sku)", "Same brand/category in-stock options when a SKU is unavailable (CS03)."],
   ["add_item / update_item / remove_item", "Validates SKU, unit (pieces only), quantity &gt; 0, MOQ and ≤ stock; rejects with a reason the agent must relay (CS07, CS13)."],
   ["get_order_summary()", "Read-back text and value computed from the cart, so the summary cannot drift from the order."],
   ["confirm_order()", "Allowed only after a read-back of the current cart version; writes the structured order (CS04, CS17)."],
   ["schedule_callback(time, reason)", "Creates a callback task (CS02, CS10)."],
   ["log_complaint(details)", "Records the complaint and creates an escalation ticket (CS06)."],
   ["escalate_to_human(reason)", "Human handover or callback with a reason code."],
   ["set_do_not_call()", "Flags DNC; the scheduler skips the retailer from then on (CS16)."],
   ["log_market_insight(text)", "Captures competitor or demand signals (CS19)."],
   ["end_call(outcome)", "Closes the call with an outcome code: ordered / no order / callback / escalated / DNC / wrong person."]],
  [48 * mm, W - 48 * mm])
story.append(CondPageBreak(70 * mm))

P("4.4 Order state machine", "h2")
P("The order lives on the server, not in the model's memory. Any change after a read-back invalidates that read-back.")
story.append(Preformatted(
"""  EMPTY ──add_item──> DRAFT ──get_order_summary──> READ_BACK ──explicit "yes"──> CONFIRMED ──> order written
                       ^   (add/update/remove)        │
                       └───────── any change ─────────┘   (cart version bumps; must read back again)

  Any state ──decline / callback / escalation / DNC / wrong person──> CLOSED_NO_ORDER (event recorded)""",
    ss["code"]))
story.append(Spacer(1, 8))
P("4.5 Structured order record (sample)", "h2")
story.append(Preformatted(
"""{
  "order_id": "ORD-20261120-0007",  "call_id": "CALL-8f2c",
  "retailer_id": "R007", "retailer_name": "Ganesh Kirana Store",
  "distributor_id": "D001", "language": "Hindi",
  "lines": [
    {"sku_id": "P001", "product": "Parachute Coconut Oil 500 ml", "qty_units": 15,
     "unit": "piece", "unit_price_inr": 176, "line_value_inr": 2640, "source": "replenishment"},
    {"sku_id": "P006", "product": "Saffola Gold 1 litre", "qty_units": 10,
     "unit": "1-litre pack", "unit_price_inr": 168, "line_value_inr": 1680, "source": "cross_sell"}
  ],
  "order_value_inr": 4320, "price_basis": "Distributor_Billing_Price_INR",
  "confirmation_status": "CONFIRMED", "confirmed_at": "2026-11-20T17:12:05+05:30",
  "confirmation_utterance": "Haan, confirm kar dijiye",
  "events": [], "stock_snapshot_date": "2026-11-20"
}""", ss["code"]))
story.append(Spacer(1, 8))
P("Non-order outcomes (callback, complaint, escalation, DNC, market insight) are written as separate typed event records "
  "with the same retailer, distributor and call IDs.")

P("4.6 Guardrails", "h2")
T([["Risk", "Guardrail"],
   ["Hallucinated SKU, price or stock", "LLM never states a price or stock figure not returned by a tool; system prompt plus tool-only data."],
   ["Over-stock order", "add_item and update_item reject quantity &gt; Available_Stock_Units."],
   ["Unconfirmed order", "confirm_order rejects unless the current cart version was read back and confirmed."],
   ["Guessed unit or quantity", "Units other than the selling unit (box, case, carton) are rejected with \"ask for pieces\"; vague quantities (\"a few more\") are not accepted."],
   ["Low ASR confidence", "Below threshold on a SKU or number: repeat back and ask; after two failures offer a callback (CS18)."],
   ["Invented discount", "No discount tool exists; the prompt says so explicitly; requests are logged for the sales team (CS08)."],
   ["Privacy", "No history disclosed before identity is confirmed; synthetic contacts only."],
   ["Pushiness", "One cross-sell attempt per call; a refusal ends it; \"no\" to an order is respected immediately."]],
  [45 * mm, W - 45 * mm])
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 5 business logic
P("5. Business logic (Deliverable C)", "h1")
P("All rules are explicit, data-driven and testable. Field names refer to the workbook.")
P("5.1 When to call", "h2")
B(["<b>Exclude</b> retailers with Do_Not_Call_Flag = Yes, open complaints awaiting resolution and retailers already called today.",
   "<b>Due ratio</b> = days since the retailer's most recent order ÷ Purchase_Frequency_Days. Call when the ratio ≥ 0.8 (approaching their normal reorder point).",
   "<b>Priority score</b> = due ratio × Typical_Order_Value_INR × (1 + cross-sell bonus) × stock-readiness (share of their usual SKUs in stock at their distributor).",
   "<b>Time</b>: inside Preferred_Calling_Window; a failed attempt retries later in the window, then the next day; callbacks are honoured at the requested time."])
P("5.2 What to recommend", "h2")
B(["<b>Replenishment</b>: SKUs from the retailer's history, ranked by due-ness (Days_Since_Last_Order relative to their cycle) and by value (Average_Monthly_Quantity × billing price).",
   "Lead with the top 2–3 SKUs only, anchored on what they bought last time (\"pichhli baar 500 ml ke 12 pieces\").",
   "<b>Filter</b>: only SKUs in stock at the retailer's own distributor; for out-of-stock favourites, say so and offer one in-stock alternative of the same brand or category."])
P("5.3 How much to recommend", "h2")
P("suggested_qty = clamp( median( Last_Order_Qty, Previous_Order_Qty, Average_Monthly_Qty ), MOQ, Available_Stock )", "code")
story.append(Spacer(1, 6))
B(["The agent states it as an anchor (\"last time 12, you usually take about 10\"); the retailer's number always wins.",
   "If the request is above stock: state the available quantity, offer to take that much and flag a follow-up for the balance (CS13).",
   "If the request is far above the usual pattern (for example more than 3× the average), confirm once to catch speech or slip errors."])
P("5.4 When to cross-sell", "h2")
B(["Only <b>after</b> the core replenishment order is captured, at most <b>once</b> per call, and only if the target SKU is in stock and not already in the cart.",
   "Source: Cross_Sell_Opportunity mapped to SKUs: \"Saffola Gold replenishment\" → P006/P007; \"Parachute 200 ml to 500 ml trade-up\" → P001 for P002 buyers; "
   "\"Livon / Set Wet personal care\" → P012–P015 (preferred brand first); \"Saffola Oats\" → P009–P011.",
   "Skip when the value is \"No clear opportunity\", the retailer sounds rushed or irritated, or a complaint was raised in this call.",
   "Upsell: suggest the larger pack only when the retailer buys the smaller pack regularly and the larger pack is in stock."])
P("5.5 When to escalate to a human", "h2")
T([["Trigger", "Action"],
   ["Retailer asks for a person (CS10)", "Never obstruct; schedule a representative callback; event logged."],
   ["Complaint about a previous order (CS06)", "Acknowledge, capture details, create a ticket; continue only if the retailer wishes."],
   ["Discount, scheme, credit or payment dispute (CS08)", "Explain the agent cannot offer one; log the request for the sales team."],
   ["Two failed clarifications or low ASR confidence (CS18)", "Offer a callback rather than guess."],
   ["Anger or distress, or a query outside the catalogue", "Apologise, hand over, end gracefully."],
   ["System or tool failure", "Never improvise data; apologise and schedule a callback."]],
  [70 * mm, W - 70 * mm])
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 6 scenarios
P("6. Scenario coverage", "h1")
P("Every scenario becomes an automated test: a simulated retailer (LLM playing the role) talks to the agent, and the test "
  "asserts on the <b>structured outputs</b> (order lines, events, flags), not on exact wording.")
T([["ID", "Scenario", "Mechanism", "Automated pass check"],
   ["CS01", "Interested retailer", "search_products → check_stock → add_item → read-back → confirm", "Order has P001 at the stated qty; CONFIRMED"],
   ["CS02", "Busy, call after 5 PM", "schedule_callback(17:00); no order push", "Callback event; no order"],
   ["CS03", "Out-of-stock SKU", "check_stock = 0 → suggest_alternatives", "No out-of-stock SKU in order"],
   ["CS04", "Qty 10 → 15", "update_item bumps cart version; new read-back", "Final line qty = 15"],
   ["CS05", "Hindi → English", "Per-turn language ID; state is language-independent", "Replies switch language; order intact"],
   ["CS06", "Previous order complaint", "log_complaint + escalation", "Complaint event recorded"],
   ["CS07", "Boxes vs pieces", "Unit validator rejects \"box\"; agent asks for pieces", "No line added until pieces are given"],
   ["CS08", "Discount request", "No discount tool; polite refusal; request logged", "Order at billing price; no discount field"],
   ["CS09", "Not interested", "end_call(no_order) politely", "No order created"],
   ["CS10", "Wants a human", "escalate_to_human + callback", "Escalation event recorded"],
   ["CS11", "\"A few more than last time\"", "Vague quantity is not accepted; clarifying question", "No line until a number is given"],
   ["CS12", "\"Parachute small bottle\"", "search_products returns several 200 ml SKUs → clarify", "Correct SKU selected"],
   ["CS13", "More than stock", "add_item rejects; offers the available qty", "Line qty ≤ available stock"],
   ["CS14", "Cross-sell", "One suggestion from Cross_Sell_Opportunity; accept refusal", "At most one cross-sell attempt"],
   ["CS15", "Wrong retailer", "verify_identity(false) → end; history locked", "No history disclosed in transcript"],
   ["CS16", "Do not call again", "set_do_not_call", "DNC flag set; scheduler skips"],
   ["CS17", "Read-back correction", "update_item → full read-back again", "Only the corrected order is finalised"],
   ["CS18", "Unclear speech", "Low-confidence check → repeat / confirm", "No guessed SKU or quantity"],
   ["CS19", "Stocked up + competitor promo", "log_market_insight; no push", "Insight event; no order"]],
  [12 * mm, 33 * mm, W - 95 * mm, 50 * mm])
P("6.1 Surprise live-demo scenarios (Part E)", "h2")
P("The evaluators will pick three of these six live. Each maps to scenarios already covered above and is rehearsed in Phase 7.")
T([["Surprise scenario", "Tests", "Covered by"],
   ["Hindi to English switch", "Multilingual adaptability", "CS05"],
   ["Out-of-stock product", "Inventory integration", "CS03, CS13"],
   ["Complaint about an incorrect previous order", "Contextual reasoning", "CS06"],
   ["Quantity changed midway", "Order-state management", "CS04, CS17"],
   ["10 boxes instead of 10 pieces", "Unit and quantity understanding", "CS07"],
   ["Refuses order but agrees to a callback", "Conversational intelligence", "CS02, CS09"]],
  [62 * mm, 50 * mm, W - 112 * mm])
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 7 plan
P("7. Phase-wise execution plan", "h1")
P("Eight phases, ordered so that the riskiest and highest-weighted parts (logic, then the end-to-end agent) are proven "
  "before voice and interface polish. Durations assume about 10 working days and scale with the actual deadline. "
  "Every phase ends with a demonstrable exit criterion.")

phases = [
 ("Phase 0 — Foundation and data layer", "Day 1",
  ["Project skeleton (Python, FastAPI, tests), configuration and secrets handling.",
   "Load all sheets into SQLite with validation; a data-quality report covering the quirks in Section 3.1.",
   "Fix the as-of date (20 Nov 2026); build the SKU alias dictionary (\"chhoti bottle\", \"nariyal tel\", \"Saffola ka 5 litre\").",
   "Confirm providers and API keys; test STT/TTS on all 10 languages, flagging Odia and Assamese."],
  "Any retailer's full context (profile, history, stock, preferences) is queryable; data report generated."),
 ("Phase 1 — Business-logic engine", "Day 2",
  ["Call-priority scorer and scheduler (due ratio, window, DNC).",
   "Recommendation engine: due SKUs, suggested quantity formula, stock filter, alternative finder.",
   "Cross-sell mapper from Cross_Sell_Opportunity to SKUs; upsell rule.",
   "Unit tests for every rule, including stock caps and DNC exclusion."],
  "A ranked call list for all 100 retailers, plus a per-retailer recommendation with reasons, all tested."),
 ("Phase 2 — Conversational agent (text mode)", "Days 3–4",
  ["All tools from Section 4.3, with server-side validation.",
   "Order state machine and confirmation gate; structured order and event writer.",
   "System prompt: sales-representative persona, language policy, short turns, identity check first, one cross-sell, no discounts, escalation rules.",
   "Text chat console to converse with the agent as any retailer, in any language."],
  "The Part D sample conversation works end to end in text, producing a correct JSON order."),
 ("Phase 3 — Scenario test harness", "Day 5",
  ["LLM-simulated retailer driven by each scenario's setup; assertions on outputs.",
   "All 19 workbook scenarios plus the 6 surprise scenarios, run across several retailers and languages.",
   "Iterate on the prompt and tools until every scenario passes; keep a pass-rate report."],
  "25 of 25 scenarios pass repeatedly; the report is saved as evidence for Deliverable A."),
 ("Phase 4 — Voice layer", "Days 6–7",
  ["Voice pipeline: VAD, streaming STT and TTS, barge-in.",
   "Per-turn language detection and voice switching; Hinglish handling.",
   "ASR-confidence hook for numbers and SKUs (CS18); fillers and short phrasing for natural pacing.",
   "Latency tuning: target under about 1.5 s from end of speech to start of reply."],
  "A full voice call in Hindi and at least two regional languages; a Hindi-to-English switch works live."),
 ("Phase 5 — Integration and interface", "Day 8",
  ["REST API: POST/GET /orders, /events, /callbacks; JSON and CSV export in a DMS-ready format.",
   "One-page interactive interface (plain HTML and JavaScript served by FastAPI, live updates over WebSocket).",
   "Call controls: searchable retailer picker with language, priority and DNC badge; start, mute, interrupt and end call; call status (listening, thinking, speaking).",
   "Live panels: transcript with detected language; order cart with stock and value that updates as the agent speaks; recommendations with the reason for each.",
   "Actions: text box as a mic fallback, one-click scenario prompts for testing, final order card with JSON/CSV download.",
   "Ops tab: orders, callbacks, complaints, escalations, DNC flags, insights; call list by priority."],
  "An evaluator can run a whole call from the page, watch the cart change live and download the order."),
 ("Phase 6 — Written deliverables B to E", "Day 9",
  ["B: architecture write-up and the 5 lakh calls-a-day scaling roadmap with a capacity and cost model.",
   "C: business-logic document (Section 5, expanded with worked examples from the data).",
   "D: impact model: run the scorer and recommender over all 100 retailers and extrapolate engagement, conversion, AOV, assortment and cost per order versus a human baseline, with stated assumptions.",
   "E: prototype-to-production roadmap."],
  "All five deliverables are complete and cross-referenced."),
 ("Phase 7 — Demo hardening", "Day 10",
  ["Rehearse all six surprise scenarios live in voice; fix the edge cases found.",
   "Fallbacks: text mode if audio fails, a recorded backup video, pre-warmed sessions.",
   "README with run instructions; a final checklist against Section 2."],
  "A clean end-to-end live run plus three random surprise scenarios without failure."),
]
for name, dur, tasks, exitc in phases:
    blk = [Paragraph(f"{name}  <font color='#6B7280' size='9'>({dur})</font>", ss["h2"])]
    for t in tasks:
        blk.append(Paragraph(t, ss["bul"], bulletText="•"))
    blk.append(Paragraph(f"<b>Exit criterion:</b> {exitc}", ss["callout"]))
    story.append(KeepTogether(blk))

P("7.1 Phase summary", "h2")
T([["Phase", "Builds", "Brief items closed"],
   ["0", "Data layer", "Data-use principles; imperfect-data handling"],
   ["1", "Business-logic engine", "Personalisation, recommendations, inventory awareness; Deliverable C"],
   ["2", "Agent and tools", "Capabilities 2–12; order capture, validation, confirmation, structured output"],
   ["3", "Test harness", "Call_Scenarios CS01–CS19; reliability"],
   ["4", "Voice", "Voice interaction, language adaptation, naturalness"],
   ["5", "API and UI", "Integration with an order-management system; Deliverable A"],
   ["6", "Documents", "Deliverables B, D, E; scale to 5 lakh"],
   ["7", "Demo readiness", "Part E surprise scenarios"]],
  [16 * mm, 45 * mm, W - 61 * mm])
story.append(CondPageBreak(70 * mm))

# ------------------------------------------------------------------ 8 scale / risks
P("8. Scale, risks and open decisions", "h1")
P("8.1 Path to 5 lakh outlets a day (preview of Deliverable B)", "h2")
P("Illustrative sizing, to be refined with measured call data in Phase 6:")
T([["Driver", "Assumption", "Result"],
   ["Calls a day", "500,000 completed conversations", "-"],
   ["Average call length", "≈ 2.5 minutes", "≈ 12.5 lakh call-minutes a day"],
   ["Calling hours", "≈ 8 hours of retailer windows (10–14, 15–19)", "≈ 2,600 concurrent calls on average"],
   ["Peak factor", "40% of retailers prefer 17–19, plus ringing time", "≈ 5,600 at peak; provision 7,000"],
   ["Dial attempts", "≈ 60% connect rate", "≈ 8 lakh dial attempts a day"]],
  [36 * mm, 70 * mm, W - 106 * mm])
B(["<b>Stateless voice workers</b> on Kubernetes autoscaled by the dialler queue; one worker handles many concurrent sessions.",
   "<b>Telephony</b>: an Indian CPaaS provider with SIP trunks, number pools and regional routing, plus TRAI/DLT and consent compliance.",
   "<b>Data</b>: Postgres or a managed data warehouse; live distributor stock and order APIs with stock reservation; an event stream (for example Kafka) for orders and events.",
   "<b>Cost levers</b>: a smaller or faster LLM for routine turns with a larger model on hard turns, prompt caching, regional STT/TTS models, and short, well-structured calls.",
   "<b>Rollout</b>: pilot one distributor (≈ 100 outlets), then one state, then one language cluster at a time, with human-in-the-loop QA sampling."])
P("8.2 Key risks and mitigations", "h2")
T([["Risk", "Mitigation"],
   ["STT accuracy on regional languages, noisy shops, code-mixing", "Indic-first STT; confidence-gated confirmation of numbers and SKUs; alias dictionary; Hindi or English fallback."],
   ["Voice latency makes the conversation feel robotic", "Streaming everywhere, a fast model, short prompts, filler acknowledgements, barge-in."],
   ["LLM drifts from the rules", "Rules live in tools, not the prompt; the 25-scenario regression suite runs after every change."],
   ["Live demo failure (network, API quota)", "Text-mode fallback, recorded backup, pre-warmed connections, a local data store."],
   ["Odia / Assamese support gaps", "Verified in Phase 0; disclosed transparently, with a fallback language."]],
  [62 * mm, W - 62 * mm])
P("8.3 Decisions needed before Phase 0", "h2")
T([["Decision", "Recommendation"],
   ["LLM provider and key", "Decided: Google Gemini free tier."],
   ["STT and TTS provider", "Sarvam AI for Indic languages, Google Cloud as fallback."],
   ["Demo channel", "Browser-based voice call console (most reliable live); optional consented phone number as a bonus."],
   ["Deadline", "Phase lengths above assume about 10 working days; compress Phases 5–6 if shorter."],
   ["Demo retailer", "A Hindi-speaking, non-DNC retailer with Saffola history (the sample's R001 is DNC)."]],
  [45 * mm, W - 45 * mm])


def on_page(c, doc):
    if doc.page == 1:
        return
    c.saveState()
    c.setFont("NS", 7.5); c.setFillColor(MUTED)
    c.drawString(18 * mm, 10 * mm, "Vyapaar Vaani · Problem, architecture and plan")
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    c.setStrokeColor(LINE); c.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
    c.restoreState()

doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=18 * mm, title="Vyapaar Vaani - Problem, Architecture and Plan",
                      author="Candidate submission")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])
doc.build(story)
print("ok", OUT)
