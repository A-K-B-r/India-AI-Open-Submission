from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch, mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, HRFlowable
)

OUT = Path("zippto-night-owl/reports/Zippto_Night_Owl_Report.pdf")
FIG = Path("zippto-night-owl/reports/figures")

NAVY = colors.HexColor("#0F2942")
TEAL = colors.HexColor("#0D9488")
TEAL_BG = colors.HexColor("#F0FDFA")
CORAL = colors.HexColor("#DC2626")
SLATE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")

styles = getSampleStyleSheet()
S = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=NAVY, spaceAfter=4),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=9.2, leading=12.5, textColor=SLATE, spaceAfter=8),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=NAVY, spaceBefore=6, spaceAfter=3),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=9.6, leading=12, textColor=TEAL, spaceBefore=5, spaceAfter=2),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=7.9, leading=10.6, textColor=colors.HexColor("#1E293B"), spaceAfter=3.2),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=6.9, leading=9.0, textColor=SLATE, spaceAfter=1.5),
    "callout": ParagraphStyle("callout", fontName="Helvetica-Bold", fontSize=8.4, leading=11.2, textColor=NAVY),
    "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.1, leading=8.8, textColor=colors.white),
    "td": ParagraphStyle("td", fontName="Helvetica", fontSize=6.9, leading=8.8, textColor=colors.HexColor("#1E293B")),
    "tdb": ParagraphStyle("tdb", fontName="Helvetica-Bold", fontSize=6.9, leading=8.8, textColor=NAVY),
    "mono": ParagraphStyle("mono", fontName="Courier", fontSize=6.6, leading=8.5, textColor=colors.HexColor("#334155")),
}

def make_table(rows, col_widths, header=True, font_size=7.4, align_right_cols=None):
    align_right_cols = set(align_right_cols or [])
    styled_rows = []
    for r_idx, row in enumerate(rows):
        out_r = []
        for c_idx, cell in enumerate(row):
            if isinstance(cell, Paragraph):
                out_r.append(cell)
            elif r_idx == 0 and header:
                out_r.append(Paragraph(str(cell), S["th"]))
            else:
                out_r.append(Paragraph(str(cell), S["td"]))
        styled_rows.append(out_r)
    t = Table(styled_rows, colWidths=col_widths, repeatRows=1 if header else 0)
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.3),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ]
    for c in align_right_cols:
        cmds.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(cmds))
    return t

def add_img(name, width_mm=176, max_height_mm=68):
    p = FIG / name
    img = Image(str(p))
    ratio = img.imageHeight / img.imageWidth
    w_mm = width_mm
    h_mm = width_mm * ratio
    if max_height_mm and h_mm > max_height_mm:
        h_mm = max_height_mm
        w_mm = h_mm / ratio
    img.drawWidth = w_mm * mm
    img.drawHeight = h_mm * mm
    img.hAlign = "CENTER"
    return img

def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(16 * mm, 12 * mm, A4[0] - 16 * mm, 12 * mm)
    canvas.setFont("Helvetica", 7.3)
    canvas.setFillColor(SLATE)
    canvas.drawString(16 * mm, 8.2 * mm, "Zippto Night Owl Analysis  ·  India AI Open Round 2  ·  Clean SQLite + Python Reproducible Pipeline")
    canvas.drawRightString(A4[0] - 16 * mm, 8.2 * mm, f"Page {doc.page}")
    canvas.restoreState()

doc = SimpleDocTemplate(
    str(OUT),
    pagesize=A4,
    leftMargin=16 * mm,
    rightMargin=16 * mm,
    topMargin=14 * mm,
    bottomMargin=17 * mm,
    title="Zippto Night Owl — CFO Memo & Analytics Report",
)

story = []
W = A4[0] - 32 * mm  # ~178 mm

# =========================================================================
# PAGE 1: STANDALONE 1-PAGE CFO DECISION MEMO (M6)
# =========================================================================
banner = Table(
    [[Paragraph(
        "<font color='#5EEAD4' size='8'><b>CFO DECISION MEMO  ·  ZIPPTO NIGHT OWL (00:00–04:00 IST)</b></font><br/>"
        "<font color='white' size='16'><b>Keep Night Delivery. End Free Delivery. Right-Size Stores.</b></font><br/>"
        "<font color='#CBD5E1' size='8.2'>To: CFO, VP Growth, COO  |  From: Data Analytics  |  Date: 23 Nov 2026 (Post-Week 16 Readout)</font>",
        ParagraphStyle("bn", leading=16.5)
    )]],
    colWidths=[W],
)
banner.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), NAVY),
    ("LEFTPADDING", (0, 0), (-1, -1), 12),
    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ("TOPPADDING", (0, 0), (-1, -1), 10),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
]))
story.append(banner)
story.append(Spacer(1, 8))

# KPI Strip
kpi_data = [[
    Paragraph("<font size='6.8' color='#64748B'><b>NIGHT CM (BLENDED)</b></font><br/><font size='13' color='#DC2626'><b>−Rs.21.52</b></font><br/><font size='6.8' color='#64748B'>Rs.−6.32L / 8 wks</font>", ParagraphStyle("k1", alignment=1, leading=12.5)),
    Paragraph("<font size='6.8' color='#64748B'><b>VAR CM (Rs.25 FEE)</b></font><br/><font size='13' color='#059669'><b>+Rs.61.99</b></font><br/><font size='6.8' color='#64748B'>Breakeven: 37.1/night</font>", ParagraphStyle("k2", alignment=1, leading=12.5)),
    Paragraph("<font size='6.8' color='#64748B'><b>FREE DEL. LIFT (W16)</b></font><br/><font size='13' color='#DC2626'><b>−0.03%</b></font><br/><font size='6.8' color='#64748B'>Down from +36.6% (W9)</font>", ParagraphStyle("k3", alignment=1, leading=12.5)),
    Paragraph("<font size='6.8' color='#64748B'><b>NIGHT REPEAT (2+)</b></font><br/><font size='13' color='#0F2942'><b>85.72%</b></font><br/><font size='6.8' color='#64748B'>83.3% even at Rs.25</font>", ParagraphStyle("k4", alignment=1, leading=12.5)),
]]
kt = Table(kpi_data, colWidths=[W/4]*4)
kt.setStyle(TableStyle([
    ("BACKGROUND", (0,0), (-1,-1), LIGHT),
    ("BOX", (0,0), (-1,-1), 0.6, BORDER),
    ("INNERGRID", (0,0), (-1,-1), 0.4, BORDER),
    ("TOPPADDING", (0,0), (-1,-1), 7),
    ("BOTTOMPADDING", (0,0), (-1,-1), 7),
]))
story.append(kt)
story.append(Spacer(1, 8))

# Decision Callout
dec = Table([[Paragraph(
    "<b>DECISION:</b> Do <b>NOT</b> shut down night delivery. Immediately <b>(1) end the Rs.0 free-delivery waiver</b> and NIGHT15 promo stacking, "
    "and <b>(2) consolidate 16 night-enabled stores to 6–8 hub stores</b> (2–3 Bengaluru, 2 Mumbai, 1–2 Gurugram &amp; Hyderabad). "
    "Together, these two levers swing night operations from <b>Rs.−6.32L / 8 wks loss</b> to <b>+Rs.4.08L to +Rs.6.62L / 8 wks profit</b>.",
    S["callout"]
)]], colWidths=[W])
dec.setStyle(TableStyle([
    ("BACKGROUND", (0,0), (-1,-1), TEAL_BG),
    ("LINEBEFORE", (0,0), (0,-1), 3.5, TEAL),
    ("BOX", (0,0), (-1,-1), 0.4, BORDER),
    ("LEFTPADDING", (0,0), (-1,-1), 10),
    ("RIGHTPADDING", (0,0), (-1,-1), 10),
    ("TOPPADDING", (0,0), (-1,-1), 7),
    ("BOTTOMPADDING", (0,0), (-1,-1), 7),
]))
story.append(dec)
story.append(Spacer(1, 6))

story.append(Paragraph("Three Pieces of Evidence", S["h1"]))
story.append(Paragraph(
    "<b>1. Variable Economics Work at Rs.25 — The Loss Is Fixed-Store Underutilization.</b> "
    "Per-order variable CM is <b>+Rs.61.99</b> in control (Rs.25 fee) vs. <b>+Rs.37.26</b> in free delivery (Rs.0 fee). "
    "Breakeven is only <b>37.1 orders/store-night</b> at Rs.25 (vs. 61.7 at Rs.0). At full control rollout across 4 stores/city, "
    "<b>Bengaluru is already profitable (+Rs.75.4k / 8 wks, +Rs.10.67/ord shared-cost view)</b> and Mumbai is near breakeven (−Rs.6.1k). "
    "Only Gurugram (−Rs.2.27L, 21.1 orders/store-night) and Hyderabad (−Rs.2.11L, 21.5 orders/store-night) burn significant cash. "
    "Right-sizing to 2 stores/city at Rs.25 flips all 4 cities to <b>+Rs.4.08L / 8 wks even at conservative 85% order retention</b>.",
    S["body"]
))
story.append(Paragraph(
    "<b>2. Free Delivery Destroyed Rs.5.24L/8 Weeks While Lift Collapsed to Zero.</b> "
    "Across 42,000 randomized users (SRM p=0.339, 100% compliance), the pooled 8-week ITT lift of <b>+14.86%</b> (0.7467 vs. 0.6501, p=1.7e-10) "
    "masks severe novelty decay: weekly lift fell <b>−4.26 pp/week</b> (p=0.0022), dropping from <b>+36.6% (W9)</b> to <b>+7.5% (W15, ns)</b> "
    "and <b>−0.03% (W16, p=0.994)</b>. It did not acquire new night buyers (conversion 21.53% vs. 21.18%, p=0.377) — it only subsidized existing buyers "
    "and cut variable CM by <b>−Rs.12.48/assigned user</b> (−Rs.2.63L actual treatment arm; <b>−Rs.5.24L/8 wks</b> at 100% rollout).",
    S["body"]
))
story.append(Paragraph(
    "<b>3. Night Repeat Is Real (85.7%) — Daytime Spillover Is Not.</b> "
    "85.72% of night buyers placed 2+ night orders in 8 weeks (83.26% even paying Rs.25). However, night users did <b>not</b> order more during the day "
    "(pre-launch diff p=0.130; DiD = −0.053, p=0.089), and the randomized free-delivery arm yielded no daytime lift (+0.033 orders/u, p=0.275). "
    "Meanwhile, <b>71.8% of night demand arrives 00:00–01:59 IST</b> (10.1% at 03:00–03:59), and stacking NIGHT15 (18.1% of orders) with free delivery crushes variable CM to Rs.25.15/order.",
    S["body"]
))

story.append(Paragraph("Key Risks &amp; Mitigations", S["h1"]))
story.append(make_table([
    ["Risk", "Impact", "Mitigation"],
    ["<b>SLA degradation after consolidation</b>", "Halving stores lengthens routes; could push 12.5m avg past 15m SLA (80.3% OT%).", "Pilot 4 → 2 stores in Hyderabad &amp; Gurugram first (4 wks); monitor actual minutes &amp; 85% retention floor."],
    ["<b>Customer pushback ending Rs.0 fee</b>", "Users accustomed to free delivery may pause orders when reverted to Rs.25.", "Position Rs.25 as standard night convenience fee; consider gated Rs.599+ threshold test later."],
    ["<b>Higher night refund rate (2.72% vs 1.81%)</b>", "1.5x day rate drags margin ~Rs.2.84/ord (22% goods) to Rs.12.92/ord (100% loss).", "Unrelated to lateness (OT 2.71% vs late 2.74%); audit night picking accuracy &amp; stockouts."],
    ["<b>Short history &amp; seasonality</b>", "8 weeks (Sep–Nov) lacks winter/holiday swings; forecast assumes steady state.", "Track W17–W20 vs. 3,568/wk forecast; evaluate trimming 03:00–04:00 IST if staffing is hourly-variable."],
], [W*0.26, W*0.36, W*0.38]))

story.append(Spacer(1, 6))
story.append(Paragraph("Recommended 30-Day Execution Plan", S["h1"]))
story.append(make_table([
    ["Horizon", "Action", "Expected 8-Wk Impact"],
    ["<b>Week 17 (Now)</b>", "End Rs.0 free-delivery waiver (revert to Rs.25 fee) and disable NIGHT15 promo stacking.", "<b>+Rs.3.3L to +Rs.5.2L</b>"],
    ["<b>Weeks 17–20</b>", "Consolidate night stores: Bengaluru 3 (or 2), Mumbai 2, Gurugram &amp; Hyderabad 2 hubs (1 hub if ret. &lt;85%).", "<b>+Rs.4.1L to +Rs.6.6L net CM</b>"],
    ["<b>Ongoing Ops</b>", "Audit night refund root causes (1.5x day rate); track actuals vs. 3,568/wk forecast.", "Protect SLA &amp; 85%+ repeat"],
], [W*0.18, W*0.58, W*0.24]))

story.append(Spacer(1, 2))
story.append(add_img("fig4_experiment_novelty_and_forest.png", width_mm=150, max_height_mm=43))
story.append(Paragraph("<i>Figure A: Free-delivery treatment lift collapses −4.26 pp/week from +36.6% (W9) to −0.03% (W16, ns).</i>", S["small"]))

story.append(PageBreak())

# =========================================================================
# PAGE 2: M1 DATA QUALITY + M2 UNIT ECONOMICS
# =========================================================================
story.append(Paragraph("M1. Data Quality Audit &amp; Cleaning Pipeline", S["h1"]))
story.append(Paragraph(
    "Raw CSVs were loaded into SQLite (<b>data/zippto.db</b>) preserving exact raw strings, cleaned in ANSI SQL (<b>sql/clean_pipeline.sql</b>), "
    "and cross-checked independently in pandas with zero discrepancies. Normalizing <i>before</i> deduplicating was critical — naive exact-row "
    "deduplication misses <b>2,569 of 3,702</b> duplicate rows because duplicates mutated city spellings and/or source_system (app vs. legacy_pos UTC).",
    S["body"]
))
story.append(make_table([
    ["Issue", "Before (Raw)", "After (Clean)", "Fix &amp; Measured Impact"],
    ["<b>Duplicate order_ids</b>", "340,249 rows", "336,547 unique", "<b>3,702 removed</b> (3,685 non-test + 17 test). Naive exact dedup catches only 1,133; 0.0s diff on 1,547 mixed-source pairs."],
    ["<b>UTC timestamps</b>", "102,224 'Z' rows", "All IST (+05:30)", "100% of legacy_pos rows in UTC. Unfixed: <b>8,835 true night orders</b> (30.1%) misclassified as day!"],
    ["<b>City spellings</b>", "13 raw strings", "4 canonical", "Mapped BLR/Bangalore/bengaluru, Bombay/mumbai, Gurgaon/gurugram, Hyd/hyderabad. 0 store/rider mismatches."],
    ["<b>QA test orders</b>", "917 raw rows", "0 (900 unique)", "is_test=True, C_TEST_QA, GMV=Rs.1.00. Eliminated all 171 discount&gt;gmv rows."],
    ["<b>Refund rows (-R)</b>", "10,005 neg. rows", "Linked to parent", "Stamped <b>exactly +6h (21,600s) after parent</b>. Linked via order_id so night refunds stay in night."],
    ["<b>Cancelled orders</b>", "8,661 unique", "Excluded", "Per brief definition (delivered orders only → <b>316,981 final delivered</b>)."],
], [W*0.18, W*0.15, W*0.15, W*0.52]))
story.append(Spacer(1, 3))
story.append(add_img("fig1_data_quality_waterfall.png", width_mm=160, max_height_mm=50))

story.append(Spacer(1, 3))
story.append(Paragraph("M2. Unit Economics by Hour Band &amp; City (Since Launch, W9–W16)", S["h1"]))
story.append(Paragraph(
    "Per cost_sheet.json: <b>Net Revenue = 0.22 × (GMV − discount) + delivery fee</b>. "
    "Fixed night store cost = 16 night-enabled stores × 56 nights × Rs.2,300 = <b>Rs.20,60,800</b> (0 empty store-nights; min 10, max 66, avg 32.75 orders/store-night). "
    "Sensitivity columns show goods-margin refund loss (22% × refund_gmv) and worst-case 100% refund hit.",
    S["body"]
))
story.append(make_table([
    ["Hour Band (IST)", "Orders", "Avg GMV", "Net Rev", "Rider", "Var CM", "Store", "Net CM", "22% Ref", "OT%", "Ref%"],
    ["<b>00–03 (Night)</b>", "29,343", "Rs.475", "Rs.113.7", "−58.0", "<b>+48.7</b>", "−70.2", "<b>−21.52</b>", "−24.36", "80.3%", "2.72%"],
    ["06–11 (Morning)", "30,545", "Rs.574", "Rs.138.6", "−34.0", "+97.6", "0.0", "+97.61", "+95.24", "66.5%", "1.88%"],
    ["12–16 (Afternoon)", "39,435", "Rs.579", "Rs.139.9", "−34.0", "+98.9", "0.0", "+98.88", "+96.59", "67.1%", "1.80%"],
    ["17–21 (Evening)", "59,747", "Rs.573", "Rs.138.6", "−34.0", "+97.6", "0.0", "+97.58", "+95.34", "66.1%", "1.77%"],
    ["22–23 (Late Eve)", "14,656", "Rs.575", "Rs.139.0", "−42.0", "+90.0", "0.0", "+90.02", "+87.68", "67.3%", "1.85%"],
], [W*0.18, W*0.09, W*0.08, W*0.09, W*0.07, W*0.08, W*0.08, W*0.09, W*0.09, W*0.075, W*0.075], align_right_cols=[1,2,3,4,5,6,7,8,9,10]))
story.append(Spacer(1, 2))
story.append(add_img("fig2_unit_economics_waterfall.png", width_mm=158, max_height_mm=52))

story.append(PageBreak())

# =========================================================================
# PAGE 3: CITY BREAKDOWN + M3 12 BUSINESS QUESTIONS
# =========================================================================
story.append(Paragraph("City Profitability, Breakeven &amp; Store Consolidation", S["h1"]))
story.append(add_img("fig3_city_profitability_and_breakeven.png", width_mm=168, max_height_mm=59))
story.append(Spacer(1, 4))
story.append(make_table([
    ["City", "Night Orders", "Ord/Store-Night", "BE (Rs.25/Rs.0)", "Blended CM/Ord", "Ctrl (Rs.25)*", "Free (Rs.0)*", "Blended Total CM"],
    ["<b>Bengaluru</b>", "10,070", "45.0", "37.2 / 59.9", "−Rs.1.77", "<b>+Rs.10.67</b>", "−Rs.12.79", "−Rs.17,816"],
    ["<b>Mumbai</b>", "8,973", "40.1", "37.1 / 63.1", "−Rs.9.41", "<b>+Rs.4.52</b>", "−Rs.20.95", "−Rs.84,422"],
    ["<b>Gurugram</b>", "5,239", "23.4", "37.7 / 63.0", "−Rs.50.65", "−Rs.37.26", "−Rs.61.85", "−Rs.2,65,380"],
    ["<b>Hyderabad</b>", "5,061", "22.6", "36.4 / 61.7", "<b>−Rs.52.14</b>", "−Rs.38.52", "−Rs.64.49", "−Rs.2,63,896"],
], [W*0.14, W*0.11, W*0.13, W*0.13, W*0.12, W*0.12, W*0.11, W*0.14], align_right_cols=[1,2,3,4,5,6,7]))
story.append(Paragraph("<i>*Shared actual city fixed store cost/order applied across arms for direct fee comparison. Store SBEN01 is already net positive (+Rs.637 / 8 wks) even blended.</i>", S["small"]))

story.append(Spacer(1, 8))
story.append(Paragraph("M3. The 12 Business Questions — Verified Answer Table", S["h1"]))
q_rows = [
    ["#", "Business Question", "Verified Answer", "Query / Notes (full SQL in sql/12_questions.sql)"],
    ["Q1", "Delivered orders after cleaning (16w)", "<b>316,981</b>", "SELECT COUNT(*) FROM fct_delivered_orders;"],
    ["Q2", "Net GMV by city since launch, ranked", "<b>1.BLR Rs.3.21Cr  2.MUM Rs.2.92Cr<br/>3.GGN Rs.1.70Cr  4.HYD Rs.1.68Cr</b>", "BLR 32,123,771.74 · MUM 29,164,027.49 · GGN 17,017,372.66 · HYD 16,815,852.52"],
    ["Q3", "Share of orders that are night (%)", "<b>16.89%</b> (16.8904%)", "29,343 night / 173,726 total delivered orders since 28 Sep 2026 IST."],
    ["Q4", "AOV (GMV) night vs. day since launch", "<b>Night: Rs.475.08 | Day: Rs.575.30</b>", "AVG(gmv) grouped by time_band; night basket −17.4% smaller."],
    ["Q5", "On-time % night vs. day since launch", "<b>Night: 80.31% | Day: 66.58%</b>", "SLA differs: 15m night (avg 12.51m) vs 10m day (avg 9.12m)."],
    ["Q6", "CM / order (night vs. day) since launch", "<b>Night: −Rs.21.52 | Day: +Rs.97.17</b>", "Exact cost_sheet.json; 22% refund adj: −Rs.24.36 / +Rs.94.88."],
    ["Q7", "City w/ most negative night CM/order", "<b>Hyderabad (−Rs.52.14 / ord)</b>", "22% refund adj: −Rs.54.67. Next: Gurugram (−Rs.50.65)."],
    ["Q8", "Night repeat rate (2+ night orders)", "<b>85.72%</b> (85.7159%)", "7,687 / 8,968 night buyers (avg 3.27). Control: 83.26%; Free: 88.11%."],
    ["Q9", "Refund rate (% GMV) night vs. day", "<b>Night: 2.72% | Day: 1.81%</b>", "By orders: 4.62% vs 2.99%. Unrelated to lateness (OT 2.71% vs late 2.74%)."],
    ["Q10", "Duplicate order rows removed", "<b>3,702</b> (3,685 non-test + 17 test)", "Dedup after city &amp; UTC→IST fix; naive exact dedup catches only 1,133."],
    ["Q11", "Raw rows stamped in UTC", "<b>102,224 raw rows</b>", "WHERE created_at LIKE '%Z' (100% of legacy_pos; 101,970 non-test)."],
    ["Q12", "Exp: night orders/user &amp; % lift", "<b>Free 0.7467 | Ctrl 0.6501 | +14.86%</b>", "95% CI [+10.3%, +19.4%], p=1.7e-10. Decays to −0.03% in W16 (ns)!"],
]
story.append(make_table(q_rows, [W*0.055, W*0.295, W*0.27, W*0.38]))

story.append(PageBreak())

# =========================================================================
# PAGE 4: M4 EXPERIMENT + BONUS + M7 AI JUDGMENT
# =========================================================================
story.append(Paragraph("M4. Experiment Deep Dive (n = 42,000) &amp; Bonus Analyses", S["h1"]))
story.append(Paragraph(
    "<b>Randomization Checks:</b> SRM passes (21,098 vs. 20,902, chi²=0.915, p=0.339); city balance passes (p=0.493); pre-launch orders (p=0.826), "
    "GMV (p=0.534), and var CM (p=0.484) all pass. Account tenure showed a small 2.95-day diff (p=0.0088), but regression adjusting for tenure, "
    "pre-orders, and city gives <b>+14.90%</b> vs. unadjusted <b>+14.86%</b> — zero bias. Night fee compliance is 100.00% (Rs.0 vs. Rs.25).",
    S["body"]
))
story.append(make_table([
    ["ITT Metric (per Assigned User)", "Free Del.", "Control", "Diff", "Lift % (95% CI)", "p-value"],
    ["Night conversion (&gt;=1 order)", "21.53%", "21.18%", "+0.35 pp", "+1.67% [−2.0, +5.4]", "0.377 (ns)"],
    ["<b>Night orders / assigned user</b>", "<b>0.7467</b>", "<b>0.6501</b>", "<b>+0.0966</b>", "<b>+14.86% [+10.3, +19.4]</b>", "<b>1.7e-10</b>"],
    ["Night Net GMV / assigned user", "Rs.345.48", "Rs.300.08", "+Rs.45.40", "+15.13% [+10.4, +19.9]", "3.5e-10"],
    ["<b>Night Variable CM / assigned user</b>", "<b>Rs.27.82</b>", "<b>Rs.40.30</b>", "<b>−Rs.12.48</b>", "<b>−30.96% [−35.1, −26.8]</b>", "<b>5.5e-48</b>"],
    ["Day orders / user (spillover check)", "3.454", "3.421", "+0.033", "+0.95% [−0.8, +2.7]", "0.275 (ns)"],
    ["Total Var CM (Night+Day) / user", "Rs.364.37", "Rs.371.84", "−Rs.7.47", "−2.01% [−3.7, −0.3]", "0.020"],
], [W*0.30, W*0.11, W*0.11, W*0.11, W*0.24, W*0.13], align_right_cols=[1,2,3,4,5]))

story.append(Spacer(1, 3))
story.append(add_img("fig5_consolidation_and_forecast.png", width_mm=160, max_height_mm=50))
story.append(Spacer(1, 2))
story.append(add_img("fig6_hourly_and_spillover.png", width_mm=160, max_height_mm=50))

story.append(Spacer(1, 6))
story.append(Paragraph("M7. AI Judgment: Where AI Helped, Verification &amp; Caught Mistakes", S["h1"]))
story.append(Paragraph(
    "<b>Where AI helped:</b> Rapidly generated the SQLite cleaning pipeline, statistical inference harness (SRM, Welch t-tests, DiD, weekly novelty regression, forecast backtest), "
    "6 matplotlib figures, and standalone interactive HTML dashboard (with live filters, store drill-down, breakeven simulator, and Ask-the-Data chat).<br/>"
    "<b>How I verified it:</b> Cross-checked every SQL answer independently in pandas (0 diffs); reconciled fixed store cost sum (Rs.20,60,800.00); "
    "verified exact_after_norm == dup_by_oid == 3,702 (0.0s diff on mixed-source pairs); checked 100% refund linkage; ran tenure-adjusted regression (+14.90% vs +14.86%); "
    "and visually inspected every PNG chart.<br/>"
    "<b>Concrete places AI was wrong (caught &amp; fixed):</b> "
    "(1) <i>Zero-variance bug:</i> initial Welch t-test crashed with ZeroDivisionError on delivery_fee (deterministic Rs.0 vs Rs.25); added an exact se==0 guard. "
    "(2) <i>Chart collisions:</i> initial fig2/fig4/fig6 overlapped legends &amp; labels with bars/CI whiskers; caught only via visual PNG inspection and fixed cleanly. "
    "(3) <i>Naive dedup trap avoided:</i> standard boilerplate df.drop_duplicates() before normalizing city/UTC catches only 1,133 of 3,702 duplicates — leaving 2,569 phantom orders.",
    S["body"]
))

doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("Wrote PDF report:", OUT, f"({OUT.stat().st_size:,} bytes), pages={doc.page}")
