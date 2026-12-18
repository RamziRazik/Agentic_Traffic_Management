"""Builds the results chart for the report from backend/results/evaluation.md.

Run:  backend\\.venv\\Scripts\\python.exe docs\\report_src\\make_figures.py
Writes docs/report_src/fig_results.svg (average wait, fixed-time vs adaptive, per scenario).
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parents[1] / "backend" / "results" / "evaluation.md"

FIXED, ADAPTIVE = "#f47230", "#257de0"     # categorical slots 2 and 1 (validated pair)
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SHORT = {"Normal": "Normal", "Peak hour": "Peak hour", "Uneven": "Uneven side road", "Incident": "Incident (lane blocked)"}


def read_rows():
    rows = []
    for line in EVAL.read_text(encoding="utf8").splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) > 4 and re.match(r"^-?\d", cells[1]):
            name = cells[0].split(" (")[0]
            rows.append((SHORT.get(name, name), float(cells[1]), float(cells[2]), cells[3]))
    return rows


def bar(x, y0, w, h, color):
    """Bar with a 3 px rounded top, square on the baseline."""
    r = min(3, h)
    return (f'<path d="M{x},{y0} V{y0 - h + r} Q{x},{y0 - h} {x + r},{y0 - h} H{x + w - r} '
            f'Q{x + w},{y0 - h} {x + w},{y0 - h + r} V{y0} Z" fill="{color}"/>')


def main():
    rows = read_rows()
    W, H = 700, 250
    left, right, top, base = 46, 690, 34, 205
    vmax = 140
    scale = (base - top) / vmax
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Arial, Helvetica, sans-serif">']
    # legend (two series)
    out.append(f'<rect x="{left}" y="6" width="10" height="10" rx="2" fill="{FIXED}"/>'
               f'<text x="{left + 15}" y="15" font-size="11" fill="{TEXT}">Fixed-time (30 s / 30 s)</text>'
               f'<rect x="{left + 170}" y="6" width="10" height="10" rx="2" fill="{ADAPTIVE}"/>'
               f'<text x="{left + 185}" y="15" font-size="11" fill="{TEXT}">Adaptive (three cooperating agents)</text>')
    for v in range(0, vmax + 1, 20):
        y = base - v * scale
        out.append(f'<line x1="{left}" x2="{right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>'
                   f'<text x="{left - 6}" y="{y + 4:.1f}" font-size="10" fill="{MUTED}" text-anchor="end">{v}</text>')
    out.append(f'<text x="12" y="{(top + base) / 2}" font-size="10" fill="{MUTED}" text-anchor="middle" '
               f'transform="rotate(-90 12 {(top + base) / 2})">average wait per vehicle (s)</text>')
    group = (right - left) / len(rows)
    bw = 46
    for i, (name, fixed, adaptive, change) in enumerate(rows):
        cx = left + group * (i + 0.5)
        for x, value, color in ((cx - bw - 1, fixed, FIXED), (cx + 1, adaptive, ADAPTIVE)):
            h = value * scale
            out.append(bar(x, base, bw, h, color))
            out.append(f'<text x="{x + bw / 2}" y="{base - h - 4:.1f}" font-size="10" fill="{TEXT}" '
                       f'text-anchor="middle">{value:g}</text>')
        out.append(f'<text x="{cx}" y="{base + 16}" font-size="11" fill="{TEXT}" text-anchor="middle">{name}</text>'
                   f'<text x="{cx}" y="{base + 30}" font-size="10.5" fill="{TEXT}" font-weight="bold" '
                   f'text-anchor="middle">{change.replace("-", "−")}</text>')
    out.append(f'<line x1="{left}" x2="{right}" y1="{base}" y2="{base}" stroke="#999" stroke-width="1"/>')
    out.append("</svg>")
    (HERE / "fig_results.svg").write_text("\n".join(out), encoding="utf8")
    print("wrote fig_results.svg:", [(r[0], r[1], r[2], r[3]) for r in rows])


if __name__ == "__main__":
    main()
