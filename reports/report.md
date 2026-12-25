# Zippto Night Owl: Data-Backed Business Case & Experiment Readout

**India AI Open — Round 2 (Data Analyst Build)**  
**Dataset:** `zippto_night_owl_v1.1` (340,249 raw rows · 16 weeks: 3 Aug – 22 Nov 2026 · 4 cities · 42,000 customers)  
**Deliverables:** SQL Pipeline ([clean_pipeline.sql](../sql/clean_pipeline.sql), [12_questions.sql](../sql/12_questions.sql)) · Interactive Dashboard ([index.html](../dashboard/index.html)) · 1-Page CFO Memo ([cfo_memo.md](cfo_memo.md)) · Publication PDF ([Zippto_Night_Owl_Report.pdf](Zippto_Night_Owl_Report.pdf))

---

## Executive Summary

**Decision: Keep midnight-to-4 AM delivery, end the free-delivery waiver immediately, eliminate `NIGHT15` promo stacking, and consolidate dark stores from 16 → 6–8 hub stores.**

Both the CFO ("nights burn cash") and Growth ("nights build habit") are half right:
- **Current blended night CM is −₹21.52/order (−₹6.32L over 8 weeks)** — the CFO is right that Zippto is currently losing money at night.
- **However, night orders are variable-margin positive (+₹61.99/order at the ₹25 control fee).** Bengaluru is *already profitable* (+₹10.67/order, +₹75.4k/8 wks) at ₹25, and Mumbai is near breakeven (−₹0.74/order).
- **The free-delivery waiver destroys value:** pooled 8-week lift is **+14.86%** (`p = 1.7×10⁻¹⁰`), but weekly lift collapses **−4.26 pp/week** from **+36.6% (W9)** to **−0.03% (W16, p = 0.994)**. Worse, waiving ₹25 costs **−₹12.48 variable CM per assigned user** (−₹5.24L projected per 8 weeks at 100% rollout).
- **Habit is real within night — not across day:** **85.72%** of night buyers repeat (83.26% even paying ₹25!), but there is **zero evidence of daytime spillover** (DiD = −0.053, p = 0.089; causal ITT = +0.033, p = 0.275).

---

## M1. Data Quality Audit & Cleaning Pipeline

All raw CSVs were loaded into SQLite (`data/zippto.db`) preserving raw strings, normalized in ANSI SQL (`sql/clean_pipeline.sql`), and independently cross-checked in Python (`pandas`).

| Issue Identified | Before (Raw) | After (Clean) | Rows Affected | Fix & Business Impact |
|---|---|---|---|---|
| **Duplicate `order_id` rows** | 340,249 raw rows | 336,547 unique IDs | **3,702 removed** (3,685 non-test + 17 test) | **Critical catch:** Naive `df.drop_duplicates()` catches only **1,133** rows because duplicates mutated `city` spelling and/or `source_system` (`app` IST vs. `legacy_pos` UTC). Deduplicating *after* normalization catches all 3,702 (100% exact match across all 14 semantic columns; 0.0s max diff across 1,547 mixed-source pairs). |
| **UTC vs. IST timestamps** | 102,224 `legacy_pos` rows ending in `Z` | All timestamps in IST (`+05:30`) | **102,224 raw rows** (101,970 non-test) | Without conversion, **8,835 true night orders (30.1% of night!)** are misclassified as day and **3,329 day orders** as night — understating night volume by 18.8%. |
| **City spelling variants** | 13 raw distinct strings | 4 canonical cities | 102,359 rows standardized | Mapped `Bangalore`/`BLR`/`bengaluru ` → `Bengaluru`, `Bombay`/`mumbai` → `Mumbai`, `Gurgaon`/`gurugram` → `Gurugram`, `Hyd`/`hyderabad ` → `Hyderabad`. Verified **0 mismatches** vs. `store_id` and `rider_id` cities. |
| **QA test orders** | `is_test = True`, `C_TEST_QA`, GMV ₹1.00 | Removed | **900 unique** (917 raw) | Eliminated all 171 nonsensical `discount > gmv` rows (all belonged to QA test orders). |
| **Refund rows (`-R` suffix)** | 10,005 unique negative GMV rows | Linked to parent `DELIVERED` order | 10,005 linked (0 orphans) | Every refund row is stamped **exactly +6 hours (21,600s) after its parent order**. Linking via `REPLACE(order_id, '-R', '')` prevents night refunds from being misattributed to morning hours (06:00–10:00 IST). |
| **Cancelled orders** | 8,661 unique (`delivered_minutes` NULL) | Excluded from delivered fact table | 8,661 excluded | Per brief definition ("delivered orders only"). |
| **Final delivered fact table** | 340,249 raw rows | **316,981 delivered orders** | — | 143,255 pre-launch (W1–W8) + 173,726 since launch (W9–W16: 29,343 night + 144,383 day). |

![Data Quality Audit Waterfall and UTC Confusion Matrix](figures/fig1_data_quality_waterfall.png)

### Raw City Mapping Breakdown
- **Bengaluru (115,003 raw):** `'Bengaluru'` (80,300), `'bengaluru '` (11,624), `'Bangalore'` (11,578), `'BLR'` (11,501)
- **Mumbai (104,103 raw):** `'Mumbai'` (72,839), `'Bombay'` (15,687), `'mumbai'` (15,577)
- **Gurugram (60,956 raw):** `'Gurugram'` (42,640), `'Gurgaon'` (9,228), `'gurugram'` (9,088)
- **Hyderabad (60,187 raw):** `'Hyderabad'` (42,111), `'hyderabad '` (9,041), `'Hyd'` (9,035)

---

## M2. Unit Economics & Profitability Analysis

Formula per `cost_sheet.json`:
- **Net Revenue** = `0.22 × (GMV − discount) + delivery_fee`
- **Variable CM / Order** = `Net Revenue − rider_cost − ₹7.00 packaging`
- **Total Contribution Margin / Order** = `Variable CM − allocated fixed night store cost`
  - Fixed night store cost = `16 night-enabled stores × 56 nights × ₹2,300 = ₹20,60,800` (verified **0 store-nights with zero orders**; min 10, max 66, avg 32.75 orders/store-night).
  - *Refund sensitivity:* Because `cost_sheet.json` excludes refunds from the net revenue line, primary CM matches the exact spec; we also report **22% goods-margin refund loss** and **100% full refund hit** for rigor.

### By Hour Band (Since Launch, W9–W16)

| Hour Band (IST) | Orders | Avg GMV | Avg Net Rev | Rider Cost | Packaging | Var CM / Ord | Fixed Store / Ord | **Net CM / Ord** | CM (22% ref adj) | On-Time % | Refund % (GMV) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **00–03 (Night)** | **29,343** | **₹475.08** | **₹113.71** | −₹58.00 | −₹7.00 | **+₹48.71** | −₹70.23 | **−₹21.52** | −₹24.36 | 80.31% | 2.72% |
| 06–11 (Morning) | 30,545 | ₹573.51 | ₹138.61 | −₹34.00 | −₹7.00 | +₹97.61 | ₹0.00 | **+₹97.61** | +₹95.24 | 66.46% | 1.88% |
| 12–16 (Afternoon) | 39,435 | ₹579.37 | ₹139.88 | −₹34.00 | −₹7.00 | +₹98.88 | ₹0.00 | **+₹98.88** | +₹96.59 | 67.13% | 1.80% |
| 17–21 (Evening Peak) | 59,747 | ₹573.48 | ₹138.58 | −₹34.00 | −₹7.00 | +₹97.58 | ₹0.00 | **+₹97.58** | +₹95.34 | 66.10% | 1.77% |
| 22–23 (Late Evening) | 14,656 | ₹575.48 | ₹139.02 | −₹42.00 | −₹7.00 | +₹90.02 | ₹0.00 | **+₹90.02** | +₹87.68 | 67.34% | 1.85% |

![Unit Economics Build-Up per Order](figures/fig2_unit_economics_waterfall.png)

### By City & Fee Arm (Night Orders, Since Launch)

| City | Orders (Blended) | Orders / Store-Night | Breakeven (₹25 / ₹0) | Blended CM / Ord | **Control CM / Ord (₹25)** | Free Del. CM / Ord (₹0) | Blended 8-Wk Total CM |
|---|---|---|---|---|---|---|---|
| **Bengaluru** | 10,070 | 45.0 | 37.2 / 59.9 | −₹1.77 | **+₹10.67** | −₹12.79 | −₹17,816 |
| **Mumbai** | 8,973 | 40.1 | 37.1 / 63.1 | −₹9.41 | **+₹4.52** | −₹20.95 | −₹84,422 |
| **Gurugram** | 5,239 | 23.4 | 37.7 / 63.0 | −₹50.65 | −₹37.26 | −₹61.85 | −₹2,65,380 |
| **Hyderabad** | 5,061 | 22.6 | 36.4 / 61.7 | **−₹52.14** | −₹38.52 | −₹64.49 | −₹2,63,896 |

*Note on table above:* "Control CM/Ord" and "Free Del. CM/Ord" share each city's actual fixed store cost per order for apples-to-apples fee comparison. Projected at **100% control rollout** (4 stores/city, removing free-delivery volume), Bengaluru nets **+₹75,430 (+₹7.90/ord)**, Mumbai **−₹6,086 (−₹0.74/ord)**, Gurugram **−₹2,26,502 (−₹47.92/ord)**, and Hyderabad **−₹2,10,871 (−₹43.85/ord)**. Notably, store **`SBEN01`** in Bengaluru is already net positive even under blended 50/50 free delivery (**+₹637 / 8 wks, 46.2 orders/night**).

![City Profitability and Breakeven Threshold](figures/fig3_city_profitability_and_breakeven.png)

### Store Right-Sizing Scenarios (₹25 Control Fee, 8 Weeks)

| City | 4 Stores (100%) | 3 Stores (85% ret.) | 2 Stores (100% ret.) | **2 Stores (85% ret.)** | 1 Hub (85% ret.) |
|---|---|---|---|---|---|
| **Bengaluru** | +₹75,430 | +₹1,15,636 | +₹3,33,030 | **+₹2,44,436** | +₹3,73,236 |
| **Mumbai** | −₹6,086 | +₹46,347 | +₹2,51,514 | **+₹1,75,147** | +₹3,03,947 |
| **Gurugram** | −₹2,26,502 | −₹1,41,007 | +₹31,098 | **−₹12,207** | +₹1,16,593 |
| **Hyderabad** | −₹2,10,871 | −₹1,27,720 | +₹46,729 | **+₹1,080** | +₹1,29,880 |
| **Total (All 4 Cities)** | **−₹3,68,137** | **−₹1,06,744** | **+₹6,62,371** | **+₹4,08,456** | **+₹9,23,656** |

### Promo Stacking (`NIGHT15`)
`NIGHT15` appears on **18.1%** of night orders (avg discount **₹59.85**). Stacking `NIGHT15` with `free_delivery` drops variable CM to **₹25.15/order** (breakeven = **91.5 orders/store-night**). Removing `NIGHT15` stacking raises control variable CM from **₹51.44 → ₹64.34/order**.

---

## M3. The 12 Business Questions (Answer Table)

Full executable queries live in [sql/12_questions.sql](../sql/12_questions.sql) (run against `data/zippto.db` and independently verified in `pandas`).

| # | Question | Verified Answer | SQL Summary / Notes |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | `SELECT COUNT(*) FROM fct_delivered_orders;` |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **1. Bengaluru ₹3,21,23,771.74**<br>**2. Mumbai ₹2,91,64,027.49**<br>**3. Gurugram ₹1,70,17,372.66**<br>**4. Hyderabad ₹1,68,15,852.52** | `SUM(gmv - refund_gmv)` where `since_launch=1` grouped by `city` (Total Net GMV = ₹9,51,21,024.41; Gross = ₹9,70,03,805.44; Refunds = ₹18,82,781.03). |
| **Q3** | Share of orders since launch that are night orders (%) | **16.89%** (16.8904%) | 29,343 night / 173,726 total delivered orders since 28 Sep 2026 00:00 IST. |
| **Q4** | Average order value (GMV) of night and day orders since launch | **Night: ₹475.08 \| Day: ₹575.30** | Night AOV is ₹100.22 (−17.4%) lower than day. |
| **Q5** | On-time % (delivered ≤ promised min) night vs. day since launch | **Night: 80.31% \| Day: 66.58%** | **SLA caveat:** Night SLA = **15 min** (actual avg **12.51m**); Day SLA = **10 min** (actual avg **9.12m**). |
| **Q6** | Contribution margin per order (night vs. day) since launch | **Night: −₹21.52 \| Day: +₹97.17** | Exact `cost_sheet.json` formula (0 empty store-nights). Sensitivity: 22% refund adj = **−₹24.36 / +₹94.88**; 100% refund hit = **−₹34.44 / +₹86.76**. |
| **Q7** | City with most negative contribution margin per night order | **Hyderabad (−₹52.14 / night order)** | 22% refund adj: −₹54.67. Next worst: Gurugram (−₹50.65), Mumbai (−₹9.41), Bengaluru (−₹1.77). |
| **Q8** | Night repeat rate (% of night customers with 2+ night orders) | **85.72%** (85.7159%) | 7,687 / 8,968 night buyers (21.4% of all 42k users; avg 3.27 orders/buyer). Control: 83.26%; Free Delivery: 88.11%. |
| **Q9** | Refund rate (refunded GMV as % of GMV) night vs. day since launch | **Night: 2.72% \| Day: 1.81%** | By order count: Night 4.62% (1,357/29,343) vs. Day 2.99% (4,320/144,383). Unrelated to late delivery (on-time 2.71% vs. late 2.74%). |
| **Q10** | Duplicate order rows removed | **3,702 total** (3,685 non-test + 17 test) | Dedup after city + UTC→IST normalization; naive exact-row dedup catches only 1,133. |
| **Q11** | Raw rows with timestamps stamped in UTC | **102,224 raw rows** | `WHERE created_at LIKE '%Z'` (100% of `legacy_pos`; 101,970 non-test). |
| **Q12** | Experiment: night orders/assigned user (free vs. control) & % lift | **Free: 0.7467 \| Control: 0.6501 \| Lift: +14.86%** | 95% CI `[+10.30%, +19.41%]`, p = 1.66×10⁻¹⁰. **Caveat:** decays to −0.03% by W16 (ns)! |

---

## M4. Free Delivery Experiment Readout (n = 42,000)

### 1. Randomization, SRM & Balance Checks
- **Sample Ratio Mismatch (SRM):** `21,098` free_delivery (50.23%) vs. `20,902` control (49.77%), `χ² = 0.915, p = 0.339` ✓
- **City balance:** `χ² = 2.406, p = 0.493` ✓
- **Compliance:** **100.00%** — `free_delivery` paid ₹0 on 15,754/15,754 night orders; `control` paid ₹25 on 13,589/13,589 night orders; all day orders paid ₹15.
- **Pre-launch balance (W1–W8):** Orders/user (`3.408` vs `3.414`, p = 0.826) ✓ · GMV/user (₹1,962 vs ₹1,973, p = 0.534) ✓ · Variable CM/user (₹331 vs ₹334, p = 0.484) ✓
- **Minor imbalance flagged:** Account tenure at launch differed by **2.95 days** (`253.62` vs `256.57`, p = 0.0088). Regression adjusting for tenure, pre-launch orders, and city yields **+0.09683 (+14.90%)** vs. unadjusted **+0.09658 (+14.86%)** — **zero confounding bias**.

### 2. Primary ITT Effects (All 42,000 Assigned Users, Welch's t-test)

| Metric (per Assigned User, W9–W16) | Free Delivery | Control | Diff | Lift % (95% CI) | p-value |
|---|---|---|---|---|---|
| Night conversion (≥1 order) | 21.53% | 21.18% | +0.35 pp | +1.67% `[−2.0%, +5.4%]` | 0.377 (ns) |
| Night repeat rate (≥2 orders, of assigned) | 18.97% | 17.63% | +1.34 pp | **+7.59%** `[+3.4%, +11.8%]` | 3.9×10⁻⁴ |
| **Night orders / assigned user** | **0.7467** | **0.6501** | **+0.0966** | **+14.86%** `[+10.3%, +19.4%]` | **1.66×10⁻¹⁰** |
| Night Net GMV / assigned user | ₹345.48 | ₹300.08 | +₹45.40 | +15.13% `[+10.4%, +19.9%]` | 3.53×10⁻¹⁰ |
| **Night Variable CM / assigned user** | **₹27.82** | **₹40.30** | **−₹12.48** | **−30.96%** `[−35.1%, −26.8%]` | **5.50×10⁻⁴⁸** |
| Day orders / assigned user (spillover) | 3.454 | 3.421 | +0.033 | +0.95% `[−0.8%, +2.7%]` | 0.275 (ns) |
| Total Variable CM (Night+Day) / user | ₹364.37 | ₹371.84 | **−₹7.47** | **−2.01%** `[−3.7%, −0.3%]` | 0.020 |

*Non-parametric check:* Mann-Whitney U on `night_orders` confirms significance; conditional **AOV** (`₹475.54` vs `₹474.54`, p = 0.707), **delivery time** (`12.51m` vs `12.52m`, p = 0.966), **on-time %** (`80.36%` vs `80.26%`, p = 0.822), and **refund/order** (`₹12.86` vs `₹12.98`, p = 0.893) are all unchanged. The entire lift comes from **higher order frequency among existing night buyers** (`3.47` vs `3.07`, **+12.97%**, p = 2.2×10⁻²⁹), *not* new buyer acquisition.

### 3. Critical Finding: Complete Novelty Decay (W9 → W16)

| Week | Free Del. Orders | Control Orders | Lift % (95% CI) | p-value | Δ Var CM / User |
|---|---|---|---|---|---|
| **W9** | 2,287 | 1,659 | **+36.57%** `[+28.0%, +45.1%]` | 5.6×10⁻¹⁷ | −₹0.77 |
| **W10** | 2,117 | 1,649 | **+27.19%** `[+18.9%, +35.5%]` | 1.3×10⁻¹⁰ | −₹1.18 |
| **W11** | 2,012 | 1,779 | **+12.05%** `[+4.3%, +19.8%]` | 0.0023 | −₹1.76 |
| **W12** | 1,908 | 1,652 | **+14.42%** `[+6.5%, +22.4%]` | 0.0004 | −₹1.50 |
| **W13** | 1,863 | 1,675 | **+10.19%** `[+2.3%, +18.1%]` | 0.0112 | −₹1.65 |
| **W14** | 1,934 | 1,703 | **+12.51%** `[+4.7%, +20.3%]` | 0.0017 | −₹1.63 |
| **W15** | 1,856 | 1,711 | +7.47% `[−0.4%, +15.3%]` | **0.0620 (ns)** | −₹1.83 |
| **W16** | 1,777 | 1,761 | **−0.03%** `[−7.5%, +7.4%]` | **0.9940 (ns)** | **−₹2.17** |

Linear trend: **−4.26 pp/week** (`r = −0.903, p = 0.0022`). By Week 16, Zippto was losing **−₹2.17 per user per week** (~₹91k/week if scaled to 42k users!) for **zero incremental orders**.

![Experiment Novelty Decay and City Forest Plot](figures/fig4_experiment_novelty_and_forest.png)

---

## Bonus Analyses (+30 Points)

### Bonus 1: Do Night Users Order More During the Day Too?
**No.** We tested both observational correlation and causal randomization:
- **Pre-launch baseline (W1–W8):** Night buyers ordered `3.454` day orders/user vs. `3.399` for day-only users (`+0.055`, p = 0.130, ns).
- **Pre/Post Difference-in-Differences:** Night buyers changed by `−0.015` vs. day-only `+0.038` → **DiD = −0.053 (p = 0.089, ns)**.
- **Causal ITT (Free Delivery → Day Orders):** Assigning users to free night delivery (which drove +14.9% more night orders) produced **`+0.033` post-launch day orders/user (`+0.95%`, p = 0.275, ns)** and **`DiD = +0.039` (p = 0.125, ns)**.

### Bonus 2: 4-Week Night Demand Forecast (W17–W20: 23 Nov – 20 Dec 2026)
- Backtested on W15–W16: post-novelty (W12–W16) day-of-week seasonal level model achieved **3.24% MAPE (RMSE 20.3)**, beating all-weeks linear trend (4.40%) and all-weeks flat DOW (4.76%).
- **Forecast:** **~3,568 night orders/week** (95% PI: `3,479–3,657`) → **14,272 orders over 4 weeks** (95% PI: `14,095–14,449`).
- **Operational lever:** **71.8% of night demand occurs 00:00–01:59 IST** (00h: 41.9%, 01h: 30.0%, 02h: 18.1%, 03h: 10.1%). If night store overhead has an hourly-variable staffing/power component, testing a **00:00–02:00 IST** window in low-density cities could cut fixed cost substantially.

![Store Consolidation and 4-Week Demand Forecast](figures/fig5_consolidation_and_forecast.png)
![Hourly Order Profile and Daytime Spillover](figures/fig6_hourly_and_spillover.png)

### Bonus 3: Interactive "Ask the Data" Chat
Embedded directly inside the live standalone dashboard ([dashboard/index.html](../dashboard/index.html)) — click **"Ask the Data 💬"** to query verified metrics on city profitability, breakeven, novelty decay, spillover, forecast, and data quality with zero hallucination.

---

## M7. AI Judgment: Where AI Helped, How I Verified It, and Where It Was Wrong

- **Where AI helped:** Rapidly scaffolding the multi-stage SQLite cleaning pipeline, statistical inference harness (SRM, Welch t-tests, DiD, weekly novelty trend, forecast backtest), publication-grade matplotlib figures, and standalone interactive HTML dashboard (with inline SVG charts and Ask-the-Data chat).
- **How I checked every output:**
  1. Reconciled SQLite query results for Q1–Q12 independently against `pandas` (`0` discrepancies).
  2. Verified fixed night store cost allocation sum equals exactly `16 × 56 × ₹2,300 = ₹20,60,800.00` (with 0 empty store-nights).
  3. Asserted `exact_after_norm == dup_by_oid == 3,702` and verified `max timestamp diff = 0.0 seconds` across all 1,547 mixed-source duplicate pairs.
  4. Verified 100% of `10,005` refund rows end in `-R`, link to a `DELIVERED` parent, and are stamped exactly `+21,600s` (+6 hours) later.
  5. Ran a tenure/pre-orders/city regression check (`+14.90%` vs `+14.86%`) to confirm the minor `p = 0.0088` tenure imbalance didn't bias the experiment.
  6. Visually inspected every rendered PNG chart instead of trusting script exit codes.
- **Concrete places AI was wrong (and caught):**
  1. **Code bug — zero-variance division:** The first draft of `welch_test()` crashed with `ZeroDivisionError` on the delivery-fee compliance check because `free_delivery` (₹0.00) and `control` (₹25.00) have zero variance in both arms. Fixed with an explicit `se == 0` guard.
  2. **Visual layout errors:** The first draft of `fig2`, `fig4`, and `fig6` placed legends and annotations directly over bars and CI whiskers (e.g., `fig6` legend colliding with `"71.8% of night orders"` text; `fig4` Panel B legend brushing Hyderabad's `ΔCM` label). Only caught by inspecting the rendered images directly and repositioning cleanly.
  3. **Analytical trap caught proactively:** Standard boilerplate cleaning pipelines often run `df.drop_duplicates()` *before* standardizing strings/timezones — which catches only **1,133** of **3,702** duplicates (silently leaving **2,569** phantom orders!). Enforcing normalization *before* deduplication eliminated the bug completely.
