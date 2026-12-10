#!/usr/bin/env python3
"""Fit applied HCD voltage against NCE setting and precursor m/z.

Input: per-scan TSV from `./run.sh DATA_DIR --scans` (default results/scans.tsv).
Compares the trailer "HCD Energy V" (applied volts) with:
  M0  V = NCE * m/z / 500                  (textbook NCE conversion, no free parameters)
  M0' V = NCE * m/z / 100                  (NCE = CE / (m/z) * 100, no free parameters)
  M1  V = k * NCE * m/z / 500              (fitted scale)
  M2  V = a + NCE * (b + c * m/z)          (fitted offset + affine m/z dependence)
M1 and M2 are fitted on all scans, per precursor charge (0 = undetermined), per MS stage,
and per charge within MS2.
m/z is the activated ion's precursor m/z from the scan event (MS3+: the last stage).
Also prints residuals of the all-scan M2 fit by MS stage and m/z bin.

Usage: python fit_collision_energy.py [SCANS_TSV]
"""
import csv
import statistics
import sys
from collections import defaultdict

MZ_BINS = [(0, 200), (200, 400), (400, 600), (600, 800), (800, 1000), (1000, 2000)]
STAGE_MZ_BINS = [(0, 200), (200, 400), (400, 600), (600, 2000)]


def load(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            mz, nce, v = float(r["precursor_mz"]), float(r["setting"]), float(r["volts"])
            if mz > 0 and nce > 0 and v > 0:  # NaN compares False and is dropped too
                rows.append((mz, nce, v, int(r["charge"]), int(r["ms_order"])))
    return rows


def lstsq(X, y):
    """Least squares via normal equations (k <= 3, well conditioned here)."""
    k = len(X[0])
    A = [[sum(x[i] * x[j] for x in X) for j in range(k)] + [sum(x[i] * t for x, t in zip(X, y))]
         for i in range(k)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(A[r][i]))
        A[i], A[p] = A[p], A[i]
        for r in range(k):
            if r != i:
                f = A[r][i] / A[i][i]
                A[r] = [a - f * b for a, b in zip(A[r], A[i])]
    return [A[i][k] / A[i][i] for i in range(k)]


def m0(rows):
    return None, [nce * mz / 500 for mz, nce, *_ in rows]


def m0_100(rows):
    return None, [nce * mz / 100 for mz, nce, *_ in rows]


def m1(rows):
    (k,) = lstsq([[nce * mz / 500] for mz, nce, *_ in rows], [v for _, _, v, *_ in rows])
    return f"k={k:.4f}", [k * nce * mz / 500 for mz, nce, *_ in rows]


def m2(rows):
    a, b, c = lstsq([[1, nce, nce * mz] for mz, nce, *_ in rows], [v for _, _, v, *_ in rows])
    return f"a={a:.3f} b={b:.4f} c={c:.6f}", [a + nce * (b + c * mz) for mz, nce, *_ in rows]


def stats(rows, pred):
    err = [p - v for (_, _, v, *_), p in zip(rows, pred)]
    rel = [abs(e) / v for e, (_, _, v, *_) in zip(err, rows)]
    rmse = (sum(e * e for e in err) / len(err)) ** 0.5
    return f"rmse={rmse:6.2f} V  max|err|={max(map(abs, err)):6.2f} V  median|rel|={statistics.median(rel):6.1%}"


def main(path):
    rows = load(path)
    by_z, by_stage = defaultdict(list), defaultdict(list)
    for r in rows:
        by_z[r[3]].append(r)
        by_stage[r[4]].append(r)
    by_ms2_z = defaultdict(list)
    for r in by_stage[2]:
        by_ms2_z[r[3]].append(r)
    groups = ([("all", rows)] + [(f"z={z}", g) for z, g in sorted(by_z.items()) if len(g) >= 10]
              + [(f"MS{o}", g) for o, g in sorted(by_stage.items()) if len(g) >= 10]
              + [(f"MS2 z={z}", g) for z, g in sorted(by_ms2_z.items()) if len(g) >= 10])

    print(f"# {len(rows)} HCD scans from {path}\n")
    for name, model in (("M0 V = NCE*mz/500", m0), ("M0' V = NCE*mz/100", m0_100),
                        ("M1 V = k*NCE*mz/500", m1), ("M2 V = a + NCE*(b + c*mz)", m2)):
        print(name)
        for label, g in groups:
            params, pred = model(g)
            print(f"  {label:8} n={len(g):5}  {stats(g, pred)}" + (f"  {params}" if params else ""))
        print()

    print("Measured V / (NCE*mz/500), median [min-max], by m/z bin and NCE (all charges)")
    ratios = defaultdict(list)
    for mz, nce, v, *_ in rows:
        b = next(b for b in MZ_BINS if b[0] <= mz < b[1])
        ratios[b, nce].append(v / (nce * mz / 500))
    nces = sorted({nce for _, nce, *_ in rows})
    print("  m/z        " + "".join(f"{f'NCE {n:g}':>20}" for n in nces))
    for b in MZ_BINS:
        cells = []
        for n in nces:
            x = ratios.get((b, n))
            cells.append(f"{statistics.median(x):.2f} [{min(x):.2f}-{max(x):.2f}]" if x and len(x) >= 3 else "-")
        print(f"  {b[0]:4}-{b[1]:<5} " + "".join(f"{c:>20}" for c in cells))

    print("\nResiduals of the all-scan M2 fit (measured - predicted, V), by MS stage and m/z bin")
    _, pred = m2(rows)
    res = defaultdict(list)
    for (mz, _, v, _, order), p in zip(rows, pred):
        b = next(b for b in STAGE_MZ_BINS if b[0] <= mz < b[1])
        res[order, b].append(v - p)
    print(f"  {'stage':5} {'m/z':9} {'n':>5} {'median':>7} {'IQR':>6} {'p5':>7} {'p95':>7}")
    for (order, b), x in sorted(res.items()):
        if len(x) < 10:
            continue
        x.sort()
        n = len(x)
        print(f"  MS{order:<3} {b[0]:4}-{b[1]:<4} {n:5} {statistics.median(x):+7.2f} "
              f"{x[n * 3 // 4] - x[n // 4]:6.2f} {x[n // 20]:+7.2f} {x[n * 19 // 20]:+7.2f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/scans.tsv")
