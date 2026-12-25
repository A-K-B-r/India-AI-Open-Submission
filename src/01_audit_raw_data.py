import pandas as pd
import numpy as np
import json
import re
from pathlib import Path

RAW = Path("zippto-night-owl/data/raw")
orders = pd.read_csv(RAW / "orders.csv", dtype={"order_id": str, "customer_id": str, "store_id": str, "rider_id": str, "city": str, "created_at": str, "source_system": str, "status": str, "promo_code": str}, keep_default_na=True)
customers = pd.read_csv(RAW / "customers.csv")
stores = pd.read_csv(RAW / "stores.csv")
riders = pd.read_csv(RAW / "riders.csv")
exp = pd.read_csv(RAW / "experiment_assignment.csv")
cost_rider = pd.read_csv(RAW / "cost_rider_by_hour.csv")
with open(RAW / "cost_sheet.json") as f:
    cost_sheet = json.load(f)

print("=" * 80)
print("1. SHAPE & BASIC INFO")
print("=" * 80)
for name, df in [("orders", orders), ("customers", customers), ("stores", stores), ("riders", riders), ("experiment_assignment", exp)]:
    print(f"{name:24s}: shape={df.shape}, exact_dups={df.duplicated().sum()}")

print("\n--- orders nulls ---")
print(orders.isna().sum())

print("\n--- orders dtypes ---")
print(orders.dtypes)

print("\n" + "=" * 80)
print("2. DIMENSION INTEGRITY")
print("=" * 80)
print("customers unique id:", customers["customer_id"].nunique(), "/", len(customers))
print("customers cities:", customers["city"].value_counts(dropna=False).to_dict())
print("customers signup_date min/max:", customers["signup_date"].min(), customers["signup_date"].max())
print("stores unique id:", stores["store_id"].nunique(), "/", len(stores))
print("stores by city x night_enabled:")
print(stores.groupby(["city", "night_enabled"]).size())
print("riders unique id:", riders["rider_id"].nunique(), "/", len(riders))
print("riders by city:", riders["city"].value_counts(dropna=False).to_dict())
print("exp unique id:", exp["customer_id"].nunique(), "/", len(exp))
print("exp groups:", exp["experiment_group"].value_counts(dropna=False).to_dict())
print("exp assigned_at:", exp["assigned_at"].value_counts(dropna=False).to_dict())
print("customers in exp:", customers["customer_id"].isin(exp["customer_id"]).sum(), "/", len(customers))
print("exp in customers:", exp["customer_id"].isin(customers["customer_id"]).sum(), "/", len(exp))
print("orders customer_id not in customers:", (~orders["customer_id"].isin(customers["customer_id"])).sum())
print("orders store_id not in stores:", (~orders["store_id"].isin(stores["store_id"])).sum())
print("orders rider_id not in riders:", (~orders["rider_id"].isin(riders["rider_id"])).sum())
print("orders customer_id not in exp:", (~orders["customer_id"].isin(exp["customer_id"])).sum())

missing_cust = orders.loc[~orders["customer_id"].isin(customers["customer_id"]), "customer_id"].value_counts()
if len(missing_cust):
    print("Missing customer_ids sample:", missing_cust.head(20).to_dict())
missing_store = orders.loc[~orders["store_id"].isin(stores["store_id"]), "store_id"].value_counts()
if len(missing_store):
    print("Missing store_ids sample:", missing_store.head(20).to_dict())
missing_rider = orders.loc[~orders["rider_id"].isin(riders["rider_id"]), "rider_id"].value_counts()
if len(missing_rider):
    print("Missing rider_ids sample:", missing_rider.head(20).to_dict())

print("\n" + "=" * 80)
print("3. STATUS, IS_TEST, SOURCE_SYSTEM, CITY, PROMO_CODE")
print("=" * 80)
print("status:\n", orders["status"].value_counts(dropna=False))
print("\nis_test:\n", orders["is_test"].value_counts(dropna=False))
print("\nstatus x is_test:\n", pd.crosstab(orders["status"].fillna("NULL"), orders["is_test"].fillna("NULL")))
print("\nsource_system:\n", orders["source_system"].value_counts(dropna=False))
print("\ncity (exact repr):")
for val, cnt in orders["city"].value_counts(dropna=False).items():
    print(f"  {repr(val):25s} : {cnt}")
print("\npromo_code:\n", orders["promo_code"].value_counts(dropna=False))

print("\n" + "=" * 80)
print("4. TIMESTAMP FORMATS & SOURCE_SYSTEM CROSS-CHECK")
print("=" * 80)
def classify_ts(s):
    if pd.isna(s): return "NULL"
    s = str(s)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", s): return "ISO_Z"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", s): return "SPACE_NAIVE"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30", s): return "ISO_IST"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00", s): return "ISO_PLUS00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", s): return "ISO_NAIVE"
    return f"OTHER:{s[:30]}"

orders["ts_fmt"] = orders["created_at"].apply(classify_ts)
print(pd.crosstab(orders["source_system"].fillna("NULL"), orders["ts_fmt"], margins=True))
print("\nstatus x ts_fmt:")
print(pd.crosstab(orders["status"].fillna("NULL"), orders["ts_fmt"], margins=True))
print("\nis_test x ts_fmt:")
print(pd.crosstab(orders["is_test"].fillna("NULL"), orders["ts_fmt"], margins=True))

print("\nCheck if any source_system='legacy_pos' is NOT ISO_Z, or any 'app' IS ISO_Z, or ends with Z:")
print("contains Z:", orders["created_at"].str.contains("Z", na=False).sum())
print("contains +05:30:", orders["created_at"].str.contains(r"\+05:30", na=False).sum())
print("contains +00:00:", orders["created_at"].str.contains(r"\+00:00", na=False).sum())
print("contains T:", orders["created_at"].str.contains("T", na=False).sum())

print("\n" + "=" * 80)
print("5. DUPLICATES ANALYSIS")
print("=" * 80)
print("Total raw rows:", len(orders))
print("Exact full-row duplicates:", orders.drop(columns=["ts_fmt"]).duplicated().sum())
non_ref = orders[orders["status"] != "REFUNDED"].copy()
ref = orders[orders["status"] == "REFUNDED"].copy()
print("Non-REFUNDED rows:", len(non_ref), "unique order_id:", non_ref["order_id"].nunique(), "dup order_id rows:", non_ref["order_id"].duplicated().sum())
print("Non-REFUNDED exact full-row dups:", non_ref.drop(columns=["ts_fmt"]).duplicated().sum())
print("REFUNDED rows:", len(ref), "unique order_id:", ref["order_id"].nunique(), "dup order_id rows:", ref["order_id"].duplicated().sum())
print("REFUNDED exact full-row dups:", ref.drop(columns=["ts_fmt"]).duplicated().sum())

# Check order_id duplicated WITHIN status
print("\nDuplicated (order_id, status) rows:", orders.duplicated(subset=["order_id", "status"]).sum())
print("Duplicated (order_id, status) exact vs non-exact:")
dup_pairs = orders[orders.duplicated(subset=["order_id", "status"], keep=False)].copy()
print("  Rows involved in (order_id, status) duplicates:", len(dup_pairs))
print("  By status:", dup_pairs["status"].value_counts().to_dict())
print("  By is_test:", dup_pairs["is_test"].value_counts().to_dict())
print("  By source_system:", dup_pairs["source_system"].value_counts().to_dict())
print("  By ts_fmt:", dup_pairs["ts_fmt"].value_counts().to_dict())

# Check whether dup pairs differ in any column
exact_dup_pairs = orders.drop(columns=["ts_fmt"]).duplicated(keep=False).sum()
print("  Rows involved in exact full-row duplicates:", exact_dup_pairs)
non_exact_mask = orders.duplicated(subset=["order_id", "status"], keep=False) & ~orders.drop(columns=["ts_fmt"]).duplicated(keep=False)
print("  Rows with same (order_id, status) but DIFFERENT column values:", non_exact_mask.sum())
if non_exact_mask.sum() > 0:
    sample_ids = orders.loc[non_exact_mask, "order_id"].unique()[:5]
    print("  Sample non-exact (order_id, status) duplicates:")
    print(orders[orders["order_id"].isin(sample_ids)].sort_values(["order_id", "status"]).drop(columns=["ts_fmt"]).to_string())

# Check if exact full-row dup differs from (order_id, status) dup when normalized
orders_norm = orders.drop(columns=["ts_fmt"]).copy()
orders_norm["city_norm"] = orders_norm["city"].str.strip().str.lower()
# Count unique (order_id, status) vs raw
print("  Unique (order_id, status) pairs:", len(orders.drop_duplicates(subset=["order_id", "status"])))
print("  Total rows - unique (order_id, status):", len(orders) - len(orders.drop_duplicates(subset=["order_id", "status"])))
print("  Check orders with multiple DIFFERENT statuses:")
st_cnt = orders.groupby("order_id")["status"].nunique()
print("  order_ids with >1 status:", (st_cnt > 1).sum())
print("  Combinations of statuses for same order_id:")
combos = orders.groupby("order_id")["status"].apply(lambda s: tuple(sorted(set(s)))).value_counts()
print(combos)

print("\n" + "=" * 80)
print("6. REFUNDED ROWS DEEP DIVE")
print("=" * 80)
print(ref.drop(columns=["ts_fmt"]).head(10).to_string())
print("\nREFUNDED gmv describe:")
print(ref["gmv"].describe())
print("REFUNDED discount unique:", ref["discount"].value_counts().head(10).to_dict())
print("REFUNDED delivery_fee unique:", ref["delivery_fee"].value_counts().head(10).to_dict())
print("REFUNDED delivered_minutes non-null:", ref["delivered_minutes"].notna().sum())
print("REFUNDED order_ids in DELIVERED:", ref["order_id"].isin(orders.loc[orders["status"]=="DELIVERED","order_id"]).sum())
print("REFUNDED order_ids NOT in DELIVERED:", (~ref["order_id"].isin(orders.loc[orders["status"]=="DELIVERED","order_id"])).sum())
if (~ref["order_id"].isin(orders.loc[orders["status"]=="DELIVERED","order_id"])).sum() > 0:
    print("  Their parent statuses:", orders[orders["order_id"].isin(ref.loc[~ref["order_id"].isin(orders.loc[orders["status"]=="DELIVERED","order_id"]), "order_id"])]["status"].value_counts().to_dict())

print("\n" + "=" * 80)
print("7. NUMERIC RANGES, NEGATIVES, OUTLIERS (BY STATUS)")
print("=" * 80)
for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    print(f"\n--- {col} ---")
    print(orders.groupby("status")[col].describe(percentiles=[0.001, 0.01, 0.5, 0.99, 0.999]))

print("\nNon-REFUNDED rows with gmv <= 0:", len(non_ref[non_ref["gmv"] <= 0]))
print("Non-REFUNDED rows with discount < 0:", len(non_ref[non_ref["discount"] < 0]))
print("Non-REFUNDED rows with discount > gmv:", len(non_ref[non_ref["discount"] > non_ref["gmv"]]))
print("Non-REFUNDED rows with delivery_fee < 0:", len(non_ref[non_ref["delivery_fee"] < 0]))
print("Non-REFUNDED rows with delivered_minutes < 0:", len(non_ref[non_ref["delivered_minutes"] < 0]))
print("DELIVERED rows with null delivered_minutes:", len(orders[(orders["status"]=="DELIVERED") & (orders["delivered_minutes"].isna())]))

print("\n" + "=" * 80)
print("8. TEST ORDERS DEEP DIVE")
print("=" * 80)
tests = orders[orders["is_test"] == True]
print("Total is_test==True rows:", len(tests))
print("is_test==True by status:", tests["status"].value_counts(dropna=False).to_dict())
print("is_test==True unique customer_ids:", tests["customer_id"].nunique(), "sample:", tests["customer_id"].value_counts().head(10).to_dict())
print("is_test==True unique order_ids:", tests["order_id"].nunique())
print("is_test==True exact full-row dups:", tests.drop(columns=["ts_fmt"]).duplicated().sum())
print("is_test==True (order_id, status) dups:", tests.duplicated(subset=["order_id", "status"]).sum())
print("Check if customer_id contains 'TEST' or unusual pattern for is_test==False:")
non_test = orders[orders["is_test"] == False]
bad_cid = non_test[~non_test["customer_id"].str.match(r"^C\d{6}$", na=False)]
print("  Non-test unusual customer_ids:", len(bad_cid), bad_cid["customer_id"].value_counts().head(10).to_dict())
bad_oid = non_test[~non_test["order_id"].str.match(r"^O\d{7}$", na=False)]
print("  Non-test unusual order_ids:", len(bad_oid), bad_oid["order_id"].value_counts().head(10).to_dict())
print("  is_test==True gmv describe:", tests["gmv"].describe().to_dict())
print("  is_test==True customer_ids in customers.csv:", tests["customer_id"].isin(customers["customer_id"]).sum())

print("\n" + "=" * 80)
print("9. STORE-CITY & RIDER-CITY CONSISTENCY")
print("=" * 80)
orders_dim = orders.merge(stores.rename(columns={"city":"store_city"}), on="store_id", how="left")
orders_dim = orders_dim.merge(customers.rename(columns={"city":"cust_city"}), on="customer_id", how="left")
orders_dim = orders_dim.merge(riders.rename(columns={"city":"rider_city"}), on="rider_id", how="left")
def norm_city(s):
    return s.str.strip().str.lower() if s is not None else s
orders_dim["city_clean_simple"] = orders_dim["city"].str.strip().str.lower().map({
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "bengalooru": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai", "bom": "Mumbai", "mum": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram", "ggn": "Gurugram", "gur": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad", "hydrabad": "Hyderabad", "cyberabad": "Hyderabad",
})
print("Unmapped city strings:", orders_dim.loc[orders_dim["city_clean_simple"].isna(), "city"].value_counts(dropna=False).to_dict())
print("Mismatch order city vs store_city:", (orders_dim["city_clean_simple"] != orders_dim["store_city"]).sum())
print("Mismatch order city vs cust_city:", (orders_dim["city_clean_simple"] != orders_dim["cust_city"]).sum())
print("Mismatch order city vs rider_city:", (orders_dim["city_clean_simple"] != orders_dim["rider_city"]).sum())
if (orders_dim["city_clean_simple"] != orders_dim["store_city"]).sum() > 0:
    print(orders_dim.loc[orders_dim["city_clean_simple"] != orders_dim["store_city"], ["order_id","city","city_clean_simple","store_id","store_city","is_test"]].head(10))

print("\n" + "=" * 80)
print("10. CANCELLED ROWS")
print("=" * 80)
if "CANCELLED" in orders["status"].unique():
    canc = orders[orders["status"] == "CANCELLED"]
    print("CANCELLED count:", len(canc))
    print(canc.drop(columns=["ts_fmt"]).head(5).to_string())
    print("CANCELLED delivered_minutes non-null:", canc["delivered_minutes"].notna().sum())

print("\n" + "=" * 80)
print("11. PROMO CODES & DELIVERY FEE")
print("=" * 80)
print("Promo code summary (non-refunded):")
print(non_ref.groupby(non_ref["promo_code"].fillna("NONE")).agg(
    n=("order_id", "count"),
    mean_gmv=("gmv", "mean"),
    mean_disc=("discount", "mean"),
    disc_pct=("discount", lambda s: s.sum()),
    mean_fee=("delivery_fee", "mean"),
))
print("\nDelivery fee value counts (non-refunded):")
print(non_ref["delivery_fee"].value_counts(dropna=False).sort_index())
