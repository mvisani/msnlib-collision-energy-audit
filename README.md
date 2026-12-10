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

## Reproduce

Requires Python 3 (stdlib only) and Docker.

```sh
python fetch_samples.py data    # ~0.6 GB: range-reads members out of the Zenodo zips
./run.sh data > results/results.tsv
```

Zenodo rate-limits range requests (HTTP 429). The fetcher backs off and retries.
