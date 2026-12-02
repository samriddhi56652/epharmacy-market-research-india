"""Step 7: build the slide deck from the mart CSVs (every number on a slide is read from data/marts).

Writes deck/epharmacy_market_study.pptx and deck/TRACE.md (slide -> number -> table -> filter).
The PDF is exported by PowerPoint itself: see deck/export_pdf.ps1.

Usage: py deck/build_deck.py      (needs python-pptx and pandas)
"""
import math
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
MARTS = ROOT / "data" / "marts"
OUT = ROOT / "deck" / "epharmacy_market_study.pptx"
mart = {p.stem: pd.read_csv(p) for p in MARTS.glob("*.csv")}

# ---------- palette: pharmacy green, saffron for Truemeds, red for the challenger ----------
DARK, PRIMARY, TINT = "0B3D3A", "0F766E", "E7F2F0"
ACCENT, THREAT = "E09A2B", "B91C1C"
TEXT, MUTED, GRID, GREY, GREY2 = "1F2937", "6B7280", "E5E7EB", "9CA3AF", "CBD5E1"
WHITE = "FFFFFF"
HEAD, BODY = "Cambria", "Calibri"
W, H, M = 13.333, 7.5, 0.6

TRACE: list[dict] = []


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


def num(slide_no: int, label: str, value, table: str, where: str):
    """Record a number shown on a slide, so the deck can be traced back to the marts."""
    TRACE.append({"slide": slide_no, "number": label, "value": value, "table": table, "where": where})
    return value


# ---------- the numbers (all read from the marts) ----------
g, tg, sos = mart["mart_growth"], mart["mart_trailing_growth"], mart["mart_share_of_search"]
h2h, ss, ws = mart["mart_head_to_head"], mart["mart_state_share"], mart["mart_white_space"]
sea, ll, ap = mart["mart_seasonality"], mart["mart_lead_lag"], mart["mart_share_all_players"]
items, intent = mart["mart_related_intent_items"], mart["mart_related_intent"]
therapy, basket, pm = mart["mart_savings_by_therapy"], mart["mart_rupee_basket"], mart["mart_price_match"]


def growth(label, year, col="avg_interest", qid="F2"):
    return g[(g.query_id == qid) & (g.label == label) & (g.year == year)][col].iloc[0]


def share(qid, period, label):
    return sos[(sos.query_id == qid) & (sos.period == period) & (sos.label == label)].share_pct.iloc[0]


def season(label, month):
    return sea[(sea.label == label) & (sea.month == month)].index_2023_2025.iloc[0]


ja22, ja25 = growth("jan aushadhi", 2022), growth("jan aushadhi", 2025)
ja_pct = round(100 * (ja25 / ja22 - 1))
ja_52 = tg[tg.label == "jan aushadhi"].change_pct.iloc[0]
op_yoy = growth("online pharmacy", 2025, "yoy_pct")
om_yoy = growth("online medicine", 2025, "yoy_pct")
gm22, gm25 = growth("generic medicine", 2022), growth("generic medicine", 2025)
tm22, tm25 = share("F1", "2022", "Truemeds"), share("F1", "2025", "Truemeds")
z = h2h[h2h.challenger == "Zeelab"].set_index("period")
z_ahead, z_weeks = int(z.loc["Last 52 weeks", "weeks_challenger_ahead"]), int(z.loc["Last 52 weeks", "weeks"])
z_prior = int(z.loc[["2022", "2023", "2024"], "weeks_challenger_ahead"].sum())
z_med, tm_med = z.loc["Last 52 weeks", "median_challenger"], z.loc["Last 52 weeks", "median_truemeds"]
all7 = ap[ap.period == "Last 52 weeks"].sort_values("share_pct", ascending=False)
top_gap = ws.sort_values("gap_rank").head(8)
south = ["Tamil Nadu", "Kerala", "Karnataka", "Telangana", "Andhra Pradesh", "Puducherry"]
bottom6 = ss.sort_values("truemeds_pct").head(6)
assert set(bottom6.state) == set(south), "bottom-6 states are no longer the southern six"
tm_strong = ss.sort_values("truemeds_pct", ascending=False).head(2)
disc_nov, disc_dec = season("medicine discount", 11), season("medicine discount", 12)
dengue_sep = season("dengue", 9)
cough_min = min(season("cough", m) for m in (12, 1, 2))
best = ll[ll.is_best_lag]
strong = best[best.correlation >= 0.2]
assert set(strong.lag_weeks) == {0}, "a strong pair now has a non-zero lag"
r_cough = ll[(ll.illness == "cough") & (ll.demand_term == "medicine delivery") & (ll.lag_weeks == 0)].correlation.iloc[0]
md_rising = items[(items.source_term == "medicine delivery") & (items.list_type == "rising")]
speed_n, speed_of = int(md_rising.intent.eq("speed").sum()), len(md_rising)
gm_items = items[items.source_term == "generic medicine"]
trust_n, trust_of = int(gm_items.intent.eq("trust & understanding").sum()), len(gm_items)
tm_items = items[items.source_term == "Truemeds"]
comp_n, comp_of = int(tm_items.intent.eq("competitor").sum()), len(tm_items)
allrow = therapy[therapy.therapy_area == "All therapy areas"].iloc[0]
save_pct, n_meds, n_prices = allrow.median_savings_pct, int(allrow.products_compared), int(allrow.brand_prices_compared)
tot = basket[basket.item_order == 99].iloc[0]
b_items = basket[basket.item_order < 99].sort_values("item_order")
hm = pm[pm.is_headline]
cheaper_brand_pct = round(100 * (hm.savings_vs_cheapest_pct < 0).mean(), 1)
spread = round((hm.branded_median_per_unit / hm.branded_min_per_unit).median(), 1)


def sample_size(p1: float, rel_lift: float, alpha_z: float = 1.959964, power_z: float = 0.841621) -> int:
    """Visitors per arm for a two-sided two-proportion test (alpha 0.05, power 0.8)."""
    p2 = p1 * (1 + rel_lift)
    pbar = (p1 + p2) / 2
    n = (alpha_z * math.sqrt(2 * pbar * (1 - pbar)) + power_z * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return math.ceil(n)


BASE_CVR, LIFT = 0.03, 0.15          # ASSUMPTIONS, labelled on the slide: replace with real baselines
N_ARM = sample_size(BASE_CVR, LIFT)

# ---------- drawing helpers ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]


def box(slide, x, y, w, h, fill=None, shape=MSO_SHAPE.RECTANGLE, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def text(slide, x, y, w, h, runs, size=16, color=TEXT, font=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, name=None, shape=None, space_after=0):
    """runs: a string, or a list of paragraphs; each paragraph is a string or a list of (text, opts)."""
    target = shape or slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        target.name = name
    tf = target.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = [runs] if isinstance(runs, str) else runs
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = rgb(o.get("color", color))
    return target


def frame(slide_no, badge, title, source, notes):
    """Light content slide: question badge, insight headline, source line, slide number."""
    s = prs.slides.add_slide(BLANK)
    b = box(s, M, 0.55, 0.62, 0.62, PRIMARY, MSO_SHAPE.OVAL, name="Question badge")
    text(s, 0, 0, 0, 0, [[(badge, {"bold": True, "size": 15 if len(badge) <= 2 else 12, "color": WHITE})]],
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=b)
    text(s, M + 0.85, 0.45, W - 2 * M - 0.85, 0.85, title, size=30, font=HEAD, bold=True, color=DARK,
         anchor=MSO_ANCHOR.MIDDLE, name="Title")
    text(s, M, H - 0.5, W - 2 * M - 0.6, 0.3, source, size=10, color=MUTED, name="Source")
    text(s, W - M - 0.5, H - 0.5, 0.5, 0.3, str(slide_no), size=10, color=MUTED, align=PP_ALIGN.RIGHT,
         name="Slide number")
    s.notes_slide.notes_text_frame.text = notes
    return s


def style_chart(chart, legend=True, size=12):
    chart.font.name, chart.font.size = BODY, Pt(size)
    chart.font.color.rgb = rgb(MUTED)
    chart.has_title = False
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(size)
        chart.legend.font.color.rgb = rgb(TEXT)
    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb(GRID)
    va.major_gridlines.format.line.width = Pt(0.75)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(size)
    va.tick_labels.font.color.rgb = rgb(MUTED)
    ca.format.line.color.rgb = rgb(GREY2)
    ca.tick_labels.font.size = Pt(size)
    ca.tick_labels.font.color.rgb = rgb(TEXT)
    ca.has_major_gridlines = False
    return chart


def line_series(ser, color, width=2.25, labels=False, fmt='0', marker=True):
    ser.smooth = False
    ser.format.line.color.rgb = rgb(color)
    ser.format.line.width = Pt(width)
    ser.marker.style = XL_MARKER_STYLE.CIRCLE if marker else XL_MARKER_STYLE.NONE
    if marker:
        ser.marker.size = 7 if width > 2.5 else 5
        ser.marker.format.fill.solid()
        ser.marker.format.fill.fore_color.rgb = rgb(color)
        ser.marker.format.line.color.rgb = rgb(color)
    if labels:
        dl = ser.data_labels
        dl.show_value = True
        dl.number_format, dl.number_format_is_linked = fmt, False
        dl.position = XL_LABEL_POSITION.ABOVE
        dl.font.size, dl.font.bold = Pt(12), True
        dl.font.color.rgb = rgb(color)


def card(slide, x, y, w, h, big, label, big_color=PRIMARY, big_size=40, fill=TINT, name=None):
    c = box(slide, x, y, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE, name=name)
    c.adjustments[0] = 0.08
    text(slide, x + 0.3, y + 0.25, w - 0.6, 0.85, [[(big, {"bold": True, "size": big_size, "color": big_color,
                                                        "font": HEAD})]], anchor=MSO_ANCHOR.TOP)
    text(slide, x + 0.3, y + 1.05, w - 0.6, h - 1.2, label, size=14, color=TEXT)
    return c


def numbered(slide, x, y, n, head, body, w=5.2, color=PRIMARY):
    b = box(slide, x, y, 0.5, 0.5, color, MSO_SHAPE.OVAL, name=f"Point {n}")
    text(slide, 0, 0, 0, 0, [[(str(n), {"bold": True, "size": 14, "color": WHITE})]], align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE, shape=b)
    text(slide, x + 0.7, y - 0.02, w, 1.0, [[(head, {"bold": True, "size": 16, "color": DARK})],
                                            [(body, {"size": 14, "color": TEXT})]], space_after=2)


TRENDS_SRC = "Source: Google Trends, India, weekly, 24 Oct 2021 – 25 Oct 2026 (relative interest, 0–100)"

# ======================================================================================
# 1  Title (dark)
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, W, H, DARK, name="Background")
box(s, W - 4.6, -1.4, 6.2, 6.2, "0F4C47", MSO_SHAPE.OVAL, name="Decor circle large")
box(s, W - 2.3, 4.3, 3.4, 3.4, "125A54", MSO_SHAPE.OVAL, name="Decor circle small")
text(s, M + 0.2, 1.55, 8.8, 0.4, [[("E-PHARMACY MARKET & COMPETITOR STUDY · INDIA", {"bold": True, "size": 14,
                                                                                  "color": ACCENT})]])
text(s, M + 0.2, 2.1, 8.6, 2.3, "Where demand for cheaper medicine is growing, and where Truemeds can win",
     size=40, font=HEAD, bold=True, color=WHITE, anchor=MSO_ANCHOR.TOP, name="Title")
text(s, M + 0.2, 4.55, 8.6, 0.9, ["Google Trends + Jan Aushadhi and branded medicine prices",
                                  "Analysed in Python and BigQuery SQL · December 2026"], size=16, color="CFE7E3")
text(s, M + 0.2, 6.35, 9.0, 0.6, ["Samriddhi Jaiswal",
                                  [("Independent study on public data. Not affiliated with or endorsed by Truemeds "
                                    "or any company named.", {"size": 11, "color": "9CC9C2"})]],
     size=14, color=WHITE, bold=False)
s.notes_slide.notes_text_frame.text = (
    "The question: where and when is demand for online and generic medicines growing in India, how visible "
    "is Truemeds versus competitors, and what should marketing do about it. Everything in this deck comes from "
    "public data and is reproducible from the GitHub repo.")

# ======================================================================================
# 2  Executive summary
s = frame(2, "★", "Cheaper medicine is in demand; Truemeds is gaining, but a challenger is ahead",
          "Sources: Google Trends (India, Oct 2021 – Oct 2026); Jan Aushadhi MRP list (Dec 2026); "
          "Kaggle A-Z Medicine Dataset of India (brand prices, Nov 2022)",
          "Four numbers carry the story. Demand for cheap, generic medicine is rising fast. Truemeds has quadrupled "
          "its share of search but Zeelab overtook it this year. And the savings message is provable in rupees. "
          "The three actions below follow directly from these.")
cw, gap, y0 = (W - 2 * M - 3 * 0.3) / 4, 0.3, 1.65
stats = [
    (f"+{num(2, 'jan aushadhi interest change 2022→2025 (%)', ja_pct, 'mart_growth', 'F2 jan aushadhi avg_interest 2025 vs 2022')}%",
     "interest in Jan Aushadhi generic medicines, 2022 → 2025", PRIMARY),
    (f"{num(2, 'Truemeds share growth 2022→2025 (×)', math.floor(tm25 / tm22), 'mart_share_of_search', 'F1 Truemeds share_pct 2025 / 2022, rounded down'):.0f}×",
     f"Truemeds' share of search among the 5 big e-pharmacies: "
     f"{num(2, 'Truemeds share of search 2022', tm22, 'mart_share_of_search', 'F1 2022 Truemeds share_pct'):.1f}% → "
     f"{num(2, 'Truemeds share of search 2025', tm25, 'mart_share_of_search', 'F1 2025 Truemeds share_pct'):.1f}%", ACCENT),
    (f"{num(2, 'weeks Zeelab ahead of Truemeds (last 52)', z_ahead, 'mart_head_to_head', 'Zeelab, Last 52 weeks, weeks_challenger_ahead')} of {z_weeks}",
     "recent weeks challenger Zeelab was searched more than Truemeds", THREAT),
    (f"₹{num(2, 'basket saving per month (₹)', int(tot.saving_month_rs), 'mart_rupee_basket', 'Total basket saving_month_rs'):,}",
     "a month saved on a diabetes + BP + cholesterol basket", PRIMARY),
]
for i, (big, label, colr) in enumerate(stats):
    card(s, M + i * (cw + gap), y0, cw, 2.05, big, label, big_color=colr, big_size=30 if "→" in big else 40,
         name=f"Stat card {i + 1}")
text(s, M, 4.0, 6, 0.4, [[("What marketing should test next", {"bold": True, "size": 18, "color": DARK,
                                                               "font": HEAD})]])
recs = [("Push in the South", "Telangana, Karnataka and Kerala: high demand, 1–2% Truemeds share."),
        ("Book campaigns before the season", "Illness searches give no early warning: launch from the calendar."),
        ("Lead with 'same salt, lower price'", "Explain generics, then prove the saving in ₹.")]
cx = (W - 2 * M) / 3
for i, (hd, bd) in enumerate(recs):
    numbered(s, M + i * cx, 4.6, i + 1, hd, bd, w=cx - 1.0)

# ======================================================================================
# 3  Q1 demand
s = frame(3, "Q1", f"Searches for Jan Aushadhi generics nearly doubled since 2022",
          TRENDS_SRC + " · table: mart_growth (yearly average of complete weeks)",
          "All five lines are from one Trends search, so they are on the same scale. Jan Aushadhi, the government "
          "generic-medicine scheme, is the clear riser. Online pharmacy searches returned to growth in 2025. "
          "'Generic medicine' itself is flat: people search for the scheme and the price, not the concept.")
terms = ["jan aushadhi", "online medicine", "medicine delivery", "online pharmacy", "generic medicine"]
years = [2022, 2023, 2024, 2025]
cd = CategoryChartData()
cd.categories = [str(y) for y in years]
for t in terms:
    cd.add_series(t, [round(growth(t, y), 1) for y in years])
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(M), Inches(1.5), Inches(7.9), Inches(5.3), cd)
gf.name = "Demand trend chart"
ch = style_chart(gf.chart)
ch.value_axis.maximum_scale, ch.value_axis.minimum_scale = 45, 0
ch.value_axis.tick_labels.number_format, ch.value_axis.tick_labels.number_format_is_linked = "0", False
for ser, colr in zip(ch.plots[0].series, [PRIMARY, "5EA89F", GREY, GREY2, "D6A86A"]):
    line_series(ser, colr, width=3.5 if ser.name == "jan aushadhi" else 2, labels=ser.name == "jan aushadhi",
                fmt="0.0")
num(3, "jan aushadhi avg 2022", round(ja22, 1), "mart_growth", "F2 jan aushadhi 2022 avg_interest")
num(3, "jan aushadhi avg 2025", round(ja25, 1), "mart_growth", "F2 jan aushadhi 2025 avg_interest")
rx = M + 8.3
card(s, rx, 1.6, W - M - rx, 1.75, f"+{ja_pct}%", "Jan Aushadhi interest, 2022 → 2025", name="Callout growth")
text(s, rx, 3.65, W - M - rx, 3.2, [
    [("Last 12 months: ", {"bold": True}),
     (f"+{num(3, 'jan aushadhi last 52 vs prior 52 (%)', ja_52, 'mart_trailing_growth', 'jan aushadhi change_pct'):.0f}% vs the year before", {})],
    [("Online pharmacy is back to growth: ", {"bold": True}),
     (f"+{num(3, 'online pharmacy YoY 2025 (%)', op_yoy, 'mart_growth', 'F2 online pharmacy 2025 yoy_pct'):.1f}% in 2025, "
      f"online medicine +{num(3, 'online medicine YoY 2025 (%)', om_yoy, 'mart_growth', 'F2 online medicine 2025 yoy_pct'):.1f}%", {})],
    [("'Generic medicine' is flat ", {"bold": True}),
     (f"({num(3, 'generic medicine avg 2022', round(gm22, 1), 'mart_growth', 'F2 generic medicine 2022')} → "
      f"{num(3, 'generic medicine avg 2025', round(gm25, 1), 'mart_growth', 'F2 generic medicine 2025')}): "
      "people search the scheme and the price, not the concept", {})],
], size=14, space_after=10)

# ======================================================================================
# 4  Q4 share of search
s = frame(4, "Q4", "Truemeds quadrupled its share of search, but Zeelab overtook it",
          TRENDS_SRC + " · tables: mart_share_of_search (F1, 5 brands), mart_head_to_head (F7)",
          "Share of search is each brand's slice of the searches for all five big e-pharmacies, an awareness signal, "
          "not market share. Truemeds went from under 2% to about 7% while PharmEasy and Netmeds halved. "
          "But a second search shows Zeelab, a generic-medicine challenger, ahead of Truemeds in most recent weeks.")
brands = [("Tata 1mg", GREY), ("Apollo 24|7", GREY2), ("PharmEasy", "8FB8B2"), ("Netmeds", "C9D8D5"),
          ("Truemeds", ACCENT)]
periods = ["2022", "2023", "2024", "2025"]
cd = CategoryChartData()
cd.categories = periods
for b, _ in brands:
    cd.add_series(b, [share("F1", p, b) for p in periods])
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(M), Inches(1.5), Inches(7.9), Inches(5.3), cd)
gf.name = "Share of search chart"
ch = style_chart(gf.chart)
ch.value_axis.maximum_scale, ch.value_axis.minimum_scale = 50, 0
ch.value_axis.tick_labels.number_format, ch.value_axis.tick_labels.number_format_is_linked = '0"%"', False
for ser, (b, colr) in zip(ch.plots[0].series, brands):
    line_series(ser, colr, width=3.5 if b == "Truemeds" else 2, labels=b in ("Truemeds", "PharmEasy"),
                fmt='0.0"%"')
    if b == "Truemeds":   # below the line, except the first point, which would sit on the axis labels
        ser.data_labels.position = XL_LABEL_POSITION.BELOW
        pt = ser.points[0].data_label
        pt.position = XL_LABEL_POSITION.ABOVE
        run = pt.text_frame.paragraphs[0].add_run()
        run.text = f"{share('F1', periods[0], 'Truemeds'):.1f}%"
        run.font.size, run.font.bold = Pt(12), True
        run.font.color.rgb = rgb(ACCENT)
for p in periods:
    for b in ("Truemeds", "PharmEasy", "Netmeds"):
        num(4, f"{b} share of search {p} (%)", share("F1", p, b), "mart_share_of_search", f"F1 {p} {b}")
rx = M + 8.3
c = card(s, rx, 1.6, W - M - rx, 1.95, f"{z_ahead} of {z_weeks}",
         f"recent weeks Zeelab was searched more than Truemeds ({z_prior} weeks in 2022–2024)", big_color=THREAT,
         name="Callout Zeelab")
num(4, "weeks Zeelab ahead 2022–2024", z_prior, "mart_head_to_head", "Zeelab 2022+2023+2024 weeks_challenger_ahead")
top5 = all7
text(s, rx, 3.85, W - M - rx, 0.35, [[("All 7 players on one scale, last 52 weeks", {"bold": True, "size": 14,
                                                                                     "color": DARK})]])
rows = []
for _, r in top5.iterrows():
    colr = ACCENT if r.label == "Truemeds" else THREAT if r.label == "Zeelab" else TEXT
    rows.append([(f"{r.label}", {"color": colr, "bold": r.label in ("Truemeds", "Zeelab")}),
                 (f"  {r.share_pct:.1f}%", {"color": colr})])
    num(4, f"{r.label} share, 7 players, last 52 weeks (%)", r.share_pct, "mart_share_all_players",
        f"Last 52 weeks {r.label}")
text(s, rx, 4.25, W - M - rx, 2.6, rows, size=14, space_after=3)

# ======================================================================================
# 5  Q2 white space
s = frame(5, "Q2", "South India is the white space: strong demand, 1–2% Truemeds share",
          TRENDS_SRC + " · tables: mart_white_space (interest-by-state indices), mart_state_share (F1 shares)",
          "Both bars are Trends 'interest by state' indices, so they compare states fairly regardless of population. "
          "The gap is demand interest minus Truemeds interest. The top gaps are all in the South, where Truemeds "
          "has only 1 to 2% of e-pharmacy searches and Apollo or Tata 1mg lead.")
tg8 = top_gap.iloc[::-1]
cd = CategoryChartData()
cd.categories = list(tg8.state)
cd.add_series("Online & generic medicine demand (index)", list(tg8.demand_index))
cd.add_series("Truemeds interest (index)", list(tg8.truemeds_index))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(M), Inches(1.5), Inches(7.9), Inches(5.3), cd)
gf.name = "White space chart"
ch = style_chart(gf.chart)
ch.value_axis.maximum_scale, ch.value_axis.minimum_scale = 100, 0
plot = ch.plots[0]
plot.gap_width, plot.overlap = 55, -5
for ser, colr in zip(plot.series, [PRIMARY, ACCENT]):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = rgb(colr)
    dl = ser.data_labels
    dl.show_value, dl.position = True, XL_LABEL_POSITION.OUTSIDE_END
    dl.number_format, dl.number_format_is_linked = "0", False
    dl.font.size = Pt(11)
    dl.font.color.rgb = rgb(TEXT)
for _, r in top_gap.head(3).iterrows():
    num(5, f"gap rank {int(r.gap_rank)}: {r.state} (demand, Truemeds index)", (r.demand_index, r.truemeds_index),
        "mart_white_space", f"{r.state} demand_index, truemeds_index")
rx = M + 8.3
card(s, rx, 1.6, W - M - rx, 1.85, "1–2%", "Truemeds' share of search in all 6 southern states and UTs, its weakest",
     big_color=ACCENT, name="Callout south")
num(5, "Truemeds share in southern states (%)", f"{bottom6.truemeds_pct.min():g}–{bottom6.truemeds_pct.max():g}",
    "mart_state_share", "6 lowest truemeds_pct = TN, KL, KA, TG, AP, PY")
lead = top_gap.head(3).set_index("state").f1_leader
text(s, rx, 3.75, W - M - rx, 3.0, [
    [("Top gaps: ", {"bold": True}), ("Telangana, Karnataka, Kerala", {})],
    [("Who leads there: ", {"bold": True}),
     (f"{lead['Telangana']} in Telangana, {lead['Karnataka']} in Karnataka and Kerala", {})],
    [("Where Truemeds is strongest: ", {"bold": True}),
     (", ".join(f"{r.state} {r.truemeds_pct:g}%" for _, r in tm_strong.iterrows()), {})],
], size=14, space_after=10)
for _, r in tm_strong.iterrows():
    num(5, f"Truemeds share {r.state} (%)", r.truemeds_pct, "mart_state_share", f"{r.state} truemeds_pct")

# ======================================================================================
# 6  Q3 seasonality + lead time
s = frame(6, "Q3", "Book campaigns before the season: searches give no early warning",
          TRENDS_SRC + " · tables: mart_seasonality (monthly index, 2023–2025), mart_lead_lag",
          "100 is a normal month for that term. Dengue peaks in September; cough runs December to February; "
          "'medicine discount' peaks in November. I tested whether illness searches rise a few weeks before medicine "
          "searches, which would be an early-warning trigger. They don't: the strongest pairs move in the same week. "
          "So the calendar is the trigger, and campaigns must be live before the peak.")
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
cd = CategoryChartData()
cd.categories = months
sea_terms = [("dengue", "C2410C"), ("cough", "5B6BB5"), ("medicine discount", PRIMARY)]
for t, _ in sea_terms:
    cd.add_series(t, [season(t, m) for m in range(1, 13)])
cd.add_series("normal month = 100", [100] * 12)
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(M), Inches(1.5), Inches(7.9), Inches(4.1), cd)
gf.name = "Seasonality chart"
ch = style_chart(gf.chart)
ch.value_axis.maximum_scale, ch.value_axis.minimum_scale = 225, 0
sers = list(ch.plots[0].series)
for ser, (t, colr) in zip(sers, sea_terms):
    line_series(ser, colr, width=3 if t == "medicine discount" else 2.25)
line_series(sers[3], GREY, width=1.25, marker=False)
sers[3].format.line.dash_style = 4  # dash
num(6, "medicine discount index Nov", disc_nov, "mart_seasonality", "medicine discount month 11 index_2023_2025")
num(6, "medicine discount index Dec", disc_dec, "mart_seasonality", "medicine discount month 12 index_2023_2025")
num(6, "dengue index Sep", dengue_sep, "mart_seasonality", "dengue month 9 index_2023_2025")
num(6, "cough index Dec–Feb minimum", cough_min, "mart_seasonality", "cough months 12, 1, 2 index_2023_2025")
# campaign calendar strip
cal_y, cw_m = 5.85, 7.9 / 12
text(s, M, cal_y - 0.05, 3, 0.3, [[("Suggested campaign windows", {"bold": True, "size": 12, "color": DARK})]])
windows = {8: "C2410C", 9: "C2410C", 10: "C2410C", 11: PRIMARY, 12: PRIMARY, 1: PRIMARY, 2: PRIMARY}
for i, mname in enumerate(months):
    colr = windows.get(i + 1, "F3F4F6")
    b = box(s, M + i * cw_m + 0.02, cal_y + 0.3, cw_m - 0.04, 0.45, colr, name=f"Month {mname}")
    text(s, 0, 0, 0, 0, [[(mname, {"size": 12, "bold": True, "color": WHITE if i + 1 in windows else MUTED})]],
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=b)
rx = M + 8.3
card(s, rx, 1.6, W - M - rx, 2.05, f"{num(6, 'best lag for strong pairs (weeks)', 0, 'mart_lead_lag', 'is_best_lag rows with correlation >= 0.2: lag_weeks')} weeks",
     "lead time between illness searches and medicine searches: they rise together", name="Callout lag")
text(s, rx, 3.95, W - M - rx, 2.9, [
    [("Dengue (orange): ", {"bold": True}), (f"peaks in Sep at {dengue_sep:.0f}, double a normal month. "
                                             "Launch in early August.", {})],
    [("Cough + discounts (green): ", {"bold": True}),
     (f"'medicine discount' peaks in Nov ({disc_nov:.0f}); cough stays above {math.floor(cough_min)} Dec–Feb. "
      "Launch in November.", {})],
    [("Strongest link: ", {"bold": True}),
     (f"cough ↔ 'medicine delivery', r = {num(6, 'cough vs medicine delivery correlation, lag 0', r_cough, 'mart_lead_lag', 'cough / medicine delivery lag 0'):.2f}, same week", {})],
], size=14, space_after=8)

# ======================================================================================
# 7  Q5 + Q6 savings and message
s = frame(7, "Q5", f"A chronic patient saves ₹{int(tot.saving_month_rs)} a month: lead with 'same salt, lower price'",
          "Sources: Jan Aushadhi MRP list (Dec 2026); Kaggle A-Z Medicine Dataset (CC BY-SA 4.0, Nov 2022); "
          "Google Trends · tables: mart_rupee_basket, mart_savings_by_therapy, mart_related_intent_items",
          "Same salt, same strength, same form, price per tablet. The typical brand is the median brand price. "
          "Brand prices are from 2022, so if anything this understates the saving. Honest caveat: the cheapest brand "
          "of a medicine is cheaper than Jan Aushadhi in about 44% of cases, so the real story is the gap between "
          "the brand people are given and the cheapest same-salt option. Right side: what people actually search for.")
cd = CategoryChartData()
cd.categories = [f"{r.condition}\n({r.salt_key})" for _, r in b_items.iterrows()]
cd.add_series("Jan Aushadhi generic", list(b_items.generic_month_rs))
cd.add_series("Typical brand (median)", list(b_items.branded_month_rs))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(M), Inches(1.5), Inches(6.6), Inches(4.4), cd)
gf.name = "Basket chart"
ch = style_chart(gf.chart, size=12)
ch.value_axis.maximum_scale, ch.value_axis.minimum_scale = 220, 0
ch.value_axis.tick_labels.number_format, ch.value_axis.tick_labels.number_format_is_linked = '"₹"0', False
plot = ch.plots[0]
plot.gap_width, plot.overlap = 70, -10
for ser, colr in zip(plot.series, [PRIMARY, GREY2]):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = rgb(colr)
    dl = ser.data_labels
    dl.show_value, dl.position = True, XL_LABEL_POSITION.OUTSIDE_END
    dl.number_format, dl.number_format_is_linked = '"₹"0', False
    dl.font.size, dl.font.bold = Pt(12), True
    dl.font.color.rgb = rgb(TEXT)
for _, r in b_items.iterrows():
    num(7, f"{r.condition} per month: generic vs brand (₹)", (r.generic_month_rs, r.branded_month_rs),
        "mart_rupee_basket", f"{r.salt_key} generic_month_rs, branded_month_rs")
text(s, M, 6.05, 6.6, 0.8, [
    [(f"₹{int(tot.generic_month_rs)} vs ₹{int(tot.branded_month_rs)} a month", {"bold": True, "size": 16,
                                                                             "color": PRIMARY}),
     (f"  ·  median saving {save_pct:.0f}% across {n_meds} medicines", {"size": 14})],
    [(f"Caveat: the cheapest brand beats the generic in {cheaper_brand_pct:.0f}% of medicines", {"size": 12,
                                                                                          "color": MUTED})]],
     size=14, space_after=2)
num(7, "basket total per month: generic vs brand (₹)", (tot.generic_month_rs, tot.branded_month_rs),
    "mart_rupee_basket", "Total basket")
num(7, "median saving, single-salt medicines (%)", save_pct, "mart_savings_by_therapy", "All therapy areas median_savings_pct")
num(7, "medicines in headline comparison", n_meds, "mart_savings_by_therapy", "All therapy areas products_compared")
num(7, "cheapest brand cheaper than generic (% of medicines)", cheaper_brand_pct, "mart_price_match",
    "is_headline rows with savings_vs_cheapest_pct < 0")
rx = M + 7.1
text(s, rx, 1.55, W - M - rx, 0.4, [[("What people search for", {"bold": True, "size": 18, "color": DARK,
                                                                 "font": HEAD})]])
msgs = [(f"{speed_n} of {speed_of}", "rising 'medicine delivery' searches are about speed (10-minute apps)",
         "Don't fight quick commerce on speed: sell savings on planned refills"),
        (f"{trust_n} of {trust_of}", "'generic medicine' searches ask what it is, or generic vs branded",
         "Explain first: same salt, same strength, lower price"),
        (f"{comp_n} of {comp_of}", "Truemeds-related searches name a competitor",
         "People compare: show the ₹ difference up front")]
for i, (big, what, sowhat) in enumerate(msgs):
    y = 2.15 + i * 1.55
    c = box(s, rx, y, W - M - rx, 1.35, TINT, MSO_SHAPE.ROUNDED_RECTANGLE, name=f"Intent card {i + 1}")
    c.adjustments[0] = 0.1
    text(s, rx + 0.25, y + 0.18, 1.45, 1.0, [[(big, {"bold": True, "size": 24, "color": PRIMARY, "font": HEAD})]])
    text(s, rx + 1.8, y + 0.15, W - M - rx - 2.0, 1.1, [[(what, {"size": 14, "color": TEXT})],
                                                       [(sowhat, {"size": 13, "bold": True, "color": DARK})]],
         space_after=3)
num(7, "speed share of rising 'medicine delivery' searches", f"{speed_n} of {speed_of}", "mart_related_intent_items",
    "medicine delivery, rising, intent = speed")
num(7, "trust share of 'generic medicine' related searches", f"{trust_n} of {trust_of}", "mart_related_intent_items",
    "generic medicine, intent = trust & understanding")
num(7, "competitor share of Truemeds related searches", f"{comp_n} of {comp_of}", "mart_related_intent_items",
    "Truemeds, intent = competitor")

# ======================================================================================
# 8  Recommendations with KPI and test
s = frame(8, "Q7", "Four tests to run next quarter, each with a KPI",
          "KPIs use data Truemeds already has (orders, sessions) plus the share-of-search tracker in this repo · "
          "sample size and test details in the appendix",
          "Each recommendation is a hypothesis with a way to measure it. The share-of-search tracker is this pipeline: "
          "re-download the Trends files monthly and re-run six commands. Sample sizes depend on Truemeds' real "
          "baselines, which I don't have; the appendix shows the calculation with a stated assumption.")
rows = [("Recommendation", "Because", "KPI", "How to test"),
        ("Regional savings campaign in Telangana, Karnataka, Kerala",
         "Biggest demand-vs-visibility gaps; Truemeds share 1–2%",
         "Share of search and new customers in test states",
         "Geo test, 8 weeks: 3 test states vs 3 southern controls (TN, AP, Puducherry)"),
        ("Pre-season calendar: launch early Aug and early Nov",
         "Illness searches give no early warning (0-week lag)",
         "Orders in peak weeks vs same weeks last year",
         "Compare against 2025 peak weeks; hold out one region"),
        ("Lead with 'same salt, lower price' + ₹ proof",
         "Searches ask 'what is generic medicine'; ₹360/month basket saving",
         "Landing-page conversion",
         f"A/B test: about {N_ARM:,} visitors per version (see appendix)"),
        ("Monthly share-of-search tracker incl. Zeelab",
         f"Zeelab ahead in {z_ahead} of the last {z_weeks} weeks",
         "Truemeds share vs Zeelab, monthly",
         "Re-download Trends, re-run the pipeline: same tables, new month"),
        ]
tbl = s.shapes.add_table(len(rows), 4, Inches(M), Inches(1.55), Inches(W - 2 * M), Inches(5.2))
tbl.name = "Recommendations table"
t = tbl.table
for j, wdt in enumerate([3.4, 3.2, 2.6, 2.933]):
    t.columns[j].width = Inches(wdt)
for i, row in enumerate(rows):
    t.rows[i].height = Inches(0.55 if i == 0 else 1.15)
    for j, val in enumerate(row):
        cell = t.cell(i, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(DARK if i == 0 else (TINT if i % 2 else WHITE))
        cell.margin_left = cell.margin_right = Inches(0.12)
        cell.margin_top = cell.margin_bottom = Inches(0.08)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = ""
        r = p.add_run()
        r.text = val
        r.font.name = BODY
        r.font.size = Pt(14 if i == 0 else 13)
        r.font.bold = i == 0 or j == 0
        r.font.color.rgb = rgb(WHITE if i == 0 else (DARK if j == 0 else TEXT))
num(8, "A/B visitors per version (assumption-based)", N_ARM, "computed in build_deck.py",
    f"two-proportion test, baseline {BASE_CVR:.0%} (assumed), +{LIFT:.0%} relative lift, alpha 0.05, power 0.8")

# ======================================================================================
# 9  Appendix A: method, sources, caveats
s = frame(9, "A", "Appendix A · How this was done, and what it can't tell you",
          "Code, data and every number: github.com/samriddhi56652/epharmacy-market-research-india",
          "For a technical reader. The key caveats: Trends is relative interest, share of search is not market share, "
          "brand prices are from 2022, and Kaggle only stores two ingredients per medicine.")
steps = [("Collect", "25 Google Trends CSVs downloaded by hand; 2 public price lists"),
         ("Clean", "Python reshapes to long tables; every row reconciled file → pandas → BigQuery"),
         ("Analyse", "15 BigQuery SQL tables: CTEs, window functions, correlations"),
         ("Check", "32 automated checks + a 20-pair manual spot-check (20/20)")]
sw = (W - 2 * M - 3 * 0.3) / 4
for i, (hd, bd) in enumerate(steps):
    x = M + i * (sw + 0.3)
    c = box(s, x, 1.6, sw, 1.55, TINT, MSO_SHAPE.ROUNDED_RECTANGLE, name=f"Method step {i + 1}")
    c.adjustments[0] = 0.1
    text(s, x + 0.25, 1.78, sw - 0.5, 1.3, [[(f"{i + 1}  {hd}", {"bold": True, "size": 16, "color": PRIMARY})],
                                            [(bd, {"size": 13, "color": TEXT})]], space_after=4)
num(9, "Trends rows loaded", 7595, "load_trends.py reconciliation", "6,550 + 684 + 361")
caveats = [
    ("Relative, not volume. ", "Google Trends is 0–100 interest, scaled per search and sampled; not sales or market share."),
    ("Two searches, one scale. ", "F1 and F7 are joined through the identical Truemeds term; the factor varies 1.1% across years."),
    ("Old brand prices. ", "Brand prices are Nov 2022, generics Dec 2026, so savings are probably understated."),
    ("Two-ingredient limit. ", f"Kaggle keeps 2 ingredients per brand, so headline savings use {n_meds} single-ingredient medicines only."),
    ("Not medical advice. ", "The basket uses common doses to illustrate cost; switching medicines is for doctors and pharmacists."),
]
text(s, M, 3.5, W - 2 * M, 0.4, [[("Caveats", {"bold": True, "size": 18, "color": DARK, "font": HEAD})]])
text(s, M, 4.0, W - 2 * M, 2.0, [[(a, {"bold": True}), (b, {})] for a, b in caveats], size=14, space_after=6)
text(s, M, 6.05, W - 2 * M, 0.75, [
    [("Data: ", {"bold": True, "color": DARK}),
     ("Google Trends (India, 5 years, weekly; downloaded manually, no scraping) · Jan Aushadhi MRP list, "
      "2,453 products · A-Z Medicine Dataset of India by Shudhanshu Singh (Kaggle, CC BY-SA 4.0), 253,973 brands", {})]],
     size=13, color=MUTED)

# ======================================================================================
# 10  Appendix B: measurement plan
s = frame(10, "B", "Appendix B · Measurement plan",
          "Sample size: two-sided two-proportion test. Baseline and lift are assumptions, to be replaced with "
          "Truemeds' own conversion data before launch.",
          "The A/B sample size uses a standard formula. I don't have Truemeds' conversion rate, so I state an "
          "assumption clearly; the method is what matters, and the number updates the moment real data is plugged in.")
blocks = [
    ("A/B test: message", [
        "Control: current savings message",
        "Variant: 'Same salt, same strength, lower price' + ₹ basket example",
        "KPI: landing-page conversion to first order",
        f"Assumed baseline {BASE_CVR:.0%}, detect +{LIFT:.0%} relative ({BASE_CVR:.1%} → {BASE_CVR * (1 + LIFT):.2%})",
        "5% significance, 80% power",
        ]),
    ("Geo test: southern push", [
        "Test: Telangana, Karnataka, Kerala",
        "Control: Tamil Nadu, Andhra Pradesh, Puducherry (similar region, also low Truemeds share)",
        "KPI: change in Truemeds share of search and new customers, test vs control",
        "8 weeks + 4 weeks before as baseline",
        ]),
    ("Tracker: refresh monthly", [
        "Re-download the F1 and F7 Trends files",
        "Run load_trends → build_marts → check_marts",
        "Watch: Truemeds vs Zeelab share; southern state shares",
        "Same checks run every time, so a broken file can't slip through",
        ]),
]
bw = (W - 2 * M - 2 * 0.3) / 3
for i, (hd, lines) in enumerate(blocks):
    x = M + i * (bw + 0.3)
    c = box(s, x, 1.6, bw, 4.6, TINT, MSO_SHAPE.ROUNDED_RECTANGLE, name=f"Plan block {i + 1}")
    c.adjustments[0] = 0.05
    text(s, x + 0.3, 1.8, bw - 0.6, 0.5, [[(hd, {"bold": True, "size": 18, "color": PRIMARY, "font": HEAD})]])
    if i == 0:
        text(s, x + 0.3, 2.35, bw - 0.6, 0.9, [[(f"{N_ARM:,}", {"bold": True, "size": 36, "color": DARK, "font": HEAD})],
                                               [("visitors per version", {"size": 13, "color": MUTED})]])
        ty = 3.45
    else:
        ty = 2.45
    tb = text(s, x + 0.3, ty, bw - 0.6, 6.0 - ty, [[(ln, {})] for ln in lines], size=14, space_after=6)
    for p in tb.text_frame.paragraphs:
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(Inches(0.22)))
        pPr.set("indent", str(-Inches(0.22)))
        bu = pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "•"})
        pPr.append(bu)

prs.save(OUT)

# ---------- trace table ----------
lines = ["# Deck trace table", "",
         "Every number shown in `epharmacy_market_study.pptx`, where it comes from. Generated by `deck/build_deck.py` "
         "from `data/marts/*.csv`; re-run it after rebuilding the marts and this file updates with the deck.", "",
         "| Slide | Number | Value | Table | Row / column |", "|---|---|---|---|---|"]
for t_ in TRACE:
    v = t_["value"]
    v = ", ".join(f"{x:g}" if isinstance(x, (int, float)) else str(x) for x in v) if isinstance(v, tuple) else (
        f"{v:g}" if isinstance(v, (int, float)) else str(v))
    cells = [str(t_['slide']), t_['number'], v, f"`{t_['table']}`", t_['where']]
    lines.append("| " + " | ".join(c.replace("|", r"\|") for c in cells) + " |")
(ROOT / "deck" / "TRACE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote {OUT.name} ({len(prs.slides)} slides) and TRACE.md ({len(TRACE)} numbers)")
