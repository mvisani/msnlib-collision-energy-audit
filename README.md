# MSnLib collision-energy audit

Question: were the MSnLib raw files ([MSnLib preprint](https://doi.org/10.26434/chemrxiv-2024-l1tqh-v2)) acquired with an **absolute collision energy (eV)** or with Thermo **normalized collision energy (NCE, %)**?

**Answer: NCE.** Every sampled file, from all 14 raw archives (7 libraries × 2 polarities), was acquired with HCD in normalized mode.

## Evidence

For each `.raw` file, `check_collision_energy.cs` reads three sources with Thermo RawFileReader:

1. **Embedded instrument method**: every MSn scan event says `Collision Energy Type = Normalized`. The settings are Fixed 20/40/60 for MS3+, plus Assisted (stepped) `15,30,45,60,75` for MS2.
2. **Scan filters**: `@hcd20.00`, `@hcd40.00`, …. This is Thermo's NCE notation.
3. **Per-scan trailer**: `HCD Energy:` (the setting) only takes the values {15, 20, 30, 40, 45, 60, 75}. `HCD Energy V:` (the voltage actually applied) changes with precursor m/z and charge. Across all files, the ratio V / setting ranges from 0.52 to 3.80, which is what NCE produces. With absolute eV, the setting and the applied voltage would be the same number.

Example (otavapep, positive):

| Scan | Filter | HCD Energy | HCD Energy V |
|---|---|---|---|
| 3 | `ms2 126.4943@hcd20.00` | 20 | 14.4 |
| 5 | `ms2 126.4943@hcd60.00` | 60 | 31.4 |
| 9 | `ms2 256.9604@hcd20.00` | 20 | 18.3 |
| 11 | `ms2 256.9604@hcd60.00` | 60 | 43.1 |

Full per-file results: [`results/results.tsv`](results/results.tsv). That is 28 files, two per archive (the smallest and the median-sized non-blank `.raw`), from Zenodo records [13785391](https://zenodo.org/records/13785391) (positive) and [13891125](https://zenodo.org/records/13891125) (negative). The instrument is an Orbitrap ID-X in all of them.

## Probable source of the "eV" claim

ThermoRawFileParser and msconvert both write the NCE number into mzML as `MS:1000045 collision energy` with the unit `UO:0000266 electronvolt`. For example, scan 3 above becomes `value="20" unitName="electronvolt"`. Anything that reads the mzML/MGF therefore reports "20 eV" for what was set as 20 % NCE. The applied eV is only available from the raw trailer (`HCD Energy V:`).

## NCE → applied voltage

The textbook conversion `eV = NCE × m/z / 500` does **not** describe these files. `./run.sh data --scans` dumps every HCD scan (precursor m/z of the activated ion, charge, setting, applied V) to [`results/scans.tsv`](results/scans.tsv). [`fit_collision_energy.py`](fit_collision_energy.py) fits it, and the output is in [`results/fit.txt`](results/fit.txt). 13,853 scans:

| Model | RMSE | median \|rel. error\| |
|---|---|---|
| `NCE × m/z / 500` | 15.1 V | 55 % |
| `k × NCE × m/z / 500` (k = 1.44) | 12.0 V | 37 % |
| `a + NCE × (b + c × m/z)` (a = 6.1 V, b = 0.368, c = 0.00116) | 1.9 V | 2.4 % |

Measured/formula is about 2–3× below m/z 200, about 1.5× at m/z 200–400, and within ±10 % only above m/z 600. Above m/z 600 there is a residual NCE trend: about +5 % at NCE 15–20 and −6 % at NCE 60. The applied voltage has a fixed offset of about 6 V, and its NCE slope grows more slowly with m/z than `m/z / 500`. The affine model is empirical and still leaves outliers of up to tens of volts at high m/z and NCE.

![Measured V vs NCE × m/z / 500, colored by m/z, with M2 curves per NCE](results/measured_vs_formula.svg)

The alternative form `NCE = CE / (m/z) × 100`, that is `CE = NCE × m/z / 100`, fits worse. It is 5× the textbook value and overpredicts every scan: measured/formula has a median of 0.45 and a range of 0.14–0.93. The median relative error is 125 % (RMSE 76 V, worst case 933 V), and only 0.08 % of scans fall within ±10 %.

The same data plotted against m/z, with the `/500` formula (dashed) and the M2 fit (solid) for each NCE:

![Measured V vs precursor m/z, colored by NCE, with formula and M2 lines](results/ce_vs_mz.svg)

### By MS stage

The remaining scatter is in MS2, not MS3+. The table fits M2 separately for each stage:

| Stage | n | a (V) | b | c | RMSE |
|---|---|---|---|---|---|
| MS2 | 2008 | 5.80 | 0.243 | 0.00140 | 3.11 V |
| MS3 | 6722 | 6.26 | 0.382 | 0.00108 | 1.22 V |
| MS4 | 4767 | 6.28 | 0.395 | 0.00102 | 0.70 V |
| MS5 | 356 | 6.41 | 0.399 | 0.00096 | 1.02 V |

- **MS3+ fit tightly.** Residuals from the all-scan fit have an interquartile range of 0.65–1.2 V below m/z 400, and the coefficients barely change between stages. Most undetermined-charge scans (92 %) are MS3+, so the missing charge does not add noise.
- **MS2 needs its own coefficients.** Its NCE term is smaller (b = 0.24 vs 0.38–0.40) and its m/z term is steeper. MS2 scans with z = 4–5 get 6–11 V less than the all-scan fit predicts, which suggests a charge correction in MS2 only.
- **The low-m/z ratio spread is the offset, not noise.** Measured/formula = (a + b·NCE + c·NCE·m/z) / (NCE·m/z/500). This ratio grows steeply as m/z falls, so across m/z 80–200 it ranges from about 2 to more than 4× while the volts stay within about 1 V of the fit. MS3+ precursors are fragments at the lowest m/z, so they dominate that bin.

The per-stage residual table is at the end of [`results/fit.txt`](results/fit.txt).

### MS2 by charge

| MS2 charge | n | m/z | a (V) | b | c | RMSE |
|---|---|---|---|---|---|---|
| 0 (undetermined) | 238 | 125–622 | 5.79 | 0.401 | 0.00092 | 0.84 V |
| 1 | 1530 | 117–1905 | 5.90 | 0.223 | 0.00145 | 2.54 V |
| 2 | 200 | 117–1321 | 5.89 | 0.245 | 0.00123 | 1.45 V |
| 4 (8 precursors, one file) | 19 | 524–646 | 5.82 | −0.078 | 0.00133 | 0.02 V |
| 5 (3 precursors, one file) | 14 | 420–423 | 5.80 | 0.290 | 0.00054 | 0.03 V |

- **The offset is the same for every charge.** It stays at 5.8–5.9 V; only the NCE terms change. The z = 4 and z = 5 fits cover only a few precursors in a narrow m/z range from one file. They describe those ions, not a charge law (z = 4 even has a negative b).
- **z = 1 is not affine.** Its own fit leaves a median residual of +2.6 V below m/z 200, −1.8 V at m/z 400–600 and +4.6 V above m/z 1000. Above m/z 1000, measured/(NCE·m/z/500) is 1.00, so the textbook formula holds there.
- **The very high m/z precursors are singly charged.** Of the 45 MS2 scans above m/z 1000, 39 are z = 1. The other 6 are two z = 2 precursors from one negative-mode file, m/z 1047.39 and 1320.93. The largest residuals (+12 to +49 V, m/z 1370–1905) all come from z = 1 ions. The two z = 2 precursors receive less than the formula gives: 0.80–0.94 of `NCE·m/z/500`, against about 1.0 for z = 1 at the same m/z. This fits a charge-dependent reduction, but it rests on two precursors.

### Annotated scans only

Many scans never become a library spectrum: blanks, unmatched features, and precursors that failed validation. To exclude them, `filter_annotated_scans.py` keeps only the raw scans listed in the `usi`/`source_scan_usi` columns of the validated MSnLib v8 MS2 table ([Zenodo 10.5281/zenodo.23492315](https://doi.org/10.5281/zenodo.23492315), `msnlib_ms2.parquet`). Every row of that table passed SMILES, formula, adduct and peak checks. Merged spectra keep all their source scans, so MS3+ scans of annotated precursor trees stay in.

This keeps 5,915 of the 13,853 scans, from 27 of the 28 files (`enammol_5004_B4_negative` has no annotated spectra). Output: [`results/scans_annotated.tsv`](results/scans_annotated.tsv) and [`results/fit_annotated.txt`](results/fit_annotated.txt).

| M2 fit | n | a (V) | b | c | RMSE |
|---|---|---|---|---|---|
| all | 5915 | 6.22 | 0.367 | 0.00117 | 1.68 V |
| MS2 | 714 | 5.89 | 0.207 | 0.00149 | 2.64 V |
| MS2 z = 1 | 672 | 5.91 | 0.200 | 0.00150 | 2.60 V |
| MS2 z = 0 | 42 | 5.78 | 0.387 | 0.00097 | 1.38 V |
| MS3 | 2718 | 6.28 | 0.381 | 0.00110 | 1.03 V |
| MS4 | 2265 | 6.33 | 0.396 | 0.00102 | 0.60 V |
| MS5 | 218 | 6.43 | 0.395 | 0.00100 | 0.74 V |

- **Every annotated precursor is singly charged.** The library contains only charge ±1 (336,765 positive, 223,252 negative). None of the annotated MS2 scans has an instrument-assigned z ≥ 2. The z = 2, 4 and 5 MS2 scans above all belong to unannotated precursors.
- **The highest-m/z annotated precursors are adducts of real molecules with z = 1.** These are 15 MS2 scans above m/z 1000: NCGC00385128-01 [M+NH4]+ at m/z 1370.69, and iodixanol [M+Cl]− at m/z 1584.68 and [M+FA]− at m/z 1594.71. The m/z 1904.82 precursor is not annotated. At these m/z, measured/(NCE·m/z/500) is 0.92–1.04, so the textbook formula holds. The affine fit's large residuals there (p95 +28.5 V for MS2 above m/z 600) come from the fit bending away from the data, not from mis-charged ions.
- **The conclusions do not change.** The offset is about 6 V, MS3+ is tight (RMSE 0.6–1.0 V), and MS2 has a smaller NCE term than MS3+. Dropping unannotated scans removes the z ≥ 2 cases but not the MS2 scatter.

![Annotated scans: measured V vs NCE × m/z / 500](results/measured_vs_formula_annotated.svg)

![Annotated scans: measured V vs precursor m/z](results/ce_vs_mz_annotated.svg)

## Reproduce

Requires Python 3 (stdlib only) and Docker. The annotated-scan filter also needs the [duckdb](https://duckdb.org) CLI.

```sh
python fetch_samples.py data    # ~0.6 GB: range-reads members out of the Zenodo zips
./run.sh data > results/results.tsv
./run.sh data --scans > results/scans.tsv
python fit_collision_energy.py results/scans.tsv > results/fit.txt
python plot_collision_energy.py results/scans.tsv results/measured_vs_formula.svg
python plot_ce_vs_mz.py results/scans.tsv results/ce_vs_mz.svg
curl -L -o data/msnlib_ms2.parquet https://zenodo.org/api/records/23492315/files/msnlib_ms2.parquet/content
python filter_annotated_scans.py data/msnlib_ms2.parquet results/scans.tsv results/scans_annotated.tsv
python fit_collision_energy.py results/scans_annotated.tsv > results/fit_annotated.txt
python plot_collision_energy.py results/scans_annotated.tsv results/measured_vs_formula_annotated.svg
python plot_ce_vs_mz.py results/scans_annotated.tsv results/ce_vs_mz_annotated.svg
```

Zenodo rate-limits range requests (HTTP 429). The fetcher backs off and retries.
