"""Web server: the call console and the order-integration API.   python3 server.py  ->  http://127.0.0.1:8000"""
import csv
import io
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from agent import data, logic
from agent.llm import Agent, load_env, provider
from agent.records import OUTPUT, Records
from agent.session import CallSession

WEB = Path(__file__).parent / "web"


class NewCall(BaseModel):
    retailer_id: str


class Turn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    confidence: float = Field(1.0, ge=0, le=1)


def create_app(output: Path = OUTPUT, client=None) -> FastAPI:
    load_env()
    records = Records(output)
    store = records.apply(data.load())
    calls: dict[str, Agent] = {}
    lock = threading.Lock()   # one turn at a time: stock and order numbers are shared
    app = FastAPI(title="Vyapaar Vaani", description="Call console and order-integration API (synthetic data)")

    def state(agent: Agent) -> dict:
        s = agent.session
        return {"call_id": s.call_id, "verified": s.verified, "cart": s.cart_view(), "order": s.order,
                "events": s.events, "outcome": s.outcome, "trace": agent.trace}

    def speak(agent: Agent, action) -> dict:
        try:
            return {"say": action(), **state(agent)}
        except Exception as exc:   # show the operator why the model call failed
            raise HTTPException(502, f"The AI model call failed: {exc}") from exc

    def find(call_id: str) -> Agent:
        if call_id not in calls:
            raise HTTPException(404, "unknown call; start a new one")
        return calls[call_id]

    @app.get("/")
    def page():
        return FileResponse(WEB / "index.html")

    @app.get("/api/status")
    def status():
        return {"model_ready": client is not None or provider() is not None}

    @app.get("/api/retailers")
    def retailers():
        rows = [{**logic.priority(store, rid), "city": r["City"], "distributor_id": r["Distributor_ID"]}
                for rid, r in store.retailers.items()]
        return sorted(rows, key=lambda x: (x["do_not_call"], not x["due"], -x["score"]))

    @app.get("/api/retailers/{retailer_id}/plan")
    def plan(retailer_id: str):
        if retailer_id not in store.retailers:
            raise HTTPException(404, "unknown retailer")
        return {**logic.recommendations(store, retailer_id), "cross_sell": logic.cross_sell(store, retailer_id)}

    @app.post("/api/calls")
    def start(body: NewCall):
        with lock:
            try:
                agent = Agent(CallSession(store, records, body.retailer_id), client=client)
            except PermissionError as exc:
                raise HTTPException(403, str(exc)) from exc
            except KeyError as exc:
                raise HTTPException(404, "unknown retailer") from exc
            except Exception as exc:
                raise HTTPException(502, f"Could not start the AI model: {exc}") from exc
            response = speak(agent, agent.start)
            calls[agent.session.call_id] = agent
            return response

    @app.post("/api/calls/{call_id}/turns")
    def turn(call_id: str, body: Turn):
        with lock:
            agent = find(call_id)
            if agent.session.outcome:
                raise HTTPException(409, "this call has ended")
            return speak(agent, lambda: agent.reply(body.text, body.confidence))

    @app.post("/api/calls/{call_id}/end")
    def hang_up(call_id: str):
        with lock:
            agent = find(call_id)
            if not agent.session.outcome:
                agent.session.end_call("no_order")   # an unconfirmed cart is never turned into an order
            agent.trace = []
            return state(agent)

    @app.get("/api/orders")
    def orders():
        return records.orders()

    @app.get("/api/orders.csv", response_class=PlainTextResponse)
    def orders_csv():
        out = io.StringIO()
        cols = ["order_id", "retailer_id", "distributor_id", "sku_id", "qty_units", "unit_price_inr",
                "line_value_inr", "confirmation_status", "confirmed_at"]
        writer = csv.DictWriter(out, cols, extrasaction="ignore")
        writer.writeheader()
        for order in records.orders():
            for line in order["lines"]:
                writer.writerow({**order, **line})
        return PlainTextResponse(out.getvalue(), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=orders.csv"})

    @app.get("/api/events")
    def events():
        return records.events()

    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
