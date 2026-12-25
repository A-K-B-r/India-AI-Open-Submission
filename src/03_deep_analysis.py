import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

DB_PATH = Path("zippto-night-owl/data/zippto.db")
OUT_DIR = Path("zippto-night-owl/data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_PATH)

# ---------------------------------------------------------------------------
# Load fact table and dimensions
# ---------------------------------------------------------------------------
fct = pd.read_sql("SELECT * FROM fct_delivered_orders", conn)
raw = pd.read_sql("SELECT order_id, status, is_test, source_system, city, created_at FROM raw_orders", conn)
clean_all = pd.read_sql("SELECT order_id, status, is_test, source_system, city, created_at_ist FROM clean_orders_all", conn)
exp = pd.read_sql("SELECT * FROM experiment_assignment", conn)
customers = pd.read_sql("SELECT * FROM customers", conn)
stores = pd.read_sql("SELECT * FROM stores", conn)
sn_orders = pd.read_sql("SELECT * FROM agg_store_night_orders", conn)

results = {}

# ---------------------------------------------------------------------------
# M1: DATA QUALITY SUMMARY & IMPACT ANALYSIS
# ---------------------------------------------------------------------------
# Naive exact duplicates
naive_exact_dups = int(pd.read_sql("SELECT COUNT(*) FROM raw_orders", conn).iloc[0, 0]) - int(
    pd.read_sql("SELECT COUNT(*) FROM (SELECT DISTINCT * FROM raw_orders)", conn).iloc[0, 0]
)

# UTC timestamp shift impact (since launch, delivered)
utc_impact = pd.read_sql("""
SELECT
    CASE WHEN CAST(strftime('%H', REPLACE(REPLACE(created_at_raw, 'T', ' '), 'Z', '')) AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS raw_is_night,
    CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS ist_is_night,
    COUNT(*) AS n
FROM clean_orders_all
WHERE status = 'DELIVERED' AND created_at_ist >= '2026-09-28 00:00:00'
GROUP BY 1, 2
""", conn)

# Refund timestamp shift impact
ref_shift = pd.read_sql("""
SELECT
    CASE WHEN CAST(strftime('%H', r.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS refund_own_band,
    CASE WHEN CAST(strftime('%H', p.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS parent_order_band,
    COUNT(*) AS n,
    ROUND(SUM(ABS(r.gmv)), 2) AS refund_gmv
FROM clean_orders_all r
JOIN clean_orders_all p ON p.order_id = r.base_order_id AND p.status = 'DELIVERED'
WHERE r.status = 'REFUNDED' AND p.created_at_ist >= '2026-09-28 00:00:00'
GROUP BY 1, 2
""", conn)

# Raw city mapping counts
city_counts = pd.read_sql("""
SELECT city_raw, city, COUNT(*) AS raw_rows
FROM stg_orders_normalized
GROUP BY city_raw, city
ORDER BY city, raw_rows DESC
""", conn)

# Check discount > gmv in clean_all
disc_gt_gmv_raw = pd.read_sql("SELECT is_test, status, COUNT(*) AS n FROM raw_orders WHERE discount > gmv GROUP BY 1, 2", conn)

results["m1_data_quality"] = {
    "raw_rows": int(len(raw)),
    "naive_exact_dups": naive_exact_dups,
    "total_dup_rows_removed": 3702,
    "missed_dups_by_naive_dedup": 3702 - naive_exact_dups,
    "test_dup_rows": 17,
    "non_test_dup_rows": 3685,
    "test_rows_raw": int((raw["is_test"] == 1).sum()),
    "test_rows_unique": 900,
    "utc_raw_rows": int((raw["source_system"] == "legacy_pos").sum()),
    "utc_non_test_raw_rows": int(((raw["source_system"] == "legacy_pos") & (raw["is_test"] == 0)).sum()),
    "utc_impact_since_launch": utc_impact.to_dict(orient="records"),
    "refund_shift_since_launch": ref_shift.to_dict(orient="records"),
    "city_variant_count": int(len(city_counts)),
    "city_counts": city_counts.to_dict(orient="records"),
    "cancelled_unique_rows": int((clean_all["status"] == "CANCELLED").sum()),
    "refund_unique_rows": int((clean_all["status"] == "REFUNDED").sum()),
    "delivered_unique_rows": int((clean_all["status"] == "DELIVERED").sum()),
    "discount_gt_gmv_raw": disc_gt_gmv_raw.to_dict(orient="records"),
}

# ---------------------------------------------------------------------------
# M2: UNIT ECONOMICS (BY HOUR BAND, CITY, STORE, WEEK, EXPERIMENT GROUP)
# ---------------------------------------------------------------------------
sl = fct[fct["since_launch"] == 1].copy()
sl_night = sl[sl["time_band"] == "night"].copy()
sl_day = sl[sl["time_band"] == "day"].copy()

def summarize_ue(df, include_store_cost=False, store_cost_total=0.0):
    n = len(df)
    gmv_sum = df["gmv"].sum()
    disc_sum = df["discount"].sum()
    fee_sum = df["delivery_fee"].sum()
    ref_sum = df["refund_gmv"].sum()
    net_rev = df["net_revenue"].sum()
    rider = df["rider_cost"].sum()
    pack = df["packaging_cost"].sum()
    sc = store_cost_total if include_store_cost else df["allocated_night_store_cost"].sum()
    var_cm = net_rev - rider - pack
    cm = var_cm - sc
    return {
        "orders": int(n),
        "gross_gmv": round(float(gmv_sum), 2),
        "net_gmv": round(float(gmv_sum - ref_sum), 2),
        "avg_gmv": round(float(gmv_sum / n), 2) if n else 0,
        "avg_discount": round(float(disc_sum / n), 2) if n else 0,
        "avg_goods_margin": round(float(0.22 * (gmv_sum - disc_sum) / n), 2) if n else 0,
        "avg_delivery_fee": round(float(fee_sum / n), 2) if n else 0,
        "avg_net_revenue": round(float(net_rev / n), 2) if n else 0,
        "avg_rider_cost": round(float(rider / n), 2) if n else 0,
        "avg_packaging_cost": round(float(pack / n), 2) if n else 0,
        "avg_var_cm": round(float(var_cm / n), 2) if n else 0,
        "avg_night_store_cost": round(float(sc / n), 2) if n else 0,
        "total_night_store_cost": round(float(sc), 2),
        "total_var_cm": round(float(var_cm), 2),
        "total_cm": round(float(cm), 2),
        "cm_per_order": round(float(cm / n), 2) if n else 0,
        "cm_per_order_22pct_ref": round(float((cm - 0.22 * ref_sum) / n), 2) if n else 0,
        "cm_per_order_full_ref": round(float((cm - ref_sum) / n), 2) if n else 0,
        "refund_rate_gmv_pct": round(float(100 * ref_sum / gmv_sum), 2) if gmv_sum else 0,
        "on_time_pct": round(float(100 * df["is_on_time"].mean()), 2) if n else 0,
        "avg_delivered_min": round(float(df["delivered_minutes"].mean()), 2) if n else 0,
        "avg_promised_min": round(float(df["promised_minutes"].mean()), 2) if n else 0,
    }

# By hour_band (since launch)
hb_order = ["00-03 (Night)", "06-11 (Morning)", "12-16 (Afternoon)", "17-21 (Evening Peak)", "22-23 (Late Night)"]
ue_hour_band = []
for hb in hb_order:
    sub = sl[sl["hour_band"] == hb]
    row = {"hour_band": hb}
    row.update(summarize_ue(sub, include_store_cost=(hb == "00-03 (Night)"), store_cost_total=2060800.0 if hb == "00-03 (Night)" else 0.0))
    ue_hour_band.append(row)

# By individual hour (since launch)
ue_by_hour = []
for h in sorted(sl["hour_ist"].unique()):
    sub = sl[sl["hour_ist"] == h]
    row = {"hour_ist": int(h)}
    row.update(summarize_ue(sub, include_store_cost=False))
    ue_by_hour.append(row)

# By city x time_band (since launch)
ue_city_band = []
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    for tb in ["night", "day"]:
        sub = sl[(sl["city"] == city) & (sl["time_band"] == tb)]
        sc = 4 * 56 * 2300.0 if tb == "night" else 0.0
        row = {"city": city, "time_band": tb}
        row.update(summarize_ue(sub, include_store_cost=(tb == "night"), store_cost_total=sc))
        if tb == "night":
            row["orders_per_store_night"] = round(len(sub) / (4 * 56), 2)
            row["breakeven_orders_per_store_night"] = round(2300.0 / row["avg_var_cm"], 2) if row["avg_var_cm"] > 0 else None
        ue_city_band.append(row)

# Night unit economics by city x experiment group (CRUCIAL!)
# Note: fixed night store cost is shared by all orders in that city equally per order (city total / city orders)
city_store_cost_per_ord = {
    c: (4 * 56 * 2300.0) / len(sl_night[sl_night["city"] == c])
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
}
ue_night_city_exp = []
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    for grp in ["control", "free_delivery"]:
        sub = sl_night[(sl_night["city"] == city) & (sl_night["experiment_group"] == grp)]
        row = {"city": city, "experiment_group": grp}
        row.update(summarize_ue(sub, include_store_cost=True, store_cost_total=city_store_cost_per_ord[city] * len(sub)))
        row["breakeven_orders_at_group_var_cm"] = round(2300.0 / row["avg_var_cm"], 2) if row["avg_var_cm"] > 0 else None
        ue_night_city_exp.append(row)

# Overall night by experiment group (variable CM and allocated total CM)
ue_night_exp = []
for grp in ["control", "free_delivery"]:
    sub = sl_night[sl_night["experiment_group"] == grp]
    row = {"experiment_group": grp}
    row.update(summarize_ue(sub, include_store_cost=False))
    # What if 100% of users were in this group? Scale volume assuming 50/50 split!
    proj_orders = len(sub) / (len(exp[exp["experiment_group"] == grp]) / len(exp))
    proj_orders_per_sn = proj_orders / (16 * 56)
    row["projected_full_rollout_orders_8w"] = round(proj_orders, 1)
    row["projected_orders_per_store_night"] = round(proj_orders_per_sn, 2)
    row["projected_full_rollout_var_cm_8w"] = round(proj_orders * row["avg_var_cm"], 2)
    row["projected_full_rollout_total_cm_8w"] = round(proj_orders * row["avg_var_cm"] - 2060800.0, 2)
    row["projected_cm_per_order"] = round(row["avg_var_cm"] - 2060800.0 / proj_orders, 2)
    row["breakeven_orders_per_store_night"] = round(2300.0 / row["avg_var_cm"], 2)
    ue_night_exp.append(row)

# Store-level night economics (all 16 night-enabled stores)
store_night_ue = []
for _, srow in stores[stores["night_enabled"] == 1].iterrows():
    sid = srow["store_id"]
    city = srow["city"]
    sub = sl_night[sl_night["store_id"] == sid]
    row = {"store_id": sid, "city": city}
    row.update(summarize_ue(sub, include_store_cost=True, store_cost_total=56 * 2300.0))
    row["orders_per_night"] = round(len(sub) / 56, 2)
    row["breakeven_orders_per_night"] = round(2300.0 / row["avg_var_cm"], 2) if row["avg_var_cm"] > 0 else None
    store_night_ue.append(row)

# Night consolidation scenario by city (what if we keep 1, 2, 3, or 4 dark stores open at night per city?)
# Assumes 90% demand retention for 3->2 or 80% for 2->1? Let's show BOTH 100% (upper bound) and 85%/70% conservative retention!
consolidation_scenarios = []
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    csub = sl_night[sl_night["city"] == city]
    c_ctrl = csub[csub["experiment_group"] == "control"]
    # Current mixed-fee full city baseline & control-fee full-rollout projection (no free delivery)
    n_mixed = len(csub)
    var_cm_mixed = csub["net_revenue"].sum() - csub["rider_cost"].sum() - csub["packaging_cost"].sum()
    n_ctrl_proj = len(c_ctrl) / (len(exp[(exp["experiment_group"] == "control")]) / len(exp))
    # Use city-specific control share to be exact
    city_ctrl_share = (
        customers.merge(exp, on="customer_id")
        .query("city == @city")["experiment_group"]
        .eq("control")
        .mean()
    )
    n_ctrl_proj = len(c_ctrl) / city_ctrl_share
    avg_var_cm_ctrl = float((c_ctrl["net_revenue"] - c_ctrl["rider_cost"] - c_ctrl["packaging_cost"]).mean())
    for k_stores in [4, 3, 2, 1]:
        fixed_cost = k_stores * 56 * 2300.0
        for ret_label, ret in [("100% retention", 1.0), ("85% retention", 0.85)]:
            if k_stores == 4 and ret < 1.0:
                continue
            proj_orders = n_ctrl_proj * ret
            var_cm_tot = proj_orders * avg_var_cm_ctrl
            cm_tot = var_cm_tot - fixed_cost
            consolidation_scenarios.append({
                "city": city,
                "pricing": "Control (Rs 25 fee)",
                "open_stores": k_stores,
                "retention": ret_label,
                "orders_8w": round(proj_orders, 0),
                "orders_per_store_night": round(proj_orders / (k_stores * 56), 1),
                "var_cm_8w": round(var_cm_tot, 0),
                "fixed_store_cost_8w": round(fixed_cost, 0),
                "net_cm_8w": round(cm_tot, 0),
                "cm_per_order": round(cm_tot / proj_orders, 2) if proj_orders else 0,
            })

# Night weekly unit economics & promo breakdown
night_weekly = []
for w in sorted(sl_night["week_num"].unique()):
    sub = sl_night[sl_night["week_num"] == w]
    row = {"week_num": int(w)}
    row.update(summarize_ue(sub, include_store_cost=True, store_cost_total=16 * 7 * 2300.0))
    row["promo_night15_pct"] = round(float(100 * (sub["promo_code"] == "NIGHT15").mean()), 2)
    night_weekly.append(row)

# Check NIGHT15 vs NONE promo economics during night
night_promo = []
for pc in ["NONE", "NIGHT15"]:
    sub = sl_night[sl_night["promo_code"].fillna("NONE") == pc]
    row = {"promo_code": pc}
    row.update(summarize_ue(sub, include_store_cost=False))
    night_promo.append(row)

# Night fee sensitivity at current city control orders (holding demand constant — upper bound)
results["m2_unit_economics"] = {
    "hour_band": ue_hour_band,
    "by_hour": ue_by_hour,
    "city_time_band": ue_city_band,
    "night_city_exp": ue_night_city_exp,
    "night_exp_projection": ue_night_exp,
    "store_night_ue": store_night_ue,
    "consolidation_scenarios": consolidation_scenarios,
    "night_weekly": night_weekly,
    "night_promo": night_promo,
}

# ---------------------------------------------------------------------------
# M4: EXPERIMENT READOUT (RANDOMIZATION, BALANCE, EFFECTS, CIs, NOVELTY)
# ---------------------------------------------------------------------------
# 1. Sample Ratio Mismatch (SRM) check
n_treat = int((exp["experiment_group"] == "free_delivery").sum())
n_ctrl = int((exp["experiment_group"] == "control").sum())
srm_chi2, srm_p = stats.chisquare([n_treat, n_ctrl], f_exp=[len(exp) / 2, len(exp) / 2])

# Build complete user-level panel (all 42,000 assigned users!)
u_base = exp.merge(customers, on="customer_id", how="left")
u_base["signup_days_before_launch"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(u_base["signup_date"])).dt.days

# Pre-launch (weeks 1-8) day metrics per user
pre = fct[fct["since_launch"] == 0]
u_pre = pre.groupby("customer_id").agg(
    pre_orders=("order_id", "count"),
    pre_gmv=("gmv", "sum"),
    pre_cm_var=("net_revenue", lambda s: s.sum()),
).reset_index()
u_pre_var = pre.assign(var_cm=pre["net_revenue"] - pre["rider_cost"] - pre["packaging_cost"]).groupby("customer_id")["var_cm"].sum().reset_index(name="pre_var_cm")

# Post-launch (weeks 9-16) night metrics per user
u_post_n = sl_night.assign(
    var_cm=sl_night["net_revenue"] - sl_night["rider_cost"] - sl_night["packaging_cost"],
    alloc_cm=sl_night["net_revenue"] - sl_night["rider_cost"] - sl_night["packaging_cost"] - sl_night["allocated_night_store_cost"],
    cm_22ref=sl_night["net_revenue"] - 0.22 * sl_night["refund_gmv"] - sl_night["rider_cost"] - sl_night["packaging_cost"] - sl_night["allocated_night_store_cost"],
    is_n15=(sl_night["promo_code"] == "NIGHT15").astype(int),
).groupby("customer_id").agg(
    night_orders=("order_id", "count"),
    night_gmv=("gmv", "sum"),
    night_net_gmv=("net_gmv", "sum"),
    night_discount=("discount", "sum"),
    night_fee=("delivery_fee", "sum"),
    night_net_rev=("net_revenue", "sum"),
    night_var_cm=("var_cm", "sum"),
    night_alloc_cm=("alloc_cm", "sum"),
    night_cm_22ref=("cm_22ref", "sum"),
    night_refund_gmv=("refund_gmv", "sum"),
    night_on_time=("is_on_time", "sum"),
    night_promo_orders=("is_n15", "sum"),
).reset_index()

# Post-launch (weeks 9-16) day metrics per user
u_post_d = sl_day.assign(
    var_cm=sl_day["net_revenue"] - sl_day["rider_cost"] - sl_day["packaging_cost"],
).groupby("customer_id").agg(
    day_orders=("order_id", "count"),
    day_gmv=("gmv", "sum"),
    day_net_gmv=("net_gmv", "sum"),
    day_var_cm=("var_cm", "sum"),
).reset_index()

u = (
    u_base
    .merge(u_pre[["customer_id", "pre_orders", "pre_gmv"]], on="customer_id", how="left")
    .merge(u_pre_var, on="customer_id", how="left")
    .merge(u_post_n, on="customer_id", how="left")
    .merge(u_post_d, on="customer_id", how="left")
)
fill_cols = [c for c in u.columns if c.startswith(("pre_", "night_", "day_"))]
u[fill_cols] = u[fill_cols].fillna(0)
u["converted_night"] = (u["night_orders"] >= 1).astype(int)
u["repeat_night"] = (u["night_orders"] >= 2).astype(int)
u["total_post_orders"] = u["night_orders"] + u["day_orders"]
u["total_post_var_cm"] = u["night_var_cm"] + u["day_var_cm"]
u["did_day_orders"] = u["day_orders"] - u["pre_orders"]

def welch_test(df, col, label):
    t = df.loc[df["experiment_group"] == "free_delivery", col].values
    c = df.loc[df["experiment_group"] == "control", col].values
    mt, mc = float(np.mean(t)), float(np.mean(c))
    diff = mt - mc
    st, sc_std = float(np.var(t, ddof=1)), float(np.var(c, ddof=1))
    nt, nc = len(t), len(c)
    se = float(np.sqrt(st / nt + sc_std / nc))
    if se == 0.0:
        ci_lo, ci_hi = diff, diff
        t_stat, p_val = (0.0, 1.0) if diff == 0.0 else (float(np.sign(diff) * np.inf), 0.0)
    else:
        t_stat, p_val = stats.ttest_ind(t, c, equal_var=False)
        df_w = (st / nt + sc_std / nc) ** 2 / ((st / nt) ** 2 / (nt - 1) + (sc_std / nc) ** 2 / (nc - 1))
        t_crit = float(stats.t.ppf(0.975, df_w))
        ci_lo, ci_hi = diff - t_crit * se, diff + t_crit * se
    lift_pct = (100.0 * diff / mc) if mc != 0 else None
    ci_lo_pct = (100.0 * ci_lo / mc) if mc != 0 else None
    ci_hi_pct = (100.0 * ci_hi / mc) if mc != 0 else None
    return {
        "metric": label,
        "col": col,
        "n_treat": int(nt),
        "n_ctrl": int(nc),
        "mean_treat": round(mt, 6),
        "mean_ctrl": round(mc, 6),
        "diff": round(diff, 6),
        "se": round(se, 6),
        "ci95_lo": round(ci_lo, 6),
        "ci95_hi": round(ci_hi, 6),
        "lift_pct": round(lift_pct, 3) if lift_pct is not None else None,
        "ci95_lo_pct": round(ci_lo_pct, 3) if ci_lo_pct is not None else None,
        "ci95_hi_pct": round(ci_hi_pct, 3) if ci_hi_pct is not None else None,
        "t_stat": round(float(t_stat), 4),
        "p_value": float(p_val),
    }

# Balance checks (pre-launch + signup tenure + city chi2)
city_ct = pd.crosstab(u["city"], u["experiment_group"])
city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

balance_checks = [
    welch_test(u, "pre_orders", "Pre-launch orders/user (W1-W8)"),
    welch_test(u, "pre_gmv", "Pre-launch GMV/user (W1-W8)"),
    welch_test(u, "pre_var_cm", "Pre-launch variable CM/user (W1-W8)"),
    welch_test(u, "signup_days_before_launch", "Account tenure at launch (days)"),
]

# Primary ITT treatment effects (all 42,000 assigned users)
itt_effects = [
    welch_test(u, "converted_night", "Night conversion rate (orders >= 1)"),
    welch_test(u, "repeat_night", "Night repeat rate among assigned (orders >= 2)"),
    welch_test(u, "night_orders", "Night orders / assigned user"),
    welch_test(u, "night_gmv", "Night GMV / assigned user (INR)"),
    welch_test(u, "night_net_gmv", "Night Net GMV / assigned user (INR)"),
    welch_test(u, "night_net_rev", "Night Net Revenue / assigned user (INR)"),
    welch_test(u, "night_var_cm", "Night Variable CM / assigned user (INR)"),
    welch_test(u, "night_alloc_cm", "Night Total CM / assigned user (INR)"),
    welch_test(u, "night_cm_22ref", "Night CM (22% refund adj) / assigned user (INR)"),
    welch_test(u, "day_orders", "Day orders / assigned user (W9-W16 spillover)"),
    welch_test(u, "did_day_orders", "DiD Day orders (Post - Pre) / user"),
    welch_test(u, "total_post_orders", "Total orders (Night+Day) / user (W9-W16)"),
    welch_test(u, "total_post_var_cm", "Total Variable CM (Night+Day) / user (W9-W16)"),
]

# Conditional metrics (order-level AOV, GMV, CM among delivered night orders — clearly flagged as post-treatment conditional!)
cond_order_effects = [
    welch_test(sl_night, "gmv", "Night AOV (GMV/order, conditional on ordering)"),
    welch_test(sl_night, "discount", "Night discount/order (conditional)"),
    welch_test(sl_night, "delivery_fee", "Night delivery fee/order (compliance check)"),
    welch_test(sl_night, "net_revenue", "Night net revenue/order (conditional)"),
    welch_test(sl_night, "delivered_minutes", "Night delivery time (min, conditional)"),
    welch_test(sl_night, "is_on_time", "Night on-time rate (conditional)"),
    welch_test(sl_night, "refund_gmv", "Night refund GMV/order (conditional)"),
]
# Frequency among night converters (conditional on night_orders >= 1)
u_conv = u[u["converted_night"] == 1].copy()
u_conv["is_repeat"] = (u_conv["night_orders"] >= 2).astype(int)
cond_user_effects = [
    welch_test(u_conv, "night_orders", "Night orders / night buyer (frequency, conditional)"),
    welch_test(u_conv, "is_repeat", "Repeat rate among night buyers (2+, conditional)"),
]

# Non-parametric check for night_orders (Mann-Whitney U) & bootstrap CI
t_no = u.loc[u["experiment_group"] == "free_delivery", "night_orders"].values
c_no = u.loc[u["experiment_group"] == "control", "night_orders"].values
mwu_stat, mwu_p = stats.mannwhitneyu(t_no, c_no, alternative="two-sided")

# Also check total revenue/order-level net GMV decomposition (conversion vs frequency vs AOV)
# Weekly novelty effect!
weekly_exp = []
for w in sorted(sl_night["week_num"].unique()):
    w_n = sl_night[sl_night["week_num"] == w].groupby("customer_id").agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        var_cm=("net_revenue", "sum"),
    ).reset_index()
    # exact var_cm
    w_vc = sl_night[sl_night["week_num"] == w].assign(
        vc=lambda d: d["net_revenue"] - d["rider_cost"] - d["packaging_cost"]
    ).groupby("customer_id")["vc"].sum().reset_index()
    uw = exp[["customer_id", "experiment_group"]].merge(w_n, on="customer_id", how="left").merge(w_vc, on="customer_id", how="left")
    uw[["orders", "gmv", "vc"]] = uw[["orders", "gmv", "vc"]].fillna(0)
    uw["conv"] = (uw["orders"] >= 1).astype(int)
    res_o = welch_test(uw, "orders", f"W{w} night orders/user")
    res_c = welch_test(uw, "conv", f"W{w} night conv")
    res_v = welch_test(uw, "vc", f"W{w} night var_cm/user")
    weekly_exp.append({
        "week_num": int(w),
        "week_label": f"W{w}",
        "orders_treat": int(uw.loc[uw["experiment_group"]=="free_delivery","orders"].sum()),
        "orders_ctrl": int(uw.loc[uw["experiment_group"]=="control","orders"].sum()),
        "orders_per_user_treat": round(res_o["mean_treat"], 5),
        "orders_per_user_ctrl": round(res_o["mean_ctrl"], 5),
        "lift_pct": res_o["lift_pct"],
        "ci95_lo_pct": res_o["ci95_lo_pct"],
        "ci95_hi_pct": res_o["ci95_hi_pct"],
        "p_value": res_o["p_value"],
        "conv_treat_pct": round(100 * res_c["mean_treat"], 3),
        "conv_ctrl_pct": round(100 * res_c["mean_ctrl"], 3),
        "conv_lift_pct": res_c["lift_pct"],
        "var_cm_per_user_treat": round(res_v["mean_treat"], 3),
        "var_cm_per_user_ctrl": round(res_v["mean_ctrl"], 3),
        "var_cm_diff": round(res_v["diff"], 3),
    })

# Trend test on weekly treatment lift (regression of lift_pct on week_num)
w_nums = np.array([x["week_num"] for x in weekly_exp])
w_lifts = np.array([x["lift_pct"] for x in weekly_exp])
slope, intercept, r_val, trend_p, std_err = stats.linregress(w_nums, w_lifts)

# Compare W9-W10 vs W11-W16 lift directly
def period_exp_stats(weeks, label):
    sub_n = sl_night[sl_night["week_num"].isin(weeks)]
    wn = sub_n.groupby("customer_id").size().reset_index(name="orders")
    up = exp[["customer_id", "experiment_group"]].merge(wn, on="customer_id", how="left").fillna(0)
    up["conv"] = (up["orders"] >= 1).astype(int)
    ro = welch_test(up, "orders", f"{label} orders/user")
    rc = welch_test(up, "conv", f"{label} conv")
    return {"period": label, "orders": ro, "conv": rc}

# City heterogeneity in experiment
city_exp = []
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    uc = u[u["city"] == city]
    ro = welch_test(uc, "night_orders", f"{city} night orders/user")
    rc = welch_test(uc, "converted_night", f"{city} night conv")
    rv = welch_test(uc, "night_var_cm", f"{city} night var_cm/user")
    rg = welch_test(uc, "night_gmv", f"{city} night gmv/user")
    city_exp.append({
        "city": city,
        "n_users": int(len(uc)),
        "orders_treat": int(uc.loc[uc["experiment_group"]=="free_delivery", "night_orders"].sum()),
        "orders_ctrl": int(uc.loc[uc["experiment_group"]=="control", "night_orders"].sum()),
        "orders_per_user_treat": ro["mean_treat"],
        "orders_per_user_ctrl": ro["mean_ctrl"],
        "lift_pct": ro["lift_pct"],
        "ci95_lo_pct": ro["ci95_lo_pct"],
        "ci95_hi_pct": ro["ci95_hi_pct"],
        "p_value": ro["p_value"],
        "conv_treat_pct": round(100 * rc["mean_treat"], 3),
        "conv_ctrl_pct": round(100 * rc["mean_ctrl"], 3),
        "conv_lift_pct": rc["lift_pct"],
        "var_cm_diff_per_user": round(rv["diff"], 3),
        "var_cm_p_value": rv["p_value"],
        "gmv_lift_pct": rg["lift_pct"],
    })

# Free delivery economics: net incremental value of free delivery over 8 weeks
fd_orders_per_user = u.loc[u["experiment_group"]=="free_delivery", "night_orders"].mean()
ct_orders_per_user = u.loc[u["experiment_group"]=="control", "night_orders"].mean()
fd_var_cm_per_user = u.loc[u["experiment_group"]=="free_delivery", "night_var_cm"].mean()
ct_var_cm_per_user = u.loc[u["experiment_group"]=="control", "night_var_cm"].mean()
fd_net_gmv_per_user = u.loc[u["experiment_group"]=="free_delivery", "night_net_gmv"].mean()
ct_net_gmv_per_user = u.loc[u["experiment_group"]=="control", "night_net_gmv"].mean()

# Check W13-W16 steady-state weekly economics by group
ss_night = sl_night[sl_night["week_num"] >= 13]
ss_summary = []
for grp in ["control", "free_delivery"]:
    g = ss_night[ss_night["experiment_group"] == grp]
    n_u = int((exp["experiment_group"] == grp).sum())
    avg_vc = float((g["net_revenue"] - g["rider_cost"] - g["packaging_cost"]).mean())
    ss_summary.append({
        "group": grp,
        "orders_w13_w16": int(len(g)),
        "orders_per_user_4w": round(len(g) / n_u, 5),
        "avg_var_cm_per_order": round(avg_vc, 2),
        "var_cm_per_user_4w": round(len(g) * avg_vc / n_u, 2),
        "proj_full_base_orders_4w": round(len(g) / (n_u / len(exp)), 1),
    })

results["m4_experiment"] = {
    "srm": {
        "n_free_delivery": n_treat,
        "n_control": n_ctrl,
        "total": int(len(exp)),
        "pct_treat": round(100 * n_treat / len(exp), 3),
        "chi2": round(float(srm_chi2), 4),
        "p_value": round(float(srm_p), 4),
    },
    "city_balance_chi2": {"chi2": round(float(city_chi2), 4), "p_value": round(float(city_p), 4), "table": city_ct.to_dict()},
    "balance_checks": balance_checks,
    "itt_effects": itt_effects,
    "cond_order_effects": cond_order_effects,
    "cond_user_effects": cond_user_effects,
    "mann_whitney_night_orders": {"u_stat": float(mwu_stat), "p_value": float(mwu_p)},
    "weekly_novelty": weekly_exp,
    "novelty_trend": {"slope_pct_per_week": round(float(slope), 4), "intercept": round(float(intercept), 3), "r_value": round(float(r_val), 4), "p_value": round(float(trend_p), 4)},
    "period_comparisons": [
        period_exp_stats([9, 10], "W9-W10 (Launch)"),
        period_exp_stats([11, 12], "W11-W12 (Mid)"),
        period_exp_stats([13, 14, 15, 16], "W13-W16 (Steady State)"),
    ],
    "city_heterogeneity": city_exp,
    "steady_state_w13_w16": ss_summary,
    "value_summary_8w": {
        "inc_orders_per_user": round(float(fd_orders_per_user - ct_orders_per_user), 5),
        "inc_orders_if_100pct_free": round(float((fd_orders_per_user - ct_orders_per_user) * len(exp)), 1),
        "inc_net_gmv_per_user": round(float(fd_net_gmv_per_user - ct_net_gmv_per_user), 2),
        "inc_var_cm_per_user": round(float(fd_var_cm_per_user - ct_var_cm_per_user), 2),
        "total_8w_profit_impact_actual_treat_arm": round(float((fd_var_cm_per_user - ct_var_cm_per_user) * n_treat), 2),
        "total_8w_profit_impact_if_100pct_free": round(float((fd_var_cm_per_user - ct_var_cm_per_user) * len(exp)), 2),
    },
}

# ---------------------------------------------------------------------------
# NIGHT REPEAT DISTRIBUTION (Q8 DEEP DIVE)
# ---------------------------------------------------------------------------
nr_dist = u_post_n["night_orders"].value_counts().sort_index()
nr_bins = {
    "1 order": int((u_post_n["night_orders"] == 1).sum()),
    "2 orders": int((u_post_n["night_orders"] == 2).sum()),
    "3-4 orders": int(u_post_n["night_orders"].between(3, 4).sum()),
    "5+ orders": int((u_post_n["night_orders"] >= 5).sum()),
}
# Cohort retention: first night order week vs ordering again in later weeks
first_nw = sl_night.groupby("customer_id")["week_num"].min().rename("cohort_week")
nw_pairs = sl_night[["customer_id", "week_num"]].drop_duplicates().merge(first_nw, on="customer_id")
cohort_tbl = nw_pairs.groupby(["cohort_week", "week_num"])["customer_id"].nunique().unstack(fill_value=0)
results["night_repeat_deep_dive"] = {
    "bins": nr_bins,
    "mean_orders_per_night_buyer": round(float(u_post_n["night_orders"].mean()), 3),
    "median_orders_per_night_buyer": float(u_post_n["night_orders"].median()),
    "max_orders_per_night_buyer": int(u_post_n["night_orders"].max()),
    "cohort_retention_counts": cohort_tbl.to_dict(),
    "pct_of_all_customers_ordered_night": round(float(100 * len(u_post_n) / len(customers)), 2),
    "repeat_by_exp_group": {
        grp: {
            "night_buyers": int(len(g)),
            "repeat_buyers": int((g["night_orders"] >= 2).sum()),
            "repeat_rate_pct": round(float(100 * (g["night_orders"] >= 2).mean()), 2),
            "avg_orders_per_buyer": round(float(g["night_orders"].mean()), 3),
        }
        for grp, g in u_conv.groupby("experiment_group")
    },
}

# ---------------------------------------------------------------------------
# BONUS 1: DO NIGHT USERS ORDER MORE DURING THE DAY TOO?
# (Observational cross-section + Pre/Post DiD + Causal Experiment ITT!)
# ---------------------------------------------------------------------------
u["is_night_user"] = (u["night_orders"] >= 1).astype(int)
u["night_bucket"] = np.where(u["night_orders"] == 0, "0 Night orders",
                    np.where(u["night_orders"] == 1, "1 Night order",
                    np.where(u["night_orders"] <= 3, "2-3 Night orders", "4+ Night orders")))

obs_summary = []
for flag, label in [(0, "Day-only users"), (1, "Night users (1+)")]:
    sub = u[u["is_night_user"] == flag]
    obs_summary.append({
        "segment": label,
        "users": int(len(sub)),
        "pre_day_orders_per_user": round(float(sub["pre_orders"].mean()), 4),
        "post_day_orders_per_user": round(float(sub["day_orders"].mean()), 4),
        "did_change_day_orders": round(float(sub["did_day_orders"].mean()), 4),
        "pct_change_day_orders": round(float(100 * (sub["day_orders"].mean() / sub["pre_orders"].mean() - 1)), 2) if sub["pre_orders"].mean() else 0,
        "post_night_orders_per_user": round(float(sub["night_orders"].mean()), 4),
    })

obs_buckets = []
for b in ["0 Night orders", "1 Night order", "2-3 Night orders", "4+ Night orders"]:
    sub = u[u["night_bucket"] == b]
    obs_buckets.append({
        "bucket": b,
        "users": int(len(sub)),
        "pre_day_orders_per_user": round(float(sub["pre_orders"].mean()), 4),
        "post_day_orders_per_user": round(float(sub["day_orders"].mean()), 4),
        "did_change_day_orders": round(float(sub["did_day_orders"].mean()), 4),
    })

# Formal DiD t-test comparing night users vs day-only users
did_night_vs_dayonly = welch_test(u.assign(g=np.where(u["is_night_user"]==1, "free_delivery", "control")).assign(experiment_group=lambda d: d["g"]), "did_day_orders", "DiD Day orders (Night users vs Day-only)")
# Formal pre-existing baseline difference!
pre_night_vs_dayonly = welch_test(u.assign(g=np.where(u["is_night_user"]==1, "free_delivery", "control")).assign(experiment_group=lambda d: d["g"]), "pre_orders", "Pre-launch Day orders (Night users vs Day-only)")
# Formal causal ITT spillover check (free_delivery vs control on day_orders & did_day_orders)
itt_day_post = welch_test(u, "day_orders", "Causal ITT: Post-launch Day orders/user")
itt_day_did = welch_test(u, "did_day_orders", "Causal ITT: DiD Day orders/user")

# Check city-level night order count correlation with day orders? Also check total pre vs post day orders overall!
results["bonus_day_spillover"] = {
    "observational_summary": obs_summary,
    "observational_buckets": obs_buckets,
    "pre_existing_diff_test": pre_night_vs_dayonly,
    "did_night_vs_dayonly_test": did_night_vs_dayonly,
    "causal_itt_post_day": itt_day_post,
    "causal_itt_did_day": itt_day_did,
    "total_pre_day_orders": int(len(pre)),
    "total_post_day_orders": int(len(sl_day)),
    "overall_day_change_pct": round(float(100 * (len(sl_day) / len(pre) - 1)), 2),
}

# ---------------------------------------------------------------------------
# BONUS 2: 4-WEEK NIGHT DEMAND FORECAST (WEEKS 17-20)
# ---------------------------------------------------------------------------
daily_night = sl_night.groupby(["order_date", "week_num", "dow_sun0"]).size().reset_index(name="orders")
daily_night["dt"] = pd.to_datetime(daily_night["order_date"])
daily_night = daily_night.sort_values("dt").reset_index(drop=True)
daily_night["t"] = np.arange(len(daily_night))

# Check day-of-week pattern!
dow_names = {0: "Sun", 1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat"}
dow_avg = daily_night.groupby("dow_sun0")["orders"].agg(["mean", "std", "count"]).reset_index()
dow_avg["day_name"] = dow_avg["dow_sun0"].map(dow_names)
overall_mean = daily_night["orders"].mean()
dow_avg["index"] = dow_avg["mean"] / overall_mean

# Model: linear trend (or steady-state level after novelty decay!) + DOW seasonal index
# Compare:
#   Model A: Linear trend across all 56 days + DOW multipliers
#   Model B: Steady-state (Weeks 12-16 = 35 days) mean + DOW multipliers (accounts for launch novelty decay!)
# Backtest on last 14 days (W15-W16) trained on W9-W14 (42 days)
def fit_seasonal_trend(train_df, test_days, use_trend=True):
    dow_idx = train_df.groupby("dow_sun0")["orders"].mean() / train_df["orders"].mean()
    deseas = train_df["orders"] / train_df["dow_sun0"].map(dow_idx)
    if use_trend:
        slp, icp, _, _, _ = stats.linregress(train_df["t"], deseas)
        preds = (icp + slp * test_days["t"].values) * test_days["dow_sun0"].map(dow_idx).values
        resid = train_df["orders"].values - (icp + slp * train_df["t"].values) * train_df["dow_sun0"].map(dow_idx).values
    else:
        lvl = deseas.mean()
        preds = lvl * test_days["dow_sun0"].map(dow_idx).values
        resid = train_df["orders"].values - lvl * train_df["dow_sun0"].map(dow_idx).values
    return preds, float(np.std(resid, ddof=2 if use_trend else 1)), dow_idx

bt_train_all = daily_night[daily_night["week_num"] <= 14]
bt_train_ss = daily_night[daily_night["week_num"].isin([12, 13, 14])]
bt_test = daily_night[daily_night["week_num"] >= 15]

p_all_trend, _, _ = fit_seasonal_trend(bt_train_all, bt_test, use_trend=True)
p_all_flat, _, _ = fit_seasonal_trend(bt_train_all, bt_test, use_trend=False)
p_ss_flat, _, _ = fit_seasonal_trend(bt_train_ss, bt_test, use_trend=False)

def err_metrics(actual, pred):
    mape = float(np.mean(np.abs(actual - pred) / actual) * 100)
    rmse = float(np.sqrt(np.mean((actual - pred) ** 2)))
    return {"mape_pct": round(mape, 2), "rmse": round(rmse, 2)}

bt_metrics = {
    "all_weeks_linear_trend_dow": err_metrics(bt_test["orders"].values, p_all_trend),
    "all_weeks_flat_dow": err_metrics(bt_test["orders"].values, p_all_flat),
    "post_novelty_flat_dow": err_metrics(bt_test["orders"].values, p_ss_flat),
}

# Produce 4-week forecast (2026-11-23 to 2026-12-20 = Weeks 17-20) using best-motivated model (post-novelty W12-W16 seasonal level!)
fc_dates = pd.date_range("2026-11-23", "2026-12-20", freq="D")
fc_df = pd.DataFrame({
    "order_date": fc_dates.strftime("%Y-%m-%d"),
    "dt": fc_dates,
    "t": np.arange(len(daily_night), len(daily_night) + len(fc_dates)),
    "dow_sun0": ((fc_dates.dayofweek + 1) % 7),  # Sun=0..Sat=6 to match SQLite %w
    "week_num": np.repeat([17, 18, 19, 20], 7),
})
ss_train = daily_night[daily_night["week_num"] >= 12]
fc_preds, fc_sigma, fc_dow_idx = fit_seasonal_trend(ss_train, fc_df, use_trend=False)
fc_df["forecast"] = np.round(fc_preds, 1)
fc_df["lo95"] = np.round(fc_preds - 1.96 * fc_sigma, 1)
fc_df["hi95"] = np.round(fc_preds + 1.96 * fc_sigma, 1)
fc_df["lo80"] = np.round(fc_preds - 1.28 * fc_sigma, 1)
fc_df["hi80"] = np.round(fc_preds + 1.28 * fc_sigma, 1)
fc_df["day_name"] = fc_df["dow_sun0"].map(dow_names)

fc_weekly = fc_df.groupby("week_num").agg(
    start_date=("order_date", "min"),
    end_date=("order_date", "max"),
    forecast_orders=("forecast", "sum"),
).reset_index()
wk_sigma = np.sqrt(7) * fc_sigma
fc_weekly["lo95"] = np.round(fc_weekly["forecast_orders"] - 1.96 * wk_sigma, 0)
fc_weekly["hi95"] = np.round(fc_weekly["forecast_orders"] + 1.96 * wk_sigma, 0)
fc_weekly["forecast_orders"] = np.round(fc_weekly["forecast_orders"], 0)
# Implied city shares from W12-W16
ss_city_share = sl_night[sl_night["week_num"] >= 12]["city"].value_counts(normalize=True).to_dict()
# Implied CM if mixed pricing vs control pricing continues
ss_avg_var_cm_mixed = float((sl_night[sl_night["week_num"] >= 12]["net_revenue"] - sl_night[sl_night["week_num"] >= 12]["rider_cost"] - sl_night[sl_night["week_num"] >= 12]["packaging_cost"]).mean())
fc_weekly["est_fixed_store_cost"] = 16 * 7 * 2300.0
fc_weekly["est_cm_mixed_pricing"] = np.round(fc_weekly["forecast_orders"] * ss_avg_var_cm_mixed - fc_weekly["est_fixed_store_cost"], 0)

results["bonus_forecast"] = {
    "dow_seasonality": dow_avg.sort_values("dow_sun0").to_dict(orient="records"),
    "backtest_w15_w16": bt_metrics,
    "model_used": "Post-novelty (W12-W16) seasonal DOW level model",
    "daily_sigma": round(fc_sigma, 2),
    "historical_daily": daily_night[["order_date", "week_num", "dow_sun0", "orders"]].to_dict(orient="records"),
    "forecast_daily": fc_df[["order_date", "week_num", "day_name", "forecast", "lo80", "hi80", "lo95", "hi95"]].to_dict(orient="records"),
    "forecast_weekly": fc_weekly.to_dict(orient="records"),
    "ss_city_share": {k: round(float(v), 4) for k, v in ss_city_share.items()},
    "total_4w_forecast_orders": int(round(fc_df["forecast"].sum())),
    "total_4w_lo95": int(round(fc_df["forecast"].sum() - 1.96 * np.sqrt(28) * fc_sigma)),
    "total_4w_hi95": int(round(fc_df["forecast"].sum() + 1.96 * np.sqrt(28) * fc_sigma)),
}

# Save complete results JSON
with open(OUT_DIR / "analysis_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

# ---------------------------------------------------------------------------
# EXPORT COMPACT CUBE FOR INTERACTIVE HTML DASHBOARD (M5)
# Filterable by city x hour_band x week_num x experiment_group!
# ---------------------------------------------------------------------------
# Aggregate all 16 weeks at grain: (city, hour_band, week_num, experiment_group)
cube = fct.groupby(["city", "hour_band", "time_band", "since_launch", "week_num", "experiment_group"]).agg(
    orders=("order_id", "count"),
    gmv=("gmv", "sum"),
    discount=("discount", "sum"),
    delivery_fee=("delivery_fee", "sum"),
    refund_gmv=("refund_gmv", "sum"),
    refund_orders=("is_refunded", "sum"),
    net_revenue=("net_revenue", "sum"),
    rider_cost=("rider_cost", "sum"),
    packaging_cost=("packaging_cost", "sum"),
    night_store_cost=("allocated_night_store_cost", "sum"),
    on_time_orders=("is_on_time", "sum"),
    sum_delivered_min=("delivered_minutes", "sum"),
    sum_promised_min=("promised_minutes", "sum"),
).reset_index()

# Store-level drill-down cube (since launch): (store_id, city, time_band, week_num, experiment_group)
store_cube = sl.groupby(["store_id", "city", "time_band", "hour_band", "week_num", "experiment_group"]).agg(
    orders=("order_id", "count"),
    gmv=("gmv", "sum"),
    discount=("discount", "sum"),
    delivery_fee=("delivery_fee", "sum"),
    refund_gmv=("refund_gmv", "sum"),
    net_revenue=("net_revenue", "sum"),
    rider_cost=("rider_cost", "sum"),
    packaging_cost=("packaging_cost", "sum"),
    night_store_cost=("allocated_night_store_cost", "sum"),
    on_time_orders=("is_on_time", "sum"),
    sum_delivered_min=("delivered_minutes", "sum"),
).reset_index()

# Hourly profile (since launch): (city, hour_ist, experiment_group)
hour_cube = sl.groupby(["city", "hour_ist", "experiment_group"]).agg(
    orders=("order_id", "count"),
    gmv=("gmv", "sum"),
    net_revenue=("net_revenue", "sum"),
    rider_cost=("rider_cost", "sum"),
    packaging_cost=("packaging_cost", "sum"),
    night_store_cost=("allocated_night_store_cost", "sum"),
    on_time_orders=("is_on_time", "sum"),
    sum_delivered_min=("delivered_minutes", "sum"),
).reset_index()

# Repeat rate lookup (for any slice of city x experiment_group x time_band since launch)
repeat_cube = []
for city_opt in ["All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    for grp_opt in ["All", "control", "free_delivery"]:
        for tb_opt in ["All", "night", "day"]:
            d = sl
            if city_opt != "All": d = d[d["city"] == city_opt]
            if grp_opt != "All": d = d[d["experiment_group"] == grp_opt]
            if tb_opt != "All": d = d[d["time_band"] == tb_opt]
            uc = d.groupby("customer_id").size()
            repeat_cube.append({
                "city": city_opt,
                "experiment_group": grp_opt,
                "time_band": tb_opt,
                "customers": int(len(uc)),
                "repeat_customers": int((uc >= 2).sum()),
            })

# Round float columns for compact JSON
for df_c in [cube, store_cube, hour_cube]:
    for col in df_c.select_dtypes(include=[np.floating]).columns:
        df_c[col] = df_c[col].round(2)

# Store metadata
store_meta = stores.to_dict(orient="records")
# Assigned users by city x experiment_group
assigned_meta = (
    customers.merge(exp, on="customer_id")
    .groupby(["city", "experiment_group"])
    .size()
    .reset_index(name="assigned_users")
    .to_dict(orient="records")
)

dashboard_payload = {
    "cube": cube.to_dict(orient="records"),
    "store_cube": store_cube.to_dict(orient="records"),
    "hour_cube": hour_cube.to_dict(orient="records"),
    "repeat_cube": repeat_cube,
    "store_meta": store_meta,
    "assigned_meta": assigned_meta,
    "weekly_exp": weekly_exp,
    "city_exp": city_exp,
    "forecast": results["bonus_forecast"],
    "consolidation": consolidation_scenarios,
    "spillover": results["bonus_day_spillover"],
    "m1_dq": {
        "raw_rows": results["m1_data_quality"]["raw_rows"],
        "naive_exact_dups": results["m1_data_quality"]["naive_exact_dups"],
        "total_dup_rows_removed": results["m1_data_quality"]["total_dup_rows_removed"],
        "test_rows_unique": results["m1_data_quality"]["test_rows_unique"],
        "utc_raw_rows": results["m1_data_quality"]["utc_raw_rows"],
        "delivered_unique_rows": results["m1_data_quality"]["delivered_unique_rows"],
        "refund_unique_rows": results["m1_data_quality"]["refund_unique_rows"],
        "cancelled_unique_rows": results["m1_data_quality"]["cancelled_unique_rows"],
    },
}

with open(OUT_DIR / "dashboard_data.json", "w", encoding="utf-8") as f:
    json.dump(dashboard_payload, f, separators=(",", ":"))

conn.close()

# Print high-signal summary to stdout!
print("=" * 80)
print("UNIT ECONOMICS BY HOUR BAND (SINCE LAUNCH)")
print("=" * 80)
print(pd.DataFrame(ue_hour_band)[["hour_band", "orders", "avg_gmv", "avg_net_revenue", "avg_rider_cost", "avg_var_cm", "avg_night_store_cost", "cm_per_order", "on_time_pct", "refund_rate_gmv_pct"]].to_string(index=False))

print("\n" + "=" * 80)
print("NIGHT UNIT ECONOMICS BY CITY (SINCE LAUNCH)")
print("=" * 80)
print(pd.DataFrame([r for r in ue_city_band if r["time_band"]=="night"])[["city", "orders", "orders_per_store_night", "breakeven_orders_per_store_night", "avg_net_revenue", "avg_var_cm", "avg_night_store_cost", "cm_per_order", "total_cm"]].to_string(index=False))

print("\n" + "=" * 80)
print("NIGHT UNIT ECONOMICS BY CITY x EXPERIMENT GROUP (SINCE LAUNCH)")
print("=" * 80)
print(pd.DataFrame(ue_night_city_exp)[["city", "experiment_group", "orders", "avg_gmv", "avg_delivery_fee", "avg_net_revenue", "avg_var_cm", "avg_night_store_cost", "cm_per_order", "breakeven_orders_at_group_var_cm"]].to_string(index=False))

print("\n" + "=" * 80)
print("FULL ROLLOUT PROJECTION (FREE DELIVERY vs CONTROL, ALL 16 STORES)")
print("=" * 80)
print(pd.DataFrame(ue_night_exp)[["experiment_group", "orders", "avg_var_cm", "projected_full_rollout_orders_8w", "projected_orders_per_store_night", "breakeven_orders_per_store_night", "projected_full_rollout_total_cm_8w", "projected_cm_per_order"]].to_string(index=False))

print("\n" + "=" * 80)
print("CONSOLIDATION SCENARIOS (CONTROL FEE Rs 25)")
print("=" * 80)
print(pd.DataFrame(consolidation_scenarios).to_string(index=False))

print("\n" + "=" * 80)
print("EXPERIMENT SRM & BALANCE CHECKS")
print("=" * 80)
print("SRM:", results["m4_experiment"]["srm"])
print("City chi2:", results["m4_experiment"]["city_balance_chi2"]["chi2"], "p=", results["m4_experiment"]["city_balance_chi2"]["p_value"])
print(pd.DataFrame(balance_checks)[["metric", "mean_treat", "mean_ctrl", "lift_pct", "p_value"]].to_string(index=False))

print("\n" + "=" * 80)
print("EXPERIMENT ITT EFFECTS (N=42,000)")
print("=" * 80)
print(pd.DataFrame(itt_effects)[["metric", "mean_treat", "mean_ctrl", "diff", "lift_pct", "ci95_lo_pct", "ci95_hi_pct", "p_value"]].to_string(index=False))

print("\n" + "=" * 80)
print("EXPERIMENT CONDITIONAL EFFECTS")
print("=" * 80)
print(pd.DataFrame(cond_order_effects + cond_user_effects)[["metric", "mean_treat", "mean_ctrl", "diff", "lift_pct", "p_value"]].to_string(index=False))

print("\n" + "=" * 80)
print("WEEKLY NOVELTY CHECK (TREND:", results["m4_experiment"]["novelty_trend"], ")")
print("=" * 80)
print(pd.DataFrame(weekly_exp)[["week_label", "orders_treat", "orders_ctrl", "lift_pct", "ci95_lo_pct", "ci95_hi_pct", "p_value", "conv_lift_pct", "var_cm_diff"]].to_string(index=False))

print("\n" + "=" * 80)
print("CITY HETEROGENEITY")
print("=" * 80)
print(pd.DataFrame(city_exp)[["city", "orders_treat", "orders_ctrl", "lift_pct", "ci95_lo_pct", "ci95_hi_pct", "p_value", "var_cm_diff_per_user"]].to_string(index=False))

print("\n" + "=" * 80)
print("BONUS 1: DAY SPILLOVER (OBS vs CAUSAL)")
print("=" * 80)
print(pd.DataFrame(obs_summary).to_string(index=False))
print("Pre-existing diff (night vs day-only):", pre_night_vs_dayonly["diff"], "p=", pre_night_vs_dayonly["p_value"])
print("DiD (night vs day-only):", did_night_vs_dayonly["diff"], "p=", did_night_vs_dayonly["p_value"])
print("Causal ITT post day orders:", itt_day_post["diff"], f"({itt_day_post['lift_pct']}%)", "p=", itt_day_post["p_value"])
print("Causal ITT DiD day orders:", itt_day_did["diff"], "p=", itt_day_did["p_value"])

print("\n" + "=" * 80)
print("BONUS 2: FORECAST BACKTEST & 4-WEEK TOTAL")
print("=" * 80)
print("Backtest W15-W16:", bt_metrics)
print(pd.DataFrame(fc_weekly).to_string(index=False))
print("4-week total:", results["bonus_forecast"]["total_4w_forecast_orders"], f"[{results['bonus_forecast']['total_4w_lo95']}, {results['bonus_forecast']['total_4w_hi95']}]")
print("\nNIGHT REPEAT DEEP DIVE:")
print(results["night_repeat_deep_dive"]["bins"])
print(results["night_repeat_deep_dive"]["repeat_by_exp_group"])
print("\nDashboard JSON bytes:", (OUT_DIR / "dashboard_data.json").stat().st_size)
