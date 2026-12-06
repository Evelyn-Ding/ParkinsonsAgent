"""Format the locally saved voice sessions for a clinical conversation."""

from datetime import date
from html import escape

FEATURE_DISPLAY = (
    ("median_f0", "Median pitch", "Hz", 1, 1),
    ("f0_iqr", "Pitch spread", "Hz", 1, 1),
    ("duration", "Analyzed duration", "s", 1, 1),
    ("median_rms", "Median recording level", "relative RMS", 3, 1),
    ("rms_iqr", "Recording level spread", "relative RMS", 3, 1),
    ("median_periodicity", "Median periodicity", "%", 1, 100),
    ("voiced_fraction", "Voiced frames", "%", 1, 100),
)

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Voice tracking report</title>
<style>
body {background:#eef3ef;color:#192d29;font:1rem/1.5 system-ui;margin:0}
main {max-width:54rem;margin:4vh auto;padding:clamp(1rem,5vw,3rem);box-sizing:border-box;
      background:white;border:1px solid #cfdcd4;border-radius:1rem}
h1 {font-size:clamp(1.8rem,5vw,2.8rem);line-height:1.1;margin-bottom:.5rem}
h2 {font-size:1.25rem;margin:1.6rem 0 .5rem}
nav {display:flex;align-items:center;gap:1rem;flex-wrap:wrap}
a {color:#21564c}
button {background:#21564c;color:#fff;border:0;border-radius:.4rem;padding:.6rem .9rem;font:inherit}
.summary {padding:.9rem 1rem;border-left:.25rem solid #21564c;background:#eef3ef;margin:1.2rem 0}
.summary p {margin:.3rem 0}
.table-wrap {overflow-x:auto}
table {border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td {text-align:left;padding:.45rem;border-bottom:1px solid #cfdcd4}
td {white-space:nowrap}
.note {color:#435b55}
@media print {
  body {background:#fff;color:#000;font-size:10pt}
  main {margin:0;padding:0;max-width:none;border:0}
  nav {display:none}
  table {break-inside:auto}
  tr {break-inside:avoid}
  h2 {break-after:avoid}
  thead {display:table-header-group}
}
</style>
<main>
<nav aria-label="Report actions">
<a href="/">Back to voice tracker</a>
PRINT_CONTROL
</nav>
<h1>Voice tracking report</h1>
REPORT_BODY
</main>
</html>
"""


def display_date(value):
    day = date.fromisoformat(value)
    return f"{day:%b} {day.day}, {day.year}"


def table(headers, rows):
    heading = "".join(f'<th scope="col">{escape(value)}</th>' for value in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(value)}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return f'<div class="table-wrap"><table><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table></div>'


def measurement(value, feature):
    _, _, unit, decimals, multiplier = feature
    return f"{value * multiplier:.{decimals}f} {unit}"


def subtotal(session):
    value = session["estimated_subtotal"]
    return f"{value:.1f} / 40" if value is not None else "Unavailable"


def render_report(sessions):
    if not sessions:
        return PAGE.replace("PRINT_CONTROL", "").replace(
            "REPORT_BODY", "<p>Analyze a recording in the voice tracker to create a report.</p>"
        )
    first, latest = sessions[0], sessions[-1]
    first_date = display_date(first["session_date"])
    latest_date = display_date(latest["session_date"])
    count = len(sessions)
    summary = f"<p>{count} saved {'session' if count == 1 else 'sessions'}"
    summary += f" on {latest_date}.</p>" if first_date == latest_date else f" from {first_date} through {latest_date}.</p>"
    summary += f'<div class="summary"><p><strong>Latest median pitch</strong> {measurement(latest["median_f0"], FEATURE_DISPLAY[0])}</p>'
    summary += f'<p><strong>Latest estimated survey subtotal</strong> {subtotal(latest)}</p></div>'

    detail = []
    for feature in FEATURE_DISPLAY:
        key, label, unit, decimals, multiplier = feature
        row = [label, measurement(latest[key], feature)]
        if count > 1:
            delta = (latest[key] - first[key]) * multiplier
            change_unit = "percentage points" if unit == "%" else unit
            change = round(delta, decimals)
            formatted = f"{change:+.{decimals}f}" if change else f"{0:.{decimals}f}"
            row += [measurement(first[key], feature), f"{formatted} {change_unit}"]
        detail.append(row)
    headings = ["Voice feature", "Latest"]
    if count > 1:
        headings += ["First", "Change from first"]
    history = [
        [display_date(s["session_date"]), measurement(s["median_f0"], FEATURE_DISPLAY[0]),
         measurement(s["f0_iqr"], FEATURE_DISPLAY[1]), subtotal(s)]
        for s in sessions
    ]

    body = summary + "<h2>Voice measurements</h2>" + table(headings, detail)
    body += "<h2>Session history</h2>" + table(
        ("Date", "Median pitch", "Pitch spread", "Estimated survey subtotal"), history
    )
    body += """
<h2>About these measurements</h2>
<p class="note">The voice features come from a sustained vowel. Microphone placement, room noise,
and speaking effort can affect the readings. The optional score estimates a research subtotal
from ten self-reported MDS-UPDRS Part II items. It can be discussed alongside clinical assessment
and the patient’s own observations.</p>
"""
    print_button = '<button type="button" onclick="window.print()">Print or save as PDF</button>'
    return PAGE.replace("PRINT_CONTROL", print_button).replace("REPORT_BODY", body)
