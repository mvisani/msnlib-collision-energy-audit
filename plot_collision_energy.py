#!/usr/bin/env python3
"""Scatter of measured HCD voltage vs NCE * m/z / DIVISOR, colored by precursor m/z (SVG, stdlib only).

DIVISOR is 500 for the textbook NCE conversion (default) or 100 for NCE = CE / (m/z) * 100.
Overlays the global M2 fit from fit_collision_energy.py, V = a + NCE*(b + c*mz), as one curve
per NCE setting, drawn over the m/z range observed at that setting.

Usage: python plot_collision_energy.py [SCANS_TSV] [OUT_SVG] [DIVISOR]
Defaults: results/scans.tsv -> results/measured_vs_formula.svg, DIVISOR 500
"""
import math
import sys

from fit_collision_energy import load, lstsq

W, H, L, R, T, B = 760, 600, 70, 150, 40, 60  # canvas and margins
VMIN = 2  # volts, both axes, log scale; VMAX is set from the data in main()
MZMIN, MZMAX = 80, 1500  # color scale, log
# viridis stops
STOPS = [(68, 1, 84), (59, 82, 139), (33, 145, 140), (94, 201, 98), (253, 231, 37)]
CURVE_COLORS = ["#e41a1c", "#ff7f00", "#a65628", "#f781bf", "#984ea3", "#000000", "#377eb8"]


def color(mz):
    t = (math.log(mz) - math.log(MZMIN)) / (math.log(MZMAX) - math.log(MZMIN))
    t = min(max(t, 0.0), 1.0) * (len(STOPS) - 1)
    i = min(int(t), len(STOPS) - 2)
    f = t - i
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * f) for a, b in zip(STOPS[i], STOPS[i + 1]))


def sx(v):
    return L + (math.log(v) - math.log(VMIN)) / (math.log(VMAX) - math.log(VMIN)) * (W - L - R)


def sy(v):
    return H - B - (math.log(v) - math.log(VMIN)) / (math.log(VMAX) - math.log(VMIN)) * (H - T - B)


def main(src, out, divisor):
    global VMAX
    rows = load(src)
    pts = sorted(((nce * mz / divisor, v, mz) for mz, nce, v, _ in rows), key=lambda p: p[2])  # high m/z on top
    VMAX = next(t for t in (200, 500, 1000, 2000) if t >= max(max(p, v) for p, v, _ in pts))
    a, b, c = lstsq([[1, nce, nce * mz] for mz, nce, _, _ in rows], [v for _, _, v, _ in rows])
    mz_range = {}
    for mz, nce, _, _ in rows:
        lo, hi = mz_range.get(nce, (mz, mz))
        mz_range[nce] = (min(lo, mz), max(hi, mz))

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="13">',
         f'<rect x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="white" stroke="#888"/>']
    for d in (t for t in (2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000) if t <= VMAX):
        x, y = sx(d), sy(d)
        s.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{H - B}" stroke="#eee"/>'
                 f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" y2="{y:.1f}" stroke="#eee"/>'
                 f'<text x="{x:.1f}" y="{H - B + 18}" text-anchor="middle">{d}</text>'
                 f'<text x="{L - 8}" y="{y + 4:.1f}" text-anchor="end">{d}</text>')
    s.append("<g fill-opacity=\"0.55\">")
    for p, v, mz in pts:
        s.append(f'<circle cx="{sx(p):.1f}" cy="{sy(v):.1f}" r="2" fill="{color(mz)}"/>')
    s.append("</g>")
    s.append(f'<line x1="{sx(VMIN):.1f}" y1="{sy(VMIN):.1f}" x2="{sx(VMAX):.1f}" y2="{sy(VMAX):.1f}" '
             'stroke="#d00" stroke-dasharray="6 4" stroke-width="1.5"/>'
             f'<text x="{sx(VMAX * 0.6):.1f}" y="{sy(VMAX * 0.75):.1f}" fill="#d00" text-anchor="end">y = x</text>')
    # M2 curves: for fixed NCE, x = NCE*mz/divisor and V = a + NCE*(b + c*mz)
    for k, (nce, (lo, hi)) in enumerate(sorted(mz_range.items())):
        col = CURVE_COLORS[k % len(CURVE_COLORS)]
        xy = []
        for i in range(41):
            mz = lo * (hi / lo) ** (i / 40)
            xy.append(f"{sx(nce * mz / divisor):.1f},{sy(a + nce * (b + c * mz)):.1f}")
        s.append(f'<polyline points="{" ".join(xy)}" fill="none" stroke="{col}" stroke-width="2"/>')
        ly = T + 20 + k * 17
        s.append(f'<line x1="{L + 10}" y1="{ly - 4}" x2="{L + 30}" y2="{ly - 4}" stroke="{col}" stroke-width="2"/>'
                 f'<text x="{L + 36}" y="{ly}">M2, NCE {nce:g}</text>')
    s.append(f'<text x="{L + 10}" y="{T + 20 + len(mz_range) * 17}" font-size="11">'
             f'V = {a:.2f} + NCE·({b:.4f} + {c:.6f}·m/z)</text>')
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 15}" text-anchor="middle">NCE × m/z / {divisor:g} (V, log)</text>'
             f'<text transform="translate(20 {(T + H - B) / 2}) rotate(-90)" text-anchor="middle">'
             'measured HCD Energy V (V, log)</text>'
             f'<text x="{L}" y="25">Applied HCD voltage vs NCE × m/z / {divisor:g} ({len(pts)} scans)</text>')
    # color bar
    cx, top, bot = W - R + 30, T + 20, H - B - 20
    n = 60
    for i in range(n):
        y0 = bot - (i + 1) * (bot - top) / n
        mz = math.exp(math.log(MZMIN) + (i + 0.5) / n * (math.log(MZMAX) - math.log(MZMIN)))
        s.append(f'<rect x="{cx}" y="{y0:.1f}" width="18" height="{(bot - top) / n + 0.5:.1f}" fill="{color(mz)}"/>')
    for mz in (100, 200, 500, 1000, 1500):
        y = bot - (math.log(mz) - math.log(MZMIN)) / (math.log(MZMAX) - math.log(MZMIN)) * (bot - top)
        s.append(f'<text x="{cx + 24}" y="{y + 4:.1f}">{mz}</text>')
    s.append(f'<text x="{cx}" y="{top - 8}">precursor m/z</text></svg>')
    with open(out, "w") as f:
        f.write("\n".join(s))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/scans.tsv",
         sys.argv[2] if len(sys.argv) > 2 else "results/measured_vs_formula.svg",
         float(sys.argv[3]) if len(sys.argv) > 3 else 500)
