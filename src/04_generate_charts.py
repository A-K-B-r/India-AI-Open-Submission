import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.ticker as mtick

# Palette: restrained executive navy / teal / amber / coral / slate
NAVY = "#0F2942"
TEAL = "#0D9488"
TEAL_LIGHT = "#5EEAD4"
AMBER = "#D97706"
CORAL = "#DC2626"
SLATE = "#64748B"
SLATE_LIGHT = "#CBD5E1"
BG = "#FFFFFF"
GRID = "#E2E8F0"

plt.rcParams.update({
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "axes.edgecolor": SLATE_LIGHT,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.7,
    "axes.axisbelow": True,
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.titlecolor": NAVY,
    "axes.labelsize": 9.5,
    "axes.labelcolor": "#334155",
    "xtick.color": "#334155",
    "ytick.color": "#334155",
    "legend.frameon": True,
    "legend.facecolor": "#FFFFFF",
    "legend.edgecolor": GRID,
    "savefig.dpi": 240,
    "savefig.bbox": "tight",
    "savefig.facecolor": BG,
})

DATA = Path("zippto-night-owl/data/processed")
FIG = Path("zippto-night-owl/reports/figures")
FIG.mkdir(parents=True, exist_ok=True)

with open(DATA / "analysis_results.json") as f:
    res = json.load(f)
with open(DATA / "extra_checks.json") as f:
    ext = json.load(f)

def clean_spines(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

# =========================================================================
# FIG 1: Data Quality Waterfall + UTC Boundary Shift Impact
# =========================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), gridspec_kw={"width_ratios": [1.35, 1]})

stages = ["Raw\nrows", "Remove\nexact+norm\ndups (-3,702)", "Remove\nQA test\n(-900)", "Separate\nrefunds\n(-10,005)", "Exclude\ncancelled\n(-8,661)", "Clean\ndelivered\norders"]
bottoms = [0, 336547, 335647, 325642, 316981, 0]
heights = [340249, 3702, 900, 10005, 8661, 316981]
colors = [NAVY, CORAL, AMBER, SLATE, SLATE, TEAL]

bars = ax1.bar(stages, heights, bottom=bottoms, color=colors, width=0.62, edgecolor="white", linewidth=0.8)
ax1.set_ylim(290000, 355000)
# Show exact baseline note since y-axis broken visually for clarity
ax1.set_yticks([295000, 310000, 325000, 340000, 355000])
ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
# Draw full total bars for start/end properly from 290k
bars[0].set_y(290000); bars[0].set_height(340249 - 290000)
bars[-1].set_y(290000); bars[-1].set_height(316981 - 290000)

labels = ["340,249", "-3,702\n(1,133 naive)", "-900", "-10,005\n(linked)", "-8,661", "316,981"]
for i, (b, h, lbl) in enumerate(zip(bottoms, heights, labels)):
    y_pos = (340249 + 1400) if i == 0 else ((316981 + 1400) if i == 5 else b + h + 1300)
    ax1.text(i, y_pos, lbl, ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=NAVY if i in (0, 5) else "#334155")
ax1.set_title("A. Cleaning Funnel (Zoomed Y-Axis: 290k–355k)", loc="left", pad=10)
ax1.set_ylabel("Row Count")
ax1.grid(axis="x", visible=False)
clean_spines(ax1)

# Panel B: UTC -> IST Confusion Matrix (Since Launch Delivered Orders)
mat = np.array([[141054, 8835], [3329, 20508]])
im = ax2.imshow(np.log1p(mat), cmap="Teal" if False else "Blues", aspect="auto", vmin=7, vmax=12.5)
ax2.set_xticks([0, 1]); ax2.set_xticklabels(["True Day\n(04–24 IST)", "True Night\n(00–04 IST)"], fontweight="bold")
ax2.set_yticks([0, 1]); ax2.set_yticklabels(["Raw Day\n(no UTC fix)", "Raw Night\n(no UTC fix)"], fontweight="bold")
cell_labels = [
    ["141,054\n(Correct Day)", "8,835\n(MISSED NIGHT!\n30.1% of night)"],
    ["3,329\n(FALSE NIGHT)", "20,508\n(Correct Night)"]
]
cell_colors = [NAVY, CORAL, AMBER, "white"]
for r in range(2):
    for c in range(2):
        bg_c = "#DCFCE7" if r == c else ("#FEE2E2" if (r==0 and c==1) else "#FEF3C7")
        rect = plt.Rectangle((c - 0.5, r - 0.5), 1, 1, facecolor=bg_c, edgecolor="white", linewidth=2.5)
        ax2.add_patch(rect)
        tc = "#166534" if r == c else ("#991B1B" if (r==0 and c==1) else "#92400E")
        ax2.text(c, r, cell_labels[r][c], ha="center", va="center", fontsize=9.2, fontweight="bold", color=tc)
ax2.set_xlim(-0.5, 1.5); ax2.set_ylim(1.5, -0.5)
ax2.grid(False)
ax2.set_title("B. UTC-to-IST Fix Impact (W9–W16, n=173,726)", loc="left", pad=10)
for sp in ax2.spines.values(): sp.set_visible(False)

fig.suptitle("Data Quality Audit: Normalization Recovers 2,569 Missed Duplicates & 8,835 Night Orders", fontsize=13, fontweight="bold", color=NAVY, y=1.03)
fig.text(0.01, -0.04, "Source: Zippto Night Owl v1.1 (raw_orders n=340,249). 102,224 raw rows (legacy_pos) stamped in UTC; 10,005 refunds linked via '-R' suffix (stamped +6h after parent order).", fontsize=7.8, color=SLATE)
plt.tight_layout()
fig.savefig(FIG / "fig1_data_quality_waterfall.png")
plt.close(fig)

# =========================================================================
# FIG 2: Contribution Margin / Order Build-Up (Day vs Night Mixed vs Control vs Free)
# =========================================================================
hb = {r["hour_band"]: r for r in res["m2_unit_economics"]["hour_band"]}
ne = {r["experiment_group"]: r for r in res["m2_unit_economics"]["night_exp_projection"]}
day_all = pd.DataFrame([r for r in res["m2_unit_economics"]["city_time_band"] if r["time_band"] == "day"])
day_n = day_all["orders"].sum()
day_nr = (day_all["avg_net_revenue"] * day_all["orders"]).sum() / day_n
day_rc = (day_all["avg_rider_cost"] * day_all["orders"]).sum() / day_n
day_pc = 7.0
day_cm = day_nr - day_rc - day_pc

night_m = hb["00-03 (Night)"]
night_c = ne["control"]
night_f = ne["free_delivery"]

# Grouped horizontal/vertical bridge comparison
cats = ["Day Orders\n(n=144,383)", "Night: Blended\n(n=29,343)", "Night: Control\n₹25 fee (n=13,589)", "Night: Free Del.\n₹0 fee (n=15,754)"]
goods_m = [day_nr - 15.0, night_m["avg_goods_margin"], night_c["avg_goods_margin"], night_f["avg_goods_margin"]]
del_fee = [15.0, night_m["avg_delivery_fee"], 25.0, 0.0]
rider_c = [-day_rc, -58.0, -58.0, -58.0]
pack_c = [-7.0, -7.0, -7.0, -7.0]
store_c = [0.0, -70.23, -75.47, -65.71]  # projected full rollout store cost/order
# Make exact net CM match projection table
cm_final = [day_cm, night_m["cm_per_order"], night_c["projected_cm_per_order"], night_f["projected_cm_per_order"]]
var_cm = [day_cm, night_m["avg_var_cm"], night_c["avg_var_cm"], night_f["avg_var_cm"]]

fig, ax = plt.subplots(figsize=(11.5, 5.2))
x = np.arange(len(cats))
w = 0.16

ax.bar(x - 2*w, goods_m, w, label="Goods Margin (22% of GMV−disc)", color=NAVY)
ax.bar(x - 1*w, del_fee, w, label="Delivery Fee Revenue", color=TEAL)
ax.bar(x, rider_c, w, label="Rider Cost", color=AMBER)
ax.bar(x + 1*w, pack_c, w, label="Packaging Cost (₹7)", color="#94A3B8")
ax.bar(x + 2*w, store_c, w, label="Fixed Night Store Cost", color=CORAL)

# Overlay net CM diamonds & variable CM markers
ax.scatter(x, cm_final, s=95, zorder=5, color="#111827", marker="D", label="Net CM / Order (incl. store cost)")
ax.scatter(x, var_cm, s=65, zorder=5, color="#059669", marker="^", label="Variable CM / Order (excl. store cost)")

for i in range(len(cats)):
    off_cm = -10 if cm_final[i] < 0 else 8
    ax.text(x[i], cm_final[i] + off_cm, f"Net: ₹{cm_final[i]:+.1f}", ha="center", va="bottom" if off_cm>0 else "top",
            fontsize=8.7, fontweight="bold", color=CORAL if cm_final[i] < 0 else "#065F46",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#FFFFFF", edgecolor=SLATE_LIGHT, alpha=0.92))
    if i >= 1:
        ax.text(x[i] + 0.08, var_cm[i] + 4, f"Var: ₹{var_cm[i]:+.1f}", ha="left", va="bottom", fontsize=7.6, fontweight="bold", color="#059669")

ax.axhline(0, color=NAVY, linewidth=1.1)
ax.set_xticks(x); ax.set_xticklabels(cats, fontweight="bold", fontsize=9.2)
ax.set_ylabel("INR (₹) per Delivered Order")
ax.set_ylim(-102, 168)
ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("₹{x:,.0f}"))
ax.set_title("Unit Economics Build-Up per Order: Night Is Variable-Positive (+₹62 at ₹25 Fee), Not Fixed-Negative", loc="left", pad=12)
ax.legend(loc="upper center", ncol=3, fontsize=7.9, bbox_to_anchor=(0.5, 0.99))
ax.grid(axis="x", visible=False)
clean_spines(ax)
fig.text(0.01, -0.03, "Source: Zippto Night Owl v1.1 (W9–W16 delivered orders). Store cost = ₹2,300/store/night × 16 stores × 56 nights = ₹20,60,800 (allocated at 100% rollout pace for arm columns).", fontsize=7.7, color=SLATE)
plt.tight_layout()
fig.savefig(FIG / "fig2_unit_economics_waterfall.png")
plt.close(fig)

# =========================================================================
# FIG 3: City Night Orders/Store-Night vs Breakeven + CM/Order by City × Arm
# =========================================================================
ce_ue = pd.DataFrame(res["m2_unit_economics"]["night_city_exp"])
city_order = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
cb_night = pd.DataFrame([r for r in res["m2_unit_economics"]["city_time_band"] if r["time_band"] == "night"]).set_index("city").loc[city_order].reset_index()

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7))

# Panel A: Orders per store-night vs Breakeven lines
y = np.arange(len(city_order))
ctrl_opsn = [cb_night.loc[cb_night.city==c, "orders_per_store_night"].values[0] for c in city_order]
# Scale control-only projected full-city orders/store-night from consolidation table
cons = pd.DataFrame(res["m2_unit_economics"]["consolidation_scenarios"])
ctrl_proj_opsn = [cons[(cons.city==c)&(cons.open_stores==4)]["orders_per_store_night"].values[0] for c in city_order]

ax1.barh(y - 0.17, ctrl_opsn, height=0.33, color=NAVY, label="Blended actual (W9–W16)")
ax1.barh(y + 0.17, ctrl_proj_opsn, height=0.33, color=TEAL, label="Control-only pace (₹25 fee)")
ax1.axvline(37.1, color="#059669", linestyle="--", linewidth=1.8, label="Breakeven w/ ₹25 fee (37.1/night)")
ax1.axvline(61.7, color=CORAL, linestyle=":", linewidth=1.8, label="Breakeven w/ ₹0 fee (61.7/night)")

for i, (bl, ct) in enumerate(zip(ctrl_opsn, ctrl_proj_opsn)):
    ax1.text(bl + 0.8, i - 0.17, f"{bl:.1f}", va="center", fontsize=8.3, fontweight="bold", color=NAVY)
    ax1.text(ct + 0.8, i + 0.17, f"{ct:.1f}", va="center", fontsize=8.3, fontweight="bold", color=TEAL)

ax1.set_yticks(y); ax1.set_yticklabels(city_order, fontweight="bold")
ax1.invert_yaxis()
ax1.set_xlim(0, 74)
ax1.set_xlabel("Orders per Night-Enabled Store per Night (4 stores/city)")
ax1.set_title("A. Utilization vs. Breakeven Threshold", loc="left", pad=10)
ax1.legend(loc="lower right", fontsize=7.6)
ax1.grid(axis="y", visible=False)
clean_spines(ax1)

# Panel B: CM / Order by City × Experiment Group
c_vals = [ce_ue[(ce_ue.city==c)&(ce_ue.experiment_group=="control")]["cm_per_order"].values[0] for c in city_order]
f_vals = [ce_ue[(ce_ue.city==c)&(ce_ue.experiment_group=="free_delivery")]["cm_per_order"].values[0] for c in city_order]
b_vals = [cb_night.loc[cb_night.city==c, "cm_per_order"].values[0] for c in city_order]

x = np.arange(len(city_order))
bw = 0.26
ax2.bar(x - bw, c_vals, bw, color=TEAL, label="Control (₹25 fee)")
ax2.bar(x, b_vals, bw, color=NAVY, label="Blended (Q7)")
ax2.bar(x + bw, f_vals, bw, color=CORAL, label="Free Delivery (₹0 fee)")
ax2.axhline(0, color="#111827", linewidth=1.0)
for i in range(len(city_order)):
    for dx, v in [(-bw, c_vals[i]), (0, b_vals[i]), (bw, f_vals[i])]:
        va = "bottom" if v >= 0 else "top"
        dy = 1.5 if v >= 0 else -1.5
        ax2.text(x[i] + dx, v + dy, f"{v:+.0f}", ha="center", va=va, fontsize=7.6, fontweight="bold", color="#1E293B")
ax2.set_xticks(x); ax2.set_xticklabels(city_order, fontweight="bold")
ax2.set_ylim(-77, 25)
ax2.set_ylabel("Contribution Margin / Night Order (₹)")
ax2.yaxis.set_major_formatter(mtick.StrMethodFormatter("₹{x:,.0f}"))
ax2.set_title("B. Night CM/Order by City & Fee Arm", loc="left", pad=10)
ax2.legend(loc="lower left", fontsize=8.0)
ax2.grid(axis="x", visible=False)
clean_spines(ax2)

fig.suptitle("Bengaluru Is Profitable Under ₹25 Fee; Gurugram & Hyderabad Need Consolidation", fontsize=13, fontweight="bold", color=NAVY, y=1.02)
fig.text(0.01, -0.04, "Source: Zippto Night Owl v1.1 (W9–W16, 16 night-enabled stores × 56 nights). Shared city fixed store cost/order applied across arms in Panel B for direct fee comparison.", fontsize=7.7, color=SLATE)
plt.tight_layout()
fig.savefig(FIG / "fig3_city_profitability_and_breakeven.png")
plt.close(fig)

# =========================================================================
# FIG 4: Experiment Novelty Decay (W9-W16) + City Heterogeneity Forest Plot
# =========================================================================
wk = pd.DataFrame(res["m4_experiment"]["weekly_novelty"])
trend = res["m4_experiment"]["novelty_trend"]
ce = pd.DataFrame(res["m4_experiment"]["city_heterogeneity"])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7), gridspec_kw={"width_ratios": [1.35, 1]})

# Panel A: Weekly Lift with 95% CIs + linear trend
wn = wk["week_num"].values
lifts = wk["lift_pct"].values
yerr_lo = lifts - wk["ci95_lo_pct"].values
yerr_hi = wk["ci95_hi_pct"].values - lifts

ax1.axhline(0, color=NAVY, linewidth=1.0, linestyle="-")
ax1.axhline(14.855, color=SLATE, linewidth=1.1, linestyle="--", label="8-wk pooled ITT (+14.9%)")
ax1.errorbar(wn, lifts, yerr=[yerr_lo, yerr_hi], fmt="o-", color=TEAL, ecolor=TEAL, elinewidth=1.8, capsize=4, markersize=7, linewidth=2.0, label="Weekly lift ± 95% CI")
# Trend line
xs = np.linspace(8.8, 16.2, 50)
ax1.plot(xs, trend["intercept"] + trend["slope_pct_per_week"] * xs, color=CORAL, linestyle="-.", linewidth=1.7,
         label=f"Trend: {trend['slope_pct_per_week']:.2f} pp/wk (p={trend['p_value']:.4f})")

for w_i, l_i, p_i, ylo, yhi in zip(wn, lifts, wk["p_value"].values, wk["ci95_lo_pct"].values, wk["ci95_hi_pct"].values):
    lbl = f"{l_i:+.1f}%" + ("*" if p_i < 0.05 else " (ns)")
    if w_i in (9, 10, 12, 14):
        y_txt = yhi + 3.0
    else:
        y_txt = ylo - 3.6
    ax1.text(w_i, y_txt, lbl, ha="center", va="center", fontsize=7.5, fontweight="bold",
             color=CORAL if p_i >= 0.05 else NAVY)

ax1.set_xticks(wn); ax1.set_xticklabels([f"W{i}" for i in wn], fontweight="bold")
ax1.set_ylim(-16, 54)
ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax1.set_ylabel("Night Orders / Assigned User Lift (%)")
ax1.set_title("A. Weekly Treatment Lift Collapses to Zero by W16", loc="left", pad=10)
ax1.legend(loc="upper right", fontsize=7.8)
clean_spines(ax1)

# Panel B: City Forest Plot (pooled W9-W16)
ce_ord = ce.set_index("city").loc[["Gurugram", "Mumbai", "Bengaluru", "Hyderabad"]].reset_index()
yy = np.arange(len(ce_ord))
ax2.axvline(0, color=NAVY, linewidth=1.0)
ax2.axvline(14.855, color=SLATE, linewidth=1.1, linestyle="--", label="Overall (+14.9%)")
errs_lo = ce_ord["lift_pct"] - ce_ord["ci95_lo_pct"]
errs_hi = ce_ord["ci95_hi_pct"] - ce_ord["lift_pct"]
ax2.errorbar(ce_ord["lift_pct"], yy, xerr=[errs_lo, errs_hi], fmt="s", color=NAVY, ecolor=NAVY, elinewidth=2.0, capsize=5, markersize=8)
for i, row in ce_ord.iterrows():
    ax2.text(row["ci95_hi_pct"] + 1.1, i, f"{row['lift_pct']:+.1f}%\n(ΔCM ₹{row['var_cm_diff_per_user']:+.1f}/u)",
             va="center", fontsize=7.6, fontweight="bold", color="#334155")
ax2.set_yticks(yy); ax2.set_yticklabels(ce_ord["city"], fontweight="bold")
ax2.invert_yaxis()
ax2.set_xlim(-5, 48)
ax2.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax2.set_xlabel("Pooled W9–W16 Lift in Night Orders / User (%)")
ax2.set_title("B. City Lift vs. Variable CM Impact (Per User)", loc="left", pad=10)
ax2.legend(loc="upper left", fontsize=7.8)
ax2.grid(axis="y", visible=False)
clean_spines(ax2)

fig.suptitle("Free Delivery Experiment (n=42,000): Positive Headline Lift Masks Total Novelty Decay", fontsize=13, fontweight="bold", color=NAVY, y=1.02)
fig.text(0.01, -0.04, "Source: Zippto Night Owl v1.1 (free_delivery n=21,098 vs control n=20,902; SRM p=0.339). *p < 0.05 (Welch's t-test); (ns) = not significant.", fontsize=7.7, color=SLATE)
plt.tight_layout()
fig.savefig(FIG / "fig4_experiment_novelty_and_forest.png")
plt.close(fig)

# =========================================================================
# FIG 5: Store Consolidation Profit Scenarios + 4-Week Night Demand Forecast
# =========================================================================
fc = res["bonus_forecast"]
hist_d = pd.DataFrame(fc["historical_daily"])
fc_d = pd.DataFrame(fc["forecast_daily"])
hist_d["dt"] = pd.to_datetime(hist_d["order_date"])
fc_d["dt"] = pd.to_datetime(fc_d["order_date"])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7), gridspec_kw={"width_ratios": [1, 1.35]})

# Panel A: Net 8-week CM by open stores/city (Control ₹25, 85% retention for <4 stores)
cons_85 = cons[(cons["open_stores"]==4) | (cons["retention"]=="85% retention")].copy()
cons_100 = cons[cons["retention"]=="100% retention"].copy()
ks = [4, 3, 2, 1]
city_colors = {"Bengaluru": TEAL, "Mumbai": NAVY, "Gurugram": AMBER, "Hyderabad": CORAL}
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    vals_85 = [cons_85[(cons_85.city==city)&(cons_85.open_stores==k)]["net_cm_8w"].values[0] / 1e5 for k in ks]
    ax1.plot(ks, vals_85, "o-", color=city_colors[city], linewidth=2.2, markersize=6.5, label=city)
ax1.axhline(0, color="#111827", linewidth=1.1, linestyle="--")
ax1.set_xticks(ks); ax1.set_xticklabels(["4\n(Current)", "3", "2", "1\n(Hub)"], fontweight="bold")
ax1.invert_xaxis()
ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("₹{x:+.1f}L"))
ax1.set_ylabel("Projected 8-Week Net CM (₹ Lakhs)")
ax1.set_xlabel("Open Night Stores per City (₹25 fee, 85% retention if consolidated)")
ax1.set_title("A. Store Right-Sizing Turns Every City Profitable", loc="left", pad=10)
ax1.legend(loc="lower right", fontsize=8.2)
clean_spines(ax1)

# Panel B: Daily Night Orders + 4-week Forecast W17-W20
ax2.plot(hist_d["dt"], hist_d["orders"], color=NAVY, linewidth=1.6, marker="o", markersize=2.8, label="Actual daily night orders (W9–W16)")
ax2.axvline(pd.Timestamp("2026-11-22 12:00"), color=SLATE, linestyle=":", linewidth=1.3)
ax2.plot(fc_d["dt"], fc_d["forecast"], color=TEAL, linewidth=2.0, linestyle="--", label="Forecast (W17–W20: 14,272 total)")
ax2.fill_between(fc_d["dt"], fc_d["lo95"], fc_d["hi95"], color=TEAL, alpha=0.14, label="95% prediction interval")
ax2.fill_between(fc_d["dt"], fc_d["lo80"], fc_d["hi80"], color=TEAL, alpha=0.25, label="80% prediction interval")
ax2.text(pd.Timestamp("2026-10-18"), 640, "Launch novelty\n(W9: 3,946/wk)", fontsize=7.6, color=AMBER, ha="center", fontweight="bold")
ax2.text(pd.Timestamp("2026-12-06"), 615, "Steady-state\n~3,568/wk\n(MAPE: 3.2%)", fontsize=7.8, color=TEAL, ha="center", fontweight="bold")
ax2.set_ylim(420, 690)
ax2.set_ylabel("Daily Night Orders (00–04 IST)")
ax2.set_title("B. 4-Week Night Demand Forecast (Post-Novelty DOW Model)", loc="left", pad=10)
ax2.legend(loc="lower left", fontsize=7.5)
import matplotlib.dates as mdates
ax2.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
plt.setp(ax2.xaxis.get_majorticklabels(), rotation=25, ha="right", fontsize=8)
clean_spines(ax2)

fig.suptitle("Path Forward: Right-Size Night Stores & Plan Around ~3,568 Night Orders / Week", fontsize=13, fontweight="bold", color=NAVY, y=1.02)
fig.text(0.01, -0.04, "Source: Zippto Night Owl v1.1. Panel A shows conservative 85% order retention when reducing stores below 4. Panel B trained on W12–W16 (backtest W15–W16 MAPE = 3.24%).", fontsize=7.7, color=SLATE)
plt.tight_layout()
fig.savefig(FIG / "fig5_consolidation_and_forecast.png")
plt.close(fig)

# =========================================================================
# FIG 6: Hourly Demand & CM Profile (00–23 IST) + Bonus Day Spillover Check
# =========================================================================
hr = pd.DataFrame(res["m2_unit_economics"]["by_hour"])
sp = res["bonus_day_spillover"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), gridspec_kw={"width_ratios": [1.35, 1]})

bar_cols = [CORAL if h in (0,1,2,3) else (AMBER if h in (22,23) else TEAL) for h in hr["hour_ist"]]
ax1.bar(hr["hour_ist"], hr["orders"], color=bar_cols, width=0.72, alpha=0.88)
ax1.set_xticks(range(0, 24, 2))
ax1.set_xticklabels([f"{h:02d}" for h in range(0, 24, 2)], fontsize=8.5)
ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
ax1.set_xlabel("Hour of Day (IST)")
ax1.set_ylabel("Delivered Orders (W9–W16)")
ax1.set_ylim(0, 15600)
# Annotate 00-01 concentration
ax1.annotate("71.8% of night orders\narrive 00:00–01:59 IST", xy=(0.5, 10800), xytext=(2.2, 9500),
             arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.1), fontsize=7.6, fontweight="bold", color=NAVY,
             bbox=dict(boxstyle="round,pad=0.22", facecolor="#FFFFFF", edgecolor=SLATE_LIGHT, alpha=0.92))
ax1.set_title("A. Hourly Order Profile (W9–W16, Clean IST)", loc="left", pad=10)
p_n = mpatches.Patch(color=CORAL, label="Night (00–03, ₹58 rider)")
p_l = mpatches.Patch(color=AMBER, label="Late Eve (22–23, ₹42 rider)")
p_d = mpatches.Patch(color=TEAL, label="Day (06–21, ₹34 rider)")
ax1.legend(handles=[p_n, p_l, p_d], loc="upper center", bbox_to_anchor=(0.50, 0.99), ncol=1, fontsize=7.3)
ax1.grid(axis="x", visible=False)
clean_spines(ax1)

# Panel B: Bonus 1 Day Spillover (Pre vs Post Day Orders per User)
obs = pd.DataFrame(sp["observational_summary"])
segs = ["Day-only users\n(n=33,032)", "Night users 1+\n(n=8,968)", "Control arm\n(n=20,902)", "Free Del. arm\n(n=21,098)"]
pre_v = [obs.loc[0, "pre_day_orders_per_user"], obs.loc[1, "pre_day_orders_per_user"], 3.4141, 3.4076]
post_v = [obs.loc[0, "post_day_orders_per_user"], obs.loc[1, "post_day_orders_per_user"], 3.4213, 3.4539]
x2 = np.arange(len(segs))
ax2.bar(x2 - 0.18, pre_v, 0.35, color=SLATE_LIGHT, edgecolor=SLATE, label="Pre-launch (W1–W8)")
ax2.bar(x2 + 0.18, post_v, 0.35, color=NAVY, label="Post-launch (W9–W16)")
ax2.axvline(1.5, color=SLATE, linestyle="--", linewidth=1.0)
ax2.text(0.5, 3.59, "Observational\n(DiD = −0.053, p=0.089)", ha="center", fontsize=7.6, fontweight="bold", color=SLATE)
ax2.text(2.5, 3.59, "Causal ITT\n(DiD = +0.039, p=0.125)", ha="center", fontsize=7.6, fontweight="bold", color=TEAL)
for i, (pr, po) in enumerate(zip(pre_v, post_v)):
    ax2.text(i - 0.18, pr + 0.012, f"{pr:.2f}", ha="center", va="bottom", fontsize=7.3, color="#334155")
    ax2.text(i + 0.18, po + 0.012, f"{po:.2f}", ha="center", va="bottom", fontsize=7.3, fontweight="bold", color=NAVY)
ax2.set_xticks(x2); ax2.set_xticklabels(segs, fontsize=8.0, fontweight="bold")
ax2.set_ylim(3.0, 3.68)
ax2.set_ylabel("Day Orders per User (8-Week Window)")
ax2.set_title("B. Bonus: No Evidence of Night-to-Day Spillover", loc="left", pad=10)
ax2.legend(loc="lower right", fontsize=7.6)
ax2.grid(axis="x", visible=False)
clean_spines(ax2)

fig.suptitle("Demand Concentration & Spillover: 00–01 IST Dominates; Zero Lift in Daytime Orders", fontsize=13, fontweight="bold", color=NAVY, y=1.02)
fig.text(0.01, -0.04, "Source: Zippto Night Owl v1.1 (04:00–05:59 IST closed). Panel B compares 8-week pre-launch vs post-launch daytime orders per user (Welch's t-test).", fontsize=7.7, color=SLATE)
plt.tight_layout()
fig.savefig(FIG / "fig6_hourly_and_spillover.png")
plt.close(fig)

print("Generated 6 charts in", FIG)
for p in sorted(FIG.glob("*.png")):
    print(" ", p.name, p.stat().st_size, "bytes")
