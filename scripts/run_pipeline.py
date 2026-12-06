from pathlib import Path
import json, sys, warnings
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"
CFG = json.loads((ROOT / "config" / "targets.json").read_text(encoding="utf-8"))
OUT.mkdir(exist_ok=True)

REQUIRED = {
 "orders":"olist_orders_dataset.csv", "items":"olist_order_items_dataset.csv",
 "customers":"olist_customers_dataset.csv", "payments":"olist_order_payments_dataset.csv",
 "reviews":"olist_order_reviews_dataset.csv", "products":"olist_products_dataset.csv",
 "sellers":"olist_sellers_dataset.csv", "geolocation":"olist_geolocation_dataset.csv",
 "translation":"product_category_name_translation.csv"
}

def load_data():
    missing = [f for f in REQUIRED.values() if not (RAW/f).exists()]
    if missing:
        raise FileNotFoundError("Missing source CSVs in data/raw/: " + ", ".join(missing) +
          "\nDownload the Olist dataset from Kaggle and extract all CSVs into data/raw/.")
    data = {}
    for key, filename in REQUIRED.items():
        data[key] = pd.read_csv(RAW/filename, low_memory=False)
    return data

def quality_checks(d):
    checks = []
    def add(name, passed, observed, expected, severity="ERROR"):
        checks.append({"check":name,"status":"PASS" if passed else "FAIL",
                       "observed":str(observed),"expected":str(expected),"severity":severity})
    expected_keys = {
    "orders": ("order_id",),
    "customers": ("customer_id",),
    "items": ("order_id", "order_item_id"),
    "payments": ("order_id", "payment_sequential"),
    "reviews": ("review_id", "order_id"),
    "products": ("product_id",),
    "sellers": ("seller_id",),
    "translation": ("product_category_name",)
    }
    for table, cols in expected_keys.items():
        df=d[table]
        add(f"{table}: null primary key", not df[list(cols)].isna().any().any(),
            int(df[list(cols)].isna().any(axis=1).sum()), 0)
        add(f"{table}: duplicate key", not df.duplicated(list(cols)).any(),
            int(df.duplicated(list(cols)).sum()), 0)
    add("items: orphan order IDs", d["items"].order_id.isin(d["orders"].order_id).all(),
        int((~d["items"].order_id.isin(d["orders"].order_id)).sum()), 0)
    add("items: orphan product IDs", d["items"].product_id.isin(d["products"].product_id).all(),
        int((~d["items"].product_id.isin(d["products"].product_id)).sum()), 0)
    add("items: orphan seller IDs", d["items"].seller_id.isin(d["sellers"].seller_id).all(),
        int((~d["items"].seller_id.isin(d["sellers"].seller_id)).sum()), 0)
    add("orders: orphan customer IDs", d["orders"].customer_id.isin(d["customers"].customer_id).all(),
        int((~d["orders"].customer_id.isin(d["customers"].customer_id)).sum()), 0)
    add("items: negative price", (pd.to_numeric(d["items"].price,errors="coerce") >= 0).all(),
        int((pd.to_numeric(d["items"].price,errors="coerce") < 0).sum()), 0)
    return pd.DataFrame(checks)

def build_marts(d):
    orders=d["orders"].copy()
    items=d["items"].copy()
    for c in ["order_purchase_timestamp","order_delivered_customer_date","order_estimated_delivery_date"]:
        orders[c]=pd.to_datetime(orders[c], errors="coerce")
    items["price"]=pd.to_numeric(items.price,errors="coerce").fillna(0)
    items["freight_value"]=pd.to_numeric(items.freight_value,errors="coerce").fillna(0)
    orders=orders.merge(d["customers"][["customer_id","customer_state","customer_city"]],on="customer_id",how="left")
    # Item-grain aggregation prevents payment/review joins from multiplying GMS.
    eligible=orders[orders.order_status.isin(CFG["eligible_order_statuses"]) &
                    orders.order_purchase_timestamp.notna()].copy()
    item_enriched=items.merge(d["products"][["product_id","product_category_name"]],on="product_id",how="left")
    item_enriched=item_enriched.merge(d["translation"],on="product_category_name",how="left")
    item_enriched["category"]=item_enriched["product_category_name_english"].fillna(
        item_enriched["product_category_name"]).fillna("unknown")
    item_enriched=item_enriched.merge(d["sellers"][["seller_id","seller_state"]],on="seller_id",how="left")
    item_enriched=item_enriched.merge(eligible[["order_id","order_purchase_timestamp","customer_state",
                                                 "order_status","order_delivered_customer_date",
                                                 "order_estimated_delivery_date"]],on="order_id",how="inner")
    item_enriched["month"]=item_enriched.order_purchase_timestamp.dt.to_period("M").dt.to_timestamp()
    item_enriched["late_delivery"]=(
      item_enriched.order_delivered_customer_date.notna() &
      item_enriched.order_estimated_delivery_date.notna() &
      (item_enriched.order_delivered_customer_date > item_enriched.order_estimated_delivery_date)
    )
    # One row per order for delivery/review metrics.
    order_metrics=eligible.copy()
    order_metrics["month"]=order_metrics.order_purchase_timestamp.dt.to_period("M").dt.to_timestamp()
    order_metrics["is_delivered"]=order_metrics.order_status.eq("delivered")
    order_metrics["late_delivery"]=(
      order_metrics.is_delivered & order_metrics.order_delivered_customer_date.notna() &
      order_metrics.order_estimated_delivery_date.notna() &
      (order_metrics.order_delivered_customer_date > order_metrics.order_estimated_delivery_date))
    rev=d["reviews"].copy()
    rev["review_score"]=pd.to_numeric(rev.review_score,errors="coerce")
    rev_order=rev.groupby("order_id",as_index=False).review_score.mean()
    order_metrics=order_metrics.merge(rev_order,on="order_id",how="left")
    monthly_items=item_enriched.groupby("month",as_index=False).agg(
      gms_brl=("price","sum"), item_count=("order_item_id","count"),
      freight_brl=("freight_value","sum"))
    monthly_orders=order_metrics.groupby("month",as_index=False).agg(
      orders=("order_id","nunique"), delivered_orders=("is_delivered","sum"),
      late_orders=("late_delivery","sum"), review_score=("review_score","mean"))
    monthly=monthly_items.merge(monthly_orders,on="month",how="outer").fillna(
      {"gms_brl":0,"item_count":0,"freight_brl":0,"orders":0,"delivered_orders":0,"late_orders":0})
    monthly["aov_brl"]=np.where(monthly.orders>0,monthly.gms_brl/monthly.orders,np.nan)
    monthly["late_delivery_rate"]=np.where(monthly.delivered_orders>0,
      monthly.late_orders/monthly.delivered_orders,np.nan)
    monthly=monthly.sort_values("month")

    category=item_enriched.groupby("category",as_index=False).agg(
      gms_brl=("price","sum"),items=("order_item_id","count"),sellers=("seller_id","nunique"))
    category=category.sort_values("gms_brl",ascending=False)
    region=item_enriched.groupby("customer_state",as_index=False).agg(
      gms_brl=("price","sum"),items=("order_item_id","count"),sellers=("seller_id","nunique"))
    region=region.rename(columns={"customer_state":"state"}).sort_values("gms_brl",ascending=False)

    seller=item_enriched.groupby("seller_id",as_index=False).agg(
      gms_brl=("price","sum"),items=("order_item_id","count"),
      late_item_lines=("late_delivery","sum"))
    seller["late_delivery_rate"] = (
        seller["late_item_lines"] / seller["items"].replace(0, np.nan)
    )
    seller=seller.merge(d["sellers"][["seller_id","seller_state"]],on="seller_id",how="left")
    # Seller review score is based on order-level review scores for orders containing seller items.
    seller_orders=item_enriched[["seller_id","order_id"]].drop_duplicates().merge(
      rev_order,on="order_id",how="left").groupby("seller_id",as_index=False).review_score.mean()
    seller=seller.merge(seller_orders,on="seller_id",how="left")
    target=float(CFG["seller_gms_target_brl"])
    seller["target_gms_brl"]=target
    seller["attainment_pct"]=seller.gms_brl/target
    seller["rag_status"]=np.select(
      [seller.attainment_pct>=1,
       (seller.attainment_pct>=0.75) & (seller.late_delivery_rate<=CFG["seller_late_delivery_rate_max"])],
      ["GREEN","AMBER"],default="RED")
    seller=seller.sort_values("gms_brl",ascending=False)
    return monthly,category,region,seller

def forecast(monthly, category, d):
    horizon=int(CFG["forecast_months"])
    # Forecast monthly total and category-level GMS from the underlying item-level fact.
    item=d["items"].copy()
    orders=d["orders"][["order_id","order_purchase_timestamp","order_status"]].copy()
    orders["order_purchase_timestamp"]=pd.to_datetime(orders.order_purchase_timestamp,errors="coerce")
    orders=orders[orders.order_status.isin(CFG["eligible_order_statuses"])]
    products=d["products"][["product_id","product_category_name"]]
    trans=d["translation"]
    x=item.merge(products,on="product_id",how="left").merge(trans,on="product_category_name",how="left")
    x["category"]=x.product_category_name_english.fillna(x.product_category_name).fillna("unknown")
    x=x.merge(orders,on="order_id",how="inner")
    x["month"]=x.order_purchase_timestamp.dt.to_period("M").dt.to_timestamp()
    x["price"]=pd.to_numeric(x.price,errors="coerce").fillna(0)
    rows=[]
    def fit_predict(series):
        series=series.asfreq("MS").fillna(0)
        if len(series)>=18 and series.sum()>0:
            try:
                from statsmodels.tsa.holtwinters import ExponentialSmoothing
                model=ExponentialSmoothing(series,trend="add",seasonal="add",
                    seasonal_periods=12, initialization_method="estimated").fit(optimized=True)
                pred=model.forecast(horizon)
                method="ETS additive trend + seasonality"
            except Exception:
                pred=pd.Series([series.tail(3).mean()]*horizon,
                    index=pd.date_range(series.index.max()+pd.offsets.MonthBegin(1),periods=horizon,freq="MS"))
                method="3-month moving-average fallback"
        else:
            avg=series.tail(min(3,len(series))).mean() if len(series) else 0
            start=(series.index.max()+pd.offsets.MonthBegin(1)) if len(series) else pd.Timestamp.today().to_period("M").to_timestamp()
            pred=pd.Series([avg]*horizon,index=pd.date_range(start,periods=horizon,freq="MS"))
            method="3-month moving-average fallback (short history)"
        return pred.clip(lower=0),method
    for cat, grp in x.groupby("category"):
        s=grp.groupby("month").price.sum().sort_index()
        if s.empty: continue
        pred,method=fit_predict(s)
        for dt,val in pred.items():
            rows.append({"category":cat,"month":dt,"forecast_gms_brl":float(val),"method":method})
    return pd.DataFrame(rows)

def write_reports(monthly,category,region,seller,quality,forecast_df):
    tables={"Monthly KPIs":monthly,"Category KPIs":category,"Region KPIs":region,
            "Seller Scorecard":seller,"Data Quality":quality,"GMS Forecast":forecast_df}
    with pd.ExcelWriter(OUT/"executive_report.xlsx",engine="openpyxl") as writer:
        for name,df in tables.items():
            df.to_excel(writer,sheet_name=name,index=False)
            ws=writer.sheets[name]
            ws.freeze_panes="A2"
            ws.auto_filter.ref=ws.dimensions
            for col in ws.columns:
                letter=col[0].column_letter
                width=min(max(max(len(str(c.value or "")) for c in col)+2,12),34)
                ws.column_dimensions[letter].width=width
    # PPT deck contains actual calculated figures and clearly labels the period.
    from pptx import Presentation
    from pptx.util import Inches,Pt
    from pptx.dml.color import RGBColor
    prs=Presentation()
    def slide(title, bullets):
        s=prs.slides.add_slide(prs.slide_layouts[5])
        s.shapes.title.text=title
        box=s.shapes.add_textbox(Inches(.8), Inches(1.5), Inches(8.5), Inches(5.2))
        tf=box.text_frame
        for i,b in enumerate(bullets):
            p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
            p.text=str(b); p.font.size=Pt(22); p.space_after=Pt(14)
    total=float(monthly.gms_brl.sum()) if not monthly.empty else 0
    orders=int(monthly.orders.sum()) if not monthly.empty else 0
    aov=total/orders if orders else 0
    late=float(monthly.late_orders.sum()/monthly.delivered_orders.sum()) if monthly.delivered_orders.sum() else 0
    period=(f"{monthly.month.min():%b %Y} – {monthly.month.max():%b %Y}" if not monthly.empty else "No data")
    slide("E-commerce Performance | Executive Review",
          [f"Reporting period: {period}", "Source: Olist Brazilian E-Commerce Public Dataset",
           "All figures below are calculated from the locally supplied source CSVs."])
    slide("Executive KPI Snapshot",
          [f"GMS: R$ {total:,.0f}",f"Eligible orders: {orders:,}",f"AOV: R$ {aov:,.2f}",
           f"Late delivery rate: {late:.1%}"])
    topcat=category.head(5)
    slide("Category Performance", [f"{r.category}: R$ {r.gms_brl:,.0f} GMS" for r in topcat.itertuples()] or ["No category data"])
    topreg=region.head(5)
    slide("Regional Performance", [f"{r.state}: R$ {r.gms_brl:,.0f} GMS" for r in topreg.itertuples()] or ["No regional data"])
    red=int((seller.rag_status=="RED").sum()) if not seller.empty else 0
    amber=int((seller.rag_status=="AMBER").sum()) if not seller.empty else 0
    green=int((seller.rag_status=="GREEN").sum()) if not seller.empty else 0
    slide("Seller Scorecard", [f"Green: {green} | Amber: {amber} | Red: {red}",
          f"Configured seller GMS target: R$ {CFG['seller_gms_target_brl']:,.0f}",
          "Targets are configurable planning assumptions, not Olist historical targets."])
    next3=forecast_df.groupby("month",as_index=False).forecast_gms_brl.sum().sort_values("month").head(3)
    slide("GMS Forecast & Recommendations",
          [f"{r.month:%b %Y}: R$ {r.forecast_gms_brl:,.0f}" for r in next3.itertuples()] +
          ["Validate forecast error against a holdout period before using targets.",
           "Prioritise categories with high GMS and review delivery/service drivers."])
    prs.save(OUT/"executive_summary.pptx")

def main():
    d=load_data()
    quality=quality_checks(d)
    monthly,category,region,seller=build_marts(d)
    forecast_df=forecast(monthly,category,d)
    monthly.to_csv(OUT/"gold_monthly_kpis.csv",index=False)
    category.to_csv(OUT/"gold_category_kpis.csv",index=False)
    region.to_csv(OUT/"gold_region_kpis.csv",index=False)
    seller.to_csv(OUT/"gold_seller_scorecard.csv",index=False)
    quality.to_csv(OUT/"data_quality_report.csv",index=False)
    forecast_df.to_csv(OUT/"monthly_gms_forecast.csv",index=False)
    write_reports(monthly,category,region,seller,quality,forecast_df)
    summary={"status":"SUCCESS","source_rows":{k:int(len(v)) for k,v in d.items()},
             "quality_passed":int((quality.status=="PASS").sum()),
             "quality_failed":int((quality.status=="FAIL").sum()),
             "gms_brl":float(monthly.gms_brl.sum()),"orders":int(monthly.orders.sum())}
    (OUT/"pipeline_run.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))
    if (quality.status=="FAIL").any():
        print("WARNING: one or more data-quality checks failed; inspect outputs/data_quality_report.csv")

if __name__=="__main__":
    main()
