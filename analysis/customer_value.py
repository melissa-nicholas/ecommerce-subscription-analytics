from pathlib import Path
import duckdb
import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ["num_orders", "avg_order_value", "tenure_days", "recency_days"]
HORIZON = 90

def snapshot(orders, cutoff):
    cutoff = pd.Timestamp(cutoff)
    history = orders[orders.order_purchase_ts < cutoff]
    future = orders[(orders.order_purchase_ts >= cutoff) &
                    (orders.order_purchase_ts < cutoff + pd.Timedelta(days=HORIZON))]
    x = history.groupby("customer_unique_id").agg(
        num_orders=("order_id", "nunique"),
        avg_order_value=("order_value", "mean"),
        first_order=("order_purchase_ts", "min"),
        last_order=("order_purchase_ts", "max"),
    )
    x["tenure_days"] = (x.last_order - x.first_order).dt.days
    x["recency_days"] = (cutoff - x.last_order).dt.days
    x["future_value"] = future.groupby("customer_unique_id").order_value.sum().reindex(x.index, fill_value=0)
    return x[FEATURES + ["future_value"]]

def evaluate(orders):
    train = snapshot(orders, "2017-10-01")
    test = snapshot(orders, "2018-04-01")
    model = LinearRegression().fit(train[FEATURES], train.future_value)
    predictions = np.maximum(0, model.predict(test[FEATURES]))
    baseline = np.full(len(test), train.future_value.mean())
    for name, pred in [("Training mean baseline", baseline), ("Linear regression", predictions)]:
        print(f"{name}: MAE={mean_absolute_error(test.future_value, pred):.2f}, "
              f"RMSE={root_mean_squared_error(test.future_value, pred):.2f}, "
              f"R2={r2_score(test.future_value, pred):.4f}")
    print(f"Train customers: {len(train):,}; test customers: {len(test):,}")
    print(f"Test customers with future purchases: {(test.future_value > 0).mean():.2%}")
    return test.future_value, predictions

def load_orders():
    with duckdb.connect(str(ROOT / "dbt_project/ecommerce.duckdb"), read_only=True) as con:
        return con.execute("""
            select c.customer_unique_id, o.order_id, o.order_purchase_ts, o.order_value
            from fct_orders o join dim_customers c using (customer_id)
            where o.order_value is not null and o.order_purchase_ts is not null
              and c.customer_unique_id is not null
        """).fetchdf()

if __name__ == "__main__":
    evaluate(load_orders())
