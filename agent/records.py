"""Persist orders and call events as files a distributor system can pick up."""
import json
from datetime import datetime
from pathlib import Path

from .data import AS_OF, Store

OUTPUT = Path(__file__).resolve().parent.parent / "output"


def now() -> str:
    """Simulation date (the data snapshot) with the real clock time."""
    return f"{AS_OF.isoformat()}T{datetime.now():%H:%M:%S}+05:30"


class Records:
    def __init__(self, folder: Path = OUTPUT):
        self.orders_dir = folder / "orders"
        self.events_file = folder / "events.jsonl"
        self.orders_dir.mkdir(parents=True, exist_ok=True)

    def orders(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted(self.orders_dir.glob("*.json"))]

    def events(self) -> list[dict]:
        if not self.events_file.exists():
            return []
        return [json.loads(line) for line in self.events_file.read_text().splitlines() if line]

    def save_order(self, order: dict) -> dict:
        order = {"order_id": f"ORD-{AS_OF:%Y%m%d}-{len(self.orders()) + 1:04d}", **order}
        (self.orders_dir / f"{order['order_id']}.json").write_text(
            json.dumps(order, indent=2, ensure_ascii=False))
        return order

    def add_event(self, event: dict) -> None:
        with self.events_file.open("a") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def apply(self, store: Store) -> Store:
        """Carry do-not-call flags and sold stock into a freshly loaded workbook."""
        for e in self.events():
            if e["type"] == "do_not_call":
                store.retailers[e["retailer_id"]]["Do_Not_Call_Flag"] = "Yes"
        for order in self.orders():
            for line in order["lines"]:
                key = (order["distributor_id"], line["sku_id"])
                store.stock[key] = max(0, store.stock[key] - line["qty_units"])
        return store
