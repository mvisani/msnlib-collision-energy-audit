#!/usr/bin/env python3
"""Measured HCD voltage vs precursor m/z, colored by NCE setting (SVG, stdlib only, linear axes).

Per NCE: dashed line = NCE * m/z / 500, solid line = global M2 fit V = a + NCE*(b + c*mz).

Usage: python plot_ce_vs_mz.py [SCANS_TSV] [OUT_SVG]
Defaults: results/scans.tsv -> results/ce_vs_mz.svg
"""
import sys

from fit_collision_energy import load, lstsq
from plot_collision_energy import CURVE_COLORS

W, H, L, R, T, B = 760, 600, 70, 130, 40, 60


def main(src, out):
    rows = load(src)
    a, b, c = lstsq([[1, nce, nce * mz] for mz, nce, _, _ in rows], [v for _, _, v, _ in rows])
    nces = sorted({nce for _, nce, _, _ in rows})
    col = {n: CURVE_COLORS[i % len(CURVE_COLORS)] for i, n in enumerate(nces)}
    mz_range = {}
    for mz, nce, _, _ in rows:
        lo, hi = mz_range.get(nce, (mz, mz))
        mz_range[nce] = (min(lo, mz), max(hi, mz))
    xmax = 200 * -(-max(mz for mz, *_ in rows) // 200)
    ymax = 20 * -(-max(v for _, _, v, _ in rows) // 20)

    def sx(mz):
        return L + mz / xmax * (W - L - R)

    def sy(v):
        return H - B - v / ymax * (H - T - B)

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="13">',
         f'<rect x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="white" stroke="#888"/>']
    for x in range(0, int(xmax) + 1, 200):
        s.append(f'<line x1="{sx(x):.1f}" y1="{T}" x2="{sx(x):.1f}" y2="{H - B}" stroke="#eee"/>'
                 f'<text x="{sx(x):.1f}" y="{H - B + 18}" text-anchor="middle">{x}</text>')
    for y in range(0, int(ymax) + 1, 20):
        s.append(f'<line x1="{L}" y1="{sy(y):.1f}" x2="{W - R}" y2="{sy(y):.1f}" stroke="#eee"/>'
                 f'<text x="{L - 8}" y="{sy(y) + 4:.1f}" text-anchor="end">{y}</text>')
    # rare settings last so they stay visible
    s.append('<g fill-opacity="0.45">')
    counts = {n: sum(1 for r in rows if r[1] == n) for n in nces}
    for mz, nce, v, _ in sorted(rows, key=lambda r: -counts[r[1]]):
        s.append(f'<circle cx="{sx(mz):.1f}" cy="{sy(v):.1f}" r="2" fill="{col[nce]}"/>')
    s.append("</g>")
    for n in nces:
        lo, hi = mz_range[n]
        top = min(hi, ymax * 500 / n)  # clip the formula line at the plot top
        s.append(f'<line x1="{sx(lo):.1f}" y1="{sy(n * lo / 500):.1f}" x2="{sx(top):.1f}" y2="{sy(n * top / 500):.1f}" '
                 f'stroke="{col[n]}" stroke-width="1.5" stroke-dasharray="6 4"/>'
                 f'<line x1="{sx(lo):.1f}" y1="{sy(a + n * (b + c * lo)):.1f}" x2="{sx(hi):.1f}" '
                 f'y2="{sy(a + n * (b + c * hi)):.1f}" stroke="{col[n]}" stroke-width="2"/>')
    # legend
    lx = W - R + 15
    for i, n in enumerate(nces):
        y = T + 20 + i * 18
        s.append(f'<circle cx="{lx + 5}" cy="{y - 4}" r="4" fill="{col[n]}"/><text x="{lx + 15}" y="{y}">NCE {n:g}</text>')
    y = T + 30 + len(nces) * 18
    s.append(f'<line x1="{lx}" y1="{y}" x2="{lx + 22}" y2="{y}" stroke="#333" stroke-dasharray="6 4"/>'
             f'<text x="{lx + 26}" y="{y + 4}" font-size="11">NCE·m/z/500</text>'
             f'<line x1="{lx}" y1="{y + 18}" x2="{lx + 22}" y2="{y + 18}" stroke="#333" stroke-width="2"/>'
             f'<text x="{lx + 26}" y="{y + 22}" font-size="11">M2 fit</text>'
             f'<text x="{L}" y="{H - 2}" font-size="11">M2: V = {a:.2f} + NCE·({b:.4f} + {c:.6f}·m/z)</text>')
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 22}" text-anchor="middle">precursor m/z</text>'
             f'<text transform="translate(20 {(T + H - B) / 2}) rotate(-90)" text-anchor="middle">'
             'measured HCD Energy V (V)</text>'
             f'<text x="{L}" y="25">Applied HCD voltage vs precursor m/z ({len(rows)} scans)</text></svg>')
    with open(out, "w") as f:
        f.write("\n".join(s))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/scans.tsv",
         sys.argv[2] if len(sys.argv) > 2 else "results/ce_vs_mz.svg")
