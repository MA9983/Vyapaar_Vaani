"""Submission decks: (1) solution presentation, 5 slides; (2) scalability approach, 3 slides.

    .venv/bin/python docs/build_decks.py
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

OUT = Path(__file__).parent
FONT = "Calibri"
C = {k: RGBColor.from_string(v) for k, v in dict(
    dark="0B4F4A", teal="0F766E", mint="14B8A6", soft="E6F4F2", ink="0F172A", mute="475569", line="CBD5E1",
    bg="F8FAFC", white="FFFFFF", amber="B45309", amberbg="FEF3C7", red="B42318").items()}


def deck():
    p = Presentation()
    p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    return p


def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    s.shadow.inherit = False
    return s


def text(slide, x, y, w, h, runs, size=14, color=None, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         shape=None, space=4):
    """runs: str, or list of paragraphs; a paragraph is str or list of (text, {bold,color,size}) tuples."""
    tb = shape or slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    paras = [runs] if isinstance(runs, str) else runs
    for i, para in enumerate(paras):
        pg = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pg.alignment = align
        pg.space_after = Pt(space)
        for chunk in ([(para, {})] if isinstance(para, str) else para):
            t, o = chunk
            r = pg.add_run()
            r.text = t
            r.font.name = FONT
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", bold)
            r.font.color.rgb = o.get("color", color or C["ink"])
    return tb


def bullets(slide, x, y, w, h, items, size=14, gap=6):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        pg = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pg.space_after = Pt(gap)
        head, _, tail = it.partition("|")
        for t, b in ((("• " + head), bool(tail)), ((" " + tail) if tail else "", False)):
            if t:
                r = pg.add_run()
                r.text, r.font.name, r.font.size, r.font.bold = t, FONT, Pt(size), b
                r.font.color.rgb = C["ink"]
    return tb


def header(slide, title, sub=None, n=None, total=None, label="Vyapaar Vaani"):
    bar = box(slide, 0, 0, 13.333, 1.05, fill=C["dark"], shape=MSO_SHAPE.RECTANGLE)
    text(slide, 0.5, 0.12, 10.8, 0.6, title, size=28, color=C["white"], bold=True)
    if sub:
        text(slide, 0.5, 0.62, 11.5, 0.4, sub, size=14, color=RGBColor.from_string("BFE9E3"))
    text(slide, 10.3, 0.2, 2.6, 0.4, label, size=12, color=RGBColor.from_string("BFE9E3"), align=PP_ALIGN.RIGHT)
    if n:
        text(slide, 11.9, 7.05, 1.2, 0.3, f"{n} / {total}", size=10, color=C["mute"], align=PP_ALIGN.RIGHT)


def blank(p):
    s = p.slides.add_slide(p.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = C["white"]
    return s


def table(slide, x, y, w, colw, rows, size=12, rowh=0.42, head=C["teal"]):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(rowh * len(rows))).table
    for j, cw in enumerate(colw):
        t.columns[j].width = Inches(w * cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(rowh)
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = head if i == 0 else (C["bg"] if i % 2 else C["white"])
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame
            tf.word_wrap = True
            r = tf.paragraphs[0].add_run()
            r.text = val
            r.font.name, r.font.size = FONT, Pt(size)
            r.font.bold = i == 0 or j == 0
            r.font.color.rgb = C["white"] if i == 0 else C["ink"]
    return t


def note(slide, txt, y=6.62, color=C["amberbg"], ink=C["amber"]):
    b = box(slide, 0.5, y, 12.33, 0.5, fill=color)
    text(slide, 0, 0, 0, 0, txt, size=12, color=ink, shape=b, anchor=MSO_ANCHOR.MIDDLE)


# =====================================================================================  DECK 1
def solution():
    p, N = deck(), 5

    # 1 ---- problem
    s = blank(p)
    header(s, "Vyapaar Vaani: an AI sales rep for General Trade retailers",
           "Marico candidate build challenge · problem statement", 1, N)
    box(s, 0.5, 1.4, 6.0, 4.35, fill=C["bg"], line=C["line"])
    text(s, 0.7, 1.5, 5.6, 0.4, "The problem", size=18, color=C["teal"], bold=True)
    bullets(s, 0.7, 2.0, 5.65, 3.7, [
        "Reach is limited.|Salespeople and telecallers can only call so many retailers a day.",
        "Retailers are hard to catch.|Busy shops, wrong times, repeated attempts.",
        "Little personalisation.|Orders are taken without using purchase history or stock.",
        "Ten languages.|Hindi, Tamil, Gujarati, Marathi, Telugu, Kannada, Malayalam, Bengali, Odia, Assamese.",
        "Missed cross-sell.|Relevant products are rarely suggested.",
    ], size=16, gap=9)
    box(s, 6.8, 1.4, 6.03, 4.35, fill=C["soft"], line=C["mint"])
    text(s, 7.0, 1.5, 5.6, 0.4, "What the agent must do on one call", size=18, color=C["teal"], bold=True)
    bullets(s, 7.0, 2.0, 5.65, 3.7, [
        "Call out and identify the retailer|before saying anything about their history.",
        "Speak their language|and switch when they do.",
        "Recommend from purchase history|and what the distributor has in stock.",
        "Understand how shopkeepers talk|(“a few more than last time”, “10 boxes”).",
        "Read back, get an explicit yes,|then emit a structured order: retailer, distributor, SKU, quantity, value.",
        "Hand over to a human|for complaints, discounts and requests it cannot handle.",
    ], size=16, gap=8)
    note(s, "Bar for success: it must sound like a capable sales rep, not an IVR menu, and never exceed stock, "
            "invent a discount, or create an order the retailer did not confirm.", y=5.95, color=C["soft"], ink=C["dark"])
    text(s, 0.5, 6.6, 12.3, 0.4, "Scope of this deck: solution architecture, technology stack and key integrations. "
         "Scale-up is in the second deck.", size=12, color=C["mute"])

    # 2 ---- call flow
    s = blank(p)
    header(s, "How one call works", "From selecting the retailer to a structured order, with exits for every exception", 2, N)
    flow = [("1", "Choose who to call", "Due for a reorder, in their calling window, not do-not-call"),
            ("2", "Greet and verify", "Confirm it is the right shop; no history disclosed before that"),
            ("3", "Recommend", "Top items from their history that are in stock at their distributor"),
            ("4", "Capture the order", "Product, pack and quantity checked against rules, stock and units"),
            ("5", "One cross-sell", "Only if relevant, in stock, and not refused"),
            ("6", "Read back and confirm", "Whole cart read aloud; order only after a clear yes"),
            ("7", "Structured order", "JSON and CSV with retailer, distributor, lines, value, status")]
    w, gap = 1.66, 0.12
    for i, (n_, t_, d_) in enumerate(flow):
        x = 0.5 + i * (w + gap)
        b = box(s, x, 1.4, w, 2.55, fill=C["soft"] if i < 6 else C["teal"], line=C["mint"])
        col = C["ink"] if i < 6 else C["white"]
        text(s, x, 1.45, w, 0.5, n_, size=24, color=C["teal"] if i < 6 else C["white"], bold=True, align=PP_ALIGN.CENTER)
        text(s, x, 1.95, w, 0.6, t_, size=15, color=col, bold=True, align=PP_ALIGN.CENTER)
        text(s, x, 2.6, w, 1.4, d_, size=13, color=col, align=PP_ALIGN.CENTER)
    text(s, 0.5, 4.1, 6, 0.4, "Exceptions, each recorded as a typed event", size=16, color=C["teal"], bold=True)
    ex = [("Busy or “call later”", "Callback task with time; no order pushed"),
          ("Complaint, discount, scheme, wants a person", "Complaint or escalation logged for the sales team; no promise made"),
          ("Not interested, wrong person, do not call", "Polite close; nothing disclosed; opt-out saved and the scheduler skips them"),
          ("Unclear speech, out of stock, over stock", "Repeat and confirm; offer an in-stock substitute or the available quantity")]
    for i, (a, b_) in enumerate(ex):
        x = 0.5 + (i % 2) * 6.2
        y = 4.55 + (i // 2) * 0.95
        box(s, x, y, 6.0, 0.82, fill=C["bg"], line=C["line"])
        text(s, x + 0.1, y + 0.03, 5.8, 0.8, [[(a, {"bold": True, "size": 14, "color": C["dark"]})], b_], size=13, space=1)
    note(s, "Design rule: the language model runs the conversation; ordinary code owns stock, price, units, identity and confirmation.",
         y=6.52, color=C["soft"], ink=C["dark"])

    # 3 ---- architecture
    s = blank(p)
    header(s, "Solution architecture: the model talks, code decides", "Four layers; every fact and rule sits behind a tool", 3, N)
    cols = [("1  Channel", ["Retailer on phone / browser mic", "Call scheduler: due, window, DNC", "Prototype: browser call console",
                            "Production: telephony (SIP / CPaaS)"], C["teal"]),
            ("2  Voice", ["Speech-to-text with confidence", "Per-turn language detection", "Text-to-speech in the retailer’s language",
                          "Barge-in: speaker interrupts the agent"], C["teal"]),
            ("3  Agent", ["LLM with a short persona prompt", "16 tools it must use for every fact and action",
                          "Tool loop with bounded retries", "Escalates safely if a turn fails"], C["dark"]),
            ("4  Rules and data", ["Order state: cart, read-back, confirm", "Stock check at set and at confirm",
                                   "Recommendation, quantity, cross-sell", "Orders, events, workbook / DMS"], C["dark"])]
    w, gap = 2.92, 0.22
    for i, (t_, items, col) in enumerate(cols):
        x = 0.5 + i * (w + gap)
        hdr = box(s, x, 1.4, w, 0.55, fill=col)
        text(s, 0, 0, 0, 0, t_, size=16, color=C["white"], bold=True, shape=hdr, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
        box(s, x, 1.95, w, 2.45, fill=C["bg"], line=C["line"])
        bullets(s, x + 0.08, 2.05, w - 0.16, 2.3, items, size=14, gap=6)
        if i < 3:
            a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + w + 0.02), Inches(2.9), Inches(0.18), Inches(0.35))
            a.fill.solid(); a.fill.fore_color.rgb = C["mint"]; a.line.fill.background()
    text(s, 0.5, 4.55, 12.3, 0.4, "Guarantees enforced in code, not in the prompt", size=16, color=C["teal"], bold=True)
    g = [("Never above stock", "Checked against the retailer’s own distributor when a line is set, and again at confirmation"),
         ("Never unconfirmed", "Confirm is refused unless the current cart was read back and the retailer replied afterwards"),
         ("No guessed units", "Boxes and cartons are not converted; the agent asks for pieces"),
         ("No leak, no cold call", "History locked until identity is confirmed; do-not-call retailers cannot be called")]
    gw = 2.92
    for i, (a_, b_) in enumerate(g):
        x = 0.5 + i * (gw + 0.22)
        box(s, x, 5.0, gw, 1.45, fill=C["soft"], line=C["mint"])
        text(s, x + 0.05, 5.05, gw - 0.1, 1.4, [[(a_, {"bold": True, "size": 14, "color": C["dark"]})], b_], size=12.5, space=2)
    text(s, 0.5, 6.6, 12.3, 0.4, "Provider-swappable: Gemini and Claude adapters exist behind one interface; speech engines can be changed per language.",
         size=12, color=C["mute"])

    # 4 ---- stack
    s = blank(p)
    header(s, "Technology stack", "What runs today, and what replaces it at production scale", 4, N)
    table(s, 0.5, 1.4, 12.33, [0.17, 0.41, 0.42], [
        ["Layer", "Prototype (built and tested)", "Production target"],
        ["Voice in", "Chrome Web Speech API (free)", "Streaming Indic STT, chosen per language on measured accuracy"],
        ["Voice out", "Browser text-to-speech", "Neural Indic voices, one persona per language"],
        ["LLM", "Google Gemini Flash-Lite, free tier, with tool calling; Claude adapter also works",
         "Small fast model for routine turns, larger model for hard cases; prompt caching"],
        ["Agent and rules", "Python; 16 server-side tools; transparent recommendation rules", "Same tool contract, versioned, plus a learned ranking from outcomes"],
        ["Backend", "FastAPI + uvicorn; REST for calls, orders, events; OpenAPI docs", "Stateless workers behind a load balancer; queue-based dialler"],
        ["Data", "Excel workbook in memory; orders and events as JSON / CSV files", "PostgreSQL; live distributor stock with reservation; event stream"],
        ["Interface", "One-page web console: call, live cart, order record, operations view", "Same console for QA and supervisors, with authentication and roles"],
        ["Quality", "109 unit tests + 19 workbook scenarios run against the live model", "Same suite on every change; sampled human review of real calls"],
    ], size=13, rowh=0.55)
    note(s, "Prototype cost is zero: free-tier model and browser speech. Free tiers are not for production; the model is a setting, not a dependency.",
         y=6.5)

    # 5 ---- integrations and proof
    s = blank(p)
    header(s, "Key integrations and what is proven", "Where the agent plugs into Marico’s systems, and the evidence so far", 5, N)
    text(s, 0.5, 1.3, 6.2, 0.4, "Integrations", size=18, color=C["teal"], bold=True)
    table(s, 0.5, 1.8, 6.3, [0.34, 0.66], [
        ["System", "What it provides or receives"],
        ["Distributor management system", "Live stock, price list, schemes; receives confirmed orders; stock reservation"],
        ["Retailer master / CRM", "Identity, language, calling window, history, do-not-call"],
        ["Telephony / CPaaS", "Outbound dialling, call state, recording with consent"],
        ["Speech providers", "STT and TTS per language, with fallback"],
        ["Sales team tools", "Complaint tickets, callbacks, escalations, market insights"],
        ["Monitoring", "Conversion, latency, tool errors, cost per order"],
    ], size=12, rowh=0.6)
    text(s, 7.1, 1.3, 5.7, 0.4, "Proof so far (synthetic workbook)", size=18, color=C["teal"], bold=True)
    kp = [("109", "automated tests pass"), ("19 / 19", "workbook scenarios pass on the live model"),
          ("3", "do-not-call retailers blocked"), ("16", "server-side tools")]
    for i, (n_, l_) in enumerate(kp):
        x = 7.1 + (i % 2) * 2.9
        y = 1.8 + (i // 2) * 1.3
        box(s, x, y, 2.75, 1.15, fill=C["soft"], line=C["mint"])
        text(s, x, y + 0.05, 2.75, 0.6, n_, size=28, color=C["teal"], bold=True, align=PP_ALIGN.CENTER)
        text(s, x, y + 0.65, 2.75, 0.5, l_, size=12, align=PP_ALIGN.CENTER)
    text(s, 7.1, 4.45, 5.7, 0.4, "The order record carries", size=14, color=C["dark"], bold=True)
    text(s, 7.1, 4.8, 5.7, 1.0, "retailer, distributor, every SKU line with quantity and price, order value, price basis, "
         "confirmation status, time and the retailer’s own confirming words.", size=12.5)
    note(s, "Not yet measured: voice latency, microphone quality and accuracy per language, real telephony. Those are the first pilot tasks.",
         y=6.2)
    p.save(OUT / "Vyapaar_Vaani_Solution_Presentation.pptx")


# =====================================================================================  DECK 2
def scale():
    p, N = deck(), 3
    lab = "Vyapaar Vaani · Scalability"

    # 1 ---- target architecture with the stack
    s = blank(p)
    header(s, "Target architecture for 5 lakh calls a day", "Proposed production stack; the prototype already runs the agent, tools and rules layer", 1, N, lab)
    flow = [("Scheduler", "Python service + Postgres", "Due list, calling window, DNC, callbacks, retries"),
            ("Dial queue", "Kafka (or SQS)", "Rate-limited per window and number pool; partitioned by region"),
            ("Telephony", "Indian CPaaS over SIP", "Exotel / Knowlarity / Twilio; number pools; consent and recording notice"),
            ("Voice workers", "LiveKit Agents or Pipecat", "Stateless pods; VAD, barge-in; one call per session"),
            ("Speech", "Streaming STT + TTS", "Sarvam, Google or self-hosted Whisper on GPU; routed per language"),
            ("Agent and tools", "LLM gateway (LiteLLM)", "Small fast model + prompt cache; fallback provider; the same 16 tools")]
    w, gap = 1.92, 0.16
    for i, (n_, tech, d_) in enumerate(flow):
        x = 0.5 + i * (w + gap)
        hb = box(s, x, 1.35, w, 0.5, fill=C["teal"] if i < 5 else C["dark"])
        text(s, 0, 0, 0, 0, f"{i + 1}  {n_}", size=14, color=C["white"], bold=True, shape=hb, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
        box(s, x, 1.85, w, 1.75, fill=C["soft"], line=C["mint"])
        text(s, x + 0.04, 1.9, w - 0.08, 1.7, [[(tech, {"bold": True, "size": 12.5, "color": C["dark"]})], d_], size=11.5, space=3)
        if i < 5:
            ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + w + 0.0), Inches(2.5), Inches(0.16), Inches(0.3))
            ar.fill.solid(); ar.fill.fore_color.rgb = C["mint"]; ar.line.fill.background()
    layers = [("State and data", "Redis: call state and locks, so any worker can resume a call  ·  PostgreSQL (HA, partitioned): orders, events, retailers  ·  Object storage: consented recordings  ·  Outbox pattern into Kafka for order events"),
              ("Integration", "API gateway to the distributor management system: live stock, price list, schemes, stock reservation with expiry, idempotent order submission; CRM for retailer master and do-not-call"),
              ("Platform", "Kubernetes with KEDA autoscaling on active calls and queue depth  ·  Terraform + Argo CD  ·  Vault for secrets  ·  OIDC authentication and roles  ·  two Indian regions for data residency"),
              ("Observability", "OpenTelemetry, Prometheus, Grafana, Loki: concurrency, latency per turn, ASR confidence, tool errors, escalation rate, cost per confirmed order, by language")]
    y = 3.8
    for k, v in layers:
        box(s, 0.5, y, 2.1, 0.62, fill=C["dark"])
        text(s, 0.5, y, 2.1, 0.62, k, size=13, color=C["white"], bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        box(s, 2.65, y, 10.18, 0.62, fill=C["bg"], line=C["line"])
        text(s, 2.7, y, 10.08, 0.62, v, size=11.5, anchor=MSO_ANCHOR.MIDDLE)
        y += 0.7
    note(s, "Built today: layer 6 (agent, 16 tools, rules) and the order API on FastAPI, with a Gemini free-tier model and browser speech. Everything else is the scale-out plan.",
         y=6.62)

    # 2 ---- bottlenecks and solutions
    s = blank(p)
    header(s, "How each scaling bottleneck is resolved", "Load figures are estimates from stated assumptions, to be replaced by pilot and load-test measurements", 2, N, lab)
    table(s, 0.5, 1.3, 12.33, [0.15, 0.22, 0.42, 0.21], [
        ["Bottleneck", "Load at 5 lakh calls a day", "How it is solved", "Technology"],
        ["Concurrent calls", "≈2,600 average, ≈5,600 at the evening peak; provision 7,000",
         "Stateless voice workers scale out on active calls; at an assumed 50 calls per worker, about 140 workers at peak", "Kubernetes, KEDA, LiveKit / Pipecat"],
        ["Telephony", "7,000 concurrent channels; 8.3 lakh dial attempts",
         "Multiple SIP trunks and number pools, retry policy inside calling windows, staggered scheduling to flatten the peak", "CPaaS + SBC, Kafka"],
        ["Model throughput", "≈15 requests per call, so ≈560 requests a second at peak",
         "Small fast model for routine turns, prompt caching of the static prompt and catalogue, two providers with retry, backoff and circuit breaker", "LLM gateway (LiteLLM), reserved capacity"],
        ["Speech", "≈5,600 live STT and TTS streams",
         "Route each language to its best engine; pre-render fixed phrases such as greetings; autoscale GPUs if Whisper is self-hosted", "Sarvam / Google / Whisper, Redis cache"],
        ["Stock and orders", "Up to 5 lakh orders a day; two calls can want the same stock",
         "Reserve stock with an expiry at read-back, re-check at confirmation, idempotency key on submit, outbox pattern so no order is lost or doubled", "PostgreSQL, Kafka, DMS API"],
        ["Call state", "Thousands of calls in flight",
         "Keep state out of the worker so a crashed pod does not drop a call; resume from the shared store", "Redis"],
        ["Reliability", "Provider outages, bad audio, model errors",
         "Health checks and failover, safe fallback to a human callback, per-language kill switch, canary releases, regression suite on every change", "Argo CD, Prometheus, pytest suite"],
    ], size=11, rowh=0.64)
    note(s, "Rules stay in code and are regression-tested, so scaling the model and the traffic does not scale the risk. Cost is steered by model choice, caching and call length.",
         y=6.62, color=C["soft"], ink=C["dark"])

    # 3 ---- rollout, geographies, languages
    s = blank(p)
    header(s, "Rollout across geographies and languages", "Each stage must pass its gate before the next starts; rolled out distributor by distributor", 3, N, lab)
    table(s, 0.5, 1.3, 7.7, [0.14, 0.18, 0.3, 0.38], [
        ["Stage", "Volume a day", "Footprint", "Gate to move on"],
        ["1 Pilot", "≈500", "1 distributor; Hindi, English; every call reviewed; human-called control group", "Order accuracy 99%+, complaints no worse than the human baseline"],
        ["2 State", "≈10,000", "One state; add its regional language; Postgres, Kafka, autoscaling live", "Cost per order and conversion on target"],
        ["3 Region", "≈1 lakh", "3 to 5 languages; second speech and telephony provider; failover", "Failover tested; every language passes its quality gate"],
        ["4 National", "5 lakh", "All languages that pass; two regions; reserved model capacity", "Load test at 7,000 concurrent calls; sampled QA continues"],
    ], size=11, rowh=0.76)
    text(s, 0.5, 5.2, 7.7, 0.35, "Language waves", size=15, color=C["teal"], bold=True)
    bullets(s, 0.5, 5.52, 7.7, 1.0, [
        "Wave 1:|Hindi, English (30 of 100 sample retailers are Hindi).",
        "Wave 2:|Tamil, Telugu, Marathi, Gujarati, Bengali, one at a time.",
        "Wave 3:|Kannada, Malayalam, Odia, Assamese; benchmark first, ask before switching, offer a human callback.",
    ], size=11.5, gap=2)
    text(s, 8.5, 1.3, 4.4, 0.35, "Deployment topology", size=15, color=C["teal"], bold=True)
    bullets(s, 8.5, 1.7, 4.35, 2.6, [
        "Two Indian regions|(for example Mumbai and Hyderabad), active-active, so data stays in India and a region can fail over.",
        "Language router|sends each call to its speech engine and prompt pack; a language can be paused alone.",
        "Canary releases|at 5% of calls before any prompt, model or provider change goes to all.",
        "Human handover pool|sized from the pilot escalation rate; complaints and discounts reach the sales team.",
    ], size=11.5, gap=5)
    text(s, 8.5, 4.35, 4.4, 0.35, "Per-language gate before go-live", size=15, color=C["teal"], bold=True)
    bullets(s, 8.5, 4.75, 4.35, 1.8, [
        "Speech accuracy on shop-floor audio",
        "Number and SKU recognition",
        "Order accuracy in test calls",
        "Native-speaker review of tone",
    ], size=11.5, gap=3)
    note(s, "Targets are plans to validate in the pilot, not measured results. The prototype has been tested only on the synthetic workbook, in text.",
         y=6.62)
    p.save(OUT / "Vyapaar_Vaani_Scalability_Approach.pptx")


if __name__ == "__main__":
    solution()
    scale()
    print("wrote decks")
