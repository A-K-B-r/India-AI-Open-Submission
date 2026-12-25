import json
from pathlib import Path

DATA_DIR = Path("zippto-night-owl/data/processed")
OUT_DIR = Path("zippto-night-owl/dashboard")
OUT_DIR.mkdir(parents=True, exist_ok=True)

with open(DATA_DIR / "dashboard_data.json", encoding="utf-8") as f:
    dash_data = json.load(f)
with open(DATA_DIR / "analysis_results.json", encoding="utf-8") as f:
    res = json.load(f)
with open(DATA_DIR / "extra_checks.json", encoding="utf-8") as f:
    ext = json.load(f)

# Load SQL answers for Q1-Q12 tab
q_records = [
    {"q": 1, "question": "Delivered orders after cleaning (all 16 weeks)", "answer": "316,981", "notes": "Out of 340,249 raw rows (after dedup, test removal, separating refunds & cancelled).", "sql": "SELECT COUNT(*) AS delivered_orders FROM fct_delivered_orders;"},
    {"q": 2, "question": "Net GMV (GMV minus refunds) by city since launch, ranked", "answer": "1. Bengaluru ₹3,21,23,771.74  |  2. Mumbai ₹2,91,64,027.49  |  3. Gurugram ₹1,70,17,372.66  |  4. Hyderabad ₹1,68,15,852.52", "notes": "Total net GMV since launch = ₹9,51,21,024.41 (Gross ₹9,70,03,805.44 − Refunds ₹18,82,781.03).", "sql": "SELECT city, ROUND(SUM(net_gmv),2) AS net_gmv, RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS rnk FROM fct_delivered_orders WHERE since_launch=1 GROUP BY city ORDER BY net_gmv DESC;"},
    {"q": 3, "question": "Share of orders since launch that are night orders (%)", "answer": "16.89%", "notes": "29,343 night orders (00:00–03:59 IST) / 173,726 total delivered orders since 28 Sep 2026.", "sql": "SELECT ROUND(100.0 * SUM(CASE WHEN time_band='night' THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct FROM fct_delivered_orders WHERE since_launch=1;"},
    {"q": 4, "question": "Average order value (GMV) of night and day orders since launch", "answer": "Night: ₹475.08  |  Day: ₹575.30", "notes": "Night baskets are ₹100.22 (−17.4%) smaller than day baskets.", "sql": "SELECT time_band, ROUND(AVG(gmv),2) AS aov FROM fct_delivered_orders WHERE since_launch=1 GROUP BY time_band;"},
    {"q": 5, "question": "On-time % (delivered ≤ promised min) night vs day since launch", "answer": "Night: 80.31% (15m SLA, avg 12.51m)  |  Day: 66.58% (10m SLA, avg 9.12m)", "notes": "SLA apples-to-oranges: night looks higher only because promised SLA is 15 min vs 10 min day.", "sql": "SELECT time_band, ROUND(100.0 * SUM(is_on_time)/COUNT(*), 4) AS on_time_pct, AVG(promised_minutes) AS sla, AVG(delivered_minutes) AS actual FROM fct_delivered_orders WHERE since_launch=1 GROUP BY time_band;"},
    {"q": 6, "question": "Contribution margin per order (night vs day) since launch", "answer": "Night: −₹21.52  |  Day: +₹97.17", "notes": "Per cost_sheet.json formula (incl. ₹20,60,800 fixed night store cost; 0 empty store-nights). Sensitivity: −₹24.36 (22% refund adj), −₹34.44 (100% refund hit).", "sql": "SELECT time_band, ROUND(AVG(net_revenue - rider_cost - packaging_cost - allocated_night_store_cost), 4) AS cm_per_order FROM fct_delivered_orders WHERE since_launch=1 GROUP BY time_band;"},
    {"q": 7, "question": "City with most negative contribution margin per night order", "answer": "Hyderabad (−₹52.14 / night order)", "notes": "Runner-up: Gurugram (−₹50.65), Mumbai (−₹9.41), Bengaluru (−₹1.77). 22% refund adj: Hyderabad −₹54.67.", "sql": "SELECT city, ROUND(AVG(net_revenue - rider_cost - packaging_cost - allocated_night_store_cost), 2) AS cm_per_order FROM fct_delivered_orders WHERE since_launch=1 AND time_band='night' GROUP BY city ORDER BY cm_per_order ASC;"},
    {"q": 8, "question": "Night repeat rate (% of night buyers with 2+ night orders)", "answer": "85.72%", "notes": "7,687 / 8,968 night buyers placed 2+ orders (avg 3.27 orders/buyer). Control: 83.26%; Free Delivery: 88.11%.", "sql": "WITH u AS (SELECT customer_id, COUNT(*) AS n FROM fct_delivered_orders WHERE since_launch=1 AND time_band='night' GROUP BY customer_id) SELECT ROUND(100.0 * SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)/COUNT(*), 4) AS repeat_pct FROM u;"},
    {"q": 9, "question": "Refund rate (refunded GMV as % of GMV) night vs day since launch", "answer": "Night: 2.72% (4.62% of orders)  |  Day: 1.81% (2.99% of orders)", "notes": "Night refund rate is 1.50× higher than day, unrelated to late delivery (on-time 2.71% vs late 2.74%).", "sql": "SELECT time_band, ROUND(100.0 * SUM(refund_gmv)/SUM(gmv), 4) AS refund_rate_gmv_pct FROM fct_delivered_orders WHERE since_launch=1 GROUP BY time_band;"},
    {"q": 10, "question": "Duplicate order rows removed", "answer": "3,702 total (3,685 non-test + 17 test)", "notes": "Naive exact-row dedup catches only 1,133; normalizing city spellings + UTC→IST recovers 2,569 hidden duplicates!", "sql": "SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_dedup) AS total_dup_rows_removed;"},
    {"q": 11, "question": "Raw rows with timestamps stamped in UTC", "answer": "102,224 raw rows", "notes": "100% of legacy_pos rows end in 'Z' (101,970 non-test). Unfixed, 8,835 night orders are misclassified as day!", "sql": "SELECT COUNT(*) AS raw_rows_utc FROM raw_orders WHERE created_at LIKE '%Z';"},
    {"q": 12, "question": "Experiment: night orders/assigned user (free delivery vs control) & % lift", "answer": "Free: 0.7467  |  Control: 0.6501  |  Lift: +14.86% (CI [+10.3%, +19.4%], p=1.7e-10)", "notes": "CAUTION: Lift collapses −4.26 pp/week from +36.6% (W9) to −0.03% (W16, ns) and cuts variable CM by −₹12.48/user!", "sql": "WITH u AS (SELECT customer_id, COUNT(*) AS n FROM fct_delivered_orders WHERE since_launch=1 AND time_band='night' GROUP BY customer_id) SELECT e.experiment_group, ROUND(1.0*COALESCE(SUM(u.n),0)/COUNT(*), 6) AS orders_per_user FROM experiment_assignment e LEFT JOIN u ON u.customer_id=e.customer_id GROUP BY e.experiment_group;"},
]

embed = {
    "cube": dash_data["cube"],
    "store_cube": dash_data["store_cube"],
    "hour_cube": dash_data["hour_cube"],
    "repeat_cube": dash_data["repeat_cube"],
    "store_meta": dash_data["store_meta"],
    "assigned_meta": dash_data["assigned_meta"],
    "weekly_exp": dash_data["weekly_exp"],
    "city_exp": dash_data["city_exp"],
    "forecast": dash_data["forecast"],
    "consolidation": dash_data["consolidation"],
    "spillover": dash_data["spillover"],
    "m1_dq": dash_data["m1_dq"],
    "m1_cities": res["m1_data_quality"]["city_counts"],
    "q_records": q_records,
    "srm": res["m4_experiment"]["srm"],
    "balance": res["m4_experiment"]["balance_checks"],
    "itt": res["m4_experiment"]["itt_effects"],
    "cond_order": res["m4_experiment"]["cond_order_effects"],
    "cond_user": res["m4_experiment"]["cond_user_effects"],
    "novelty_trend": res["m4_experiment"]["novelty_trend"],
    "city_chi2": res["m4_experiment"]["city_balance_chi2"],
    "night_exp_proj": res["m2_unit_economics"]["night_exp_projection"],
    "night_city_exp": res["m2_unit_economics"]["night_city_exp"],
    "store_tbl": ext["store_tbl"],
    "night_by_hour": ext["night_by_hour"],
    "night15_summary": ext["night15_summary"],
    "tenure_adj": ext["tenure_adjusted_reg"],
    "repeat_deep": res["night_repeat_deep_dive"],
}

embed_json = json.dumps(embed, separators=(",", ":"))

html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Zippto Night Owl — Executive Analytics Dashboard</title>
<style>
  :root {
    --navy: #0F2942;
    --navy-2: #173B5E;
    --teal: #0D9488;
    --teal-soft: #CCFBF1;
    --amber: #D97706;
    --amber-soft: #FEF3C7;
    --coral: #DC2626;
    --coral-soft: #FEE2E2;
    --green: #059669;
    --green-soft: #D1FAE5;
    --bg: #F1F5F9;
    --card: #FFFFFF;
    --border: #E2E8F0;
    --text: #0F172A;
    --muted: #64748B;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.45;
  }
  header {
    background: linear-gradient(135deg, var(--navy) 0%, #1B4366 100%);
    color: #fff; padding: 18px 28px; display: flex; justify-content: space-between; align-items: center;
    flex-wrap: wrap; gap: 12px; box-shadow: 0 2px 10px rgba(15,41,66,0.18);
  }
  header h1 { margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; }
  header p { margin: 3px 0 0; font-size: 12.5px; color: #CBD5E1; }
  .badge {
    display: inline-block; background: rgba(13,148,136,0.28); border: 1px solid #2DD4BF;
    color: #CCFBF1; padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 600;
  }
  .btn-chat {
    background: var(--teal); color: #fff; border: none; border-radius: 8px;
    padding: 8px 14px; font-weight: 600; cursor: pointer; font-size: 13px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.2);
  }
  .btn-chat:hover { background: #0F766E; }
  .container { max-width: 1360px; margin: 0 auto; padding: 18px 22px 48px; }
  .verdict-banner {
    background: linear-gradient(90deg, #F0FDFA 0%, #FFFFFF 100%);
    border-left: 5px solid var(--teal); border-top: 1px solid var(--border);
    border-right: 1px solid var(--border); border-bottom: 1px solid var(--border);
    border-radius: 8px; padding: 12px 18px; margin-bottom: 16px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
  }
  .verdict-banner strong { color: var(--navy); font-size: 14px; }
  .verdict-banner span { color: #334155; font-size: 13px; }
  .filters {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 12px 16px; display: flex; flex-wrap: wrap; gap: 14px; align-items: flex-end;
    margin-bottom: 16px; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
  }
  .fg { display: flex; flex-direction: column; gap: 4px; min-width: 165px; }
  .fg label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }
  .fg select {
    padding: 7px 10px; border: 1px solid #CBD5E1; border-radius: 6px; font-size: 13px;
    background: #fff; color: var(--text); cursor: pointer;
  }
  .btn-reset {
    background: #F1F5F9; border: 1px solid #CBD5E1; color: var(--navy); padding: 7px 12px;
    border-radius: 6px; font-size: 12.5px; font-weight: 600; cursor: pointer;
  }
  .btn-reset:hover { background: #E2E8F0; }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 16px;
  }
  @media (max-width: 1100px) { .kpi-grid { grid-template-columns: repeat(3, 1fr); } }
  @media (max-width: 640px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
  .kpi {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 14px 15px; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
  }
  .kpi .lbl { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }
  .kpi .val { font-size: 22px; font-weight: 800; color: var(--navy); margin: 5px 0 3px; letter-spacing: -0.02em; }
  .kpi .val.pos { color: var(--green); }
  .kpi .val.neg { color: var(--coral); }
  .kpi .sub { font-size: 11.5px; color: var(--muted); }
  .tabs {
    display: flex; gap: 6px; border-bottom: 2px solid var(--border); margin-bottom: 16px; flex-wrap: wrap;
  }
  .tab {
    padding: 9px 16px; background: transparent; border: none; border-bottom: 3px solid transparent;
    margin-bottom: -2px; font-size: 13.5px; font-weight: 600; color: var(--muted); cursor: pointer;
  }
  .tab:hover { color: var(--navy); }
  .tab.active { color: var(--navy); border-bottom-color: var(--teal); }
  .panel { display: none; }
  .panel.active { display: block; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }
  .grid-3 { display: grid; grid-template-columns: 1.35fr 1fr; gap: 16px; margin-bottom: 16px; }
  @media (max-width: 960px) { .grid-2, .grid-3 { grid-template-columns: 1fr; } }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); margin-bottom: 16px;
  }
  .card h3 { margin: 0 0 4px; font-size: 15px; color: var(--navy); }
  .card .subtitle { margin: 0 0 12px; font-size: 12px; color: var(--muted); }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th {
    text-align: left; background: #F8FAFC; color: var(--navy); font-weight: 700;
    padding: 8px 10px; border-bottom: 2px solid var(--border); white-space: nowrap;
  }
  th.num, td.num { text-align: right; font-variant-numeric: tabular-nums; }
  td { padding: 7px 10px; border-bottom: 1px solid #F1F5F9; }
  tr:hover td { background: #F8FAFC; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { background: #E2E8F0; }
  .pill {
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700;
  }
  .pill.pos { background: var(--green-soft); color: #065F46; }
  .pill.neg { background: var(--coral-soft); color: #991B1B; }
  .pill.warn { background: var(--amber-soft); color: #92400E; }
  .pill.info { background: #E0F2FE; color: #075985; }
  .sql-box {
    background: #0F172A; color: #E2E8F0; padding: 8px 10px; border-radius: 6px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px;
    overflow-x: auto; margin-top: 4px;
  }
  .svg-wrap { width: 100%; overflow-x: auto; }
  .svg-wrap svg { display: block; width: 100%; height: auto; }
  .tooltip {
    position: fixed; pointer-events: none; background: rgba(15,23,42,0.94); color: #fff;
    padding: 7px 10px; border-radius: 6px; font-size: 12px; z-index: 9999; display: none;
    box-shadow: 0 4px 12px rgba(0,0,0,0.22); max-width: 260px;
  }
  .sim-row { display: flex; flex-wrap: wrap; gap: 18px; align-items: center; margin-bottom: 12px; background: #F8FAFC; padding: 12px 14px; border-radius: 8px; border: 1px solid var(--border); }
  .sim-item { display: flex; flex-direction: column; gap: 4px; min-width: 190px; }
  .sim-item label { font-size: 12px; font-weight: 600; color: var(--navy); }
  /* Chat Drawer */
  .chat-drawer {
    position: fixed; right: 20px; bottom: 20px; width: 390px; max-width: calc(100vw - 32px);
    height: 520px; max-height: calc(100vh - 90px); background: #fff; border: 1px solid var(--border);
    border-radius: 14px; box-shadow: 0 12px 40px rgba(15,41,66,0.24); display: none; flex-direction: column; z-index: 1000;
  }
  .chat-drawer.open { display: flex; }
  .chat-hdr {
    background: var(--navy); color: #fff; padding: 12px 15px; border-radius: 14px 14px 0 0;
    display: flex; justify-content: space-between; align-items: center;
  }
  .chat-hdr strong { font-size: 14px; }
  .chat-close { background: transparent; border: none; color: #CBD5E1; font-size: 18px; cursor: pointer; }
  .chat-body { flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 10px; background: #F8FAFC; }
  .msg { padding: 9px 11px; border-radius: 10px; font-size: 12.5px; line-height: 1.45; max-width: 92%; }
  .msg.bot { background: #fff; border: 1px solid var(--border); align-self: flex-start; }
  .msg.usr { background: var(--navy); color: #fff; align-self: flex-end; }
  .chat-chips { display: flex; flex-wrap: wrap; gap: 5px; padding: 6px 12px; background: #fff; border-top: 1px solid var(--border); }
  .chip {
    background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 999px; padding: 3px 9px;
    font-size: 11px; cursor: pointer; color: var(--navy); font-weight: 600;
  }
  .chip:hover { background: var(--teal-soft); border-color: var(--teal); }
  .chat-in { display: flex; gap: 6px; padding: 10px; border-top: 1px solid var(--border); background: #fff; border-radius: 0 0 14px 14px; }
  .chat-in input { flex: 1; padding: 8px 10px; border: 1px solid #CBD5E1; border-radius: 7px; font-size: 12.5px; }
  .chat-in button { background: var(--teal); color: #fff; border: none; border-radius: 7px; padding: 0 14px; font-weight: 600; cursor: pointer; }
  footer { text-align: center; color: var(--muted); font-size: 12px; padding: 12px; }
  .search-input { padding: 6px 10px; border: 1px solid #CBD5E1; border-radius: 6px; font-size: 12.5px; min-width: 220px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>Zippto Night Owl — Executive Analytics Dashboard</h1>
    <p>Midnight-to-4 AM Delivery Business Case · 16 Weeks (Aug 3 – Nov 22, 2026) · 316,981 Clean Delivered Orders</p>
  </div>
  <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
    <span class="badge">Decision: Keep Night · End Free Delivery · Right-Size Stores</span>
    <button class="btn-chat" id="toggleChat">Ask the Data 💬</button>
  </div>
</header>

<div class="container">
  <div class="verdict-banner">
    <div>
      <strong>Executive Verdict:</strong>
      <span>Night orders earn <b>+₹62.0 variable CM/order</b> at the ₹25 fee (Bengaluru is already profitable!). Free delivery lift collapsed from <b>+36.6% (W9) to −0.03% (W16)</b> while losing <b>₹12.48/user</b>. End free delivery and consolidate dark stores from 16 → 6–8 hub stores.</span>
    </div>
    <span class="pill warn" id="filterStatus">Showing: Since Launch (W9–W16)</span>
  </div>

  <!-- Global Filters -->
  <div class="filters">
    <div class="fg">
      <label for="fCity">City</label>
      <select id="fCity">
        <option value="All">All 4 Cities</option>
        <option value="Bengaluru">Bengaluru</option>
        <option value="Mumbai">Mumbai</option>
        <option value="Gurugram">Gurugram</option>
        <option value="Hyderabad">Hyderabad</option>
      </select>
    </div>
    <div class="fg">
      <label for="fHour">Hour Band (IST)</label>
      <select id="fHour">
        <option value="All">All Hours</option>
        <option value="night">00–03 (Night Only)</option>
        <option value="day">Day Only (06–23)</option>
        <option value="06-11 (Morning)">06–11 (Morning)</option>
        <option value="12-16 (Afternoon)">12–16 (Afternoon)</option>
        <option value="17-21 (Evening Peak)">17–21 (Evening Peak)</option>
        <option value="22-23 (Late Night)">22–23 (Late Evening)</option>
      </select>
    </div>
    <div class="fg">
      <label for="fWeek">Week Window</label>
      <select id="fWeek">
        <option value="since_launch">Since Launch (W9–W16)</option>
        <option value="all">All 16 Weeks (W1–W16)</option>
        <option value="pre">Pre-Launch (W1–W8)</option>
        <option value="9">Week 9 (Sep 28 – Oct 4)</option>
        <option value="10">Week 10 (Oct 5 – Oct 11)</option>
        <option value="11">Week 11 (Oct 12 – Oct 18)</option>
        <option value="12">Week 12 (Oct 19 – Oct 25)</option>
        <option value="13">Week 13 (Oct 26 – Nov 1)</option>
        <option value="14">Week 14 (Nov 2 – Nov 8)</option>
        <option value="15">Week 15 (Nov 9 – Nov 15)</option>
        <option value="16">Week 16 (Nov 16 – Nov 22)</option>
      </select>
    </div>
    <div class="fg">
      <label for="fExp">Experiment Group</label>
      <select id="fExp">
        <option value="All">All Assigned Users</option>
        <option value="control">Control (₹25 night fee)</option>
        <option value="free_delivery">Free Delivery (₹0 night fee)</option>
      </select>
    </div>
    <button class="btn-reset" id="btnReset">Reset Filters</button>
  </div>

  <!-- 6 KPI Cards -->
  <div class="kpi-grid">
    <div class="kpi"><div class="lbl">Delivered Orders</div><div class="val" id="kOrders">—</div><div class="sub" id="kOrdersSub">—</div></div>
    <div class="kpi"><div class="lbl">Net GMV (ex. Refunds)</div><div class="val" id="kGmv">—</div><div class="sub" id="kGmvSub">—</div></div>
    <div class="kpi"><div class="lbl">Average Order Value</div><div class="val" id="kAov">—</div><div class="sub" id="kAovSub">—</div></div>
    <div class="kpi"><div class="lbl">CM / Order</div><div class="val" id="kCm">—</div><div class="sub" id="kCmSub">—</div></div>
    <div class="kpi"><div class="lbl">Repeat Rate (2+)</div><div class="val" id="kRep">—</div><div class="sub" id="kRepSub">—</div></div>
    <div class="kpi"><div class="lbl">On-Time %</div><div class="val" id="kOt">—</div><div class="sub" id="kOtSub">—</div></div>
  </div>

  <!-- Navigation Tabs -->
  <div class="tabs">
    <button class="tab active" data-tab="overview">Executive Overview</button>
    <button class="tab" data-tab="ue">Unit Economics</button>
    <button class="tab" data-tab="exp">Experiment & Novelty</button>
    <button class="tab" data-tab="stores">City & Store Drill-Down</button>
    <button class="tab" data-tab="bonus">Forecast & Spillover</button>
    <button class="tab" data-tab="dq">Data Quality & Q1–Q12</button>
  </div>

  <!-- TAB 1: OVERVIEW -->
  <div class="panel active" id="tab-overview">
    <div class="grid-3">
      <div class="card">
        <h3>Weekly Orders & Contribution Margin Trend</h3>
        <p class="subtitle">Updates live with selected City, Hour Band, Week, and Experiment Group</p>
        <div class="svg-wrap" id="chartWeekly"></div>
      </div>
      <div class="card">
        <h3>City Breakdown (Filtered Slice)</h3>
        <p class="subtitle">Orders, Net GMV, AOV, CM/Order & On-Time %</p>
        <div style="overflow-x:auto"><table id="tblCityOverview"></table></div>
      </div>
    </div>
    <div class="card">
      <h3>Hourly Order Volume Profile (00–23 IST, Since Launch)</h3>
      <p class="subtitle">Filtered by City and Experiment Group · Note 04:00–05:59 IST closed · 71.8% of night orders arrive 00:00–01:59 IST</p>
      <div class="svg-wrap" id="chartHourly"></div>
    </div>
  </div>

  <!-- TAB 2: UNIT ECONOMICS -->
  <div class="panel" id="tab-ue">
    <div class="grid-2">
      <div class="card">
        <h3>Margin Build-Up by Hour Band (Filtered Slice)</h3>
        <p class="subtitle">Net revenue = 22% × (GMV − discount) + delivery fee</p>
        <div style="overflow-x:auto"><table id="tblUeHourBand"></table></div>
      </div>
      <div class="card">
        <h3>CM / Order Comparison (Filtered Slice)</h3>
        <p class="subtitle">Variable CM (green) vs. Net CM incl. fixed night store cost (navy/red)</p>
        <div class="svg-wrap" id="chartUeBridge"></div>
      </div>
    </div>
    <div class="card">
      <h3>Interactive Night Breakeven & Pricing Simulator</h3>
      <p class="subtitle">Test how delivery fee, promo removal, and store count change 8-week net CM per city</p>
      <div class="sim-row">
        <div class="sim-item">
          <label>Open Night Stores / City: <b id="simStoresVal">2</b></label>
          <input type="range" id="simStores" min="1" max="4" step="1" value="2" />
        </div>
        <div class="sim-item">
          <label>Demand Retention (if &lt;4 stores): <b id="simRetVal">85%</b></label>
          <input type="range" id="simRet" min="65" max="100" step="5" value="85" />
        </div>
        <div class="sim-item">
          <label>Night Delivery Fee: <b id="simFeeVal">₹25</b></label>
          <input type="range" id="simFee" min="0" max="35" step="5" value="25" />
        </div>
        <div class="sim-item">
          <label><input type="checkbox" id="simNoPromo" /> Eliminate NIGHT15 promo (+₹10.9/ord avg)</label>
          <span style="font-size:11px;color:var(--muted)">Note: holds volume constant (sensitivity)</span>
        </div>
      </div>
      <div style="overflow-x:auto"><table id="tblSim"></table></div>
    </div>
  </div>

  <!-- TAB 3: EXPERIMENT -->
  <div class="panel" id="tab-exp">
    <div class="grid-3">
      <div class="card">
        <h3>Weekly Treatment Lift & Novelty Decay (W9–W16)</h3>
        <p class="subtitle">Night orders/assigned user lift (%) ± 95% CI · Slope: <b>−4.26 pp/week</b> (r=−0.903, p=0.0022)</p>
        <div class="svg-wrap" id="chartNovelty"></div>
      </div>
      <div class="card">
        <h3>Randomization & SRM Checks</h3>
        <p class="subtitle">n = 42,000 assigned users (21,098 free_delivery vs 20,902 control)</p>
        <div style="overflow-x:auto"><table id="tblBalance"></table></div>
        <div style="margin-top:10px;font-size:12px;color:#334155;background:#F8FAFC;padding:9px 11px;border-radius:6px;border:1px solid var(--border);">
          <b>Tenure Check:</b> Account tenure differed by 2.95 days (p=0.0088). Regression-adjusted lift controlling for tenure, pre-launch orders, and city = <b>+14.90%</b> vs unadjusted <b>+14.86%</b> — zero bias.
        </div>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3>ITT Treatment Effects (All 42,000 Assigned Users)</h3>
        <p class="subtitle">Welch's t-test · Two-sided 95% confidence intervals</p>
        <div style="overflow-x:auto"><table id="tblItt"></table></div>
      </div>
      <div class="card">
        <h3>City Heterogeneity & Conditional Decomposition</h3>
        <p class="subtitle">Lift in orders/user vs. lost variable CM per assigned user</p>
        <div style="overflow-x:auto;margin-bottom:14px"><table id="tblCityExp"></table></div>
        <h3 style="font-size:13.5px;">Conditional Order-Level & Buyer Checks</h3>
        <div style="overflow-x:auto"><table id="tblCond"></table></div>
      </div>
    </div>
  </div>

  <!-- TAB 4: STORES -->
  <div class="panel" id="tab-stores">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
        <div>
          <h3>Store-Level Drill-Down (Filtered by Global Controls)</h3>
          <p class="subtitle" style="margin-bottom:0">Click any column header to sort · Shows all 16 night-enabled stores (+ day stores when Day/All selected)</p>
        </div>
        <input class="search-input" id="storeSearch" placeholder="Search store ID or city..." />
      </div>
      <div style="overflow-x:auto"><table id="tblStores"></table></div>
    </div>
    <div class="card">
      <h3>Store Consolidation Matrix (Control ₹25 Fee, Projected Full Rollout)</h3>
      <p class="subtitle">8-week net CM (₹) across 4 → 3 → 2 → 1 open night stores per city (100% vs conservative 85% retention)</p>
      <div style="overflow-x:auto"><table id="tblCons"></table></div>
    </div>
  </div>

  <!-- TAB 5: BONUS FORECAST & SPILLOVER -->
  <div class="panel" id="tab-bonus">
    <div class="grid-3">
      <div class="card">
        <h3>4-Week Night Demand Forecast (W17–W20: Nov 23 – Dec 20, 2026)</h3>
        <p class="subtitle">Post-novelty (W12–W16) DOW seasonal model · Backtest W15–W16 MAPE: <b>3.24%</b> · 4-wk total: <b>14,272</b> [14,095–14,449]</p>
        <div class="svg-wrap" id="chartForecast"></div>
      </div>
      <div class="card">
        <h3>Weekly Forecast Summary</h3>
        <p class="subtitle">Estimated net CM under current mixed pricing (₹25/₹0) at 16 stores</p>
        <div style="overflow-x:auto;margin-bottom:12px"><table id="tblFcWeekly"></table></div>
        <h3 style="font-size:13.5px;">00–03 IST Hourly Concentration</h3>
        <div style="overflow-x:auto"><table id="tblNightHr"></table></div>
      </div>
    </div>
    <div class="card">
      <h3>Bonus 1: Do Night Users Order More During the Day Too?</h3>
      <p class="subtitle">Separating observational correlation, pre/post difference-in-differences (DiD), and causal experiment ITT</p>
      <div style="overflow-x:auto"><table id="tblSpill"></table></div>
      <p style="margin:10px 0 0;font-size:12.5px;color:#334155;">
        <b>Takeaway:</b> <u>No evidence of daytime spillover.</u> Night users ordered 3.45/user pre-launch vs 3.40 for day-only (p=0.130). Post-launch DiD is slightly negative (−0.053, p=0.089, ns). Crucially, the randomized free-delivery arm (which increased night orders +14.9%) produced <b>no significant lift in day orders</b> (+0.033/user, p=0.275).
      </p>
    </div>
  </div>

  <!-- TAB 6: DATA QUALITY & Q1-Q12 -->
  <div class="panel" id="tab-dq">
    <div class="grid-2">
      <div class="card">
        <h3>M1 Data Quality Summary (Before → After)</h3>
        <p class="subtitle">Every planted issue caught and fixed in SQL pipeline</p>
        <div style="overflow-x:auto"><table id="tblDq"></table></div>
      </div>
      <div class="card">
        <h3>Raw City Spelling Standardization (13 → 4)</h3>
        <p class="subtitle">0 mismatches vs. store_id city and rider_id city after cleaning</p>
        <div style="overflow-x:auto"><table id="tblCities"></table></div>
      </div>
    </div>
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
        <div>
          <h3>M3: The 12 Business Questions & Verified SQL Queries</h3>
          <p class="subtitle" style="margin-bottom:0">Computed directly in SQLite (`sql/12_questions.sql`) and cross-checked in pandas</p>
        </div>
        <input class="search-input" id="qSearch" placeholder="Filter questions..." />
      </div>
      <div style="overflow-x:auto"><table id="tblQ"></table></div>
    </div>
  </div>
</div>

<!-- Ask the Data Chat Widget (Bonus 3) -->
<div class="chat-drawer" id="chatDrawer">
  <div class="chat-hdr">
    <strong>Ask the Data — Zippto Night Owl</strong>
    <button class="chat-close" id="closeChat">×</button>
  </div>
  <div class="chat-body" id="chatBody">
    <div class="msg bot">Hi! Ask me anything about Zippto Night Owl — orders, GMV, unit economics, breakeven, city ranking, experiment lift, novelty decay, spillover, forecast, or data quality. Every answer pulls exact verified numbers + SQL.</div>
  </div>
  <div class="chat-chips">
    <span class="chip" data-q="Which city loses the most at night?">Worst city?</span>
    <span class="chip" data-q="Is free delivery working?">Free delivery?</span>
    <span class="chip" data-q="What is the breakeven per store-night?">Breakeven?</span>
    <span class="chip" data-q="Do night users order more during the day?">Day spillover?</span>
    <span class="chip" data-q="What is the 4-week forecast?">Forecast?</span>
    <span class="chip" data-q="How many duplicates and UTC rows were fixed?">Data quality?</span>
  </div>
  <div class="chat-in">
    <input id="chatInput" placeholder="e.g. What is Bengaluru's CM under ₹25 fee?" />
    <button id="chatSend">Ask</button>
  </div>
</div>

<footer>Zippto Night Owl Analysis · Built for India AI Open (Round 2, Data Analyst Build) · 100% reproducible SQLite + Python + standalone HTML</footer>
<div class="tooltip" id="tip"></div>

<script>
const D = __EMBED_JSON__;
const fmtInt = n => Math.round(n).toLocaleString("en-IN");
const fmtInr = (n, dec=0) => (n < 0 ? "−₹" : "₹") + Math.abs(n).toLocaleString("en-IN", {minimumFractionDigits: dec, maximumFractionDigits: dec});
const fmtInrSigned = (n, dec=2) => (n >= 0 ? "+₹" : "−₹") + Math.abs(n).toLocaleString("en-IN", {minimumFractionDigits: dec, maximumFractionDigits: dec});
const fmtCrL = n => {
  const s = n < 0 ? "−₹" : "₹";
  const a = Math.abs(n);
  if (a >= 1e7) return s + (a/1e7).toFixed(2) + " Cr";
  if (a >= 1e5) return s + (a/1e5).toFixed(2) + " L";
  return s + fmtInt(a);
};
const fmtPct = (n, d=2) => n.toFixed(d) + "%";
const tip = document.getElementById("tip");
function showTip(evt, html) {
  tip.innerHTML = html; tip.style.display = "block";
  const x = Math.min(evt.clientX + 14, window.innerWidth - 275);
  const y = Math.max(10, evt.clientY - 10);
  tip.style.left = x + "px"; tip.style.top = y + "px";
}
function hideTip() { tip.style.display = "none"; }

// State
const S = { city: "All", hour: "All", week: "since_launch", exp: "All", storeSort: { col: "cm_per_order", asc: true } };

function matchWeek(w, sl) {
  if (S.week === "all") return true;
  if (S.week === "since_launch") return sl === 1;
  if (S.week === "pre") return sl === 0;
  return w === Number(S.week);
}
function matchHour(r) {
  if (S.hour === "All") return true;
  if (S.hour === "night") return r.time_band === "night";
  if (S.hour === "day") return r.time_band === "day";
  return r.hour_band === S.hour;
}
function filteredCube() {
  return D.cube.filter(r =>
    (S.city === "All" || r.city === S.city) &&
    matchHour(r) &&
    matchWeek(r.week_num, r.since_launch) &&
    (S.exp === "All" || r.experiment_group === S.exp)
  );
}
function agg(rows) {
  const o = { orders:0, gmv:0, discount:0, delivery_fee:0, refund_gmv:0, refund_orders:0, net_revenue:0, rider_cost:0, packaging_cost:0, night_store_cost:0, on_time_orders:0, sum_delivered_min:0, sum_promised_min:0 };
  for (const r of rows) {
    for (const k in o) o[k] += (r[k] || 0);
  }
  o.net_gmv = o.gmv - o.refund_gmv;
  o.var_cm = o.net_revenue - o.rider_cost - o.packaging_cost;
  o.cm = o.var_cm - o.night_store_cost;
  o.aov = o.orders ? o.gmv / o.orders : 0;
  o.cm_per_order = o.orders ? o.cm / o.orders : 0;
  o.var_cm_per_order = o.orders ? o.var_cm / o.orders : 0;
  o.on_time_pct = o.orders ? 100 * o.on_time_orders / o.orders : 0;
  o.refund_rate_pct = o.gmv ? 100 * o.refund_gmv / o.gmv : 0;
  o.avg_del_min = o.orders ? o.sum_delivered_min / o.orders : 0;
  o.avg_sla = o.orders ? o.sum_promised_min / o.orders : 0;
  return o;
}

function updateKPIs(rows) {
  const a = agg(rows);
  document.getElementById("kOrders").textContent = fmtInt(a.orders);
  const nights = rows.filter(r=>r.time_band==="night").reduce((s,r)=>s+r.orders,0);
  document.getElementById("kOrdersSub").textContent = a.orders ? `${fmtPct(100*nights/a.orders,1)} night share` : "No orders";
  document.getElementById("kGmv").textContent = fmtCrL(a.net_gmv);
  document.getElementById("kGmvSub").textContent = `Refund rate: ${fmtPct(a.refund_rate_pct,2)}`;
  document.getElementById("kAov").textContent = fmtInr(a.aov, 0);
  document.getElementById("kAovSub").textContent = `Avg disc: ${fmtInr(a.orders?a.discount/a.orders:0,1)} · Fee: ${fmtInr(a.orders?a.delivery_fee/a.orders:0,1)}`;
  const kCm = document.getElementById("kCm");
  kCm.textContent = fmtInrSigned(a.cm_per_order, 2);
  kCm.className = "val " + (a.cm_per_order >= 0 ? "pos" : "neg");
  document.getElementById("kCmSub").textContent = `Var CM: ${fmtInrSigned(a.var_cm_per_order,1)} · Total: ${fmtCrL(a.cm)}`;
  // Repeat rate lookup (exact for since_launch slices!)
  const tbKey = (S.hour === "night") ? "night" : ((S.hour === "day" || ["06-11 (Morning)","12-16 (Afternoon)","17-21 (Evening Peak)","22-23 (Late Night)"].includes(S.hour)) ? "day" : "All");
  const repRow = D.repeat_cube.find(x => x.city === S.city && x.experiment_group === S.exp && x.time_band === tbKey);
  if (S.week === "since_launch" && repRow && !["06-11 (Morning)","12-16 (Afternoon)","17-21 (Evening Peak)","22-23 (Late Night)"].includes(S.hour)) {
    document.getElementById("kRep").textContent = fmtPct(100 * repRow.repeat_customers / repRow.customers, 2);
    document.getElementById("kRepSub").textContent = `${fmtInt(repRow.repeat_customers)} / ${fmtInt(repRow.customers)} buyers`;
  } else {
    document.getElementById("kRep").textContent = "—";
    document.getElementById("kRepSub").textContent = "Available for W9–W16 full band";
  }
  document.getElementById("kOt").textContent = fmtPct(a.on_time_pct, 2);
  document.getElementById("kOtSub").textContent = `Avg ${a.avg_del_min.toFixed(2)}m vs ${a.avg_sla.toFixed(1)}m SLA`;

  const wLabel = document.getElementById("fWeek").selectedOptions[0].text;
  document.getElementById("filterStatus").textContent = `Showing: ${S.city} · ${S.hour==="All"?"All Hours":S.hour} · ${wLabel} · ${S.exp==="All"?"All Users":S.exp}`;
}

function renderWeeklyChart(rows) {
  const byW = {};
  for (const r of rows) {
    if (!byW[r.week_num]) byW[r.week_num] = [];
    byW[r.week_num].push(r);
  }
  const wks = Object.keys(byW).map(Number).sort((a,b)=>a-b);
  const el = document.getElementById("chartWeekly");
  if (!wks.length) { el.innerHTML = "<p style='color:#64748B'>No data for selected filters.</p>"; return; }
  const data = wks.map(w => ({ w, ...agg(byW[w]) }));
  const W = 680, H = 265, pl = 52, pr = 52, pt = 22, pb = 34;
  const cw = W - pl - pr, ch = H - pt - pb;
  const maxO = Math.max(...data.map(d=>d.orders)) * 1.15;
  const cms = data.map(d=>d.cm_per_order);
  const minC = Math.min(0, Math.min(...cms)) - 12;
  const maxC = Math.max(0, Math.max(...cms)) + 15;
  const xStep = cw / Math.max(data.length, 1);
  const barW = Math.min(34, xStep * 0.56);
  const yO = v => pt + ch - (v / maxO) * ch;
  const yC = v => pt + ch - ((v - minC) / (maxC - minC)) * ch;

  let svg = `<svg viewBox="0 0 ${W} ${H}">`;
  for (let i=0;i<=4;i++) {
    const gv = maxO * i / 4; const yy = yO(gv);
    svg += `<line x1="${pl}" y1="${yy}" x2="${W-pr}" y2="${yy}" stroke="#E2E8F0" stroke-width="1"/>`;
    svg += `<text x="${pl-6}" y="${yy+4}" font-size="10" text-anchor="end" fill="#64748B">${fmtInt(gv)}</text>`;
  }
  // zero CM line
  if (minC < 0 && maxC > 0) {
    svg += `<line x1="${pl}" y1="${yC(0)}" x2="${W-pr}" y2="${yC(0)}" stroke="#94A3B8" stroke-dasharray="4,3" stroke-width="1"/>`;
  }
  data.forEach((d, i) => {
    const cx = pl + xStep * (i + 0.5);
    const bh = pt + ch - yO(d.orders);
    svg += `<rect x="${cx-barW/2}" y="${yO(d.orders)}" width="${barW}" height="${bh}" rx="3" fill="${d.w>=9?'#0D9488':'#94A3B8'}" opacity="0.82"
      onmousemove="showTip(event, '<b>Week ${d.w}</b><br>Orders: ${fmtInt(d.orders)}<br>Net GMV: ${fmtCrL(d.net_gmv)}<br>CM/Order: ${fmtInrSigned(d.cm_per_order,2)}<br>On-Time: ${fmtPct(d.on_time_pct,1)}')"
      onmouseout="hideTip()"/>`;
    svg += `<text x="${cx}" y="${H-12}" font-size="10" text-anchor="middle" fill="#334155" font-weight="600">W${d.w}</text>`;
  });
  const pts = data.map((d,i)=>`${pl+xStep*(i+0.5)},${yC(d.cm_per_order)}`).join(" ");
  svg += `<polyline points="${pts}" fill="none" stroke="#0F2942" stroke-width="2.4"/>`;
  data.forEach((d,i)=>{
    const cx = pl + xStep*(i+0.5);
    const col = d.cm_per_order >= 0 ? "#059669" : "#DC2626";
    svg += `<circle cx="${cx}" cy="${yC(d.cm_per_order)}" r="4.2" fill="${col}" stroke="#fff" stroke-width="1.3"
      onmousemove="showTip(event,'<b>Week ${d.w} CM</b><br>CM/Order: ${fmtInrSigned(d.cm_per_order,2)}<br>Var CM: ${fmtInrSigned(d.var_cm_per_order,2)}')" onmouseout="hideTip()"/>`;
  });
  svg += `<text x="${W-pr+6}" y="${pt+8}" font-size="10" fill="#0F2942">₹${Math.round(maxC)}</text>`;
  svg += `<text x="${W-pr+6}" y="${pt+ch}" font-size="10" fill="#0F2942">₹${Math.round(minC)}</text>`;
  svg += `<text x="${pl}" y="12" font-size="10" fill="#0D9488" font-weight="700">▮ Orders (left axis)</text>`;
  svg += `<text x="${pl+135}" y="12" font-size="10" fill="#0F2942" font-weight="700">●─ CM/Order (right axis)</text>`;
  svg += `</svg>`;
  el.innerHTML = svg;
}

function renderCityOverview(rows) {
  const cities = ["Bengaluru","Mumbai","Gurugram","Hyderabad"];
  const list = cities.map(c => ({ city: c, ...agg(rows.filter(r=>r.city===c)) })).filter(r=>r.orders>0);
  list.sort((a,b)=>b.net_gmv - a.net_gmv);
  let html = `<thead><tr><th>City</th><th class="num">Orders</th><th class="num">Net GMV</th><th class="num">AOV</th><th class="num">CM/Ord</th><th class="num">OT%</th></tr></thead><tbody>`;
  list.forEach(r => {
    const cls = r.cm_per_order >= 0 ? "pos" : "neg";
    html += `<tr><td><b>${r.city}</b></td><td class="num">${fmtInt(r.orders)}</td><td class="num">${fmtCrL(r.net_gmv)}</td><td class="num">${fmtInr(r.aov,0)}</td><td class="num"><span class="pill ${cls}">${fmtInrSigned(r.cm_per_order,1)}</span></td><td class="num">${fmtPct(r.on_time_pct,1)}</td></tr>`;
  });
  html += `</tbody>`;
  document.getElementById("tblCityOverview").innerHTML = html;
}

function renderHourlyChart() {
  const rows = D.hour_cube.filter(r =>
    (S.city === "All" || r.city === S.city) &&
    (S.exp === "All" || r.experiment_group === S.exp)
  );
  const byH = {};
  for (const r of rows) {
    if (!byH[r.hour_ist]) byH[r.hour_ist] = { h: r.hour_ist, orders:0, net_revenue:0, rider_cost:0, packaging_cost:0, night_store_cost:0 };
    byH[r.hour_ist].orders += r.orders;
    byH[r.hour_ist].net_revenue += r.net_revenue;
    byH[r.hour_ist].rider_cost += r.rider_cost;
    byH[r.hour_ist].packaging_cost += r.packaging_cost;
    byH[r.hour_ist].night_store_cost += r.night_store_cost;
  }
  const el = document.getElementById("chartHourly");
  const W = 1040, H = 225, pl = 52, pr = 20, pt = 20, pb = 30;
  const cw = W - pl - pr, ch = H - pt - pb;
  const maxO = Math.max(100, ...Object.values(byH).map(d=>d.orders)) * 1.12;
  const xStep = cw / 24;
  let svg = `<svg viewBox="0 0 ${W} ${H}">`;
  for (let i=0;i<=4;i++) {
    const v = maxO*i/4, y = pt + ch - (v/maxO)*ch;
    svg += `<line x1="${pl}" y1="${y}" x2="${W-pr}" y2="${y}" stroke="#E2E8F0"/>`;
    svg += `<text x="${pl-6}" y="${y+4}" font-size="10" text-anchor="end" fill="#64748B">${fmtInt(v)}</text>`;
  }
  for (let h=0; h<24; h++) {
    const d = byH[h];
    const cx = pl + xStep*(h+0.5);
    if (d) {
      const col = h<=3 ? "#DC2626" : (h>=22 ? "#D97706" : "#0D9488");
      const bh = (d.orders/maxO)*ch;
      const cm = (d.net_revenue - d.rider_cost - d.packaging_cost - d.night_store_cost)/d.orders;
      svg += `<rect x="${cx - xStep*0.36}" y="${pt+ch-bh}" width="${xStep*0.72}" height="${bh}" rx="2" fill="${col}" opacity="0.86"
        onmousemove="showTip(event,'<b>${String(h).padStart(2,'0')}:00 IST</b><br>Orders: ${fmtInt(d.orders)}<br>CM/Order: ${fmtInrSigned(cm,2)}')" onmouseout="hideTip()"/>`;
    } else {
      svg += `<text x="${cx}" y="${pt+ch-8}" font-size="8.5" text-anchor="middle" fill="#94A3B8">closed</text>`;
    }
    svg += `<text x="${cx}" y="${H-10}" font-size="10" text-anchor="middle" fill="#334155">${String(h).padStart(2,'0')}</text>`;
  }
  svg += `<text x="${pl}" y="12" font-size="10" fill="#DC2626" font-weight="700">▮ 00–03 Night (₹58 rider)</text>`;
  svg += `<text x="${pl+165}" y="12" font-size="10" fill="#0D9488" font-weight="700">▮ 06–21 Day (₹34 rider)</text>`;
  svg += `<text x="${pl+320}" y="12" font-size="10" fill="#D97706" font-weight="700">▮ 22–23 Late Eve (₹42 rider)</text>`;
  svg += `</svg>`;
  el.innerHTML = svg;
}

function renderUE(rows) {
  const bands = ["00-03 (Night)","06-11 (Morning)","12-16 (Afternoon)","17-21 (Evening Peak)","22-23 (Late Night)"];
  const data = bands.map(b => ({ band: b, ...agg(rows.filter(r=>r.hour_band===b)) })).filter(r=>r.orders>0);
  let html = `<thead><tr><th>Hour Band</th><th class="num">Orders</th><th class="num">AOV</th><th class="num">Net Rev</th><th class="num">Rider</th><th class="num">Var CM</th><th class="num">Store</th><th class="num">Net CM</th></tr></thead><tbody>`;
  data.forEach(r => {
    const cls = r.cm_per_order >= 0 ? "pos" : "neg";
    html += `<tr><td><b>${r.band}</b></td><td class="num">${fmtInt(r.orders)}</td><td class="num">${fmtInr(r.aov,0)}</td>
      <td class="num">${fmtInr(r.net_revenue/r.orders,1)}</td><td class="num">−${fmtInr(r.rider_cost/r.orders,0)}</td>
      <td class="num">${fmtInrSigned(r.var_cm_per_order,1)}</td><td class="num">${r.night_store_cost>0?'−'+fmtInr(r.night_store_cost/r.orders,1):'₹0'}</td>
      <td class="num"><span class="pill ${cls}">${fmtInrSigned(r.cm_per_order,1)}</span></td></tr>`;
  });
  html += `</tbody>`;
  document.getElementById("tblUeHourBand").innerHTML = html;

  // Bridge SVG
  const el = document.getElementById("chartUeBridge");
  const W = 540, H = 260, pl = 48, pr = 16, pt = 22, pb = 42;
  const cw = W - pl - pr, ch = H - pt - pb;
  const vals = data.flatMap(d=>[d.var_cm_per_order, d.cm_per_order]);
  const mn = Math.min(-30, Math.min(...vals)) - 12, mx = Math.max(105, Math.max(...vals)) + 12;
  const y = v => pt + ch - ((v - mn)/(mx - mn))*ch;
  const xs = cw / Math.max(data.length, 1);
  let svg = `<svg viewBox="0 0 ${W} ${H}">`;
  svg += `<line x1="${pl}" y1="${y(0)}" x2="${W-pr}" y2="${y(0)}" stroke="#0F2942" stroke-width="1.2"/>`;
  [-40,-20,0,25,50,75,100].filter(v=>v>=mn&&v<=mx).forEach(v=>{
    svg += `<line x1="${pl}" y1="${y(v)}" x2="${W-pr}" y2="${y(v)}" stroke="#E2E8F0"/>`;
    svg += `<text x="${pl-6}" y="${y(v)+4}" font-size="10" text-anchor="end" fill="#64748B">₹${v}</text>`;
  });
  data.forEach((d,i)=>{
    const cx = pl + xs*(i+0.5), bw = Math.min(24, xs*0.32);
    const vy0 = y(0), vv = y(d.var_cm_per_order), cv = y(d.cm_per_order);
    svg += `<rect x="${cx-bw-1}" y="${Math.min(vy0,vv)}" width="${bw}" height="${Math.abs(vy0-vv)}" rx="2" fill="#0D9488"
      onmousemove="showTip(event,'<b>${d.band}</b><br>Variable CM: ${fmtInrSigned(d.var_cm_per_order,2)}')" onmouseout="hideTip()"/>`;
    svg += `<rect x="${cx+1}" y="${Math.min(vy0,cv)}" width="${bw}" height="${Math.abs(vy0-cv)}" rx="2" fill="${d.cm_per_order>=0?'#0F2942':'#DC2626'}"
      onmousemove="showTip(event,'<b>${d.band}</b><br>Net CM: ${fmtInrSigned(d.cm_per_order,2)}')" onmouseout="hideTip()"/>`;
    const shortLbl = d.band.split(" ")[0];
    svg += `<text x="${cx}" y="${H-22}" font-size="10" text-anchor="middle" fill="#334155" font-weight="600">${shortLbl}</text>`;
    svg += `<text x="${cx}" y="${H-10}" font-size="9" text-anchor="middle" fill="${d.cm_per_order>=0?'#065F46':'#991B1B'}" font-weight="700">${fmtInrSigned(d.cm_per_order,0)}</text>`;
  });
  svg += `<text x="${pl}" y="12" font-size="10" fill="#0D9488" font-weight="700">▮ Variable CM/Ord</text>`;
  svg += `<text x="${pl+115}" y="12" font-size="10" fill="#0F2942" font-weight="700">▮ Net CM/Ord (incl. store cost)</text>`;
  svg += `</svg>`;
  el.innerHTML = svg;
}

function renderSimulator() {
  const k = Number(document.getElementById("simStores").value);
  const ret = Number(document.getElementById("simRet").value) / 100;
  const fee = Number(document.getElementById("simFee").value);
  const noPromo = document.getElementById("simNoPromo").checked;
  document.getElementById("simStoresVal").textContent = k;
  document.getElementById("simRetVal").textContent = Math.round(ret*100) + "%";
  document.getElementById("simFeeVal").textContent = "₹" + fee;

  const cities = ["Bengaluru","Mumbai","Gurugram","Hyderabad"];
  const effRet = k === 4 ? 1.0 : ret;
  let totVar = 0, totFix = 0, totNet = 0, totOrd = 0;
  let html = `<thead><tr><th>City</th><th class="num">Proj. Orders (8w)</th><th class="num">Orders / Store-Night</th><th class="num">Var CM / Ord</th><th class="num">Fixed Store Cost</th><th class="num">Net CM (8w)</th><th class="num">CM / Ord</th></tr></thead><tbody>`;
  cities.forEach(c => {
    const base = D.consolidation.find(x => x.city===c && x.open_stores===4);
    const ctrlRow = D.night_city_exp.find(x => x.city===c && x.experiment_group==="control");
    const orders = base.orders_8w * effRet;
    const varCmOrd = ctrlRow.avg_var_cm + (fee - 25) + (noPromo ? (ctrlRow.avg_discount * 0.78) : 0);
    const fix = k * 56 * 2300;
    const net = orders * varCmOrd - fix;
    totOrd += orders; totVar += orders*varCmOrd; totFix += fix; totNet += net;
    html += `<tr><td><b>${c}</b></td><td class="num">${fmtInt(orders)}</td><td class="num">${(orders/(k*56)).toFixed(1)}</td>
      <td class="num">${fmtInrSigned(varCmOrd,2)}</td><td class="num">${fmtCrL(fix)}</td>
      <td class="num"><span class="pill ${net>=0?'pos':'neg'}">${fmtCrL(net)}</span></td>
      <td class="num">${fmtInrSigned(net/orders,2)}</td></tr>`;
  });
  html += `<tr style="background:#F8FAFC;font-weight:700"><td>TOTAL (${k*4} stores)</td><td class="num">${fmtInt(totOrd)}</td><td class="num">${(totOrd/(k*4*56)).toFixed(1)}</td>
    <td class="num">${fmtInrSigned(totVar/totOrd,2)}</td><td class="num">${fmtCrL(totFix)}</td>
    <td class="num"><span class="pill ${totNet>=0?'pos':'neg'}">${fmtCrL(totNet)}</span></td>
    <td class="num">${fmtInrSigned(totNet/totOrd,2)}</td></tr></tbody>`;
  document.getElementById("tblSim").innerHTML = html;
}

function renderStaticTabs() {
  // Novelty chart
  const wk = D.weekly_exp;
  const elN = document.getElementById("chartNovelty");
  const W = 680, H = 265, pl = 48, pr = 20, pt = 22, pb = 34;
  const cw = W-pl-pr, ch = H-pt-pb;
  const mn = -16, mx = 52;
  const y = v => pt + ch - ((v-mn)/(mx-mn))*ch;
  const xs = i => pl + (cw/(wk.length))* (i + 0.5);
  let svg = `<svg viewBox="0 0 ${W} ${H}">`;
  [-10,0,10,20,30,40,50].forEach(v=>{
    svg += `<line x1="${pl}" y1="${y(v)}" x2="${W-pr}" y2="${y(v)}" stroke="${v===0?'#0F2942':'#E2E8F0'}" stroke-width="${v===0?1.3:1}"/>`;
    svg += `<text x="${pl-6}" y="${y(v)+4}" font-size="10" text-anchor="end" fill="#64748B">${v}%</text>`;
  });
  // pooled line
  svg += `<line x1="${pl}" y1="${y(14.855)}" x2="${W-pr}" y2="${y(14.855)}" stroke="#64748B" stroke-dasharray="5,4"/>`;
  // trend line
  const tr = D.novelty_trend;
  svg += `<line x1="${xs(0)}" y1="${y(tr.intercept+tr.slope_pct_per_week*9)}" x2="${xs(7)}" y2="${y(tr.intercept+tr.slope_pct_per_week*16)}" stroke="#DC2626" stroke-dasharray="6,3" stroke-width="1.8"/>`;
  // points + CI
  const poly = wk.map((d,i)=>`${xs(i)},${y(d.lift_pct)}`).join(" ");
  svg += `<polyline points="${poly}" fill="none" stroke="#0D9488" stroke-width="2.4"/>`;
  wk.forEach((d,i)=>{
    const cx = xs(i);
    svg += `<line x1="${cx}" y1="${y(d.ci95_lo_pct)}" x2="${cx}" y2="${y(d.ci95_hi_pct)}" stroke="#0D9488" stroke-width="1.8"/>`;
    svg += `<line x1="${cx-5}" y1="${y(d.ci95_lo_pct)}" x2="${cx+5}" y2="${y(d.ci95_lo_pct)}" stroke="#0D9488" stroke-width="1.8"/>`;
    svg += `<line x1="${cx-5}" y1="${y(d.ci95_hi_pct)}" x2="${cx+5}" y2="${y(d.ci95_hi_pct)}" stroke="#0D9488" stroke-width="1.8"/>`;
    svg += `<circle cx="${cx}" cy="${y(d.lift_pct)}" r="4.8" fill="${d.p_value<0.05?'#0D9488':'#DC2626'}" stroke="#fff" stroke-width="1.4"
      onmousemove="showTip(event,'<b>Week ${d.week_num}</b><br>Lift: ${d.lift_pct>=0?'+':''}${d.lift_pct.toFixed(2)}%<br>95% CI: [${d.ci95_lo_pct.toFixed(1)}%, ${d.ci95_hi_pct.toFixed(1)}%]<br>p = ${d.p_value<0.001?d.p_value.toExponential(2):d.p_value.toFixed(3)}<br>Free: ${d.orders_treat} vs Ctrl: ${d.orders_ctrl}')" onmouseout="hideTip()"/>`;
    const lblY = (i===0||i===1||i===3||i===5) ? y(d.ci95_hi_pct)-6 : y(d.ci95_lo_pct)+13;
    svg += `<text x="${cx}" y="${lblY}" font-size="9.5" font-weight="700" text-anchor="middle" fill="${d.p_value<0.05?'#0F2942':'#DC2626'}">${d.lift_pct>=0?'+':''}${d.lift_pct.toFixed(1)}%${d.p_value>=0.05?' (ns)':''}</text>`;
    svg += `<text x="${cx}" y="${H-10}" font-size="10.5" font-weight="600" text-anchor="middle" fill="#334155">W${d.week_num}</text>`;
  });
  svg += `<text x="${pl}" y="12" font-size="10" fill="#0D9488" font-weight="700">●─ Weekly Lift ±95% CI</text>`;
  svg += `<text x="${pl+145}" y="12" font-size="10" fill="#DC2626" font-weight="700">── Trend (−4.26 pp/wk)</text>`;
  svg += `<text x="${pl+295}" y="12" font-size="10" fill="#64748B" font-weight="700">--- Pooled (+14.9%)</text>`;
  svg += `</svg>`;
  elN.innerHTML = svg;

  // Balance table
  let bHtml = `<thead><tr><th>Check</th><th class="num">Free</th><th class="num">Control</th><th class="num">p-val</th></tr></thead><tbody>`;
  bHtml += `<tr><td>Sample Ratio (SRM)</td><td class="num">21,098</td><td class="num">20,902</td><td class="num"><span class="pill pos">${D.srm.p_value.toFixed(3)}</span></td></tr>`;
  bHtml += `<tr><td>City Distribution (χ²)</td><td class="num" colspan="2">χ² = ${D.city_chi2.chi2}</td><td class="num"><span class="pill pos">${D.city_chi2.p_value.toFixed(3)}</span></td></tr>`;
  D.balance.forEach(b => {
    const ok = b.p_value >= 0.05;
    bHtml += `<tr><td>${b.metric}</td><td class="num">${b.mean_treat.toFixed(2)}</td><td class="num">${b.mean_ctrl.toFixed(2)}</td><td class="num"><span class="pill ${ok?'pos':'warn'}">${b.p_value.toFixed(3)}</span></td></tr>`;
  });
  document.getElementById("tblBalance").innerHTML = bHtml + `</tbody>`;

  // ITT table
  let iHtml = `<thead><tr><th>Metric (per Assigned User)</th><th class="num">Free</th><th class="num">Ctrl</th><th class="num">Lift %</th><th class="num">p-value</th></tr></thead><tbody>`;
  D.itt.forEach(r => {
    const pv = r.p_value < 0.001 ? r.p_value.toExponential(1) : r.p_value.toFixed(3);
    const sigCls = r.p_value >= 0.05 ? "info" : (r.metric.includes("CM")||r.metric.includes("Revenue") ? (r.diff>=0?"pos":"neg") : "pos");
    const lStr = Math.abs(r.lift_pct) > 200 ? "N/A" : `${r.lift_pct>=0?'+':''}${r.lift_pct.toFixed(2)}%`;
    iHtml += `<tr><td>${r.metric}</td><td class="num">${r.mean_treat.toFixed(3)}</td><td class="num">${r.mean_ctrl.toFixed(3)}</td><td class="num"><span class="pill ${sigCls}">${lStr}</span></td><td class="num">${pv}</td></tr>`;
  });
  document.getElementById("tblItt").innerHTML = iHtml + `</tbody>`;

  // City exp table
  let ceHtml = `<thead><tr><th>City</th><th class="num">Free/u</th><th class="num">Ctrl/u</th><th class="num">Lift (95% CI)</th><th class="num">ΔVar CM/u</th></tr></thead><tbody>`;
  D.city_exp.forEach(r => {
    ceHtml += `<tr><td><b>${r.city}</b></td><td class="num">${r.orders_per_user_treat.toFixed(3)}</td><td class="num">${r.orders_per_user_ctrl.toFixed(3)}</td>
      <td class="num">${r.lift_pct>=0?'+':''}${r.lift_pct.toFixed(1)}% [${r.ci95_lo_pct.toFixed(1)}, ${r.ci95_hi_pct.toFixed(1)}]</td>
      <td class="num"><span class="pill neg">${fmtInrSigned(r.var_cm_diff_per_user,2)}</span></td></tr>`;
  });
  document.getElementById("tblCityExp").innerHTML = ceHtml + `</tbody>`;

  // Conditional table
  let cHtml = `<thead><tr><th>Metric (Conditional)</th><th class="num">Free</th><th class="num">Ctrl</th><th class="num">Lift %</th><th class="num">p-val</th></tr></thead><tbody>`;
  [...D.cond_order, ...D.cond_user].forEach(r => {
    const pv = r.p_value === 0 ? "<1e-300" : (r.p_value < 0.001 ? r.p_value.toExponential(1) : r.p_value.toFixed(3));
    cHtml += `<tr><td>${r.metric}</td><td class="num">${r.mean_treat.toFixed(2)}</td><td class="num">${r.mean_ctrl.toFixed(2)}</td><td class="num">${r.lift_pct>=0?'+':''}${r.lift_pct.toFixed(2)}%</td><td class="num">${pv}</td></tr>`;
  });
  document.getElementById("tblCond").innerHTML = cHtml + `</tbody>`;

  // Consolidation matrix
  let coHtml = `<thead><tr><th>City</th><th class="num">4 Stores</th><th class="num">3 Stores (85%)</th><th class="num">2 Stores (100%)</th><th class="num">2 Stores (85%)</th><th class="num">1 Hub (85%)</th></tr></thead><tbody>`;
  ["Bengaluru","Mumbai","Gurugram","Hyderabad"].forEach(c => {
    const get = (k,ret) => D.consolidation.find(x=>x.city===c&&x.open_stores===k&&x.retention===ret);
    const cell = o => `<td class="num"><span class="pill ${o.net_cm_8w>=0?'pos':'neg'}">${fmtCrL(o.net_cm_8w)}</span></td>`;
    coHtml += `<tr><td><b>${c}</b></td>${cell(get(4,'100% retention'))}${cell(get(3,'85% retention'))}${cell(get(2,'100% retention'))}${cell(get(2,'85% retention'))}${cell(get(1,'85% retention'))}</tr>`;
  });
  document.getElementById("tblCons").innerHTML = coHtml + `</tbody>`;

  // Forecast SVG
  const fc = D.forecast;
  const hd = fc.historical_daily, fd = fc.forecast_daily;
  const allLen = hd.length + fd.length;
  const fW = 700, fH = 265, fpl = 46, fpr = 16, fpt = 20, fpb = 34;
  const fcw = fW - fpl - fpr, fch = fH - fpt - fpb;
  const fmn = 430, fmx = 655;
  const fx = i => fpl + (i / (allLen - 1)) * fcw;
  const fy = v => fpt + fch - ((v - fmn) / (fmx - fmn)) * fch;
  let fsvg = `<svg viewBox="0 0 ${fW} ${fH}">`;
  [450,500,550,600,650].forEach(v=>{
    fsvg += `<line x1="${fpl}" y1="${fy(v)}" x2="${fW-fpr}" y2="${fy(v)}" stroke="#E2E8F0"/>`;
    fsvg += `<text x="${fpl-6}" y="${fy(v)+4}" font-size="10" text-anchor="end" fill="#64748B">${v}</text>`;
  });
  // 95% band
  const band95 = fd.map((d,i)=>`${fx(hd.length+i)},${fy(d.hi95)}`).join(" ") + " " + [...fd].reverse().map((d,i)=>`${fx(allLen-1-i)},${fy(d.lo95)}`).join(" ");
  fsvg += `<polygon points="${band95}" fill="#0D9488" opacity="0.16"/>`;
  const band80 = fd.map((d,i)=>`${fx(hd.length+i)},${fy(d.hi80)}`).join(" ") + " " + [...fd].reverse().map((d,i)=>`${fx(allLen-1-i)},${fy(d.lo80)}`).join(" ");
  fsvg += `<polygon points="${band80}" fill="#0D9488" opacity="0.26"/>`;
  // split line
  fsvg += `<line x1="${fx(hd.length-0.5)}" y1="${fpt}" x2="${fx(hd.length-0.5)}" y2="${fpt+fch}" stroke="#64748B" stroke-dasharray="4,3"/>`;
  fsvg += `<polyline points="${hd.map((d,i)=>`${fx(i)},${fy(d.orders)}`).join(" ")}" fill="none" stroke="#0F2942" stroke-width="1.9"/>`;
  fsvg += `<polyline points="${fd.map((d,i)=>`${fx(hd.length+i)},${fy(d.forecast)}`).join(" ")}" fill="none" stroke="#0D9488" stroke-width="2.1" stroke-dasharray="5,3"/>`;
  fd.forEach((d,i)=>{
    fsvg += `<circle cx="${fx(hd.length+i)}" cy="${fy(d.forecast)}" r="3.5" fill="transparent"
      onmousemove="showTip(event,'<b>${d.order_date} (${d.day_name})</b><br>Forecast: ${d.forecast}<br>95% PI: [${d.lo95}, ${d.hi95}]')" onmouseout="hideTip()"/>`;
  });
  [0,14,28,42,56,70,83].forEach(i=>{
    const dt = i < hd.length ? hd[i].order_date : fd[i-hd.length].order_date;
    fsvg += `<text x="${fx(i)}" y="${fH-10}" font-size="9.5" text-anchor="middle" fill="#334155">${dt.slice(5)}</text>`;
  });
  fsvg += `<text x="${fpl}" y="12" font-size="10" fill="#0F2942" font-weight="700">── Actual W9–W16</text>`;
  fsvg += `<text x="${fpl+115}" y="12" font-size="10" fill="#0D9488" font-weight="700">--- Forecast W17–W20 (±80%/95% PI)</text>`;
  fsvg += `</svg>`;
  document.getElementById("chartForecast").innerHTML = fsvg;

  // Forecast weekly table
  let fwHtml = `<thead><tr><th>Week</th><th>Dates</th><th class="num">Forecast</th><th class="num">95% PI</th><th class="num">Est. CM</th></tr></thead><tbody>`;
  fc.forecast_weekly.forEach(w => {
    fwHtml += `<tr><td><b>W${w.week_num}</b></td><td>${w.start_date.slice(5)}–${w.end_date.slice(5)}</td><td class="num">${fmtInt(w.forecast_orders)}</td><td class="num">${fmtInt(w.lo95)}–${fmtInt(w.hi95)}</td><td class="num"><span class="pill neg">${fmtCrL(w.est_cm_mixed_pricing)}</span></td></tr>`;
  });
  document.getElementById("tblFcWeekly").innerHTML = fwHtml + `</tbody>`;

  // Night hourly table
  let nhHtml = `<thead><tr><th>Hour</th><th class="num">Orders</th><th class="num">Share</th><th class="num">OT%</th><th class="num">Ref%</th></tr></thead><tbody>`;
  D.night_by_hour.forEach(h => {
    nhHtml += `<tr><td><b>${String(h.hour_ist).padStart(2,'0')}:00</b></td><td class="num">${fmtInt(h.orders)}</td><td class="num">${h.share_of_night_pct.toFixed(1)}%</td><td class="num">${h.on_time_pct.toFixed(1)}%</td><td class="num">${h.refund_rate_pct.toFixed(2)}%</td></tr>`;
  });
  document.getElementById("tblNightHr").innerHTML = nhHtml + `</tbody>`;

  // Spillover table
  let spHtml = `<thead><tr><th>Comparison</th><th class="num">Users / Arm</th><th class="num">Pre Day/u</th><th class="num">Post Day/u</th><th class="num">Change / DiD</th><th class="num">p-value</th></tr></thead><tbody>`;
  const sp = D.spillover;
  sp.observational_summary.forEach(s => {
    spHtml += `<tr><td>${s.segment}</td><td class="num">${fmtInt(s.users)}</td><td class="num">${s.pre_day_orders_per_user.toFixed(3)}</td><td class="num">${s.post_day_orders_per_user.toFixed(3)}</td><td class="num">${s.did_change_day_orders>=0?'+':''}${s.did_change_day_orders.toFixed(3)}</td><td class="num">—</td></tr>`;
  });
  spHtml += `<tr style="background:#F8FAFC"><td><b>Obs. DiD (Night vs Day-only)</b></td><td class="num">42,000</td><td class="num">+0.055 diff</td><td class="num">+0.002 diff</td><td class="num"><span class="pill warn">${sp.did_night_vs_dayonly_test.diff.toFixed(3)}</span></td><td class="num">${sp.did_night_vs_dayonly_test.p_value.toFixed(3)}</td></tr>`;
  spHtml += `<tr style="background:#F0FDFA"><td><b>Causal ITT (Free Del. vs Control)</b></td><td class="num">21,098 / 20,902</td><td class="num">−0.007 diff</td><td class="num">+0.033 diff</td><td class="num"><span class="pill info">+${sp.causal_itt_did_day.diff.toFixed(3)}</span></td><td class="num">${sp.causal_itt_did_day.p_value.toFixed(3)}</td></tr>`;
  document.getElementById("tblSpill").innerHTML = spHtml + `</tbody>`;

  // DQ table
  const dqRows = [
    ["Raw order rows", "340,249", "316,981", "Delivered orders across 16 weeks"],
    ["Duplicate order_id rows", "3,702 dup rows", "0", "1,133 naive exact + 2,569 hidden by city/UTC mutation (3,685 non-test + 17 test)"],
    ["QA test orders (C_TEST_QA)", "900 unique (917 raw)", "0", "GMV = ₹1.00, 171 had discount > GMV"],
    ["UTC timestamps (legacy_pos)", "102,224 raw rows", "0 (all IST)", "Recovered 8,835 true night orders misclassified as day"],
    ["City spelling variants", "13 distinct strings", "4 canonical", "0 mismatches vs store & rider city"],
    ["Refund rows (-R suffix)", "10,005 neg. rows", "Linked to parent", "Stamped +6h after parent order! Linked via order_id"],
    ["Cancelled orders", "8,661 unique", "Excluded", "Per brief definition (delivered only)"],
  ];
  let dHtml = `<thead><tr><th>Issue</th><th>Before</th><th>After</th><th>Impact / Fix</th></tr></thead><tbody>`;
  dqRows.forEach(r => dHtml += `<tr><td><b>${r[0]}</b></td><td>${r[1]}</td><td>${r[2]}</td><td>${r[3]}</td></tr>`);
  document.getElementById("tblDq").innerHTML = dHtml + `</tbody>`;

  let cmHtml = `<thead><tr><th>Raw String</th><th>Canonical City</th><th class="num">Raw Rows</th></tr></thead><tbody>`;
  D.m1_cities.forEach(c => cmHtml += `<tr><td><code>"${c.city_raw}"</code></td><td><b>${c.city}</b></td><td class="num">${fmtInt(c.raw_rows)}</td></tr>`);
  document.getElementById("tblCities").innerHTML = cmHtml + `</tbody>`;

  renderQTable("");
}

function renderQTable(q) {
  const ql = q.toLowerCase();
  const rows = D.q_records.filter(r => !ql || r.question.toLowerCase().includes(ql) || r.answer.toLowerCase().includes(ql) || String(r.q)===ql);
  let html = `<thead><tr><th>#</th><th>Question</th><th>Answer</th><th>Notes & SQL</th></tr></thead><tbody>`;
  rows.forEach(r => {
    html += `<tr><td><b>Q${r.q}</b></td><td>${r.question}</td><td><b>${r.answer}</b></td><td><div style="font-size:11.5px;color:#475569">${r.notes}</div><div class="sql-box">${r.sql}</div></td></tr>`;
  });
  document.getElementById("tblQ").innerHTML = html + `</tbody>`;
}

function renderStoreTable() {
  const q = document.getElementById("storeSearch").value.toLowerCase();
  const rows = D.store_cube.filter(r =>
    (S.city === "All" || r.city === S.city) &&
    matchHour(r) &&
    (S.week === "since_launch" || S.week === "all" || r.week_num === Number(S.week)) &&
    (S.exp === "All" || r.experiment_group === S.exp)
  );
  const byS = {};
  for (const r of rows) {
    if (!byS[r.store_id]) byS[r.store_id] = { store_id: r.store_id, city: r.city, orders:0, gmv:0, refund_gmv:0, net_revenue:0, rider_cost:0, packaging_cost:0, night_store_cost:0, on_time_orders:0, sum_delivered_min:0 };
    const b = byS[r.store_id];
    b.orders += r.orders; b.gmv += r.gmv; b.refund_gmv += r.refund_gmv;
    b.net_revenue += r.net_revenue; b.rider_cost += r.rider_cost; b.packaging_cost += r.packaging_cost;
    b.night_store_cost += r.night_store_cost; b.on_time_orders += r.on_time_orders; b.sum_delivered_min += r.sum_delivered_min;
  }
  const metaMap = Object.fromEntries(D.store_meta.map(m=>[m.store_id, m]));
  let list = Object.values(byS).map(b => {
    const cm = b.net_revenue - b.rider_cost - b.packaging_cost - b.night_store_cost;
    return {
      store_id: b.store_id, city: b.city, night_enabled: metaMap[b.store_id].night_enabled===1,
      orders: b.orders, aov: b.gmv/b.orders, cm_total: cm, cm_per_order: cm/b.orders,
      on_time_pct: 100*b.on_time_orders/b.orders, avg_min: b.sum_delivered_min/b.orders,
    };
  }).filter(x => !q || x.store_id.toLowerCase().includes(q) || x.city.toLowerCase().includes(q));

  const { col, asc } = S.storeSort;
  list.sort((a,b) => (a[col] > b[col] ? 1 : a[col] < b[col] ? -1 : 0) * (asc ? 1 : -1));
  const cols = [["store_id","Store",0],["city","City",0],["night_enabled","Night?",0],["orders","Orders",1],["aov","AOV",1],["cm_total","Total CM",1],["cm_per_order","CM/Order",1],["on_time_pct","OT%",1],["avg_min","Avg Min",1]];
  let html = `<thead><tr>` + cols.map(c=>`<th class="sortable ${c[2]?'num':''}" data-col="${c[0]}">${c[1]} ${col===c[0]?(asc?'▲':'▼'):''}</th>`).join("") + `</tr></thead><tbody>`;
  list.forEach(r => {
    html += `<tr><td><b>${r.store_id}</b></td><td>${r.city}</td><td>${r.night_enabled?'<span class="pill info">Yes</span>':'No'}</td>
      <td class="num">${fmtInt(r.orders)}</td><td class="num">${fmtInr(r.aov,0)}</td>
      <td class="num">${fmtCrL(r.cm_total)}</td>
      <td class="num"><span class="pill ${r.cm_per_order>=0?'pos':'neg'}">${fmtInrSigned(r.cm_per_order,2)}</span></td>
      <td class="num">${fmtPct(r.on_time_pct,1)}</td><td class="num">${r.avg_min.toFixed(2)}m</td></tr>`;
  });
  if (!list.length) html += `<tr><td colspan="9" style="text-align:center;color:#64748B;padding:18px;">No store records match current filters (note: store drill-down covers W9–W16).</td></tr>`;
  document.getElementById("tblStores").innerHTML = html + `</tbody>`;
  document.querySelectorAll("#tblStores th.sortable").forEach(th => {
    th.onclick = () => {
      const c = th.dataset.col;
      if (S.storeSort.col === c) S.storeSort.asc = !S.storeSort.asc;
      else { S.storeSort.col = c; S.storeSort.asc = c==="store_id"||c==="city"; }
      renderStoreTable();
    };
  });
}

function updateAll() {
  const rows = filteredCube();
  updateKPIs(rows);
  renderWeeklyChart(rows);
  renderCityOverview(rows);
  renderHourlyChart();
  renderUE(rows);
  renderStoreTable();
}

// Listeners
["fCity","fHour","fWeek","fExp"].forEach(id => {
  document.getElementById(id).onchange = e => {
    const k = { fCity:"city", fHour:"hour", fWeek:"week", fExp:"exp" }[id];
    S[k] = e.target.value; updateAll();
  };
});
document.getElementById("btnReset").onclick = () => {
  S.city="All"; S.hour="All"; S.week="since_launch"; S.exp="All";
  document.getElementById("fCity").value="All";
  document.getElementById("fHour").value="All";
  document.getElementById("fWeek").value="since_launch";
  document.getElementById("fExp").value="All";
  updateAll();
};
["simStores","simRet","simFee","simNoPromo"].forEach(id => document.getElementById(id).oninput = renderSimulator);
document.getElementById("storeSearch").oninput = renderStoreTable;
document.getElementById("qSearch").oninput = e => renderQTable(e.target.value);

document.querySelectorAll(".tab").forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll(".tab").forEach(t=>t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach(p=>p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
  };
});

// Bonus 3: Deterministic "Ask the Data" Assistant
const chatDrawer = document.getElementById("chatDrawer");
const chatBody = document.getElementById("chatBody");
document.getElementById("toggleChat").onclick = () => chatDrawer.classList.toggle("open");
document.getElementById("closeChat").onclick = () => chatDrawer.classList.remove("open");

function answerQuery(q) {
  const s = q.toLowerCase();
  if (/worst|most negative|hyderabad|gurugram|lose/.test(s) && /city|night/.test(s)) {
    return `<b>Hyderabad</b> has the most negative night CM: <b>−₹52.14/order</b> (₹−2.64L over 8 wks, 22.6 orders/store-night).<br>Ranking (worst→best): Hyderabad (−₹52.14), Gurugram (−₹50.65), Mumbai (−₹9.41), Bengaluru (−₹1.77). Under ₹25 control fee, Bengaluru flips to <b>+₹10.67/order!</b>`;
  }
  if (/bengaluru|bangalore|mumbai/.test(s) && /cm|profit|margin|fee/.test(s)) {
    return `Under <b>Control (₹25 fee)</b> across 4 stores/city:<br>• <b>Bengaluru:</b> +₹10.67/ord (+₹75.4k/8w, <b>profitable!</b>)<br>• <b>Mumbai:</b> −₹0.74/ord (−₹6.1k/8w, breakeven)<br>Blended actual (50% free delivery): Bengaluru −₹1.77, Mumbai −₹9.41.`;
  }
  if (/free delivery|experiment|lift|novelty|a\/b|ab test/.test(s)) {
    return `Pooled 8-week lift: <b>+14.86%</b> night orders/user (0.7467 vs 0.6501, p=1.7×10⁻¹⁰).<br><b>However, it is pure novelty decay:</b> −4.26 pp/week (p=0.0022), collapsing from <b>+36.6% (W9)</b> to <b>−0.03% (W16, ns)</b>.<br>It also destroys <b>−₹12.48 variable CM/user</b> (~₹5.24L/8w at 100% rollout). Recommendation: <b>end free delivery.</b>`;
  }
  if (/breakeven|break-even|break even|consolidat|store/.test(s)) {
    return `Fixed night store cost = ₹2,300/store-night (₹20.61L total across 16 stores × 56 nights).<br>• At <b>₹25 fee</b> (Var CM +₹61.99): breakeven = <b>37.1 orders/store-night</b>.<br>• At <b>₹0 fee</b> (Var CM +₹37.26): breakeven = <b>61.7 orders/store-night</b>.<br>Consolidating 16 → 8 stores (2/city) at ₹25 fee (85% retention) flips total net CM to <b>+₹4.08L / 8 wks!</b>`;
  }
  if (/spillover|day|habit|repeat/.test(s)) {
    return `<b>Night repeat rate:</b> 85.72% (7,687 / 8,968 night buyers placed 2+ orders; avg 3.27). Even in control (₹25 fee), repeat rate is 83.26%.<br><b>Day spillover? NO.</b> Pre-launch diff p=0.130; observational DiD = −0.053 (p=0.089); causal ITT from free delivery on day orders = +0.033/u (p=0.275, ns).`;
  }
  if (/forecast|next 4|demand|w17|predict/.test(s)) {
    return `<b>4-week night forecast (W17–W20): 14,272 orders</b> (95% PI: 14,095–14,449), or ~<b>3,568/week</b>.<br>Model: Post-novelty (W12–W16) seasonal DOW level (backtest W15–W16 MAPE = <b>3.24%</b>). Note: 71.8% of night demand arrives 00:00–01:59 IST.`;
  }
  if (/dup|utc|clean|quality|test order|refund/.test(s)) {
    return `<b>Data quality fixes (340,249 → 316,981 delivered):</b><br>• <b>3,702</b> duplicates removed (naive exact dedup caught only 1,133!)<br>• <b>102,224</b> raw UTC rows converted to IST (saved 8,835 night orders!)<br>• <b>900</b> unique QA test orders removed<br>• <b>13 → 4</b> city spellings fixed<br>• <b>10,005</b> refund rows (-R, stamped +6h later) linked to parent orders.`;
  }
  if (/on-time|ontime|sla|late|refund/.test(s)) {
    return `<b>On-time %:</b> Night 80.31% vs Day 66.58% — <i>misleading!</i> Night SLA is 15 min (actual avg 12.51m) vs Day SLA 10 min (actual avg 9.12m).<br><b>Refund rate (GMV):</b> Night 2.72% vs Day 1.81% (1.5× higher — unrelated to lateness: on-time 2.71% vs late 2.74%).`;
  }
  if (/margin|cm|contribution|unit econ/.test(s)) {
    return `<b>Since launch CM/order:</b> Night <b>−₹21.52</b> (Var +₹48.71 − Store ₹70.23) vs Day <b>+₹97.17</b>.<br>At ₹25 control fee, Night Var CM is <b>+₹61.99/ord</b> (vs +₹37.26 free delivery).`;
  }
  return `Try asking about: <i>worst city</i>, <i>Bengaluru profit</i>, <i>free delivery experiment</i>, <i>breakeven</i>, <i>day spillover</i>, <i>repeat rate</i>, <i>4-week forecast</i>, <i>on-time SLA</i>, or <i>duplicates & UTC fixes</i>.`;
}

function sendChat(txt) {
  const q = txt.trim(); if (!q) return;
  const uDiv = document.createElement("div"); uDiv.className = "msg usr"; uDiv.textContent = q;
  chatBody.appendChild(uDiv);
  const bDiv = document.createElement("div"); bDiv.className = "msg bot"; bDiv.innerHTML = answerQuery(q);
  chatBody.appendChild(bDiv);
  chatBody.scrollTop = chatBody.scrollHeight;
  document.getElementById("chatInput").value = "";
}
document.getElementById("chatSend").onclick = () => sendChat(document.getElementById("chatInput").value);
document.getElementById("chatInput").onkeydown = e => { if (e.key === "Enter") sendChat(e.target.value); };
document.querySelectorAll(".chip").forEach(ch => ch.onclick = () => sendChat(ch.dataset.q));

// Init
renderStaticTabs();
renderSimulator();
updateAll();
</script>
</body>
</html>
"""

final_html = html.replace("__EMBED_JSON__", embed_json)
out_file = OUT_DIR / "index.html"
out_file.write_text(final_html, encoding="utf-8")
print("Wrote standalone interactive dashboard:", out_file, f"({out_file.stat().st_size:,} bytes)")
