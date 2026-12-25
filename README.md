# Zippto Night Owl — Midnight-to-4 AM Delivery Business Case

**India AI Open — Round 2 (Data Analyst Build)**

> **Bottom Line:** **Keep night delivery — end free delivery immediately, stop `NIGHT15` promo stacking, and consolidate 16 night-enabled dark stores down to 6–8 hub stores.** That swings 8-week night contribution margin from **−₹6.32L** to **+₹4.08L – +₹6.62L**.

## Key Deliverables
| Deliverable | Path | Notes |
|---|---|---|
| **1-Page CFO Memo** | [`reports/cfo_memo.md`](reports/cfo_memo.md) | Also Page 1 of the PDF |
| **Full Analysis Report (PDF)** | [`reports/Zippto_Night_Owl_Report.pdf`](reports/Zippto_Night_Owl_Report.pdf) | 4-page executive PDF with all 6 charts |
| **Full Analysis Report (MD)** | [`reports/report.md`](reports/report.md) | M1–M7 + Bonus 1–3 |
| **Interactive Dashboard (Live-Ready)** | [`dashboard/index.html`](dashboard/index.html) | Zero-dependency HTML with filters, store drill-down, breakeven simulator & **Ask the Data** chat |
| **SQL Pipeline & Q1–Q12** | [`sql/clean_pipeline.sql`](sql/clean_pipeline.sql), [`sql/12_questions.sql`](sql/12_questions.sql) | Executable ANSI SQLite SQL |
| **Python Scripts** | [`src/`](src/) | Reproducible audit → DB → analysis → charts → dashboard → PDF |

## Headline Findings
- **M1 Data Quality:** `340,249` raw rows → `316,981` delivered orders. Removed `3,702` duplicates (naive exact dedup caught only `1,133`), `900` unique QA test orders, standardized `13 → 4` city spellings, converted `102,224` UTC rows to IST (recovering `8,835` night orders), and linked `10,005` `-R` refund rows (stamped `+6h` after parent order).
- **M2 Unit Economics:** Blended night CM = **−₹21.52/order** (vs. day **+₹97.17**), driven by fixed dark-store overhead (`₹70.23/order`) and free-delivery subsidies. At the ₹25 control fee, variable CM is **+₹61.99/order** (breakeven **37.1 orders/store-night**); **Bengaluru is already profitable (+₹75.4k/8 wks)** and Mumbai is breakeven (−₹6.1k).
- **M4 Experiment (n = 42,000):** SRM passes (`p = 0.339`). Pooled lift = **+14.86%** (`p = 1.7×10⁻¹⁰`), but decays **−4.26 pp/week** (`p = 0.0022`) from **+36.6% (W9)** to **−0.03% (W16, ns)** while losing **−₹12.48 variable CM/user** (−₹5.24L/8 wks projected at 100% rollout).
- **Bonus:** No daytime spillover (`DiD = −0.053, p = 0.089`; causal `ITT = +0.033, p = 0.275`). 4-week steady-state forecast (W17–W20): **14,272 night orders** (`~3,568/wk`, backtest MAPE **3.24%**).

## How to Reproduce
Place the raw dataset CSVs inside `data/raw/` and run:
```bash
python src/01_audit_raw_data.py
python src/01b_audit_deep_checks.py
python src/02_build_db_and_verify.py
python src/03_deep_analysis.py
python src/03b_extra_checks.py
python src/04_generate_charts.py
python src/05_build_dashboard.py
python src/06_build_pdf.py
```

## Deploying Live Dashboard & Public Repo
1. Copy `zippto-night-owl/` into a new **public GitHub repo** (created after brief unlock).
2. Enable **GitHub Pages** on `main` → open `.../dashboard/index.html` as your live interactive dashboard URL.
3. Share `reports/Zippto_Night_Owl_Report.pdf` directly from GitHub as your public report link.
