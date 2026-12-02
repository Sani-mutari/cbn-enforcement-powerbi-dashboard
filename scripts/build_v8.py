"""Build the three CBN Enforcement report pages in the "FRC Executive Dashboard V8" style.

Layout per page (1920 x 1080):
  * left 3D green side panel with brand, data box and page buttons (active page in pink)
  * hero card: pink kicker, green title, subtitle, pills, filters
  * "At a glance" section head + one row of gradient KPI tiles (first one a gauge)
  * white rounded chart cards: this year (green) vs last year (grey), green/pink change bars

Needs the measures from build_measures.py and the SVGs from build_v8_assets.py.
Re-runnable; owns pages exec_overview, recovery_risk, bank_league.
Usage: py -I build_v8.py "<path to .Report folder>"
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_v8_assets as A  # noqa: E402

REPORT = Path(sys.argv[1])
PAGES_DIR = REPORT / "definition" / "pages"
VIS_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
M = "Dax_House"

# ---- V8 palette (FRC Green theme)
G950, G900, G800, G700, G600, G100, G50 = "#082a1c", "#0F3D2A", "#145236", "#1F6B4A", "#1F7A54", "#E3F1EA", "#F2F8F5"
PINK, PINK100, PINK50, GREY, AMBER, BLUE = "#D14D84", "#FCE4EC", "#FFF5F8", "#A3ACA8", "#C98A1B", "#3B6FB6"
INK, INK2, INK3, LINE, BG, WHITE = "#14201A", "#46534C", "#77837D", "#E1E8E4", "#EEF3F0", "#FFFFFF"

W, H = 1920, 1080
SIDE = 250
MX, MW = 270, 1630          # main area x and width (ends at 1900)
GAP = 14
ASSETS = {"v8_page.svg": A.page_svg(SIDE, W, H), "v8_hero.svg": A.hero_svg(MW, 118)}

PAGES = [  # (name, nav label)
    ("exec_overview", "◉   Executive Overview"),
    ("recovery_risk", "▥   Recovery & Risk"),
    ("bank_league", "⚖   Bank League Table"),
    ("663c602015a343e6e89c", "✎   Original draft"),
]


# ---------------------------------------------------------------- JSON helpers
def lit(v): return {"expr": {"Literal": {"Value": v}}}
def s(t): return lit("'" + t.replace("'", "''") + "'")
def num(n): return lit(f"{n}D")
def b(v): return lit("true" if v else "false")
def solid(h): return {"solid": {"color": s(h)}}
def mcolour(m): return {"solid": {"color": {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": M}}, "Property": m}}}}}
def field(t, p, kind): return {kind: {"Expression": {"SourceRef": {"Entity": t}}, "Property": p}}


def proj(t, p, kind="Measure", display=None, active=False):
    d = {"field": field(t, p, kind), "queryRef": f"{t}.{p}", "nativeQueryRef": p}
    if display: d["displayName"] = display
    if active: d["active"] = True
    return d


def meas(n, display=None): return proj(M, n, "Measure", display)
def col(t, n, display=None, active=False): return proj(t, n, "Column", display, active)
def mref(n): return f"{M}.{n}"


def sort_by(t, p, kind="Measure", direction="Descending"):
    return {"sort": [{"field": field(t, p, kind), "direction": direction}], "isDefaultSort": True}


def wildcard_fill(measure):
    return [{"properties": {"fill": mcolour(measure)},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]


def value_fill(t, c, colours):
    return [{"properties": {"fill": solid(hx)},
             "selector": {"data": [{"scopeId": {"Comparison": {
                 "ComparisonKind": 0, "Left": field(t, c, "Column"),
                 "Right": {"Literal": {"Value": "'" + v + "'"}}}}}]}} for v, hx in colours.items()]


def series_fill(colours):  # {measure name: hex}
    return [{"properties": {"fill": solid(hx)}, "selector": {"metadata": mref(m)}} for m, hx in colours.items()]


def bool_filter(name, t, c, v=True):
    return {"name": name, "field": field(t, c, "Column"), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "d", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": c}}],
                           "Values": [[{"Literal": {"Value": "true" if v else "false"}}]]}}}]}}


def topn_filter(name, t, c, n, measure):
    return {"name": name, "field": field(t, c, "Column"), "type": "TopN",
            "filter": {"Version": 2,
                       "From": [{"Name": "subquery", "Expression": {"Subquery": {"Query": {
                           "Version": 2,
                           "From": [{"Name": "d", "Entity": t, "Type": 0}, {"Name": "m", "Entity": M, "Type": 0}],
                           "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": c}, "Name": "field"}],
                           "OrderBy": [{"Direction": 2, "Expression": {"Measure": {
                               "Expression": {"SourceRef": {"Source": "m"}}, "Property": measure}}}],
                           "Top": n}}}, "Type": 2},
                                {"Name": "d", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": c}}],
                           "Table": {"SourceRef": {"Source": "subquery"}}}}}]}}


def pad(n): return [{"properties": {k: num(n) for k in ("top", "bottom", "left", "right")}}]


def bare():
    """Container with no background/border/shadow/title."""
    return {"background": [{"properties": {"show": b(False)}}],
            "border": [{"properties": {"show": b(False)}}],
            "dropShadow": [{"properties": {"show": b(False)}}],
            "title": [{"properties": {"show": b(False)}}],
            "visualHeader": [{"properties": {"show": b(False)}}],
            "padding": pad(0)}


def card_box(title, subtitle=None):
    """V8 white card: radius 16, hairline border, soft shadow, green title, grey subtitle."""
    o = {"background": [{"properties": {"show": b(True), "color": solid(WHITE), "transparency": num(0)}}],
         "border": [{"properties": {"show": b(True), "color": solid(LINE), "width": num(1), "radius": num(16)}}],
         "dropShadow": [{"properties": {"show": b(True), "color": solid("#0A2819"), "position": s("Outer"),
                                        "preset": s("Custom"), "shadowBlur": num(22), "shadowDistance": num(6),
                                        "shadowSpread": num(0), "angle": num(90), "transparency": num(91)}}],
         "visualHeader": [{"properties": {"show": b(False)}}],
         "title": [{"properties": {"show": b(True), "text": s(title), "fontColor": solid(G900), "fontSize": num(14),
                                   "bold": b(True), "fontFamily": s("Segoe UI Semibold")}}],
         "padding": pad(16)}
    if subtitle:
        t = ({"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": M}}, "Property": subtitle[1:]}}}
             if subtitle.startswith("=") else s(subtitle))
        o["subTitle"] = [{"properties": {"show": b(True), "text": t, "fontColor": solid(INK3), "fontSize": num(10)}}]
    return o


AXIS = {
    "categoryAxis": [{"properties": {"fontSize": num(9), "labelColor": solid(INK2), "showAxisTitle": b(False)}}],
    "valueAxis": [{"properties": {"fontSize": num(9), "labelColor": solid(INK3), "showAxisTitle": b(False),
                                  "gridlineColor": solid("#EDF2EF"), "gridlineStyle": s("dotted")}}],
    "legend": [{"properties": {"show": b(True), "position": s("TopLeft"), "fontSize": num(10),
                               "labelColor": solid(INK2)}}],
}


# ---------------------------------------------------------------- page builder
class Page:
    def __init__(self, name, display):
        self.name, self.display = name, display
        self.visuals, self.interactions, self.z = [], [], 1000

    def add(self, vid, vtype, x, y, w, h, query=None, objects=None, vco=None, sort=None,
            filters=None, sync_group=None, extra=None):
        self.z += 1000
        v = {"visualType": vtype}
        if query:
            q = {"queryState": query}
            if sort: q["sortDefinition"] = sort
            v["query"] = q
        if objects: v["objects"] = objects
        v["visualContainerObjects"] = vco if vco is not None else bare()
        if sync_group: v["syncGroup"] = {"groupName": sync_group, "fieldChanges": True, "filterChanges": True}
        if extra: v.update(extra)
        v["drillFilterOtherVisuals"] = True
        c = {"$schema": VIS_SCHEMA, "name": f"{self.name}_{vid}",
             "position": {"x": round(x, 2), "y": round(y, 2), "z": self.z, "height": round(h, 2),
                          "width": round(w, 2), "tabOrder": self.z},
             "visual": v}
        if filters: c["filterConfig"] = {"filters": filters}
        self.visuals.append(c)
        return c["name"]

    # ---- primitives
    def image(self, vid, x, y, w, h, resource):
        self.add(vid, "image", x, y, w, h, objects={
            "general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
                "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": resource}}}}}],
            "imageScaling": [{"properties": {"imageScalingType": s("Fit")}}]})

    def text(self, vid, x, y, w, h, runs, bg=None, radius=0):
        paras = [{"textRuns": [{"value": t, "textStyle": {
            "fontFamily": "Segoe UI Semibold" if bold else "Segoe UI", "fontSize": f"{size}pt", "color": colour,
            **({"fontWeight": "bold"} if bold else {})}} for (t, size, colour, bold) in para]} for para in runs]
        vco = bare()
        if bg:
            vco["background"] = [{"properties": {"show": b(True), "color": solid(bg), "transparency": num(0)}}]
            vco["border"] = [{"properties": {"show": b(True), "color": solid(bg), "width": num(1), "radius": num(radius)}}]
            vco["padding"] = [{"properties": {"top": num(2), "bottom": num(0), "left": num(10), "right": num(6)}}]
        self.add(vid, "textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paras}}]}, vco=vco)

    def card(self, vid, x, y, w, h, measure, size, colour=None, colour_measure=None, bold=True,
             bg=None, radius=0, font="Segoe UI"):
        fc = mcolour(colour_measure) if colour_measure else solid(colour or G900)
        vco = bare()
        if bg:
            vco["background"] = [{"properties": {"show": b(True), "color": solid(bg), "transparency": num(0)}}]
            vco["border"] = [{"properties": {"show": b(True), "color": solid(bg), "width": num(1), "radius": num(radius)}}]
        self.add(vid, "cardVisual", x, y, w, h, query={"Data": {"projections": [meas(measure)]}}, objects={
            "fillCustom": [{"properties": {"show": b(False)}}],
            "outline": [{"properties": {"show": b(False)}, "selector": {"id": "default"}}],
            "label": [{"properties": {"show": b(False)}, "selector": {"id": "default"}}],
            "value": [{"properties": {"fontSize": num(size), "fontColor": fc, "bold": b(bold),
                                      "fontFamily": s(font)}, "selector": {"id": "default"}}],
        }, vco=vco)

    def button(self, vid, x, y, w, h, label, target, active):
        fill, fg = (PINK100, G900) if active else (WHITE, "#E6F2EC")
        vco = bare()
        vco["visualLink"] = [{"properties": {"show": b(True), "type": s("PageNavigation"),
                                             "navigationSection": s(target)}}]
        vco["dropShadow"] = [{"properties": {"show": b(True), "color": solid("#000000"), "position": s("Outer"),
                                             "preset": s("Custom"), "shadowBlur": num(10), "shadowDistance": num(4),
                                             "shadowSpread": num(0), "angle": num(90), "transparency": num(65)}}]
        self.add(vid, "actionButton", x, y, w, h, objects={
            "icon": [{"properties": {"show": b(False)}}],
            "shape": [{"properties": {"tileShape": s("rectangleRounded"), "roundEdge": num(12)}}],
            "fill": [{"properties": {"show": b(True), "fillColor": solid(fill),
                                     "transparency": num(0 if active else 88)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": b(False)}}],
            "text": [{"properties": {"show": b(True), "text": s(label), "fontColor": solid(fg),
                                     "fontSize": num(12), "bold": b(active), "fontFamily": s("Segoe UI"),
                                     "horizontalAlignment": s("left"), "leftMargin": num(14)},
                      "selector": {"id": "default"}}],
        }, vco=vco)

    def slicer(self, vid, x, y, w, h, t, c, title, sync_group=None):
        self.add(vid, "slicer", x, y, w, h, sync_group=sync_group,
                 query={"Values": {"projections": [col(t, c, active=True)]}},
                 objects={"data": [{"properties": {"mode": s("Dropdown")}}],
                          "header": [{"properties": {"show": b(True), "text": s(title.upper()), "fontColor": solid(INK3),
                                                     "textSize": num(8), "bold": b(True)}}],
                          "items": [{"properties": {"fontColor": solid(INK), "textSize": num(10),
                                                    "background": solid(WHITE), "outlineColor": solid("#C9D6CF"),
                                                    "outline": s("Frame")}}]})

    # ---- V8 composites
    def side_panel(self):
        # The panel artwork is part of the page background (see write()), so nothing sits under the navigator.
        self.card("data", 28, 136, SIDE - 56, 32, "Report Date Text", 11, WHITE, bold=True)
        meta = json.loads((PAGES_DIR / "pages.json").read_text(encoding="utf-8"))
        n_pages = len(set(meta.get("pageOrder", [])) | {"exec_overview", "recovery_risk", "bank_league"})
        self.navigator("nav", 16, 228, SIDE - 32, n_pages * 56)

    def navigator(self, vid, x, y, w, h):
        """Power BI's built-in Page navigator: lists every page, highlights the current one.
        Property names/values match what Power BI Desktop itself saves (orientation 1 = vertical,
        state selectors 'default' / 'hover' / 'selected')."""
        vco = bare()
        self.add(vid, "pageNavigator", x, y, w, h, objects={
            "layout": [{"properties": {"orientation": num(1)}}],
            "shape": [{"properties": {"tileShape": s("rectangleRounded"), "roundEdge": num(12)}}],
            "outline": [{"properties": {"show": b(False)}}],
            "fill": [
                {"properties": {"show": b(True), "fillColor": solid(WHITE), "transparency": num(86)},
                 "selector": {"id": "default"}},
                {"properties": {"fillColor": solid(WHITE), "transparency": num(72)}, "selector": {"id": "hover"}},
                {"properties": {"fillColor": solid(PINK100), "transparency": num(0)}, "selector": {"id": "selected"}},
            ],
            "text": [
                {"properties": {"fontColor": solid("#E6F2EC"), "fontSize": num(12), "fontFamily": s("Segoe UI"),
                                "horizontalAlignment": s("left"), "leftMargin": num(16)},
                 "selector": {"id": "default"}},
                {"properties": {"fontColor": solid(WHITE)}, "selector": {"id": "hover"}},
                {"properties": {"fontColor": solid(G900), "bold": b(True)}, "selector": {"id": "selected"}},
            ],
        }, vco=vco, extra=None)
        self.visuals[-1]["howCreated"] = "InsertVisualButton"

    def hero(self, kicker, title, subtitle, slicers):
        hx, hy, hw, hh = MX, 14, MW, 118
        self.image("hero", hx - 8, hy - 4, hw + 16, hh + 20, "v8_hero.svg")
        self.text("kick", hx + 24, hy + 14, 900, 20, [[(kicker, 8, "#B23A6D", True)]])
        self.text("h1", hx + 24, hy + 32, 1000, 40, [[(title, 20, G900, True)]])
        self.text("sub", hx + 24, hy + 70, 1000, 22, [[(subtitle, 10.5, INK2, False)]])
        self.card("pill1", hx + 24, hy + 92, 330, 22, "KPI Period Label", 9, "#8A1F4E", bold=True, bg=PINK100, radius=11)
        self.text("pill2", hx + 362, hy + 92, 118, 22, [[("Synthetic data", 9, G800, True)]], bg=G100, radius=11)
        # filters box on the right of the hero
        n = len(slicers)
        fw = 210 * n + 24
        fx = hx + hw - fw - 18
        self.add("fbox", "shape", fx, hy + 20, fw, 78, objects={
            "shape": [{"properties": {"tileShape": s("rectangle")}}],
            "fill": [{"properties": {"show": b(False)}}], "outline": [{"properties": {"show": b(False)}}]},
            vco={**bare(), "background": [{"properties": {"show": b(True), "color": solid(WHITE), "transparency": num(0)}}],
                 "border": [{"properties": {"show": b(True), "color": solid(LINE), "width": num(1), "radius": num(14)}}]})
        for i, (t, c, label, sync) in enumerate(slicers):
            self.slicer(f"slc{i}", fx + 12 + i * 210, hy + 28, 200, 64, t, c, label, sync)

    def section(self, measure_or_text, y):
        if measure_or_text.startswith("="):
            self.card("sec", MX + 4, y, 900, 30, measure_or_text[1:], 14, G900, bold=True, font="Segoe UI Semibold")
        else:
            self.text("sec", MX + 4, y, 900, 30, [[(measure_or_text, 14, G900, True)]])

    def kpi_row(self, tiles, y, h=150):
        n = len(tiles)
        tw = (MW - (n - 1) * 12) / n
        for i, t in enumerate(tiles):
            x = MX + i * (tw + 12)
            self.kpi(t, x, y, tw, h)
        return tw

    def kpi(self, t, x, y, w, h):
        k = t["key"]
        # gradient tile image: tile + 8px side / 4px top / 14px bottom room for the coloured shadow
        colour, icon = t["img"]
        res = f"v8_kpi_{colour}_{icon}_{round(w)}.svg"
        c1, c2 = A.GRADIENTS[colour]
        ASSETS[res] = A.kpi_svg(c1, c2, A.ICONS[icon], w, h)
        self.image(f"{k}_img", x - A.PAD_X, y - A.PAD_TOP, round(w) + 2 * A.PAD_X, round(h) + A.PAD_TOP + A.PAD_BOTTOM, res)
        self.text(f"{k}_lbl", x + 16, y + 14, w - 70, 22, [[(t["label"].upper(), 8.5, WHITE, True)]])
        if t.get("gauge"):
            self.add(f"{k}_gauge", "gauge", x + 6, y + 30, w - 60, h - 58,
                     query={"Y": {"projections": [meas(t["gauge"])]},
                            "MaxValue": {"projections": [meas("Gauge Max")]},
                            "TargetValue": {"projections": [meas("Gauge Target")]}},
                     objects={
                         "dataPoint": [{"properties": {"fill": solid(WHITE), "target": solid("#FDE68A")}}],
                         "calloutValue": [{"properties": {"color": solid(WHITE), "fontSize": num(20), "bold": b(True)}}],
                         "labels": [{"properties": {"show": b(False)}}],
                         "target": [{"properties": {"show": b(False)}}],
                     })
            self.card(f"{k}_read", x + 12, y + h - 30, w - 24, 24, t["read"], 9, WHITE, bold=False)
            return
        self.card(f"{k}_val", x + 8, y + 36, w - 20, 54, t["value"], 24, WHITE, bold=True)
        if t.get("pill"):
            self.card(f"{k}_pill", x + 16, y + h - 44, 96, 26, t["pill"], 9.5,
                      colour_measure=t["pill_colour"], bold=True, bg=WHITE, radius=13)
            self.card(f"{k}_vs", x + 118, y + h - 44, w - 130, 26, "KPI Vs Label", 9, WHITE, bold=False)
        elif t.get("foot"):
            self.text(f"{k}_foot", x + 16, y + h - 42, w - 30, 24, [[(t["foot"], 9, WHITE, False)]])

    def write(self):
        pdir = PAGES_DIR / self.name
        (pdir / "visuals").mkdir(parents=True, exist_ok=True)
        wanted = {v["name"] for v in self.visuals}
        for old in (pdir / "visuals").iterdir():
            if old.is_dir() and old.name not in wanted:
                shutil.rmtree(old, ignore_errors=True)
        page = {"$schema": PAGE_SCHEMA, "name": self.name, "displayName": self.display,
                "displayOption": "FitToPage", "height": H, "width": W,
                "objects": {"background": [{"properties": {
                    "color": solid(BG),
                    "image": {"image": {
                        "name": s("v8_page.svg"),
                        "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                                                 "PackageType": 1, "ItemName": "v8_page.svg"}}},
                        "scaling": s("Fit")}},
                    "transparency": num(0)}}],
                    "outspace": [{"properties": {"color": solid(BG)}}]}}
        if self.interactions:
            page["visualInteractions"] = self.interactions
        (pdir / "page.json").write_text(json.dumps(page, indent=2, ensure_ascii=False), encoding="utf-8")
        for v in self.visuals:
            d = pdir / "visuals" / v["name"]
            d.mkdir(exist_ok=True)
            (d / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")


def kpi(key, label, img, value=None, pill=None, pill_colour=None, foot=None, gauge=None, read=None):
    return {"key": key, "label": label, "img": img, "value": value, "pill": pill, "pill_colour": pill_colour,
            "foot": foot, "gauge": gauge, "read": read}


def std_kpi(key, label, img, k):
    return kpi(key, label, img, f"KPI {k} Value", f"KPI {k} Pill", f"KPI {k} Var Colour")


KPI_Y, KPI_H = 176, 150
ROW_A_Y = KPI_Y + KPI_H + 20       # 346
ROW_A_H = 340
ROW_B_Y = ROW_A_Y + ROW_A_H + GAP  # 700
ROW_B_H = H - ROW_B_Y - 16         # 364


def cols(*fractions):
    """Split the main width into card x/width pairs."""
    total = MW - GAP * (len(fractions) - 1)
    out, x = [], MX
    for f in fractions:
        w = total * f
        out.append((x, w))
        x += w + GAP
    return out


# ================================================================ PAGE 1
p1 = Page("exec_overview", "Executive Overview")
p1.side_panel()
p1.hero("CBN ENFORCEMENT ANALYTICS  ·  SANCTIONS, PENALTIES & RECOVERY",
        "Executive Overview: Enforcement, Penalties & Recovery",
        "How many banks were sanctioned, what they were fined, and how much of it has been recovered.",
        [("Dim_Date.", "Year", "Year", "Year"), ("Dim_Bank", "Category", "Bank category", None)])
p1.section("=Sec Glance", 142)
p1.kpi_row([
    kpi("rate", "Collection rate", ("green", "gauge"), gauge="Collection Rate", read="Gauge Coll Label"),
    std_kpi("cases", "Enforcement cases", ("pink", "cases"), "Cases"),
    std_kpi("pen", "Penalties logged", ("orange", "penalty"), "Penalties"),
    std_kpi("coll", "Amount collected", ("teal", "naira"), "Collected"),
    std_kpi("out", "Outstanding balance", ("indigo", "warn"), "Outstanding"),
    std_kpi("inv", "Total invoiced", ("sky", "invoice"), "Invoiced"),
], KPI_Y, KPI_H)

(a1x, a1w), (a2x, a2w) = cols(0.5, 0.5)
p1.add("monthly", "clusteredColumnChart", a1x, ROW_A_Y, a1w, ROW_A_H,
       query={"Category": {"projections": [col("Dim_Date.", "Month Short", "Month", active=True)]},
              "Y": {"projections": [meas("Collected Last Year", "Last year"), meas("Collected This Year", "This year")]}},
       sort=sort_by("Dim_Date.", "Month Short", "Column", "Ascending"),
       objects={**AXIS, "dataPoint": series_fill({"Collected Last Year": GREY, "Collected This Year": G600})},
       vco=card_box("Monthly collections: this year vs last year", "=Sub Monthly"))
p1.add("cumul", "lineChart", a2x, ROW_A_Y, a2w, ROW_A_H,
       query={"Category": {"projections": [col("Dim_Date.", "Month Short", "Month", active=True)]},
              "Y": {"projections": [meas("Collected Last Year Cumulative", "Last year"),
                                    meas("Collected This Year Cumulative", "This year")]}},
       sort=sort_by("Dim_Date.", "Month Short", "Column", "Ascending"),
       objects={**AXIS, "dataPoint": series_fill({"Collected Last Year Cumulative": GREY,
                                                   "Collected This Year Cumulative": G600}),
                "lineStyles": [{"properties": {"strokeWidth": num(3), "showMarker": b(True), "markerSize": num(4)}}]},
       vco=card_box("Cumulative collections", "=Sub Cumulative"))

(b1x, b1w), (b2x, b2w), (b3x, b3w) = cols(0.32, 0.32, 0.36)
p1.add("chan_chg", "barChart", b1x, ROW_B_Y, b1w, ROW_B_H,
       query={"Category": {"projections": [col("Fact_Payments", "Channel", "Channel", active=True)]},
              "Y": {"projections": [meas("Collected Change", "Change")]}},
       sort=sort_by(M, "Collected Change"),
       objects={**AXIS, "dataPoint": wildcard_fill("Change Colour"),
                "labels": [{"properties": {"show": b(True), "color": solid(INK), "fontSize": num(9)}}],
                "legend": [{"properties": {"show": b(False)}}]},
       vco=card_box("Where the change came from: payment channel", "=Sub Channel Change"))
p1.add("breach_chg", "barChart", b2x, ROW_B_Y, b2w, ROW_B_H,
       query={"Category": {"projections": [col("Fact_Cases", "Breach_Short", "Breach", active=True)]},
              "Y": {"projections": [meas("Penalties Change", "Change")]}},
       sort=sort_by(M, "Penalties Change"),
       objects={**AXIS, "dataPoint": wildcard_fill("Penalties Change Colour"),
                "labels": [{"properties": {"show": b(True), "color": solid(INK), "fontSize": num(9)}}],
                "legend": [{"properties": {"show": b(False)}}]},
       vco=card_box("Penalties by breach type: change vs last year", "=Sub Breach Change"))
p1.add("leak", "columnChart", b3x, ROW_B_Y, b3w, ROW_B_H,
       query={"Category": {"projections": [col("Dim_Date.", "Year", "Year", active=True)]},
              "Y": {"projections": [meas("Recovered on Invoices", "Recovered"),
                                    meas("Outstanding Balance", "Invoiced, unpaid"),
                                    meas("Penalties Not Invoiced", "Never invoiced")]}},
       sort=sort_by("Dim_Date.", "Year", "Column", "Ascending"),
       objects={**AXIS, "dataPoint": series_fill({"Recovered on Invoices": G600, "Outstanding Balance": PINK,
                                                   "Penalties Not Invoiced": GREY})},
       vco=card_box("Where each year's penalties end up", "=Sub Leakage"))
p1.interactions.append({"source": "exec_overview_slc0", "target": "exec_overview_leak", "type": "NoFilter"})

# ================================================================ PAGE 2
p2 = Page("recovery_risk", "Recovery & Risk")
p2.side_panel()
p2.hero("CBN ENFORCEMENT ANALYTICS  ·  RECOVERY & RISK",
        "Recovery & Risk: who owes, how they pay",
        "Which banks still owe the most, how invoices are being settled, and where enforcement risk is concentrated.",
        [("Dim_Date.", "Year", "Year", "Year"), ("Dim_Bank", "Category", "Bank category", None)])
p2.section("=Sec Glance", 142)
p2.kpi_row([
    kpi("paid", "Invoices fully paid", ("green", "check"), gauge="Fully Paid Share", read="Gauge Paid Label"),
    std_kpi("inv", "Total invoiced", ("sky", "invoice"), "Invoiced"),
    std_kpi("out", "Outstanding balance", ("pink", "warn"), "Outstanding"),
    std_kpi("overdue", "Overdue invoices", ("orange", "clock"), "Overdue"),
    std_kpi("days", "Avg days to pay", ("indigo", "clock"), "Days"),
    std_kpi("unm", "Unmatched payments", ("teal", "swap"), "Unmatched"),
], KPI_Y, KPI_H)

(a1x, a1w), (a2x, a2w) = cols(0.58, 0.42)
p2.add("risk", "scatterChart", a1x, ROW_A_Y, a1w, ROW_A_H,
       query={"Category": {"projections": [col("Dim_Bank", "Bank_Name", "Bank", active=True)]},
              "X": {"projections": [meas("Total Penalties Logged", "Penalties logged")]},
              "Y": {"projections": [meas("Outstanding Balance", "Outstanding")]},
              "Size": {"projections": [meas("Total Cases", "Cases")]}},
       objects={**AXIS, "dataPoint": wildcard_fill("Bank Risk Colour"),
                "legend": [{"properties": {"show": b(False)}}],
                "categoryLabels": [{"properties": {"show": b(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": b(True), "fontSize": num(9),
                                                 "gridlineColor": solid("#EDF2EF")}}],
                "valueAxis": [{"properties": {"showAxisTitle": b(True), "fontSize": num(9),
                                              "gridlineColor": solid("#EDF2EF")}}],
                "bubbles": [{"properties": {"bubbleSize": num(-10)}}]},
       vco=card_box("Bank risk map: penalties vs unpaid balance (hover for bank)",
                    "Pink = above-average penalties AND unpaid balance  ·  amber = one of the two  ·  grey = neither"))
p2.add("debtors", "barChart", a2x, ROW_A_Y, a2w, ROW_A_H,
       query={"Category": {"projections": [col("Dim_Bank", "Bank_Name", "Bank", active=True)]},
              "Y": {"projections": [meas("Outstanding Balance", "Outstanding")]}},
       sort=sort_by(M, "Outstanding Balance"),
       filters=[topn_filter("f_top10", "Dim_Bank", "Bank_Name", 10, "Outstanding Balance")],
       objects={**AXIS, "dataPoint": [{"properties": {"fill": solid(PINK)}}],
                "labels": [{"properties": {"show": b(True), "color": solid(INK), "fontSize": num(9)}}],
                "legend": [{"properties": {"show": b(False)}}],
                "valueAxis": [{"properties": {"show": b(False)}}]},
       vco=card_box("Biggest debtors: outstanding balance", "=Sub Outstanding Banks"))

(b1x, b1w), (b2x, b2w), (b3x, b3w) = cols(0.38, 0.28, 0.34)
p2.add("paystat", "hundredPercentStackedBarChart", b1x, ROW_B_Y, b1w, ROW_B_H,
       query={"Category": {"projections": [col("Dim_Date.", "Year", "Year", active=True)]},
              "Series": {"projections": [col("Fact_Invoices", "Payment_Status", "Status")]},
              "Y": {"projections": [meas("Invoice Count", "Invoices")]}},
       sort=sort_by("Dim_Date.", "Year", "Column", "Ascending"),
       objects={**AXIS, "dataPoint": value_fill("Fact_Invoices", "Payment_Status", {
           "Fully paid": G600, "Part-paid": AMBER, "Unpaid": PINK, "Overpaid": BLUE}),
                "labels": [{"properties": {"show": b(True), "color": solid(WHITE), "fontSize": num(9)}}]},
       vco=card_box("Invoices: paid, part-paid or unpaid", "=Sub Unpaid"))
p2.add("channel", "donutChart", b2x, ROW_B_Y, b2w, ROW_B_H,
       query={"Category": {"projections": [col("Fact_Payments", "Channel", active=True)]},
              "Y": {"projections": [meas("Total Collected", "Collected")]}},
       objects={"dataPoint": value_fill("Fact_Payments", "Channel", {
           "Remita": G600, "Bank Transfer": G900, "RTGS": PINK, "NIBSS": AMBER, "TSA": BLUE}),
                "legend": [{"properties": {"show": b(True), "position": s("Bottom"), "fontSize": num(10),
                                           "labelColor": solid(INK2)}}],
                "labels": [{"properties": {"show": b(True), "labelStyle": s("Percent of total"), "fontSize": num(10)}}],
                "slices": [{"properties": {"innerRadiusRatio": num(64)}}]},
       vco=card_box("How fines are paid", "=Sub Channel"))
p2.add("catrate", "barChart", b3x, ROW_B_Y, b3w, ROW_B_H,
       query={"Category": {"projections": [col("Dim_Bank", "Category", "Category", active=True)]},
              "Y": {"projections": [meas("Collection Rate", "Collection rate")]}},
       sort=sort_by(M, "Collection Rate"),
       objects={**AXIS, "dataPoint": [{"properties": {"fill": solid(G600)}}],
                "labels": [{"properties": {"show": b(True), "color": solid(INK), "fontSize": num(9)}}],
                "legend": [{"properties": {"show": b(False)}}],
                "valueAxis": [{"properties": {"show": b(False)}}]},
       vco=card_box("Collection rate by bank category", "=Sub Category Rate"))

# ================================================================ PAGE 3
p3 = Page("bank_league", "Bank League Table")
p3.side_panel()
p3.hero("CBN ENFORCEMENT ANALYTICS  ·  BANK LEAGUE TABLE",
        "Bank League Table: every sanctioned bank, ranked",
        "Ranked by what each bank still owes, with year-on-year arrows for penalties, debt and collection rate.",
        [("Dim_Date.", "Year", "Year", "Year"), ("Dim_Bank", "Category", "Bank category", None)])
p3.section("=Sec Glance", 142)
p3.kpi_row([
    std_kpi("banks", "Banks sanctioned", ("pink", "bank"), "Banks"),
    kpi("repeat", "Repeat offenders", ("orange", "repeat"), "KPI Repeat Value", foot="Banks with 10 or more cases"),
    std_kpi("low", "Below 75% collection", ("indigo", "down"), "LowColl"),
    std_kpi("penbank", "Avg penalty per bank", ("sky", "penalty"), "PenBank"),
    kpi("revoked", "Owed by revoked banks", ("teal", "ban"), "KPI RevDebt Value",
        foot="Outstanding from revoked licences"),
], KPI_Y, KPI_H)

lt_cols = [
    meas("LT Rank", "#"), col("Dim_Bank", "Bank_Name", "Bank"), meas("LT Licence", " "),
    meas("LT Category", "Category"), meas("LT Cases", "Cases"), meas("LT Penalties", "Penalties"),
    meas("LT Penalties Trend", "Δ Penalties"), meas("LT Invoiced", "Invoiced"), meas("LT Collected", "Collected"),
    meas("LT Outstanding", "Outstanding"), meas("LT Outstanding Trend", "Δ Outstanding"),
    meas("LT Collection Rate", "Collection rate"), meas("LT Rate Trend", "Δ Rate"),
]


def fmt(m, colour_measure=None, back_measure=None, colour=None):
    p = {}
    if colour_measure: p["fontColor"] = mcolour(colour_measure)
    if colour: p["fontColor"] = solid(colour)
    if back_measure: p["backColor"] = mcolour(back_measure)
    return {"properties": p, "selector": {"metadata": mref(m)}}


def align(m, a="Center"):
    return {"properties": {"alignment": s(a)}, "selector": {"metadata": mref(m)}}


p3.add("table", "tableEx", MX, ROW_A_Y, MW, H - ROW_A_Y - 16,
       query={"Values": {"projections": lt_cols}},
       sort=sort_by(M, "LT Outstanding"),
       objects={
           "grid": [{"properties": {"gridVertical": b(False), "gridHorizontal": b(True),
                                    "gridHorizontalColor": solid("#EDF2EF"), "gridHorizontalWeight": num(1),
                                    "rowPadding": num(8), "outlineColor": solid(LINE), "textSize": num(11)}}],
           "columnHeaders": [{"properties": {"fontColor": solid(WHITE), "backColor": solid(G800), "bold": b(True),
                                             "fontSize": num(10.5), "outline": s("None")}}],
           "values": [
               {"properties": {"fontColor": solid(INK), "backColor": solid(WHITE), "fontColorSecondary": solid(INK),
                               "backColorSecondary": solid("#FAFCFB"), "fontSize": num(11), "outline": s("None")}},
               fmt("LT Licence", "LT Licence Colour", "LT Licence Back"),
               fmt("LT Category", "LT Category Colour", "LT Category Back"),
               fmt("LT Penalties Trend", "LT Penalties Trend Colour"),
               fmt("LT Outstanding Trend", "LT Outstanding Trend Colour"),
               fmt("LT Rate Trend", "LT Rate Trend Colour"),
               fmt("LT Collection Rate", "LT Rate Colour"),
               fmt("LT Outstanding", colour="#8A1F4E"),
               fmt("LT Rank", colour=INK3),
           ],
           "columnFormatting": [
               {"properties": {"dataBars": {"positiveColor": solid(G600), "negativeColor": solid(PINK),
                                            "axisColor": solid(LINE), "reverseDirection": b(False), "hideText": b(False)}},
                "selector": {"metadata": mref("LT Collection Rate")}},
               {"properties": {"dataBars": {"positiveColor": solid("#F6CFDD"), "negativeColor": solid(G600),
                                            "axisColor": solid(LINE), "reverseDirection": b(False), "hideText": b(False)}},
                "selector": {"metadata": mref("LT Outstanding")}},
               align("LT Licence"), align("LT Category"), align("LT Rank"),
               align("LT Penalties Trend"), align("LT Outstanding Trend"), align("LT Rate Trend"),
           ],
           "total": [{"properties": {"totals": b(True), "fontColor": solid(G900), "backColor": solid(G100),
                                     "bold": b(True), "fontSize": num(11)}}],
       },
       vco=card_box("Bank league table", "=Sub League"))

# ================================================================ write
pages = (p1, p2, p3)
for pg in pages:
    pg.write()
print("assets:", A.register(REPORT, ASSETS))
pj = PAGES_DIR / "pages.json"
meta = json.loads(pj.read_text(encoding="utf-8"))
names = [p.name for p in pages]
meta["pageOrder"] = names + [p for p in meta.get("pageOrder", []) if p not in names]
meta["activePageName"] = p1.name
pj.write_text(json.dumps(meta, indent=2), encoding="utf-8")
for pg in pages:
    print(f"{pg.display}: {len(pg.visuals)} visuals")
