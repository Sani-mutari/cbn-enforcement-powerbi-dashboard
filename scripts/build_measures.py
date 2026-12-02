"""(Re)write the report's helper measures into Dax_House.tmdl.

Owns two display folders and replaces them wholesale on every run:
  "08 KPI Cards"      - headline text values, focus-year change labels & colours
  "09 Report Helpers" - dynamic chart subtitles and colour rules

Run with Power BI Desktop CLOSED (or close it without saving afterwards).
Usage: py -I build_measures.py "<path to Dax_House.tmdl>"
"""
import re
import sys
from pathlib import Path

TMDL = Path(sys.argv[1])
OWNED = ("08 KPI Cards", "09 Report Helpers", "10 League Table")

GOOD, BAD, NEUTRAL = "#15803D", "#B91C1C", "#77837D"   # V8 change-pill colours
GOOD_ON_DARK, BAD_ON_DARK, NEUTRAL_ON_DARK = "#B9F6CA", "#FFD1D1", "#E3E8EF"
measures = []  # (name, expression, formatString or None, folder)


def add(name, expr, fmt=None, folder="08 KPI Cards"):
    measures.append((name, expr.strip("\n"), fmt, folder))


def naira_text(base):
    return f"""VAR v = {base}
RETURN
    IF (
        ISBLANK ( v ), "–",
        "₦" & IF ( ABS ( v ) >= 1e9, FORMAT ( v / 1e9, "#,0.00" ) & "bn", FORMAT ( v / 1e6, "#,0.0" ) & "M" )
    )"""


# ------------------------------------------------------------ focus year
add("KPI Focus Year", """VAR Latest =
    YEAR (
        CALCULATE (
            MAX ( Fact_Cases[Date_Reported] ),
            REMOVEFILTERS (),
            Fact_Cases[Date_Reported] <= TODAY ()
        )
    )
RETURN
    IF ( ISFILTERED ( 'Dim_Date.'[Year] ), MAX ( 'Dim_Date.'[Year] ), Latest )""", "0")

add("KPI Period Label", """VAR Y = [KPI Focus Year]
RETURN
    IF (
        ISFILTERED ( 'Dim_Date.'[Year] ),
        "Showing " & Y & "  ·  change vs " & ( Y - 1 ),
        "All-time totals  ·  change: " & Y & " vs " & ( Y - 1 )
    )""")

# ------------------------------------------------------------ KPI sets
# key, base measure, headline text expression, up-is-good, kind ("pct" or "pp")
KPIS = [
    ("Cases", "[Total Cases]", 'FORMAT ( [Total Cases], "#,0" )', False),
    ("Penalties", "[Total Penalties Logged]", None, False),
    ("Collected", "[Total Collected]", None, True),
    ("Outstanding", "[Outstanding Balance]", None, False),
    ("Invoiced", "[Total Invoiced]", None, True),
    ("Overdue", "[Overdue Invoices]", 'FORMAT ( [Overdue Invoices], "#,0" )', False),
    ("Days", "[Avg Days to Pay]", 'FORMAT ( [Avg Days to Pay], "#,0.0" ) & " days"', False),
    ("Unmatched", "[Unmatched Payments Amount]", None, False),
    # page 3 - bank league table
    ("Banks", "[Banks with Cases]", 'FORMAT ( [Banks with Cases], "#,0" )', False),
    ("LowColl", "[Banks Below Collection Target]", 'FORMAT ( [Banks Below Collection Target], "#,0" )', False),
    ("PenBank", "[Penalty per Bank]", None, False),
]

for key, base, text, up_good in KPIS:
    add(f"KPI {key} Value", text if text else naira_text(base))
    add(f"KPI {key} CY", f"""VAR Y = [KPI Focus Year]
RETURN CALCULATE ( {base}, 'Dim_Date.'[Year] = Y )""")
    add(f"KPI {key} PY", f"""VAR Y = [KPI Focus Year]
RETURN CALCULATE ( {base}, 'Dim_Date.'[Year] = Y - 1 )""")
    add(f"KPI {key} Var %", f"DIVIDE ( [KPI {key} CY] - [KPI {key} PY], [KPI {key} PY] )", "+0.0%;-0.0%;0.0%")
    add(f"KPI {key} Var Label", f"""VAR Chg = [KPI {key} Var %]
VAR Y = [KPI Focus Year]
VAR Period = Y & " vs " & ( Y - 1 )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [KPI {key} PY] ) || ISBLANK ( [KPI {key} CY] ), "–  no data for " & Period,
        Chg > 0, "▲ " & FORMAT ( Chg, "0.0%" ) & "   " & Period,
        Chg < 0, "▼ " & FORMAT ( ABS ( Chg ), "0.0%" ) & "   " & Period,
        "► 0.0%   " & Period
    )""")
    up, down = (GOOD, BAD) if up_good else (BAD, GOOD)
    add(f"KPI {key} Var Colour", f"""VAR Chg = [KPI {key} Var %]
RETURN
    SWITCH ( TRUE (), ISBLANK ( Chg ), "{NEUTRAL}", Chg > 0, "{up}", Chg < 0, "{down}", "{NEUTRAL}" )""")
    # same rule, but colours that stay readable on a solid coloured tile
    up_d, down_d = (GOOD_ON_DARK, BAD_ON_DARK) if up_good else (BAD_ON_DARK, GOOD_ON_DARK)
    add(f"KPI {key} Var Colour Dark", f"""VAR Chg = [KPI {key} Var %]
RETURN
    SWITCH ( TRUE (), ISBLANK ( Chg ), "{NEUTRAL_ON_DARK}", Chg > 0, "{up_d}", Chg < 0, "{down_d}", "{NEUTRAL_ON_DARK}" )""")

# Collection rate (percentage-point change)
add("KPI Coll Rate Value", 'FORMAT ( [Collection Rate], "0.0%" )')
add("KPI Coll Rate CY", """VAR Y = [KPI Focus Year]
RETURN CALCULATE ( [Collection Rate], 'Dim_Date.'[Year] = Y )""", "0.0%")
add("KPI Coll Rate PY", """VAR Y = [KPI Focus Year]
RETURN CALCULATE ( [Collection Rate], 'Dim_Date.'[Year] = Y - 1 )""", "0.0%")
add("KPI Coll Rate Var pp", "[KPI Coll Rate CY] - [KPI Coll Rate PY]", "+0.0%;-0.0%;0.0%")
add("KPI Coll Rate Var Label", """VAR Chg = [KPI Coll Rate Var pp]
VAR Y = [KPI Focus Year]
VAR Period = Y & " vs " & ( Y - 1 )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [KPI Coll Rate PY] ) || ISBLANK ( [KPI Coll Rate CY] ), "–  no data for " & Period,
        Chg > 0, "▲ " & FORMAT ( Chg * 100, "0.0" ) & " pp   " & Period,
        Chg < 0, "▼ " & FORMAT ( ABS ( Chg ) * 100, "0.0" ) & " pp   " & Period,
        "► 0.0 pp   " & Period
    )""")
add("KPI Coll Rate Var Colour", f"""VAR Chg = [KPI Coll Rate Var pp]
RETURN
    SWITCH ( TRUE (), ISBLANK ( Chg ), "{NEUTRAL}", Chg > 0, "{GOOD}", Chg < 0, "{BAD}", "{NEUTRAL}" )""")

# ---- V8 change pill: arrow + % only (period shown next to it as plain text)
for key, *_ in KPIS:
    add(f"KPI {key} Pill", f"""VAR Chg = [KPI {key} Var %]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [KPI {key} PY] ) || ISBLANK ( [KPI {key} CY] ), "– n/a",
        Chg > 9.99, "▲ >999%",
        Chg > 0, "▲ " & FORMAT ( Chg, "0.0%" ),
        Chg < 0, "▼ " & FORMAT ( ABS ( Chg ), "0.0%" ),
        "► 0.0%"
    )""")
add("KPI Coll Rate Pill", """VAR Chg = [KPI Coll Rate Var pp]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [KPI Coll Rate PY] ) || ISBLANK ( [KPI Coll Rate CY] ), "– n/a",
        Chg > 0, "▲ " & FORMAT ( Chg * 100, "0.0" ) & " pp",
        Chg < 0, "▼ " & FORMAT ( ABS ( Chg ) * 100, "0.0" ) & " pp",
        "► 0.0 pp"
    )""")
add("KPI Vs Label", """VAR Y = [KPI Focus Year]
RETURN Y & " vs " & ( Y - 1 )""")
add("Sec Glance", """VAR Y = [KPI Focus Year]
RETURN
    IF (
        ISFILTERED ( 'Dim_Date.'[Year] ),
        "At a glance: " & Y & "  ·  change vs " & ( Y - 1 ),
        "At a glance: all-time totals  ·  change " & Y & " vs " & ( Y - 1 )
    )""")
add("Gauge Target", "0.9", "0%")
add("Gauge Max", "1", "0%")
add("Fully Paid Share", "DIVIDE ( [Fully Paid Invoices], [Invoice Count] )", "0.0%")
add("Gauge Coll Label", """"Target 90%  ·  " & IF ( [Collection Rate] >= 0.9, "on target", FORMAT ( ( 0.9 - [Collection Rate] ) * 100, "0.0" ) & " pp short" )""")
add("Gauge Paid Label", """"Target 90%  ·  " & IF ( [Fully Paid Share] >= 0.9, "on target", FORMAT ( ( 0.9 - [Fully Paid Share] ) * 100, "0.0" ) & " pp short" )""")
add("Report Date Text", """"Data as at " & FORMAT ( TODAY (), "d mmm yyyy" )""")

add("KPI Repeat Value", 'FORMAT ( [Repeat Offender Banks], "#,0" )')
add("KPI RevDebt Value", naira_text("[Revoked Bank Outstanding]"))

# ------------------------------------------------------------ chart helpers
H = "09 Report Helpers"
add("Banks Below Collection Target", """COUNTROWS (
    FILTER (
        VALUES ( Dim_Bank[Bank_Name] ),
        NOT ISBLANK ( [Collection Rate] ) && [Collection Rate] < 0.75
    )
) + 0""", "#,0", H)
add("Revoked Bank Outstanding",
    'CALCULATE ( [Outstanding Balance], Dim_Bank[Licence_Status] = "Revoked" ) + 0', "₦#,0", H)
add("Penalty per Bank", "DIVIDE ( [Total Penalties Logged], [Banks with Cases] )", "₦#,0", H)

# ---- V8 charts: focus year (green) vs prior year (grey)
for key, base in (("Collected", "[Total Collected]"), ("Cases", "[Total Cases]"), ("Penalties", "[Total Penalties Logged]")):
    add(f"{key} This Year", f"""VAR Y = [KPI Focus Year]
RETURN CALCULATE ( {base}, 'Dim_Date.'[Year] = Y )""", "₦#,0" if key != "Cases" else "#,0", H)
    add(f"{key} Last Year", f"""VAR Y = [KPI Focus Year]
RETURN CALCULATE ( {base}, 'Dim_Date.'[Year] = Y - 1 )""", "₦#,0" if key != "Cases" else "#,0", H)
    add(f"{key} This Year Cumulative", f"""VAR Y = [KPI Focus Year]
VAR M = MAX ( 'Dim_Date.'[Month No] )
RETURN
    CALCULATE (
        {base},
        'Dim_Date.'[Year] = Y,
        'Dim_Date.'[Month No] <= M,
        REMOVEFILTERS ( 'Dim_Date.'[Month Short] )
    )""", "₦#,0" if key != "Cases" else "#,0", H)
    add(f"{key} Last Year Cumulative", f"""VAR Y = [KPI Focus Year]
VAR M = MAX ( 'Dim_Date.'[Month No] )
RETURN
    CALCULATE (
        {base},
        'Dim_Date.'[Year] = Y - 1,
        'Dim_Date.'[Month No] <= M,
        REMOVEFILTERS ( 'Dim_Date.'[Month Short] )
    )""", "₦#,0" if key != "Cases" else "#,0", H)

add("Collected Change", "[Collected This Year] - [Collected Last Year]", "₦#,0", H)
add("Change Colour", 'IF ( [Collected Change] >= 0, "#1F7A54", "#D14D84" )', None, H)
add("Penalties Change", "[Penalties This Year] - [Penalties Last Year]", "₦#,0", H)
add("Penalties Change Colour", 'IF ( [Penalties Change] > 0, "#D14D84", "#1F7A54" )', None, H)
add("Sub Channel Change", """VAR Y = [KPI Focus Year]
VAR Chg = [Collected Change]
RETURN
    "Total collections " & IF ( Chg >= 0, "up ₦", "down ₦" ) & FORMAT ( ABS ( Chg ) / 1e6, "#,0.0" ) & "M, "
        & Y & " vs " & ( Y - 1 ) & "  ·  green = increase, pink = decrease\"""", None, H)
add("Sub Breach Change", """VAR Y = [KPI Focus Year]
RETURN "Change in penalties by breach, " & Y & " vs " & ( Y - 1 ) & "  ·  pink = more, green = less\"""", None, H)
add("Sub Monthly", """VAR Y = [KPI Focus Year]
RETURN "Collections by month (₦)  ·  " & Y & " green, " & ( Y - 1 ) & " grey\"""", None, H)
add("Sub Cumulative", """VAR Y = [KPI Focus Year]
VAR Gap = [Collected This Year Cumulative] - [Collected Last Year Cumulative]
RETURN "Running total through the year  ·  " & Y & " is " & IF ( Gap >= 0, "₦", "-₦" ) & FORMAT ( ABS ( Gap ) / 1e6, "#,0" ) & "M " & IF ( Gap >= 0, "ahead of ", "behind " ) & ( Y - 1 )""", None, H)

# ------------------------------------------------------------ league table (page 3)
L = "10 League Table"
NAIRA_M = '₦#,0,,.0"m"'
add("LT Cases", "[Total Cases]", "#,0", L)
add("LT Penalties", "[Total Penalties Logged]", NAIRA_M, L)
add("LT Invoiced", "[Total Invoiced]", NAIRA_M, L)
add("LT Collected", "[Recovered on Invoices]", NAIRA_M, L)
add("LT Outstanding", "[Outstanding Balance]", NAIRA_M, L)
add("LT Collection Rate", "[Collection Rate]", "0.0%", L)
add("LT Category", """IF (
    NOT ISBLANK ( [Total Cases] ) || NOT ISBLANK ( [Total Invoiced] ),
    SUBSTITUTE ( SELECTEDVALUE ( Dim_Bank[Category] ), "Commercial - ", "Comm. " )
)""", None, L)
add("LT Licence", """IF (
    SELECTEDVALUE ( Dim_Bank[Licence_Status] ) = "Revoked"
        && ( NOT ISBLANK ( [Total Cases] ) || NOT ISBLANK ( [Total Invoiced] ) ),
    "Licence revoked"
)""", None, L)
add("LT Licence Colour",
    'IF ( SELECTEDVALUE ( Dim_Bank[Licence_Status] ) = "Revoked", "#B3261E", "#14201A" )', None, L)
add("LT Licence Back",
    'IF ( SELECTEDVALUE ( Dim_Bank[Licence_Status] ) = "Revoked", "#FCE4E4", "#FFFFFF" )', None, L)
add("LT Rate Colour", """VAR R = [Collection Rate]
RETURN SWITCH ( TRUE (), ISBLANK ( R ), "#1B2B3A", R < 0.6, "#B3261E", R < 0.75, "#B7791F", "#1B2B3A" )""", None, L)
add("Sub League", """VAR Worst = TOPN ( 1, FILTER ( VALUES ( Dim_Bank[Bank_Name] ), NOT ISBLANK ( [Collection Rate] ) ), [Collection Rate], ASC )
VAR Y = [KPI Focus Year]
RETURN
    "▲▼ = change " & Y & " vs " & ( Y - 1 ) & " (green = better, red = worse)  ·  click a header to sort  ·  lowest collection: "
        & MAXX ( Worst, Dim_Bank[Bank_Name] ) & " (" & FORMAT ( MAXX ( Worst, [Collection Rate] ), "0.0%" ) & ")"
""", None, H)

add("LT Rank", """IF (
    ISINSCOPE ( Dim_Bank[Bank_Name] ) && NOT ISBLANK ( [Outstanding Balance] ),
    RANKX (
        FILTER ( ALLSELECTED ( Dim_Bank[Bank_Name] ), NOT ISBLANK ( [Outstanding Balance] ) ),
        [Outstanding Balance], , DESC, DENSE
    )
)""", "0", L)

# Per-bank arrows: focus year vs prior year
def trend(name, cy, py, up_good, pp=False):
    good, bad = "#145236", "#9B1C12"
    up, down = (good, bad) if up_good else (bad, good)
    if pp:
        chg = f"{cy} - {py}"
        txt_up = '"▲ " & FORMAT ( Chg * 100, "0.0" ) & " pp"'
        txt_dn = '"▼ " & FORMAT ( ABS ( Chg ) * 100, "0.0" ) & " pp"'
    else:
        chg = f"DIVIDE ( {cy} - {py}, {py} )"
        txt_up = 'IF ( Chg > 9.99, "▲ >999%", "▲ " & FORMAT ( Chg, "0%" ) )'
        txt_dn = '"▼ " & FORMAT ( ABS ( Chg ), "0%" )'
    add(f"LT {name} Trend", f"""VAR C = {cy}
VAR P = {py}
VAR Chg = {chg}
RETURN
    IF (
        ISINSCOPE ( Dim_Bank[Bank_Name] ),
        SWITCH (
            TRUE (),
            ISBLANK ( C ) && ISBLANK ( P ), BLANK (),
            ISBLANK ( P ), "● new",
            ISBLANK ( C ), "● none",
            Chg > 0, {txt_up},
            Chg < 0, {txt_dn},
            "► flat"
        )
    )""", None, L)
    add(f"LT {name} Trend Colour", f"""VAR C = {cy}
VAR P = {py}
VAR Chg = {chg}
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( C ) || ISBLANK ( P ), "#8A8A8A",
        Chg > 0, "{up}",
        Chg < 0, "{down}",
        "#8A8A8A"
    )""", None, L)


trend("Penalties", "[KPI Penalties CY]", "[KPI Penalties PY]", up_good=False)
trend("Outstanding", "[KPI Outstanding CY]", "[KPI Outstanding PY]", up_good=False)
trend("Rate", "[KPI Coll Rate CY]", "[KPI Coll Rate PY]", up_good=True, pp=True)

# Category chips: text colour + soft background per bank category
CATS = {
    "Commercial - International": ("#234B83", "#E3ECF8"),
    "Commercial - National": ("#5B3A7A", "#EFE3F7"),
    "Commercial - Regional": ("#145236", "#E3F1EA"),
    "Merchant": ("#7A5208", "#FFF2DA"),
    "Non-Interest": ("#8A1F4E", "#FCE4EC"),
}
add("LT Category Colour", "SWITCH ( SELECTEDVALUE ( Dim_Bank[Category] ), "
    + ", ".join(f'"{k}", "{v[0]}"' for k, v in CATS.items()) + ', "#1B2B3A" )', None, L)
add("LT Category Back", "SWITCH ( SELECTEDVALUE ( Dim_Bank[Category] ), "
    + ", ".join(f'"{k}", "{v[1]}"' for k, v in CATS.items()) + ', "#FFFFFF" )', None, L)
add("Penalties Not Invoiced",
    "VAR Gap = [Total Penalties Logged] - [Total Invoiced] RETURN IF ( Gap > 0, Gap )",
    "₦#,0", H)
add("Recovered on Invoices", "[Total Invoiced] - [Outstanding Balance]", "₦#,0", H)

add("Bank Risk Colour", f"""VAR P = [Total Penalties Logged]
VAR O = [Outstanding Balance]
VAR AvgP = AVERAGEX ( ALLSELECTED ( Dim_Bank[Bank_Name] ), [Total Penalties Logged] )
VAR AvgO = AVERAGEX ( ALLSELECTED ( Dim_Bank[Bank_Name] ), [Outstanding Balance] )
RETURN
    SWITCH (
        TRUE (),
        P >= AvgP && O >= AvgO, "#D14D84",
        P >= AvgP || O >= AvgO, "#C98A1B",
        "#A3ACA8"
    )""", None, H)

add("State Shade", """VAR C = [Total Cases]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( SELECTEDVALUE ( Dim_Bank[HQ_State] ) ), "#C9D6CF",
        C >= 20, "#0F3D2A",
        C >= 12, "#1F6B4A",
        C >= 8, "#1F7A54",
        "#A3ACA8"
    )""", None, H)

# Dynamic subtitles
add("Sub Breach", """VAR T2 = TOPN ( 2, VALUES ( Fact_Cases[Breach_Short] ), [Total Penalties Logged], DESC )
VAR Share = DIVIDE ( SUMX ( T2, [Total Penalties Logged] ), [Total Penalties Logged] )
RETURN
    CONCATENATEX ( T2, Fact_Cases[Breach_Short], " & ", [Total Penalties Logged], DESC )
        & " drive " & FORMAT ( Share, "0%" ) & " of all penalties"
""", None, H)

add("Sub Category Rate", """VAR Cats = FILTER ( VALUES ( Dim_Bank[Category] ), NOT ISBLANK ( [Collection Rate] ) )
VAR Lo = TOPN ( 1, Cats, [Collection Rate], ASC )
VAR Hi = TOPN ( 1, Cats, [Collection Rate], DESC )
RETURN
    MAXX ( Lo, Dim_Bank[Category] ) & " lags at " & FORMAT ( MAXX ( Lo, [Collection Rate] ), "0%" )
        & " vs " & FORMAT ( MAXX ( Hi, [Collection Rate] ), "0%" ) & " for " & MAXX ( Hi, Dim_Bank[Category] )""", None, H)

add("Sub Case Status",
    '"' + "Open (pending, in progress or appealed): " + '" & FORMAT ( DIVIDE ( [Open Cases], [Total Cases] ), "0%" ) & " of cases"',
    None, H)

add("Sub Leakage", """VAR NotInv = [Total Penalties Logged] - [Total Invoiced]
RETURN
    "₦" & FORMAT ( NotInv / 1e6, "#,0" ) & "M never invoiced  ·  ₦"
        & FORMAT ( [Outstanding Balance] / 1e6, "#,0" ) & "M invoiced but unpaid"
""", None, H)

add("Sub Outstanding Banks", """VAR T4 = TOPN ( 4, VALUES ( Dim_Bank[Bank_Name] ), [Outstanding Balance], DESC )
VAR AllBanks = CALCULATE ( [Outstanding Balance], REMOVEFILTERS ( Dim_Bank[Bank_Name] ) )  -- ignore the chart's top-10 filter
RETURN
    "Top 4 banks hold " & FORMAT ( DIVIDE ( SUMX ( T4, [Outstanding Balance] ), AllBanks ), "0%" )
        & " of the unpaid balance (top 10 shown)"
""", None, H)

add("Sub Channel", """VAR T1 = TOPN ( 1, VALUES ( Fact_Payments[Channel] ), [Total Collected], DESC )
RETURN
    MAXX ( T1, Fact_Payments[Channel] ) & " carries " & FORMAT ( DIVIDE ( MAXX ( T1, [Total Collected] ), [Total Collected] ), "0%" )
        & " of all collections"
""", None, H)

add("Sub Unpaid", """VAR U = CALCULATE ( [Total Invoiced], Fact_Invoices[Payment_Status] = "Unpaid" )
RETURN "₦" & FORMAT ( U / 1e6, "#,0" ) & "M sits in invoices with no payment at all"
""", None, H)

add("Sub State", """VAR T1 = TOPN ( 1, FILTER ( VALUES ( Dim_Bank[HQ_State] ), NOT ISBLANK ( Dim_Bank[HQ_State] ) ), [Total Cases], DESC )
RETURN
    MAXX ( T1, Dim_Bank[HQ_State] ) & "-based banks: " & FORMAT ( DIVIDE ( MAXX ( T1, [Total Cases] ), [Total Cases] ), "0%" )
        & " of cases  ·  grey = licence not in bank register"
""", None, H)

add("Sub Risk Map",
    '"Red = above-average penalties AND unpaid balance  ·  amber = one of the two  ·  bubble = cases"',
    None, H)


# ------------------------------------------------------------ write TMDL
def block(name, expr, fmt, folder):
    lines = expr.split("\n")
    out = []
    if len(lines) == 1:
        out.append(f"\tmeasure '{name}' = {lines[0]}")
    else:
        out.append(f"\tmeasure '{name}' =")
        out += [f"\t\t\t{l}" for l in lines]
    if fmt:
        out.append(f"\t\tformatString: {fmt}")
    out.append(f"\t\tdisplayFolder: {folder}")
    return "\n".join(out) + "\n\n"


raw = TMDL.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
text = raw.replace("\r\n", "\n")

# Split the table body into top-level members (each starts at a line with exactly one tab
# followed by a keyword or a /// description). Drop members in folders this script owns.
lines = text.split("\n")
starts = []
for i, l in enumerate(lines):
    if re.match(r"^\t(measure |column |partition |hierarchy |annotation |calculationGroup)", l):
        j = i
        while j > 0 and lines[j - 1].startswith("\t///"):  # keep /// descriptions with their member
            j -= 1
        starts.append(j)
chunks, head = [], "\n".join(lines[:starts[0]]) + "\n"
for a, b in zip(starts, starts[1:] + [len(lines)]):
    chunks.append("\n".join(lines[a:b]) + ("\n" if b < len(lines) else ""))
kept = [c for c in chunks
        if not any(re.search(rf"^\t\tdisplayFolder: {re.escape(f)}\s*$", c, re.M) for f in OWNED)]
removed = len(chunks) - len(kept)

new_block = "".join(block(*m) for m in measures)
out, inserted = [], False
for c in kept:
    if not inserted and c.startswith("\tcolumn "):
        out.append(new_block)
        inserted = True
    out.append(c)
if not inserted:
    raise SystemExit("no 'column' member found to insert before")

result = head + "".join(out)
TMDL.write_bytes(result.replace("\n", nl).encode("utf-8"))
print(f"removed {removed} old members, wrote {len(measures)} measures")
