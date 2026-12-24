# Final revision analyses — 24 December 2026

Base source: jossanlop/counter-dml-pv, commit 64ad05fbb4cac8e84a75a1e2a41f060103448dc7. Preserve the directory layout. This folder adds Appendix J; Appendices H/I and the base workflow remain separately identified.

## Run

Python 3.12. Install `requirements_closure.txt` in an isolated environment. The base repository's `requirements.txt` describes a different preserved environment; do not silently replace the check environment with it.

Set `PV_DATA_DIR` to the directory containing `dkasc`, `dkasc_other`, and `yulara` from the 21-file checksum manifest. Raw CSVs are external and unchanged. Example (bash):

```bash
export PV_DATA_DIR=/path/to/data_australia
python cierre-envio/verify_ols_interval.py
python cierre-envio/run_yulara_episodes.py
python cierre-envio/run_matched_rdtools.py
python cierre-envio/audit_matched_samples.py
python cierre-envio/run_ols_calibration.py
python cierre-envio/build_closure_materials.py
```

In PowerShell use `$env:PV_DATA_DIR = 'C:\Users\Josem\Desktop\datasets\data_australia'`, adjusted to the actual directory containing the three subfolders. No raw-data path is guessed or created by the scripts.

The scripts read `real-all-2026-12-24/DS*/baseline_panel.csv` and `telemetry-all-2026-12-24/DS*/coverage_0.9_panel.csv`, alongside daily audit files. Those are supplied in the full archive. To regenerate them from raw data, use the commands in `README_ANALISIS_REAL_2026-12-24.md` at the archive root. The stored CSV panels are parsed with pandas' default float parser, which can perturb RF near-tied splits by a few thousandths compared with direct raw-panel fitting. The appendix uses two decimals and identifies each computed sample.

The calculation scripts resume completed outputs. For a fresh rerun, copy the folder and move its `yulara`, `matched_rdtools` and `ols_calibration` output directories aside before execution; retain raw inputs and prior outputs. The generator is deterministic at its recorded seeds. `build_closure_materials.py` regenerates the new appendix tables and figure directly from CSV outputs, without altering base manuscript tables. The current `.tex` sources are authoritative for editorial wording.

## Analyses and limits

- Yulara: seven systems × two coverage selections × four common calendar windows = 56 paired DML/OLS comparisons. Exclusions are post-hoc diagnostics, not a way to select a preferred degradation rate. Original calendar dates are preserved; the annual retention filter is not reapplied after exclusions.
- RdTools 3.1.1: 21 systems × two nested exact daily intersections. Same finite daily dates enter all three methods within each comparison, with no imputation or calendar compression. Intraday filters, irradiance channels and normalizers still differ. The new table has point estimates only; no old confidence intervals are attached.
- `sample_audit.csv`: date bounds, represented years, first-365-day RdTools normalizer and usable YoY pair count. The diagnostic calculation is checked numerically against the installed public RdTools point estimator.
- OLS: 200 repetitions × eight scenarios × two sites, two models each = 6,400 fits. The seasonal comparator includes annual and semiannual harmonics. The delta method includes denominator uncertainty conditional on regressors. Normal 1.96 intervals with Bartlett HAC90/HAC365 remain under-covering. The gap-scenario reference includes the imposed recording factor, not just physical loss.
- `verify_ols_interval.py`: checks a numerical gradient against statsmodels' HAC covariance on complete calendars and a direct lag sum on calendars with missing dates. These are implementation checks, not statistical calibration.
- Bibliography audit: DOI metadata are checked against Crossref/DataCite, with the JMLR, arXiv, IEA and UC eScholarship records for nonstandard entries. This verifies bibliographic identity/metadata, not every scientific statement in every source.

## Publication state

The new archive is prepared for publication. The base GitHub branch has not been updated: creating a branch was rejected with HTTP 403 by the connected integration. The additional package must be published at a reviewer-accessible permanent URL before removing the P06 note. No DOI or successful repository update is claimed.
