"""Generate the V8-style SVG assets and register them in the report.

Creates in <Report>/StaticResources/RegisteredResources:
  v8_side.svg              dark-green 3D side panel (brand, data box, footer)
  v8_hero.svg              hero banner background (white -> mint -> pink)
  v8_kpi_<colour>_<icon>.svg   gradient KPI tiles with circle + icon box
and adds each to report.json's RegisteredResources package (type Image).

Usage: py -I build_v8_assets.py "<path to .Report folder>"
"""
import json
import sys
from pathlib import Path


# V8 "pie" KPI gradients (from the FRC Executive Dashboard V8 CSS)
GRADIENTS = {
    "green": ("#15803d", "#4ade80"),
    "pink": ("#be185d", "#f472b6"),
    "teal": ("#0f766e", "#2dd4bf"),
    "orange": ("#c2410c", "#fb923c"),
    "indigo": ("#4338ca", "#818cf8"),
    "sky": ("#0369a1", "#38bdf8"),
}
ICONS = {  # file key -> glyph
    "gauge": "◎", "cases": "⚖", "penalty": "§", "naira": "₦", "warn": "⚠", "invoice": "▤",
    "clock": "⌛", "swap": "⇄", "bank": "⌂", "repeat": "↻", "down": "▼", "ban": "⊘", "check": "✔",
}
PAD_X, PAD_TOP, PAD_BOTTOM = 8, 4, 14   # image = tile + room for the coloured shadow


def kpi_svg(c1, c2, glyph, TILE_W=264, TILE_H=150):
    TILE_W, TILE_H = round(TILE_W), round(TILE_H)
    w, h = TILE_W + 2 * PAD_X, TILE_H + PAD_TOP + PAD_BOTTOM
    x, y = PAD_X, PAD_TOP
    icon = "" if not glyph else f"""
  <rect x="{x + TILE_W - 50}" y="{y + 12}" width="38" height="38" rx="12" fill="#ffffff" fill-opacity="0.22"/>
  <text x="{x + TILE_W - 31}" y="{y + 38}" text-anchor="middle" font-family="Segoe UI Symbol, Segoe UI, sans-serif"
        font-size="19" font-weight="700" fill="#ffffff">{glyph}</text>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/>
    </linearGradient>
    <clipPath id="c"><rect x="{x}" y="{y}" width="{TILE_W}" height="{TILE_H}" rx="16"/></clipPath>
    <filter id="s" x="-10%" y="-10%" width="120%" height="140%">
      <feDropShadow dx="0" dy="8" stdDeviation="6" flood-color="{c1}" flood-opacity="0.35"/>
    </filter>
  </defs>
  <rect x="{x}" y="{y}" width="{TILE_W}" height="{TILE_H}" rx="16" fill="url(#g)" filter="url(#s)"/>
  <g clip-path="url(#c)">
    <circle cx="{x + TILE_W - 27}" cy="{y + TILE_H - 15}" r="58" fill="#ffffff" fill-opacity="0.14"/>
  </g>{icon}
</svg>"""


def side_svg(w=250, h=1080):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0.55" y2="1">
      <stop offset="0" stop-color="#1c6b49"/><stop offset="0.45" stop-color="#114a32"/><stop offset="1" stop-color="#082a1c"/>
    </linearGradient>
    <radialGradient id="hl" cx="0" cy="0" r="0.75">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.12"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <pattern id="st" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(25)">
      <rect width="2" height="9" fill="#ffffff" fill-opacity="0.025"/>
    </pattern>
    <linearGradient id="emb" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#d7e6dd"/>
    </linearGradient>
    <linearGradient id="box" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="1" stop-color="#ffffff" stop-opacity="0.02"/>
    </linearGradient>
  </defs>
  <rect width="{w}" height="{h}" fill="url(#bg)"/>
  <rect width="{w}" height="{h}" fill="url(#hl)"/>
  <rect width="{w}" height="{h}" fill="url(#st)"/>
  <rect x="{w - 1}" width="1" height="{h}" fill="#ffffff" fill-opacity="0.08"/>
  <!-- brand -->
  <rect x="18" y="28" width="52" height="52" rx="16" fill="#0a3524"/>
  <rect x="18" y="22" width="52" height="52" rx="16" fill="url(#emb)"/>
  <text x="44" y="57" text-anchor="middle" font-family="Segoe UI Symbol, Segoe UI" font-size="26" fill="#145236">⚖</text>
  <text x="82" y="44" font-family="Segoe UI Semibold, Segoe UI" font-size="15" font-weight="700" fill="#ffffff">CBN Enforcement</text>
  <text x="82" y="63" font-family="Segoe UI" font-size="11.5" fill="#E6F2EC" fill-opacity="0.8">Cases · Penalties · Recovery</text>
  <!-- data box (live text is a card visual placed on top) -->
  <rect x="16" y="104" width="{w - 32}" height="74" rx="14" fill="#000000" fill-opacity="0.18"/>
  <circle cx="32" cy="124" r="4" fill="#5ee39b"/>
  <text x="42" y="128" font-family="Segoe UI" font-size="11.5" fill="#E6F2EC">Live model · Power BI</text>
  <!-- section label for navigation -->
  <text x="18" y="214" font-family="Segoe UI Semibold, Segoe UI" font-size="10.5" letter-spacing="1.2" fill="#E6F2EC" fill-opacity="0.7">PAGES</text>
  <!-- footer -->
  <rect x="16" y="{h - 118}" width="{w - 32}" height="1" fill="#ffffff" fill-opacity="0.14"/>
  <text font-family="Segoe UI" font-size="11" fill="#E6F2EC" fill-opacity="0.82">
    <tspan x="16" y="{h - 94}">Source: CBN enforcement dataset</tspan>
    <tspan x="16" y="{h - 78}">(cases · invoices · payments)</tspan>
    <tspan x="16" y="{h - 54}">Synthetic data · portfolio project</tspan>
  </text>
</svg>"""


def page_svg(side_w=250, w=1920, h=1080, bg="#EEF3F0"):
    """Full-page background: V8 grey-green canvas with the 3D side panel drawn on the left.
    Used as the page background so no visual sits under the page navigator."""
    side = side_svg(side_w, h)
    inner = side[side.index(">") + 1: side.rindex("</svg>")]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" fill="{bg}"/>
  <svg x="0" y="0" width="{side_w}" height="{h}" viewBox="0 0 {side_w} {h}">{inner}</svg>
</svg>"""


def hero_svg(w, h):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w + 16}" height="{h + 20}" viewBox="0 0 {w + 16} {h + 20}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="0.35">
      <stop offset="0" stop-color="#ffffff"/><stop offset="0.55" stop-color="#F2F8F5"/><stop offset="1" stop-color="#FCE4EC"/>
    </linearGradient>
    <filter id="s" x="-5%" y="-20%" width="110%" height="150%">
      <feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#0a2819" flood-opacity="0.08"/>
    </filter>
  </defs>
  <rect x="8" y="4" width="{w}" height="{h}" rx="18" fill="url(#g)" stroke="#E1E8E4" filter="url(#s)"/>
</svg>"""


def register(report_dir, files):
    """Write {name: svg_text} into RegisteredResources and list them in report.json (type Image).
    Previously generated v8_*.svg files that are no longer used are removed."""
    report_dir = Path(report_dir)
    res = report_dir / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        (res / name).write_text(svg, encoding="utf-8")
    for old in res.glob("v8_*.svg"):
        if old.name not in files:
            old.unlink(missing_ok=True)
    rj = report_dir / "definition" / "report.json"
    data = json.loads(rj.read_text(encoding="utf-8"))
    pkg = next(p for p in data["resourcePackages"] if p["type"] == "RegisteredResources")
    pkg["items"] = [i for i in pkg["items"] if not (i["name"].startswith("v8_") and i["name"] not in files)]
    existing = {i["name"] for i in pkg["items"]}
    for name in files:
        if name not in existing:
            pkg["items"].append({"name": name, "path": name, "type": "Image"})
    rj.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(files)
