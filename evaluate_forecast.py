
import pandas as pd
import numpy as np
from pathlib import Path
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"

orders = pd.read_csv(RAW / "olist_orders_dataset.csv")
items = pd.read_csv(RAW / "olist_order_items_dataset.csv")

# 1. Prepare data
orders["order_purchase_timestamp"] = pd.to_datetime(
    orders["order_purchase_timestamp"], errors="coerce"
)

eligible_statuses = [
    "delivered", "shipped", "invoiced",
    "processing", "approved"
]

orders = orders[
    orders["order_status"].isin(eligible_statuses)
    & orders["order_purchase_timestamp"].notna()
].copy()

data = items.merge(
    orders[["order_id", "order_purchase_timestamp"]],
    on="order_id",
    how="inner"
)

data["month"] = (
    data["order_purchase_timestamp"]
    .dt.to_period("M")
    .dt.to_timestamp()
)

# 2. Aggregate monthly GMS
monthly = (
    data.groupby("month")["price"]
    .sum()
    .sort_index()
    .asfreq("MS")
    .fillna(0)
)

print("\n===== MONTHLY DATA PROFILE =====")
print(monthly.to_string())

# 3. Exclude incomplete final month
# September 2018 has only a small number of observed sales.
monthly = monthly[monthly.index < "2018-09-01"]

# 4. Train-test split
HORIZON = 2

train = monthly.iloc[:-HORIZON]
test = monthly.iloc[-HORIZON:]

print("\nTraining observations:", len(train))
print("Testing observations:", len(test))

print("\nActual test values:")
print(test)

# 5. Holt's linear trend model
# No seasonal component: insufficient history for
# reliable two-cycle seasonal initialization.
model = ExponentialSmoothing(
    train,
    trend="add",
    seasonal=None,
    initialization_method="estimated"
)

fitted = model.fit(optimized=True)
holt_forecast = fitted.forecast(HORIZON).clip(lower=0)

# 6. Seasonal naive baseline
seasonal_naive = pd.Series(
    [
        train.loc[date - pd.DateOffset(years=1)]
        for date in test.index
    ],
    index=test.index
)

# 7. Evaluation metrics
def evaluate(actual, predicted):

    mae = mean_absolute_error(actual, predicted)

    rmse = np.sqrt(
        mean_squared_error(actual, predicted)
    )

    wape = (
        np.abs(actual - predicted).sum()
        / np.abs(actual).sum()
        * 100
    )

    return {
        "MAE": mae,
        "RMSE": rmse,
        "WAPE (%)": wape
    }

results = pd.DataFrame({
    "Holt Linear": evaluate(test, holt_forecast),
    "Seasonal Naive": evaluate(test, seasonal_naive)
}).T

# 8. Display results
print("\n===== MODEL PERFORMANCE =====")
print(results.round(2))

comparison = pd.DataFrame({
    "actual_gms": test,
    "holt_forecast": holt_forecast,
    "seasonal_naive": seasonal_naive
})

print("\n===== ACTUAL VS PREDICTED =====")
print(comparison.round(2))

# 9. Save outputs
results.to_csv(OUT / "forecast_evaluation.csv")
comparison.to_csv(OUT / "forecast_holdout_comparison.csv")

print("\nForecast evaluation completed.")
print("Results saved in outputs/")
