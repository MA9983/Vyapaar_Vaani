# Vyapaar Vaani

An AI voice agent that makes outbound calls to General Trade retailers, understands what they need, recommends from
their purchase history and the distributor's stock, and captures a **confirmed, structured order**.
Built for the Marico candidate build challenge. All data is synthetic.

---

## 1. The problem

Marico's General Trade channel relies on salespeople and telecallers to contact retailers, understand stock needs,
discuss products and take replenishment orders. That process has:

- **Limited reach:** a person can only make so many calls a day.
- **Availability problems:** busy shops, wrong timing, repeated attempts.
- **Little personalisation:** orders are taken without using purchase history or stock.
- **Language complexity:** retailers prefer one of ten languages (Hindi, Tamil, Gujarati, Marathi, Telugu, Kannada,
  Malayalam, Bengali, Odia, Assamese).
- **Missed cross-sell:** relevant products are rarely suggested.

**The challenge:** build a working agent that independently calls a retailer, identifies them, speaks their language,
asks about stock, recommends products, answers product / price / pack questions, understands colloquial quantities
("a few more than last time", "10 boxes"), cross-sells once, reads the order back, gets an explicit confirmation, and
outputs a structured order (retailer ID, distributor ID, SKU, quantity, value, confirmation status). It must hand over
to a human when it cannot help. It should feel like a capable sales representative, not an IVR menu.

**What counts as correct** (the rules this project is built around):

| Must never happen | Must always happen |
|---|---|
| Order more than the retailer's distributor has in stock | Identify the retailer before revealing any history |
| Invent a discount, scheme, price or product | Read back the whole order and get an explicit yes |
| Guess a quantity, pack size or box-to-piece conversion | Record a callback, complaint or escalation with a reason |
| Create an order the retailer did not confirm | Skip do-not-call retailers |
| Call a do-not-call retailer | Work in the retailer's language, and switch when they do |

Real outbound calling is simulated: the console starts a call in the browser. No real phone numbers are used.

---

## 2. Architecture and how it works

**Design principle: the language model owns the conversation; ordinary code owns the facts and the rules.**
The model decides what to say and which tool to use. Stock, price, units, identity and confirmation are enforced in
code, so a model mistake cannot produce a wrong order.

```
 Retailer ── browser mic / typed text
      │
      ▼
 ┌──────────────┐   text    ┌────────────────────┐   tool calls   ┌─────────────────────────┐
 │ Voice layer  │ ────────▶ │  Agent (LLM)       │ ─────────────▶ │ CallSession (16 tools)  │
 │ Chrome STT   │           │  persona + prompt  │ ◀───────────── │ every rule enforced     │
 │ + browser TTS│ ◀──────── │  Gemini or Claude  │    results     │ here, in code           │
 └──────────────┘   reply   └────────────────────┘                └───────────┬─────────────┘
                                                                              │
                                    ┌─────────────────────────────────────────┼───────────────┐
                                    ▼                     ▼                   ▼               ▼
                              Business logic        Product search      Data (workbook)   Records
                              due, rank, qty,       aliases, packs,     retailers, SKUs,  orders (JSON),
                              cross-sell            ambiguity           history, stock    events (JSONL)
```

### One call, step by step

1. **Choose who to call.** A retailer is *due* when days since last order ÷ purchase frequency ≥ 0.8. Priority =
   due ratio (capped at 3) × typical order value × 1.2 if a cross-sell exists × share of usual SKUs in stock.
   Do-not-call retailers are never listed and a call to one is refused.
2. **Greet and verify.** The agent greets in the retailer's language and confirms it is the right shop. History is
   locked until `verify_identity(true)`; a wrong person gets nothing.
3. **Recommend.** Up to three of the retailer's own SKUs, ranked by due-ness × monthly quantity × price, only if in
   stock at *their* distributor. For an unavailable favourite it offers an in-stock substitute (same category, same
   brand first).
4. **Capture.** `search_products` returns every candidate (ambiguity such as "Parachute small bottle" is asked, never
   guessed). `set_item` validates unit, whole-number quantity and stock. Boxes and cartons are refused because the
   data has no conversion. Quantities far above the usual are double-checked. Vague requests are refused outright.
5. **Cross-sell once.** From the retailer's recorded opportunity, only if in stock, not already in the cart, and not
   after a complaint. A refusal ends it.
6. **Read back and confirm.** `get_order_summary` records the cart version; `confirm_order` is refused unless that
   exact version was read back *and* the retailer replied afterwards. Stock is re-checked at confirmation.
7. **Structured order.** `ORD-20261120-0001.json` with retailer, distributor, every line (SKU, quantity, unit, price,
   value), order value, price basis, confirmation status and time, and the retailer's own confirming words.

**Exceptions** are tools, each writing a typed event: `schedule_callback` (busy), `log_complaint` (also escalates),
`escalate_to_human` (wants a person, asks for a discount or scheme), `set_do_not_call` (opt-out, persisted),
`log_market_insight` (competitor offer, no order forced), `end_call`.

### Rules enforced in code (not in the prompt)

| Guarantee | Where |
|---|---|
| Never above the distributor's stock | checked in `set_item` and again in `confirm_order` |
| No unconfirmed order | read-back of the current cart version plus a later retailer turn |
| No guessed units | only the selling unit; litres accepted only for 1-litre packs |
| No guessed quantity | `set_item` requires `retailer_gave_exact_number`; false is refused |
| No history to the wrong person | all context and order tools locked until identity is verified |
| No call to do-not-call retailers | `CallSession` cannot be created for them |
| No action on unclear audio | speech confidence below 0.6 blocks item changes and confirmation |
| Order is never created by hanging up | `/api/calls/{id}/end` records `no_order` |

### Components

| Part | File | Role |
|---|---|---|
| Data | `agent/data.py` | Loads the workbook, joins retailers / SKUs / history / stock, data-quality report |
| Matching | `agent/catalogue.py` | Spoken and Devanagari aliases, pack sizes, returns all candidates |
| Business logic | `agent/logic.py` | Due ratio, priority, recommendations, quantity, alternatives, cross-sell |
| Call tools | `agent/session.py` | The 16 tools and every guardrail; one `CallSession` per call |
| Records | `agent/records.py` | Orders as JSON, events as JSONL; restores sold stock and opt-outs on restart |
| Conversation | `agent/llm.py` | System prompt and the tool loop; escalates safely if a turn fails |
| Model adapter | `agent/gemini.py` | Gemini over REST (free tier), model fallback on overload or daily quota |
| API and console | `server.py`, `web/index.html` | REST API with OpenAPI docs and a one-page call console |

The model provider is swappable: Gemini is the default (free); Claude is used if only `ANTHROPIC_API_KEY` is set.

### Voice

In the prototype, speech comes from the browser: Chrome's Web Speech API for listening and the browser's voices for
speaking, with a typed box as fallback. The console follows the language the agent is speaking. A production system
would use telephony with streaming Indic speech models (see `docs/`).

---

## 3. Scaling to 5 lakh retailers a day

The prototype runs one call at a time on one machine. The architecture above (model plus tools plus rules) carries
over unchanged; what changes is the infrastructure around it. Figures below are **estimates from stated assumptions**
to be replaced by pilot measurements.

### Sizing

| Driver | Assumption | Result |
|---|---|---|
| Completed conversations | 5,00,000 a day | 5 lakh calls |
| Average call length | 2.5 minutes | 12.5 lakh call-minutes a day |
| Connect rate | 60% | about 8.3 lakh dial attempts a day |
| Calling hours | 8 effective hours (480 minutes) | about **2,600** simultaneous calls on average |
| Evening peak | 40% of calls fall in the 17:00 to 19:00 window | about **5,600** at peak; provision for **7,000** sessions until a load test says otherwise |

Preferred calling windows in the data fall in four two-hour slots, and 40% of retailers prefer 17:00 to 19:00, so the
peak, not the average, sets the capacity. Offering other slots to retailers who accept them is the cheapest saving.

### What changes from the prototype

| Today | At scale |
|---|---|
| Call state held in one process | Stateless voice workers; call state in a shared store |
| Orders as local files | PostgreSQL plus an event stream with retries and dead-letter handling |
| Stock read from a snapshot, no reservation | Live distributor stock with atomic reservation, so two calls cannot oversell; idempotent order submission |
| Browser speech, one retailer at a time | Telephony (SIP or an Indian CPaaS) with spoken barge-in and number pools; streaming Indic speech models chosen per language |
| One free-tier model | Reserved model capacity, fallback providers, prompt caching, a small fast model for routine turns |
| Callbacks recorded only | A dialler queue that honours callbacks, calling windows and do-not-call, and skips retailers already called that day |
| No authentication | Authentication, roles, audit logs, encryption |

### Proposed production stack

| Layer | Technology (proposed) |
|---|---|
| Scheduler and dial queue | Python service with PostgreSQL; Kafka (or SQS), rate-limited per window and number pool |
| Telephony | Indian CPaaS over SIP (Exotel, Knowlarity or Twilio), number pools, consent and recording notice |
| Voice workers | LiveKit Agents or Pipecat on Kubernetes; stateless pods; VAD and barge-in |
| Speech | Streaming STT and TTS routed per language (Sarvam, Google, or self-hosted Whisper on GPU) |
| Agent | The 16 tools and rules from this repo behind an LLM gateway (LiteLLM): small fast model, prompt caching, fallback provider |
| State and data | Redis for call state and locks; PostgreSQL (HA, partitioned) for orders and events; object storage for recordings; outbox pattern into Kafka |
| Integration | API gateway to the distributor system: live stock, stock reservation with expiry, idempotent order submission |
| Platform | Kubernetes with KEDA autoscaling, Terraform, Argo CD, Vault, OIDC, two Indian regions |
| Observability | OpenTelemetry, Prometheus, Grafana, Loki |

How each bottleneck is handled (concurrency, telephony channels, about 560 model requests a second at peak, speech
streams, stock races, call state, reliability) is in `docs/Vyapaar_Vaani_Scalability_Approach.pdf`.

### Staged rollout

| Stage | Volume | Languages | Added | Exit gate |
|---|---|---|---|---|
| 1. Pilot | 1 distributor, about 500 calls a day | Hindi, English | Real telephony, live stock, human review of every call, a control group of human-called retailers | Order accuracy 99%+; complaints no worse than the human baseline |
| 2. State | about 10,000 a day | add the state's regional language | Dialler queue, autoscaled workers, Postgres, monitoring and alerts | Cost per order and conversion on target; stable latency |
| 3. Region | about 1 lakh a day | 3 to 5 per region | Multiple speech and telephony providers, per-language quality dashboards, failover | Failover tested; quality gate met for every live language |
| 4. National | 5 lakh a day | all ten that pass their gates | Reserved model capacity, multi-zone deployment, staggered scheduling | Load test at 7,000 concurrent calls; sampled human QA continues |

### Geographies and languages

- **Unit of rollout is the distributor,** because stock, price list and order submission are per distributor. The
  sample data already carries state, language and distributor (15 states, 10 distributors, 10 languages).
- **Language waves.** Wave 1: Hindi and English (30 of the 100 sample retailers are Hindi). Wave 2: Tamil, Telugu,
  Marathi, Gujarati, Bengali, added one at a time after a native-speaker test set passes. Wave 3: Kannada, Malayalam,
  Odia, Assamese, where speech coverage is weakest: benchmark first, ask before switching language, and offer a human
  callback.
- **Per-language gate before go-live:** speech accuracy on shop-floor audio, number and SKU recognition, order
  accuracy in test calls, and native-speaker review of tone.

### Cost and commercial view

- Model choice is the biggest cost lever. With illustrative list prices, a call costs roughly Rs 7 (small model) to
  Rs 19 (large model, no caching), against about Rs 19 for a human call at 50 calls per person per day. A large model
  without caching can cost as much as a human; the case rests on a small model or heavy caching, and on shorter calls.
- Impact is measured in a pilot against a human-called control group: engagement (connected / attempted), productivity
  (calls per person), order conversion, average order value, assortment penetration and cost per confirmed order.
- The Solution PDF in `docs/` has the full assumptions, the average-order-value scenarios and a sensitivity table.

### Controls that make scale safe

Compliance (consent, DND and TRAI rules, AI disclosure, call-recording notice, data protection), human handover in the
call and a stop switch per language or region, monitoring (conversion, latency, tool errors, escalation rate, cost per
order, by language), and fallbacks (a second speech and model provider; a callback when a provider fails).
Rules stay in code and are regression-tested on every change, so scaling the model does not scale the risk.

---

## 4. Run it

### Setup
```bash
cd "Vyapaar Vaani"
python3 -m venv .venv                      # once
.venv/bin/pip install -r requirements.txt
cp .env.example .env                       # then paste a free key after GEMINI_API_KEY=
```
Get a free key at <https://aistudio.google.com/apikey>. Keep it in `.env` only; `.env` is git-ignored. Use the
project's `.venv` (a broken global FastAPI install can fail with `No module named 'annotated_doc'`).

### Call console
```bash
.venv/bin/python server.py                 # open http://127.0.0.1:8000 in Google Chrome
```
Pick a retailer (try **R039 Anand Stores**, Hindi, due now), press **Start call**, then talk or type. The **Scenario
coach** has ready-made lines for the challenge scenarios. The **Operations** tab shows orders, events, KPIs and the
call list. Do-not-call retailers (R001, R025, R082) cannot be called.

### Text mode
```bash
.venv/bin/python -m agent.chat --list      # who to call, by priority
.venv/bin/python -m agent.chat R039
```

### Outputs
Orders: `output/orders/*.json`. Events: `output/events.jsonl`. Download all orders as CSV from `/api/orders.csv`.

### API
`GET /api/retailers`, `GET /api/retailers/{id}/plan`, `POST /api/calls`, `POST /api/calls/{id}/turns`,
`POST /api/calls/{id}/end`, `GET /api/orders`, `GET /api/orders.csv`, `GET /api/events`. Interactive docs at `/docs`.

---

## 5. Tests

```bash
.venv/bin/python -m pytest -q              # 111 unit tests, no API key needed
```
They cover the data (every retailer), business rules, all 16 tools and their error paths, the order and confirmation
gates, record persistence, the model loop's failure handling, the Gemini adapter, and every HTTP endpoint.

**Live scenarios.** Runs the 19 workbook scenarios (CS01 to CS19) against the real model with a scripted retailer and
checks the recorded state (orders, events, cart), not the wording:
```bash
.venv/bin/python -m scripts.live_scenarios            # all
.venv/bin/python -m scripts.live_scenarios CS03 CS07  # some
```
Transcripts go to `output/live/`. It uses free-tier quota (about 15 requests per scenario). The six challenge
surprise cases map to CS02 to CS07 and CS09 (Hindi to English, out of stock, complaint, quantity change, boxes vs
pieces, refuses but accepts a callback).

**Browser check.** `scripts/ui_check.py` drives the console in headless Chrome with a scripted model
(needs `requirements-dev.txt`).

---

## 6. Data notes

- Workbook: 100 retailers, 20 SKUs, 1,000 purchase rows, 200 distributor-stock rows, 19 scenarios.
  The workbook's own README says 100 inventory rows and 20 scenarios; the sheets contain 200 and 19, so the data wins.
- Fixed simulation date: **20 November 2026**, which makes days-since-last-order reproducible.
- Stock is always read from the retailer's own distributor. Price is `Distributor_Billing_Price_INR`.
- No box or case conversion exists, so the agent never converts one.
- Three retailers are do-not-call, including R001 (the brief's sample "Sharma Traders").

---

## 7. Documents

| File | What |
|---|---|
| `docs/Vyapaar_Vaani_Solution_Presentation.pptx` / `.pdf` | 5 slides: problem, call flow, architecture, stack, integrations |
| `docs/Vyapaar_Vaani_Scalability_Approach.pptx` / `.pdf` | 3 slides: pilot to 5 lakh retailers, geographies and languages |
| `docs/Marico_AI_Telecalling_Plan.pdf` | Problem statement, architecture and phase-wise plan |
| `docs/Vyapaar_Vaani_Solution.pdf` | Deliverables B to E: architecture, business logic, business impact, roadmap |

The generators are `docs/build_*.py` (they need `requirements-dev.txt`).

---

## 8. Project layout

```
agent/      data, matching, business rules, call tools, records, model loop and adapters
server.py   call console and order API
web/        one-page console (plain HTML and JavaScript)
tests/      111 unit tests
scripts/    live scenario runner, browser check
data/       synthetic workbook
docs/       decks, PDFs and their generators
```

## 9. Status and limits

**Working and tested:** data layer, business rules, all tools and guardrails, conversation loop, call console, order
API, all 19 workbook scenarios on the live model (Gemini free tier), 111 unit tests, browser check.

**Known limits of the prototype:**
- The free Gemini tier has daily and demand limits; the client falls back to another Gemini model, but a
  production system needs a paid model.
- State is in one process: sessions are lost on restart, stock is not reserved across processes, and there is no
  idempotency key on order creation.
- The console and API have no authentication and listen on `127.0.0.1` only.
- Orders are files, not a database or a distributor system.
- Automatic dialling of callbacks is not built; callbacks are recorded for the sales team.

**Next (production):** live distributor integration with stock reservation, telephony with streaming Indic speech,
per-language quality gates, authentication, monitoring, and a consented pilot. See the scalability deck.
