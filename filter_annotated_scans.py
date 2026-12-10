#!/usr/bin/env python3
"""Keep only the raw scans that contributed to an annotated MSnLib spectrum.

The reference is the MSnLib v8 MS2 table in MassSpecGym format (Zenodo 10.5281/zenodo.23492315,
msnlib_ms2.parquet). Every row there passed SMILES/formula/adduct/peak validation, i.e. the spectrum
belongs to a real molecule. Its `usi` and `source_scan_usi` columns list the raw scans each spectrum
came from as mzspec USIs (`mzspec:MSV...:<raw file stem>:<scans>`, scans like `176`, `176-199` or
`218-251,401-412`). Merged spectra (ALL_ENERGIES, ALL_MSN_TO_PSEUDO_MS2, ...) contribute all their
scans, so MS3+ scans of an annotated precursor tree are kept too.

Requires the duckdb CLI to read the Parquet file.

Usage: python filter_annotated_scans.py PARQUET [SCANS_TSV] [OUT_TSV]
Defaults: results/scans.tsv -> results/scans_annotated.tsv
"""
import csv
import re
import subprocess
import sys

USI = re.compile(r"mzspec:[^:]+:([^:\s,\]]+):(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)")


def annotated_scans(parquet, stems):
    """(file stem, scan) pairs referenced by any spectrum, restricted to `stems`."""
    sql = f"SELECT concat_ws(' ', usi, source_scan_usi) FROM read_parquet('{parquet}')"
    out = subprocess.run(["duckdb", "-csv", "-noheader", "-c", sql],
                         check=True, capture_output=True, text=True).stdout
    keep = set()
    for stem, spec in USI.findall(out):
        if stem not in stems:
            continue
        for part in spec.split(","):
            lo, _, hi = part.partition("-")
            keep.update((stem, s) for s in range(int(lo), int(hi or lo) + 1))
    return keep


def main(parquet, src, out):
    with open(src, newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        fields, rows = reader.fieldnames, list(reader)
    stems = {r["file"].removesuffix(".raw") for r in rows}
    keep = annotated_scans(parquet, stems)
    kept = [r for r in rows if (r["file"].removesuffix(".raw"), int(r["scan"])) in keep]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(kept)
    per_file = {}
    for r in kept:
        per_file[r["file"]] = per_file.get(r["file"], 0) + 1
    print(f"{len(kept)} of {len(rows)} HCD scans kept; "
          f"{len(per_file)} of {len(stems)} files have annotated scans", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1],
         sys.argv[2] if len(sys.argv) > 2 else "results/scans.tsv",
         sys.argv[3] if len(sys.argv) > 3 else "results/scans_annotated.tsv")
