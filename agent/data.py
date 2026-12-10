"""Load the synthetic workbook into typed lookups. The only module that reads Excel."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

WORKBOOK = Path(__file__).resolve().parent.parent / "data" / "Marico_Synthetic_Data.xlsx"
# Order_Date + Days_Since_Last_Order and inventory Last_Updated all resolve to this day.
AS_OF = date(2026, 11, 20)


@dataclass
class Store:
    retailers: dict   # retailer_id -> master + preference fields
    products: dict    # sku_id -> product fields
    history: dict     # retailer_id -> list of purchase rows
    stock: dict       # (distributor_id, sku_id) -> units (mutable: reduced on confirmed orders)
    scenarios: list

    def stock_for(self, retailer_id: str, sku_id: str) -> int:
        """Stock is always read from the retailer's own distributor."""
        return self.stock.get((self.retailers[retailer_id]["Distributor_ID"], sku_id), 0)


def load(path: Path = WORKBOOK) -> Store:
    x = pd.read_excel(path, sheet_name=None)
    rec = lambda name: x[name].to_dict("records")

    prefs = {r["Retailer_ID"]: r for r in rec("Retailer_Preferences")}
    retailers = {r["Retailer_ID"]: {**prefs[r["Retailer_ID"]], **r} for r in rec("Retailer_Master")}
    products = {p["SKU_ID"]: p for p in rec("Product_Master")}
    history = {rid: [] for rid in retailers}
    for row in rec("Purchase_History"):
        history[row["Retailer_ID"]].append(row)
    stock = {(r["Distributor_ID"], r["SKU_ID"]): int(r["Available_Stock_Units"])
             for r in rec("Distributor_Inventory")}
    return Store(retailers, products, history, stock, rec("Call_Scenarios"))


def quality_report(s: Store) -> list[str]:
    """Referential and consistency checks on the workbook."""
    issues = []
    for rid, r in s.retailers.items():
        missing = [k for k in s.products if (r["Distributor_ID"], k) not in s.stock]
        if missing:
            issues.append(f"{rid}: no inventory rows for {missing}")
        for h in s.history[rid]:
            if h["SKU_ID"] not in s.products:
                issues.append(f"{rid}: unknown SKU {h['SKU_ID']}")
            gap = (AS_OF - date.fromisoformat(str(h["Order_Date"])[:10])).days
            if gap != h["Days_Since_Last_Order"]:
                issues.append(f"{h['Transaction_ID']}: days-since does not match order date")
    if len(s.stock) != 100:
        issues.append(f"README states 100 inventory rows; found {len(s.stock)}")
    if len(s.scenarios) != 20:
        issues.append(f"README states 20 scenarios; found {len(s.scenarios)}")
    dnc = [rid for rid, r in s.retailers.items() if r["Do_Not_Call_Flag"] == "Yes"]
    issues.append(f"Do-not-call retailers excluded from calling: {dnc}")
    return issues
