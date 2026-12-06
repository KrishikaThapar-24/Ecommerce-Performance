# Power BI build guide
1. Run the Python pipeline first.
2. Import `gold_monthly_kpis.csv`, `gold_category_kpis.csv`, `gold_region_kpis.csv`, `gold_seller_scorecard.csv`, and `data_quality_report.csv`.
3. Set date types for month fields and decimal types for BRL metrics.
4. Create a date table and relate it to monthly KPI and forecast month columns if building a combined model.
5. Build four report pages: Executive Overview, Category & Region, Seller Scorecard, Data Health.
6. Add the measures from `measures.dax`.
7. Use conditional formatting on seller `rag_status` (GREEN/AMBER/RED).
8. Save as `Olist_Performance_Dashboard.pbix` locally and commit only if your repository policy permits.

The `.pbix` is a Power BI Desktop artifact and must be saved from Power BI Desktop; the project supplies the clean Gold datasets and DAX measures.
