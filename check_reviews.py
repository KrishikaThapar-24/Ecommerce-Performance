import pandas as pd

df = pd.read_csv("data/raw/olist_order_reviews_dataset.csv")

print("Duplicate (review_id, order_id) combinations:",
      df.duplicated(["review_id", "order_id"]).sum())

print("\nReview IDs occurring more than twice:")
print(
    df.groupby("review_id").size()
      .loc[lambda x: x > 2]
      .sort_values(ascending=False)
      .head(20)
)

print("\nOrders having multiple review records:")
print(
    df.groupby("order_id")["review_id"]
      .nunique()
      .loc[lambda x: x > 1]
      .head(20)
)