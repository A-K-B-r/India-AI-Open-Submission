# CFO Decision Memo — Zippto Night Owl (00:00–04:00 IST)

**To:** Chief Financial Officer, VP Growth, Chief Operating Officer  
**From:** Data Analytics Team  
**Date:** 23 November 2026 (Post–Week 16 Readout)  
**Subject:** Keep Night Delivery, End Free Delivery Immediately, and Right-Size Dark Stores

---

## Decision

**Keep night delivery — do NOT shut it down.** Instead, **end the free-delivery waiver immediately**, **stop `NIGHT15` promo stacking**, and **consolidate night operations from 16 dark stores to 6–8 hub stores** (keeping 2–3 in Bengaluru, 2 in Mumbai, and 1–2 hub stores each in Gurugram and Hyderabad).

**Why:** Neither the CFO nor Growth is fully right. Night delivery looks unprofitable overall (**−₹21.52/order, −₹6.32L over 8 weeks**) because of **two self-inflicted leaks** — subsidizing a ₹25 delivery fee for half of users and keeping 16 dark stores open when Gurugram and Hyderabad run at ~23 orders/store-night. Under the ₹25 fee, **night orders earn +₹61.99 variable CM/order**; Bengaluru is **already profitable (+₹10.67/order)** without touching a single store.

---

## Three Pieces of Evidence

1. **Variable Economics Work at ₹25 — The Loss Is Fixed-Store Underutilization.**  
   Per-order contribution margin before store overhead is **+₹61.99** in `control` (₹25 fee: ₹126.99 net revenue − ₹58 rider − ₹7 packaging) vs. **+₹37.26** in `free_delivery` (₹0 fee). Breakeven is **37.1 orders/store-night** at ₹25 (vs. **61.7** at ₹0). At full rollout with ₹25 fee and 4 stores/city, Bengaluru earns **+₹75k/8 wks** (+₹10.67/ord), Mumbai is essentially breakeven (**−₹6k/8 wks**, −₹0.74/ord), while Gurugram (**−₹2.27L**) and Hyderabad (**−₹2.11L**) run at only 21–22 orders/store-night. Consolidating to **2 stores/city at ₹25 fee** flips total 8-week net CM to **+₹4.08L even at conservative 85% order retention** (Bengaluru +₹2.44L, Mumbai +₹1.75L, Hyderabad +₹1k, Gurugram −₹12k — move Gurugram to 1 hub for +₹1.17L).

2. **Free Delivery Failed: Lift Collapsed to Zero While Destroying ₹5.2L/8 Weeks.**  
   Across 42,000 randomized users (SRM p = 0.339), the pooled 8-week lift of **+14.86%** night orders/user (`0.7467` vs. `0.6501`, 95% CI `[+10.3%, +19.4%]`, p = 1.7×10⁻¹⁰) **hides complete novelty decay**: weekly lift fell **−4.26 pp/week** (r = −0.903, p = 0.0022), plunging from **+36.6% in Week 9** to **+7.5% in Week 15 (p = 0.062, ns)** and **−0.03% in Week 16 (p = 0.994)**. Worse, free delivery did **not** expand the night buyer base (`21.53%` vs. `21.18%` conversion, p = 0.377) — it merely subsidized repeat orders from existing buyers, losing **−₹12.48 variable CM per assigned user** (−₹2.63L in the 50% treatment arm; **−₹5.24L/8 weeks** at 100% rollout).

3. **Real Night Repeat, Zero Daytime Spillover, and Fixable Operational Leakage.**  
   **85.72%** of night buyers placed 2+ night orders in 8 weeks (even **83.26%** when paying ₹25!). However, Growth’s broader habit claim does **not** carry into daytime: night users ordered no more during the day post-launch (`DiD = −0.053`, p = 0.089), and the randomized free-delivery arm yielded **no significant daytime lift** (`+0.033 orders/user`, p = 0.275). Meanwhile, **71.8% of night demand arrives 00:00–01:59 IST** (10.1% in 03:00–03:59), and stacking `NIGHT15` (18.1% of night orders) on top of free delivery crushes variable CM to **₹25.15/order**.

---

## Key Risks & Mitigations

| Risk | Why It Matters | Mitigation |
|---|---|---|
| **SLA & churn loss from store consolidation** | Reducing 4 → 2 stores/city lengthens rider routes; could push 12.5 min avg delivery past the 15 min SLA (currently 80.3% on-time) and hurt repeat. | Pilot 4 → 2 stores in **Hyderabad & Gurugram first** for 4 weeks while tracking actual delivery time, cancellation, and retention vs. 85% floor. |
| **Backlash from ending free delivery** | Users exposed to ₹0 fee for 8 weeks may reduce orders initially when reverted to ₹25. | Frame ₹25 as standard night convenience fee (or test ₹15–₹25 / free above ₹599 minimum basket) and monitor W17–W20 orders against our **3,568/wk** baseline forecast. |
| **Higher structural night refund rate (2.72% vs 1.81%)** | 1.5× higher refunds drag goods margin by ~₹2.84/order (or −₹12.92/order at 100% loss). Unrelated to lateness (on-time 2.71% vs late 2.74%). | Audit night-shift picking accuracy, stockouts, and fraud/chargebacks before scaling further. |
| **Post-launch novelty / seasonality** | 8 weeks of history (Sep–Nov) lacks winter/holiday seasonality; 4-week forecast (14,272 orders) assumes steady post-novelty demand. | Re-run weekly cohort and CM dashboards after W20; evaluate trimming **03:00–04:00 IST** if hourly staffing/power costs are variable. |

---

## Recommended 30-Day Action Plan

1. **Week 17 (Immediate):** Sunset the ₹0 free-delivery waiver (revert to ₹25 fee; test ₹599+ free-delivery threshold only as a gated experiment) and disable `NIGHT15` stacking. **Impact: +₹3.3L to +₹5.2L / 8 wks.**
2. **Weeks 17–20 (Consolidation Pilot):** Keep Bengaluru at 3 stores (or 2 to maximize CM), Mumbai at 2, and consolidate Gurugram & Hyderabad to 2 hub stores (step to 1 hub in Gurugram if retention <85%). **Impact: +₹4.1L to +₹6.4L / 8 wks total net CM vs. current −₹6.3L loss.**
3. **Ongoing Ops:** Investigate night refund root causes (1.5× day rate) and monitor W17–W20 actuals against forecast (`3,568 ± 89 orders/week`).
