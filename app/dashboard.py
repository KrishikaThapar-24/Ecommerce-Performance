from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"outputs"
st.set_page_config(page_title="Olist Performance Intelligence",layout="wide")
st.title("E-commerce Performance Intelligence")
st.caption("Olist Brazilian E-Commerce | Executive KPI, category, region and seller reporting")
required=["gold_monthly_kpis.csv","gold_category_kpis.csv","gold_region_kpis.csv",
          "gold_seller_scorecard.csv","data_quality_report.csv","monthly_gms_forecast.csv"]
missing=[f for f in required if not (OUT/f).exists()]
if missing:
    st.warning("Run `python scripts/run_pipeline.py` after adding the Olist CSV files to data/raw/.")
    st.stop()
monthly,category,region,seller,quality,forecast=[pd.read_csv(OUT/f) for f in required]
monthly["month"]=pd.to_datetime(monthly.month)
forecast["month"]=pd.to_datetime(forecast.month)
c1,c2,c3,c4=st.columns(4)
gms=monthly.gms_brl.sum()
orders=monthly.orders.sum()
c1.metric("GMS",f"R$ {gms:,.0f}")
c2.metric("Orders",f"{orders:,.0f}")
c3.metric("AOV",f"R$ {gms/orders:,.2f}" if orders else "—")
delivered=monthly.delivered_orders.sum()
late=monthly.late_orders.sum()
c4.metric("Late delivery",f"{late/delivered:.1%}" if delivered else "—")
st.subheader("Monthly performance")
fig=px.line(monthly,x="month",y="gms_brl",markers=True,title="Monthly GMS (BRL)")
st.plotly_chart(fig,use_container_width=True)
left,right=st.columns(2)
with left:
    st.subheader("Top categories")
    st.plotly_chart(px.bar(category.head(12),x="gms_brl",y="category",orientation="h"),use_container_width=True)
with right:
    st.subheader("Regional performance")
    st.plotly_chart(px.bar(region.head(12),x="gms_brl",y="state"),use_container_width=True)
st.subheader("Seller scorecard")
st.dataframe(seller[["seller_id","seller_state","gms_brl","target_gms_brl","attainment_pct",
                     "late_delivery_rate","review_score","rag_status"]],use_container_width=True)
st.subheader("Monthly GMS forecast")
fc=forecast.groupby("month",as_index=False).forecast_gms_brl.sum()
st.plotly_chart(px.bar(fc,x="month",y="forecast_gms_brl"),use_container_width=True)
st.subheader("Data health")
st.dataframe(quality,use_container_width=True)
