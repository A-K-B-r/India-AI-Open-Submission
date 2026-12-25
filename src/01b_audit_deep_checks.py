import pandas as pd
import numpy as np
from pathlib import Path

RAW = Path("zippto-night-owl/data/raw")
orders = pd.read_csv(RAW / "orders.csv", dtype={"order_id": str, "customer_id": str, "store_id": str, "rider_id": str, "city": str, "created_at": str, "source_system": str, "status": str, "promo_code": str})
customers = pd.read_csv(RAW / "customers.csv")
stores = pd.read_csv(RAW / "stores.csv")
exp = pd.read_csv(RAW / "experiment_assignment.csv")

# Normalize city & timestamp
CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].str.strip().str.lower().map(CITY_MAP)

# Convert timestamps to IST naive datetime
is_utc = orders["source_system"] == "legacy_pos"
ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
ts_utc_parsed = pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True)
ts_ist.loc[is_utc] = ts_utc_parsed.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
ts_ist.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"])
orders["created_at_ist"] = ts_ist

print("1. CHECK DUPLICATES AFTER CITY + TIMESTAMP NORMALIZATION")
compare_cols = ["order_id", "customer_id", "store_id", "rider_id", "city_clean", "created_at_ist", "status", "gmv", "discount", "delivery_fee", "promo_code", "promised_minutes", "delivered_minutes", "is_test"]
exact_after_norm = orders.duplicated(subset=compare_cols).sum()
dup_by_oid = orders.duplicated(subset=["order_id"]).sum()
print(f"  dup_by_oid: {dup_by_oid}")
print(f"  exact_after_norm: {exact_after_norm}")
if dup_by_oid != exact_after_norm:
    diff_mask = orders.duplicated(subset=["order_id"], keep=False) & ~orders.duplicated(subset=compare_cols, keep=False)
    print(f"  Rows differing even after norm: {diff_mask.sum()}")
    s_ids = orders.loc[diff_mask, "order_id"].unique()[:10]
    print(orders[orders["order_id"].isin(s_ids)].sort_values("order_id")[compare_cols + ["source_system", "city", "created_at"]].to_string())

# Verify UTC <-> IST diff on mixed-source dup pairs
dups_all = orders[orders.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
oid_nsrc = dups_all.groupby("order_id")["source_system"].nunique()
print(f"  Dup order_ids with BOTH app and legacy_pos: {(oid_nsrc > 1).sum()}")
mixed_ids = oid_nsrc[oid_nsrc > 1].index
mixed_diffs = dups_all[dups_all["order_id"].isin(mixed_ids)].groupby("order_id")["created_at_ist"].apply(lambda s: (s.max() - s.min()).total_seconds())
print(f"  Max timestamp diff (sec) on mixed-source dups: {mixed_diffs.max()}, count>0: {(mixed_diffs > 0).sum()}")

# Check discount > gmv
print("\n2. CHECK DISCOUNT > GMV")
dgt = orders[orders["discount"] > orders["gmv"]]
print(f"  Count: {len(dgt)}")
print(dgt["is_test"].value_counts(dropna=False).to_dict())
print(dgt.head(5)[["order_id","customer_id","gmv","discount","promo_code","is_test","status"]].to_string())

# Dedup & remove test
dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
print("\n3. DEDUP & TEST ORDER BREAKDOWN")
print(f"  Raw rows: {len(orders)}")
print(f"  After dedup on order_id: {len(dedup)} (removed {len(orders) - len(dedup)})")
print(f"  In dedup, is_test==True: {dedup['is_test'].sum()} (by status: {dedup[dedup['is_test']]['status'].value_counts().to_dict()})")
clean_all = dedup[~dedup["is_test"]].copy()
print(f"  After removing is_test: {len(clean_all)}")
print(f"  clean_all by status: {clean_all['status'].value_counts().to_dict()}")

# Also check order if remove test first vs dedup first
no_test = orders[~orders["is_test"]]
print(f"  If remove is_test first: {len(no_test)} (removed {len(orders)-len(no_test)} test rows), then dedup removes {no_test['order_id'].duplicated().sum()} dup rows -> {len(no_test.drop_duplicates('order_id'))}")

# Check delivered duplicates vs cancelled vs refunded
for st in ["DELIVERED", "CANCELLED", "REFUNDED"]:
    sub = orders[orders["status"] == st]
    sub_nt = sub[~sub["is_test"]]
    print(f"  Status {st:10s}: raw={len(sub)}, test={sub['is_test'].sum()}, non_test_raw={len(sub_nt)}, non_test_uniq={sub_nt['order_id'].nunique()}, non_test_dups={sub_nt['order_id'].duplicated().sum()}")

# Check refunds linkage
print("\n4. REFUND LINKAGE (-R suffix)")
refs = clean_all[clean_all["status"] == "REFUNDED"].copy()
refs["parent_order_id"] = refs["order_id"].str.replace(r"-R$", "", regex=True)
print(f"  Unique refund rows: {len(refs)}")
print(f"  All end with -R: {refs['order_id'].str.endswith('-R').all()}")
parent_status = clean_all.set_index("order_id")["status"]
refs["parent_status"] = refs["parent_order_id"].map(parent_status)
print(f"  parent_status value counts:\n{refs['parent_status'].value_counts(dropna=False)}")

# Compare refund timestamp, city, store, hour vs parent order
parents = clean_all[clean_all["status"] == "DELIVERED"].set_index("order_id")
refs_m = refs.merge(parents[["created_at_ist", "gmv", "discount", "delivery_fee", "city_clean", "store_id", "customer_id"]], left_on="parent_order_id", right_index=True, suffixes=("_ref", "_ord"))
refs_m["ts_diff_sec"] = (refs_m["created_at_ist_ref"] - refs_m["created_at_ist_ord"]).dt.total_seconds()
refs_m["refund_ratio"] = (-refs_m["gmv_ref"]) / refs_m["gmv_ord"]
print(f"  ts_diff_sec min/median/max: {refs_m['ts_diff_sec'].min()}, {refs_m['ts_diff_sec'].median()}, {refs_m['ts_diff_sec'].max()}")
print(f"  ts_diff_sec == 0: {(refs_m['ts_diff_sec']==0).sum()} / {len(refs_m)}")
print(f"  city mismatch: {(refs_m['city_clean_ref'] != refs_m['city_clean_ord']).sum()}")
print(f"  store mismatch: {(refs_m['store_id_ref'] != refs_m['store_id_ord']).sum()}")
print(f"  customer mismatch: {(refs_m['customer_id_ref'] != refs_m['customer_id_ord']).sum()}")
print(f"  refund_ratio describe:\n{refs_m['refund_ratio'].describe()}")
print(f"  refund_ratio > 1.0: {(refs_m['refund_ratio'] > 1.0001).sum()}")
print(f"  Exact full refunds (ratio ~ 1): {((refs_m['refund_ratio'] - 1.0).abs() < 0.001).sum()}")
print(f"  Duplicate parent_order_id in refunds: {refs['parent_order_id'].duplicated().sum()}")

# Check date ranges & night orders before/after launch
print("\n5. DATE RANGES, WEEKS, LAUNCH, NIGHT HOURS")
deliv = clean_all[clean_all["status"] == "DELIVERED"].copy()
deliv["hour_ist"] = deliv["created_at_ist"].dt.hour
deliv["is_night"] = deliv["hour_ist"].between(0, 3)  # 00:00 to 03:59:59 IST
launch_dt = pd.Timestamp("2026-09-28 00:00:00")
deliv["since_launch"] = deliv["created_at_ist"] >= launch_dt
deliv["week_num"] = ((deliv["created_at_ist"] - pd.Timestamp("2026-08-03 00:00:00")).dt.days // 7) + 1

print(f"  min created_at_ist: {deliv['created_at_ist'].min()}")
print(f"  max created_at_ist: {deliv['created_at_ist'].max()}")
print(f"  Exact 04:00:00 boundary orders: {(deliv['created_at_ist'].dt.strftime('%H:%M:%S') == '04:00:00').sum()}")
print(f"  Exact 00:00:00 boundary orders: {(deliv['created_at_ist'].dt.strftime('%H:%M:%S') == '00:00:00').sum()}")
print(f"  week_num x is_night:")
print(pd.crosstab(deliv["week_num"], deliv["is_night"], margins=True))

print("\n  Hour distribution pre-launch vs since-launch:")
print(pd.crosstab(deliv["hour_ist"], deliv["since_launch"]))

print("\n  Night orders by night_enabled store:")
deliv = deliv.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
print(pd.crosstab([deliv["since_launch"], deliv["is_night"]], deliv["night_enabled"], margins=True))

# Check if any UTC->IST boundary shifts occur on raw hour vs IST hour
print("\n6. RAW TIMESTAMP HOUR vs TRUE IST HOUR (IMPACT OF UTC BUG)")
deliv["raw_hour"] = pd.to_datetime(deliv["created_at"].str.replace("Z","").str.replace("T"," ")).dt.hour
deliv["raw_is_night"] = deliv["raw_hour"].between(0, 3)
print(pd.crosstab(deliv.loc[deliv["since_launch"], "raw_is_night"], deliv.loc[deliv["since_launch"], "is_night"], rownames=["raw_is_night"], colnames=["true_ist_is_night"], margins=True))

# Check pre-launch night orders (00:00-04:00 IST) if any
print("\n7. CHECK DELIVERY FEE BY EXPERIMENT GROUP & TIME BAND (SINCE LAUNCH)")
deliv = deliv.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
sl = deliv[deliv["since_launch"]]
print(pd.crosstab([sl["is_night"], sl["experiment_group"]], sl["delivery_fee"], margins=True))

# Check exact count of raw rows with UTC in different subsets
print("\n8. UTC TIMESTAMP ROW COUNTS")
print(f"  All raw rows ending in Z: {orders['created_at'].str.endswith('Z').sum()}")
print(f"  Raw non-test rows ending in Z: {orders.loc[~orders['is_test'], 'created_at'].str.endswith('Z').sum()}")
print(f"  Dedup non-test rows ending in Z: {clean_all['created_at'].str.endswith('Z').sum()}")
print(f"  Dedup non-test DELIVERED rows ending in Z: {deliv['created_at'].str.endswith('Z').sum()}")
