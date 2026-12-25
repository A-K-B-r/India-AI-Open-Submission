import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl — Executive Dashboard",
    page_icon="🌙",
    layout="wide",
)

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "processed"


@st.cache_data
def load_data():
    with open(DATA / "dashboard_data.json", encoding="utf-8") as f:
        dash = json.load(f)
    with open(DATA / "analysis_results.json", encoding="utf-8") as f:
        res = json.load(f)
    with open(DATA / "extra_checks.json", encoding="utf-8") as f:
        ext = json.load(f)
    return dash, res, ext


dash, res, ext = load_data()
cube = pd.DataFrame(dash["cube"])
store_cube = pd.DataFrame(dash["store_cube"])
hour_cube = pd.DataFrame(dash["hour_cube"])
repeat_df = pd.DataFrame(dash["repeat_cube"])
store_meta = pd.DataFrame(dash["store_meta"])

# Header
st.title("Zippto Night Owl — Executive Analytics Dashboard")
st.caption(
    "Midnight-to-4 AM Delivery Business Case · 16 Weeks (Aug 3 – Nov 22, 2026) · "
    "316,981 Clean Delivered Orders · Decision: Keep Night, End Free Delivery, Right-Size Stores"
)

st.info(
    "**Executive Verdict:** Night orders earn **+₹61.99 variable CM/order** at the ₹25 control fee "
    "(Bengaluru is already profitable). Free delivery lift collapsed from **+36.6% (W9) to −0.03% (W16)** "
    "while losing **−₹12.48/user** (−₹5.24L projected/8 wks). End free delivery & consolidate 16 → 6–8 dark stores."
)

# Sidebar Filters
with st.sidebar:
    st.header("Global Filters")
    city_sel = st.selectbox("City", ["All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
    hour_sel = st.selectbox(
        "Hour Band (IST)",
        [
            "All",
            "00-03 (Night)",
            "Day Only (06-23)",
            "06-11 (Morning)",
            "12-16 (Afternoon)",
            "17-21 (Evening Peak)",
            "22-23 (Late Night)",
        ],
    )
    week_sel = st.selectbox(
        "Week Window",
        ["Since Launch (W9-W16)", "All 16 Weeks (W1-W16)", "Pre-Launch (W1-W8)"]
        + [f"Week {w}" for w in range(9, 17)],
    )
    exp_sel = st.selectbox("Experiment Group", ["All", "control", "free_delivery"])
    st.divider()
    st.markdown("**Data Pipeline Checks**")
    st.caption(
        "• 340,249 raw → 316,981 delivered\n"
        "• 3,702 dups removed (1,133 naive)\n"
        "• 102,224 UTC rows → IST (+8,835 night)\n"
        "• 10,005 refunds linked (-R, +6h)"
    )

# Filter cube
f = cube.copy()
if city_sel != "All":
    f = f[f["city"] == city_sel]
if hour_sel == "Day Only (06-23)":
    f = f[f["time_band"] == "day"]
elif hour_sel != "All":
    f = f[f["hour_band"] == hour_sel]
if week_sel == "Since Launch (W9-W16)":
    f = f[f["since_launch"] == 1]
elif week_sel == "Pre-Launch (W1-W8)":
    f = f[f["since_launch"] == 0]
elif week_sel.startswith("Week "):
    wn = int(week_sel.split()[1])
    f = f[f["week_num"] == wn]
if exp_sel != "All":
    f = f[f["experiment_group"] == exp_sel]

# KPI Strip
orders = int(f["orders"].sum())
gmv = float(f["gmv"].sum())
refund_gmv = float(f["refund_gmv"].sum())
net_gmv = gmv - refund_gmv
net_rev = float(f["net_revenue"].sum())
rider_c = float(f["rider_cost"].sum())
pack_c = float(f["packaging_cost"].sum())
store_c = float(f["night_store_cost"].sum())
var_cm = net_rev - rider_c - pack_c
cm = var_cm - store_c
aov = gmv / orders if orders else 0.0
cm_ord = cm / orders if orders else 0.0
var_cm_ord = var_cm / orders if orders else 0.0
ot_pct = 100.0 * f["on_time_orders"].sum() / orders if orders else 0.0
avg_del = f["sum_delivered_min"].sum() / orders if orders else 0.0
avg_sla = f["sum_promised_min"].sum() / orders if orders else 0.0
night_share = 100.0 * f.loc[f["time_band"] == "night", "orders"].sum() / orders if orders else 0.0

tb_key = "night" if hour_sel == "00-03 (Night)" else ("day" if hour_sel == "Day Only (06-23)" else "All")
rep_match = repeat_df[
    (repeat_df["city"] == city_sel)
    & (repeat_df["experiment_group"] == exp_sel)
    & (repeat_df["time_band"] == tb_key)
]
rep_str = "—"
rep_sub = "W9-W16 full band only"
if week_sel == "Since Launch (W9-W16)" and hour_sel in ("All", "00-03 (Night)", "Day Only (06-23)") and len(rep_match):
    rc = int(rep_match["repeat_customers"].iloc[0])
    tc = int(rep_match["customers"].iloc[0])
    rep_str = f"{100.0 * rc / tc:.2f}%"
    rep_sub = f"{rc:,} / {tc:,} buyers"

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Delivered Orders", f"{orders:,}", f"{night_share:.1f}% night share")
c2.metric("Net GMV", f"₹{net_gmv / 1e7:.2f} Cr" if net_gmv >= 1e7 else f"₹{net_gmv / 1e5:.2f} L", f"Ref: {100*refund_gmv/gmv:.2f}%" if gmv else "—")
c3.metric("AOV (GMV)", f"₹{aov:,.0f}", f"Disc: ₹{f['discount'].sum()/orders:.1f}" if orders else "—")
c4.metric("CM / Order", f"₹{cm_ord:+.2f}", f"Var: ₹{var_cm_ord:+.1f}")
c5.metric("Repeat Rate (2+)", rep_str, rep_sub)
c6.metric("On-Time %", f"{ot_pct:.2f}%", f"{avg_del:.2f}m vs {avg_sla:.1f}m SLA")

# Tabs
t1, t2, t3, t4, t5, t6 = st.tabs([
    "Overview", "Unit Economics", "Experiment & Novelty",
    "Store Drill-Down", "Forecast & Spillover", "Ask the Data & Q1–Q12"
])

with t1:
    col1, col2 = st.columns([1.4, 1])
    with col1:
        wk = f.groupby("week_num", as_index=False).agg(
            orders=("orders", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
        )
        wk["cm_per_order"] = (wk["net_revenue"] - wk["rider_cost"] - wk["packaging_cost"] - wk["night_store_cost"]) / wk["orders"]
        fig_w = go.Figure()
        fig_w.add_bar(x=[f"W{w}" for w in wk["week_num"]], y=wk["orders"], name="Orders", marker_color="#0D9488", opacity=0.85)
        fig_w.add_scatter(x=[f"W{w}" for w in wk["week_num"]], y=wk["cm_per_order"], name="CM / Order (₹)", yaxis="y2", mode="lines+markers", line=dict(color="#0F2942", width=2.5))
        fig_w.update_layout(
            title="Weekly Orders & CM / Order",
            yaxis=dict(title="Orders"),
            yaxis2=dict(title="CM / Order (₹)", overlaying="y", side="right"),
            legend=dict(orientation="h", y=1.12),
            height=360,
        )
        st.plotly_chart(fig_w, use_container_width=True)
    with col2:
        ct = f.groupby("city", as_index=False).agg(
            orders=("orders", "sum"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            on_time_orders=("on_time_orders", "sum"),
        )
        ct["Net GMV (₹)"] = (ct["gmv"] - ct["refund_gmv"]).round(0)
        ct["AOV (₹)"] = (ct["gmv"] / ct["orders"]).round(0)
        ct["CM / Ord (₹)"] = ((ct["net_revenue"] - ct["rider_cost"] - ct["packaging_cost"] - ct["night_store_cost"]) / ct["orders"]).round(2)
        ct["OT %"] = (100 * ct["on_time_orders"] / ct["orders"]).round(2)
        st.subheader("City Breakdown")
        st.dataframe(ct[["city", "orders", "Net GMV (₹)", "AOV (₹)", "CM / Ord (₹)", "OT %"]].sort_values("Net GMV (₹)", ascending=False), hide_index=True, use_container_width=True)

    hc = hour_cube.copy()
    if city_sel != "All":
        hc = hc[hc["city"] == city_sel]
    if exp_sel != "All":
        hc = hc[hc["experiment_group"] == exp_sel]
    hsum = hc.groupby("hour_ist", as_index=False).agg(orders=("orders", "sum"))
    hsum["band"] = np.where(hsum["hour_ist"] <= 3, "Night (₹58 rider)", np.where(hsum["hour_ist"] >= 22, "Late Eve (₹42 rider)", "Day (₹34 rider)"))
    fig_h = px.bar(
        hsum, x="hour_ist", y="orders", color="band",
        color_discrete_map={"Night (₹58 rider)": "#DC2626", "Day (₹34 rider)": "#0D9488", "Late Eve (₹42 rider)": "#D97706"},
        labels={"hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders"},
        title="Hourly Demand Profile (W9–W16, Clean IST — 04:00–05:59 Closed)",
    )
    fig_h.update_layout(height=320, xaxis=dict(dtick=1))
    st.plotly_chart(fig_h, use_container_width=True)

with t2:
    hb = f.groupby("hour_band", as_index=False).agg(
        orders=("orders", "sum"), gmv=("gmv", "sum"), net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"), packaging_cost=("packaging_cost", "sum"), night_store_cost=("night_store_cost", "sum"),
    )
    hb["AOV (₹)"] = (hb["gmv"] / hb["orders"]).round(2)
    hb["Net Rev (₹)"] = (hb["net_revenue"] / hb["orders"]).round(2)
    hb["Rider (₹)"] = (hb["rider_cost"] / hb["orders"]).round(2)
    hb["Var CM (₹)"] = ((hb["net_revenue"] - hb["rider_cost"] - hb["packaging_cost"]) / hb["orders"]).round(2)
    hb["Store (₹)"] = (hb["night_store_cost"] / hb["orders"]).round(2)
    hb["Net CM (₹)"] = (hb["Var CM (₹)"] - hb["Store (₹)"]).round(2)
    st.subheader("Contribution Margin Build-Up by Hour Band")
    st.dataframe(hb[["hour_band", "orders", "AOV (₹)", "Net Rev (₹)", "Rider (₹)", "Var CM (₹)", "Store (₹)", "Net CM (₹)"]], hide_index=True, use_container_width=True)

    st.subheader("Interactive Night Breakeven & Consolidation Simulator")
    s1, s2, s3, s4 = st.columns(4)
    k_stores = s1.slider("Open Night Stores / City", 1, 4, 2)
    ret_pct = s2.slider("Demand Retention (<4 stores, %)", 65, 100, 85, step=5)
    fee_val = s3.slider("Night Delivery Fee (₹)", 0, 35, 25, step=5)
    no_promo = s4.checkbox("Eliminate NIGHT15 promo")

    cons_base = pd.DataFrame(dash["consolidation"])
    ctrl_city_ue = {r["city"]: r for r in res["m2_unit_economics"]["night_city_exp"] if r["experiment_group"] == "control"}
    eff_ret = 1.0 if k_stores == 4 else ret_pct / 100.0
    sim_rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        base_n = cons_base[(cons_base["city"] == city) & (cons_base["open_stores"] == 4)]["orders_8w"].iloc[0]
        cr = ctrl_city_ue[city]
        proj_o = base_n * eff_ret
        vc = cr["avg_var_cm"] + (fee_val - 25) + (cr["avg_discount"] * 0.78 if no_promo else 0.0)
        fix = k_stores * 56 * 2300.0
        net = proj_o * vc - fix
        sim_rows.append({
            "City": city, "Proj. Orders (8w)": round(proj_o),
            "Orders / Store-Night": round(proj_o / (k_stores * 56), 1),
            "Var CM / Ord (₹)": round(vc, 2), "Fixed Cost (₹)": round(fix),
            "Net CM 8w (₹)": round(net), "CM / Ord (₹)": round(net / proj_o, 2),
        })
    sim_df = pd.DataFrame(sim_rows)
    st.dataframe(sim_df, hide_index=True, use_container_width=True)
    tot_net = sim_df["Net CM 8w (₹)"].sum()
    st.success(f"**Portfolio Total ({k_stores*4} open night stores):** Net 8-week CM = **₹{tot_net:,.0f}**")

with t3:
    wk_exp = pd.DataFrame(dash["weekly_exp"])
    fig_nov = go.Figure()
    fig_nov.add_scatter(
        x=wk_exp["week_label"], y=wk_exp["lift_pct"], mode="lines+markers",
        name="Weekly Lift % (±95% CI)", line=dict(color="#0D9488", width=2.5),
        error_y=dict(type="data", symmetric=False, array=wk_exp["ci95_hi_pct"] - wk_exp["lift_pct"], arrayminus=wk_exp["lift_pct"] - wk_exp["ci95_lo_pct"]),
    )
    tr = res["m4_experiment"]["novelty_trend"]
    fig_nov.add_scatter(x=wk_exp["week_label"], y=tr["intercept"] + tr["slope_pct_per_week"] * wk_exp["week_num"], mode="lines", name=f"Trend ({tr['slope_pct_per_week']:.2f} pp/wk)", line=dict(color="#DC2626", dash="dashdot"))
    fig_nov.add_hline(y=0, line_color="#0F2942", line_width=1)
    fig_nov.add_hline(y=14.855, line_color="#64748B", line_dash="dash", annotation_text="8-wk pooled (+14.9%)")
    fig_nov.update_layout(title="Weekly Free-Delivery Lift & Novelty Decay (n=42,000, SRM p=0.339)", yaxis_title="Lift (%)", height=360)
    st.plotly_chart(fig_nov, use_container_width=True)

    c_l, c_r = st.columns(2)
    with c_l:
        st.subheader("ITT Treatment Effects (W9–W16)")
        st.dataframe(pd.DataFrame(res["m4_experiment"]["itt_effects"])[["metric", "mean_treat", "mean_ctrl", "lift_pct", "p_value"]], hide_index=True, use_container_width=True)
    with c_r:
        st.subheader("City Heterogeneity")
        st.dataframe(pd.DataFrame(dash["city_exp"])[["city", "orders_treat", "orders_ctrl", "lift_pct", "ci95_lo_pct", "ci95_hi_pct", "var_cm_diff_per_user"]], hide_index=True, use_container_width=True)

with t4:
    sc = store_cube.copy()
    if city_sel != "All":
        sc = sc[sc["city"] == city_sel]
    if hour_sel == "Day Only (06-23)":
        sc = sc[sc["time_band"] == "day"]
    elif hour_sel != "All":
        sc = sc[sc["hour_band"] == hour_sel]
    if week_sel.startswith("Week "):
        sc = sc[sc["week_num"] == int(week_sel.split()[1])]
    if exp_sel != "All":
        sc = sc[sc["experiment_group"] == exp_sel]
    st_agg = sc.groupby(["store_id", "city"], as_index=False).agg(
        orders=("orders", "sum"), gmv=("gmv", "sum"), net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"), packaging_cost=("packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"), on_time_orders=("on_time_orders", "sum"), sum_delivered_min=("sum_delivered_min", "sum"),
    )
    st_agg = st_agg.merge(store_meta[["store_id", "night_enabled"]], on="store_id", how="left")
    st_agg["Total CM (₹)"] = (st_agg["net_revenue"] - st_agg["rider_cost"] - st_agg["packaging_cost"] - st_agg["night_store_cost"]).round(0)
    st_agg["CM / Ord (₹)"] = (st_agg["Total CM (₹)"] / st_agg["orders"]).round(2)
    st_agg["OT %"] = (100 * st_agg["on_time_orders"] / st_agg["orders"]).round(1)
    st_agg["Avg Min"] = (st_agg["sum_delivered_min"] / st_agg["orders"]).round(2)
    st.subheader("Store-Level Drill-Down (W9–W16)")
    st.dataframe(st_agg[["store_id", "city", "night_enabled", "orders", "Total CM (₹)", "CM / Ord (₹)", "OT %", "Avg Min"]].sort_values("CM / Ord (₹)"), hide_index=True, use_container_width=True)

with t5:
    fc = dash["forecast"]
    hd = pd.DataFrame(fc["historical_daily"])
    fd = pd.DataFrame(fc["forecast_daily"])
    fig_fc = go.Figure()
    fig_fc.add_scatter(x=hd["order_date"], y=hd["orders"], name="Actual (W9–W16)", line=dict(color="#0F2942", width=2))
    fig_fc.add_scatter(x=fd["order_date"], y=fd["forecast"], name="Forecast (W17–W20: 14,272)", line=dict(color="#0D9488", width=2, dash="dash"))
    fig_fc.add_scatter(x=list(fd["order_date"]) + list(fd["order_date"][::-1]), y=list(fd["hi95"]) + list(fd["lo95"][::-1]), fill="toself", fillcolor="rgba(13,148,136,0.16)", line=dict(color="rgba(0,0,0,0)"), name="95% PI")
    fig_fc.update_layout(title="4-Week Night Demand Forecast (Post-Novelty DOW Model, Backtest MAPE: 3.24%)", yaxis_title="Daily Night Orders", height=360)
    st.plotly_chart(fig_fc, use_container_width=True)

    st.subheader("Bonus 1: Do Night Users Order More During the Day?")
    st.dataframe(pd.DataFrame(dash["spillover"]["observational_summary"]), hide_index=True, use_container_width=True)
    st.caption("Observational DiD = −0.053 (p=0.089, ns) · Causal ITT from free night delivery onto day orders = +0.033/user (p=0.275, ns). No spillover evidence.")

with t6:
    st.subheader("Ask the Data (Deterministic Verified Q&A)")
    q_in = st.text_input("Ask about Zippto Night Owl (e.g., worst city, free delivery, breakeven, spillover, forecast, duplicates):")
    if q_in:
        s = q_in.lower()
        if any(k in s for k in ["worst", "hyderabad", "negative"]):
            st.success("Hyderabad has the most negative night CM: **−₹52.14/order** (₹−2.64L/8 wks). Ranking: Hyderabad (−₹52.14), Gurugram (−₹50.65), Mumbai (−₹9.41), Bengaluru (−₹1.77).")
        elif any(k in s for k in ["free", "experiment", "lift", "novelty"]):
            st.success("Pooled 8-wk lift = **+14.86%** (0.7467 vs 0.6501, p=1.7e-10), but decays **−4.26 pp/wk** to **−0.03% in W16 (ns)** while losing **−₹12.48 var CM/user**.")
        elif any(k in s for k in ["breakeven", "break-even", "store", "consolidat"]):
            st.success("Breakeven = **37.1 orders/store-night** at ₹25 fee vs **61.7** at ₹0 fee. Consolidating 16 → 8 stores at ₹25 fee (85% retention) flips CM to **+₹4.08L / 8 wks**.")
        elif any(k in s for k in ["spillover", "day", "repeat", "habit"]):
            st.success("Night repeat rate = **85.72%** (control: 83.26%). Day spillover: **NO** (DiD = −0.053, p=0.089; causal ITT = +0.033, p=0.275).")
        elif any(k in s for k in ["forecast", "predict", "w17"]):
            st.success("4-week forecast (W17–W20): **14,272 orders** (~3,568/wk, 95% PI [14,095, 14,449], backtest MAPE **3.24%**).")
        elif any(k in s for k in ["dup", "utc", "clean", "quality"]):
            st.success("Cleaned 340,249 → **316,981** delivered: **3,702** dups removed (1,133 naive exact), **102,224** UTC rows fixed (+8,835 night orders), **900** QA test orders removed, **10,005** refunds linked (+6h after parent).")
        else:
            st.info("Try keywords: `worst city`, `free delivery`, `breakeven`, `spillover`, `forecast`, `duplicates`.")

    st.subheader("Verified SQL Answers (Q1–Q12)")
    sql_text = (BASE / "sql" / "12_questions.sql").read_text(encoding="utf-8")
    with st.expander("View Full `sql/12_questions.sql`"):
        st.code(sql_text, language="sql")
