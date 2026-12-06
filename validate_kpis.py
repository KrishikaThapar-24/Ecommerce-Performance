
import pandas as pd
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"

cfg = json.loads(
    (ROOT / "config" / "targets.json").read_text()
)

orders = pd.read_csv(RAW / "olist_orders_dataset.csv")
items = pd.read_csv(RAW / "olist_order_items_dataset.csv")

monthly = pd.read_csv(OUT / "gold_monthly_kpis.csv")
category = pd.read_csv(OUT / "gold_category_kpis.csv")
region = pd.read_csv(OUT / "gold_region_kpis.csv")
seller = pd.read_csv(OUT / "gold_seller_scorecard.csv")

eligible = orders[
    orders["order_status"].isin(
        cfg["eligible_order_statuses"]
    )
].copy()

valid_items = items.merge(
    eligible[["order_id"]],
    on="order_id",
    how="inner"
)

raw_gms = valid_items["price"].sum()

print("\n===== KPI RECONCILIATION =====")

print(f"Raw GMS:       {raw_gms:,.2f}")
print(f"Monthly GMS:   {monthly['gms_brl'].sum():,.2f}")
print(f"Category GMS:  {category['gms_brl'].sum():,.2f}")
print(f"Region GMS:    {region['gms_brl'].sum():,.2f}")
print(f"Seller GMS:    {seller['gms_brl'].sum():,.2f}")

print("\n===== RECONCILIATION STATUS =====")

for name, value in {
    "Monthly": monthly["gms_brl"].sum(),
    "Category": category["gms_brl"].sum(),
    "Region": region["gms_brl"].sum(),
    "Seller": seller["gms_brl"].sum()
}.items():

    passed = abs(raw_gms - value) < 0.01

    print(
        f"{name}: {'PASS' if passed else 'FAIL'}"
    )

print("\nEligible order count:", eligible["order_id"].nunique())
print("Reported order count:", int(monthly["orders"].sum()))
