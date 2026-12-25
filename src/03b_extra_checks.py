import json
import sqlite3
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.linear_model import LinearRegression

DB = Path("zippto-night-owl/data/zippto.db")
OUT = Path("zippto-night-owl/data/processed")
conn = sqlite3.connect(DB)

fct = pd.read_sql("SELECT * FROM fct_delivered_orders", conn)
exp = pd.read_sql("SELECT * FROM experiment_assignment", conn)
cust = pd.read_sql("SELECT * FROM customers", conn)
sl_n = fct[(fct["since_launch"] == 1) & (fct["time_band"] == "night")].copy()

# 1. Tenure-adjusted & pre-orders-adjusted (CUPED-style!) estimate of treatment effect
pre_o = fct[fct["since_launch"] == 0].groupby("customer_id").size().reset_index(name="pre_orders")
post_no = sl_n.groupby("customer_id").size().reset_index(name="night_orders")
u = exp.merge(cust, on="customer_id").merge(pre_o, on="customer_id", how="left").merge(post_no, on="customer_id", how="left")
u[["pre_orders", "night_orders"]] = u[["pre_orders", "night_orders"]].fillna(0)
u["treat"] = (u["experiment_group"] == "free_delivery").astype(int)
u["tenure"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(u["signup_date"])).dt.days
city_dum = pd.get_dummies(u["city"], drop_first=True, dtype=float)
X = pd.concat([u[["treat", "tenure", "pre_orders"]], city_dum], axis=1)
lr = LinearRegression().fit(X, u["night_orders"])
adj_diff = float(lr.coef_[0])
ctrl_mean = float(u.loc[u["treat"] == 0, "night_orders"].mean())

# 2. Store-level night summary (all 16 night-enabled stores)
store_tbl = sl_n.groupby(["city", "store_id"]).agg(
    orders=("order_id", "count"),
    avg_gmv=("gmv", "mean"),
    avg_net_rev=("net_revenue", "mean"),
    avg_var_cm=("net_revenue", lambda s: 0),
    on_time_pct=("is_on_time", lambda s: 100 * s.mean()),
    avg_del_min=("delivered_minutes", "mean"),
).reset_index()
sl_n["var_cm"] = sl_n["net_revenue"] - sl_n["rider_cost"] - sl_n["packaging_cost"]
store_vc = sl_n.groupby("store_id")["var_cm"].agg(["mean", "sum"]).reset_index().rename(columns={"mean": "avg_var_cm", "sum": "total_var_cm"})
store_tbl = store_tbl.drop(columns=["avg_var_cm"]).merge(store_vc, on="store_id")
store_tbl["orders_per_night"] = (store_tbl["orders"] / 56).round(2)
store_tbl["fixed_cost_8w"] = 56 * 2300.0
store_tbl["net_cm_8w"] = (store_tbl["total_var_cm"] - store_tbl["fixed_cost_8w"]).round(2)
store_tbl["cm_per_order"] = (store_tbl["net_cm_8w"] / store_tbl["orders"]).round(2)
store_tbl = store_tbl.sort_values(["city", "orders"], ascending=[True, False])

# 3. NIGHT15 promo check
n15 = sl_n.groupby([sl_n["promo_code"].fillna("NONE"), "experiment_group"]).agg(
    orders=("order_id", "count"),
    avg_gmv=("gmv", "mean"),
    avg_discount=("discount", "mean"),
    avg_fee=("delivery_fee", "mean"),
    avg_var_cm=("var_cm", "mean"),
).reset_index()

n15_wk = sl_n.groupby("week_num").agg(
    orders=("order_id", "count"),
    n15_orders=("promo_code", lambda s: (s == "NIGHT15").sum()),
).reset_index()
n15_wk["n15_pct"] = (100 * n15_wk["n15_orders"] / n15_wk["orders"]).round(2)

# 4. Night orders by exact hour (0, 1, 2, 3) + rider cost + CM
hr_night = sl_n.groupby("hour_ist").agg(
    orders=("order_id", "count"),
    avg_gmv=("gmv", "mean"),
    avg_var_cm=("var_cm", "mean"),
    on_time_pct=("is_on_time", lambda s: 100 * s.mean()),
    avg_del_min=("delivered_minutes", "mean"),
    refund_rate_pct=("refund_gmv", lambda s: 100 * s.sum()),
).reset_index()
hr_gmv = sl_n.groupby("hour_ist")["gmv"].sum().reset_index(name="sum_gmv")
hr_night = hr_night.merge(hr_gmv, on="hour_ist")
hr_night["refund_rate_pct"] = (hr_night["refund_rate_pct"] / hr_night["sum_gmv"]).round(2)
hr_night["share_of_night_pct"] = (100 * hr_night["orders"] / len(sl_n)).round(2)

# 5. Quick check: does experiment lift differ in tenure quartiles? (rules out tenure confounding!)
u["tenure_q"] = pd.qcut(u["tenure"], 4, labels=["Q1 (Newest)", "Q2", "Q3", "Q4 (Oldest)"])
tq_tbl = []
for q, g in u.groupby("tenure_q", observed=False):
    mt = g.loc[g["treat"] == 1, "night_orders"].mean()
    mc = g.loc[g["treat"] == 0, "night_orders"].mean()
    tq_tbl.append({"tenure_q": str(q), "mean_treat": round(mt, 4), "mean_ctrl": round(mc, 4), "lift_pct": round(100 * (mt / mc - 1), 2)})

# 6. Check refund rate by delivery delay (on-time vs late) — explains why night refund rate is higher!
sl = fct[fct["since_launch"] == 1]
ref_delay = sl.groupby(["time_band", "is_on_time"]).agg(
    orders=("order_id", "count"),
    refund_orders=("is_refunded", "sum"),
    refund_gmv=("refund_gmv", "sum"),
    gmv=("gmv", "sum"),
).reset_index()
ref_delay["refund_rate_gmv_pct"] = (100 * ref_delay["refund_gmv"] / ref_delay["gmv"]).round(2)
ref_delay["refund_rate_ord_pct"] = (100 * ref_delay["refund_orders"] / ref_delay["orders"]).round(2)

# 7. Check total refund amount night vs day & W9-W16 total GMV/CM
extra = {
    "tenure_adjusted_reg": {
        "unadjusted_diff": round(float(u.loc[u["treat"]==1,"night_orders"].mean() - ctrl_mean), 6),
        "adjusted_diff_tenure_pre_city": round(adj_diff, 6),
        "adjusted_lift_pct": round(100 * adj_diff / ctrl_mean, 3),
        "tenure_coef_per_day": round(float(lr.coef_[1]), 6),
        "pre_orders_coef": round(float(lr.coef_[2]), 6),
    },
    "tenure_quartile_lift": tq_tbl,
    "store_tbl": store_tbl.to_dict(orient="records"),
    "night15_summary": n15.to_dict(orient="records"),
    "night15_weekly": n15_wk.to_dict(orient="records"),
    "night_by_hour": hr_night.drop(columns=["sum_gmv"]).to_dict(orient="records"),
    "refund_by_ontime": ref_delay.to_dict(orient="records"),
}

with open(OUT / "extra_checks.json", "w", encoding="utf-8") as f:
    json.dump(extra, f, indent=2)

print("=== REGRESSION-ADJUSTED TREATMENT EFFECT ===")
print(extra["tenure_adjusted_reg"])
print("\n=== TENURE QUARTILE CHECK ===")
print(pd.DataFrame(tq_tbl).to_string(index=False))
print("\n=== NIGHT15 PROMO SUMMARY ===")
print(n15.to_string(index=False))
print("\n=== NIGHT15 WEEKLY SHARE ===")
print(n15_wk.to_string(index=False))
print("\n=== NIGHT BY HOUR (00-03 IST) ===")
print(hr_night.drop(columns=["sum_gmv"]).to_string(index=False))
print("\n=== REFUND BY ON-TIME STATUS ===")
print(ref_delay.to_string(index=False))
print("\n=== STORE-LEVEL NIGHT TABLE (ALL 16) ===")
print(store_tbl[["city", "store_id", "orders", "orders_per_night", "avg_var_cm", "net_cm_8w", "cm_per_order", "on_time_pct"]].to_string(index=False))

# Check if exact "0.0" or "25.0" fee explains why free delivery hurts city profit even after consolidation
conn.close()
