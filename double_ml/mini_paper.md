# Performance Loss Rate Estimation in Australian PV Systems Using Double Machine Learning

## Introduction

The **performance loss rate (PLR)** is a compact measure of how photovoltaic (PV) production changes over time. In this project, the main practical difficulty is that changes in **irradiance**, **temperature**, and **rainfall** can make a simple time trend look like degradation even when part of the movement is only meteorological. The pipeline therefore estimates PLR with **Double Machine Learning (DML)** so that the year effect is isolated after conditioning on observed weather covariates.

The topic is relevant because a reader who sees only annual energy totals may confuse climate variability with physical degradation. This is particularly important here because the systems span multiple years and two site groups with different coverage windows after quality control.

**Related-literature note.** The local workspace does not contain an annotated bibliography or a curated review of prior PLR studies. To avoid introducing unverifiable claims, this mini-paper limits the literature component to the methodological motivation that is directly supported by the implemented pipeline. A paper-level literature review should be added separately by the paper lead.

The study objective is to estimate a weather-adjusted PLR for each system and to compare that baseline estimate with (i) a simple YoY benchmark and (ii) alternative nuisance-learner choices. The working hypothesis encoded in the pipeline is that, after conditioning on weather, most systems will still show a non-zero calendar-time effect compatible with performance loss.

## Methodology

### Data and sample

The pipeline processes **21 PV systems** stored under `data_australia/`. After quality control, the retained sample is:

| Dataset group | Systems | Valid daily rows | Valid year span |
|---------------|---------|------------------|-----------------|
| DKASC | 4 | 15916 | 2011-2021 |
| DKASC Other | 10 | 37346 | 2011-2021 |
| Yulara | 7 | 14190 | 2016-2021 |

The baseline estimation uses daily observations with the following variables:

- **Outcome**: daily energy, `energy_kwh`
- **Treatment**: normalized calendar year
- **Observed confounders**: `ghi_mean`, `temp_mean`, `rainfall`

### Quality-control procedure

The script applies three explicit filters before estimation:

1. Remove rows with missing or negative power.
2. Aggregate the sub-hourly series to daily energy and remove days with positive energy but non-positive irradiance.
3. Remove years with fewer than **200 valid daily observations**.

This means the estimation sample is not the full raw archive; it is the post-QC daily panel saved in `outputs/tables/daily_cleaned.csv`.

### DML pipeline, step by step

The implemented model is the partial linear form

$$Y_t = \theta D_t + g(X_t) + \varepsilon_t,$$

where $Y_t$ is daily energy, $D_t$ is normalized year, and $X_t$ contains the weather controls.

The estimation proceeds in four operational steps:

1. **Split the daily sample into 5 chronological folds.** The script uses `KFold(shuffle=False)` so that the original order is preserved.
2. **Learn the nuisance functions out of fold.** For each fold, one model predicts energy from weather, $\hat g(X)$, and another predicts normalized year from weather, $\hat m(X)$.
3. **Residualize both sides.** The script computes $\tilde Y = Y - \hat g(X)$ and $\tilde D = D - \hat m(X)$.
4. **Run the debiased regression.** The causal parameter is estimated from the residual-on-residual regression $\hat\theta = (\tilde D'\tilde D)^{-1}\tilde D'\tilde Y$ and then converted to PLR in % per year.

### Intuition with a toy example

Consider two days with very similar weather. If the nuisance model says both days should produce about **19 kWh** based on weather alone, but the earlier day actually produced **20 kWh** and the later day produced **18 kWh**, then the weather-adjusted residual moved from **+1** to **-1**. DML does not attribute that residual difference to irradiance, temperature, or rainfall because those have already been partialled out; instead, it asks whether such residual declines line up systematically with the residualized time variable across the full sample.

### How to read the main result columns

| Column | Meaning | Reader interpretation |
|--------|---------|-----------------------|
| `theta_kwh_per_normalized_year` | Slope from the residual-on-residual regression | Negative values imply lower energy as normalized year increases |
| `plr_dml_pct_per_year` | Weather-adjusted PLR derived from theta | Positive values indicate estimated performance loss |
| `plr_dml_ci95_low_pct_per_year` and `plr_dml_ci95_high_pct_per_year` | 95% interval for PLR | Wider intervals indicate more uncertainty |
| `theta_p_value` | Two-sided p-value for theta | Large values mean the baseline DML effect is not clearly different from zero |
| `plr_yoy_pct_per_year` | Simple YoY comparator | Useful as a non-causal baseline |
| `plr_robust_ridge_ridge_pct_per_year` and `plr_robust_rf_ridge_pct_per_year` | Sensitivity checks under alternative nuisance learners | Large deviations from the baseline indicate specification sensitivity |

## Results

Table 1 reports the baseline RF/RF DML estimates for all systems.

| System | Group | Valid years | DML PLR (%/year) | 95% CI | p-value | n daily obs |
|--------|-------|-------------|------------------|--------|---------|-------------|
| DS1 | DKASC | 2011-2021 | 1.741 | [1.688, 1.793] | <1e-16 | 3979 |
| DS2 | DKASC | 2011-2021 | 0.937 | [0.875, 0.998] | <1e-16 | 3979 |
| DS3 | DKASC | 2011-2021 | 0.789 | [0.743, 0.835] | <1e-16 | 3979 |
| DS4 | DKASC | 2011-2021 | 1.645 | [1.590, 1.701] | <1e-16 | 3979 |
| DS5 | DKASC Other | 2011-2021 | 0.910 | [0.847, 0.972] | <1e-16 | 3909 |
| DS6 | DKASC Other | 2011-2021 | 1.560 | [1.396, 1.724] | <1e-16 | 3979 |
| DS7 | DKASC Other | 2011-2021 | 18.630 | [18.188, 19.071] | <1e-16 | 3979 |
| DS8 | DKASC Other | 2011-2021 | 7.931 | [7.442, 8.420] | <1e-16 | 3977 |
| DS9 | DKASC Other | 2011-2021 | 0.133 | [-0.615, 0.881] | 0.7281 | 3981 |
| DS10 | DKASC Other | 2014-2021 | 15.596 | [15.281, 15.910] | <1e-16 | 2884 |
| DS11 | DKASC Other | 2011-2021 | 6.142 | [5.812, 6.471] | <1e-16 | 3979 |
| DS12 | DKASC Other | 2014-2021 | 2.092 | [1.887, 2.298] | <1e-16 | 2884 |
| DS13 | DKASC Other | 2011-2021 | 2.509 | [2.293, 2.725] | <1e-16 | 3979 |
| DS14 | DKASC Other | 2011-2021 | 2.218 | [1.903, 2.534] | <1e-16 | 3795 |
| DS15 | Yulara | 2016-2021 | 15.353 | [14.365, 16.341] | <1e-16 | 2035 |
| DS16 | Yulara | 2016-2021 | 14.699 | [13.695, 15.703] | <1e-16 | 2039 |
| DS17 | Yulara | 2016-2021 | -2.600 | [-3.217, -1.983] | 2.22e-16 | 2043 |
| DS18 | Yulara | 2016-2021 | 6.565 | [5.777, 7.352] | <1e-16 | 1939 |
| DS19 | Yulara | 2016-2021 | 6.518 | [5.769, 7.268] | <1e-16 | 2039 |
| DS20 | Yulara | 2016-2021 | 5.360 | [4.611, 6.109] | <1e-16 | 2041 |
| DS21 | Yulara | 2016-2021 | 12.414 | [11.616, 13.212] | <1e-16 | 2041 |

Objectively, the baseline DML estimates are **positive for 20 systems** and **negative for 1 system**. The largest estimated loss is **DS7 = 18.630%/year**, while the only negative estimate is **DS17 = -2.600%/year**. At the 5% level, **20 of 21 systems** are statistically significant; the non-significant case is the one flagged in the structured CSV notes.

Table 2 places the baseline result next to the YoY benchmark and the two alternative learner settings.

| System | DML RF/RF | YoY | Ridge/Ridge | RF/Ridge |
|--------|-----------|-----|-------------|----------|
| DS1 | 1.741 | 0.274 | 1.779 | 1.719 |
| DS2 | 0.937 | -0.746 | 0.987 | 0.925 |
| DS3 | 0.789 | -0.714 | 0.856 | 0.772 |
| DS4 | 1.645 | 0.906 | 1.685 | 1.621 |
| DS5 | 0.910 | 2.870 | 0.890 | 0.854 |
| DS6 | 1.560 | 2.630 | 1.653 | 1.555 |
| DS7 | 18.630 | 8.422 | 18.348 | 18.321 |
| DS8 | 7.931 | 4.302 | 8.677 | 6.977 |
| DS9 | 0.133 | -8.854 | 3.808 | 0.025 |
| DS10 | 15.596 | 9.682 | 15.849 | 15.538 |
| DS11 | 6.142 | 1.630 | 6.145 | 6.048 |
| DS12 | 2.092 | 7.139 | 2.291 | 2.133 |
| DS13 | 2.509 | 0.619 | 2.480 | 2.504 |
| DS14 | 2.218 | 6.824 | 1.879 | 2.143 |
| DS15 | 15.353 | -1.663 | -37.406 | -0.000 |
| DS16 | 14.699 | -0.774 | -45.084 | -0.000 |
| DS17 | -2.600 | -16.293 | -387.737 | 0.000 |
| DS18 | 6.565 | -1.799 | -2.225 | -0.000 |
| DS19 | 6.518 | -1.574 | -68.648 | -0.000 |
| DS20 | 5.360 | -1.447 | -87.209 | -0.000 |
| DS21 | 12.414 | -1.494 | -123.507 | -0.000 |

The overlap diagnostics remained below the pre-specified risk threshold used in the script (absolute correlation > 0.7). The cleaned-data correlations are:

- DS1: corr(year, GHI)=0.088, corr(year, temperature)=0.009, corr(year, rainfall)=-0.015.
- DS2: corr(year, GHI)=0.114, corr(year, temperature)=0.014, corr(year, rainfall)=-0.015.
- DS3: corr(year, GHI)=0.117, corr(year, temperature)=0.013, corr(year, rainfall)=-0.015.
- DS4: corr(year, GHI)=0.114, corr(year, temperature)=0.014, corr(year, rainfall)=-0.015.
- DS5: corr(year, GHI)=0.113, corr(year, temperature)=0.017, corr(year, rainfall)=-0.010.
- DS6: corr(year, GHI)=0.116, corr(year, temperature)=0.014, corr(year, rainfall)=-0.015.
- DS7: corr(year, GHI)=0.068, corr(year, temperature)=0.027, corr(year, rainfall)=-0.011.
- DS8: corr(year, GHI)=0.665, corr(year, temperature)=0.191, corr(year, rainfall)=-0.008.
- DS9: corr(year, GHI)=-0.312, corr(year, temperature)=-0.096, corr(year, rainfall)=-0.016.
- DS10: corr(year, GHI)=0.090, corr(year, temperature)=-0.017, corr(year, rainfall)=0.003.
- DS11: corr(year, GHI)=0.114, corr(year, temperature)=0.013, corr(year, rainfall)=-0.015.
- DS12: corr(year, GHI)=0.077, corr(year, temperature)=-0.020, corr(year, rainfall)=0.003.
- DS13: corr(year, GHI)=0.112, corr(year, temperature)=0.014, corr(year, rainfall)=-0.015.
- DS14: corr(year, GHI)=0.120, corr(year, temperature)=0.001, corr(year, rainfall)=0.006.
- DS15: corr(year, GHI)=0.012, corr(year, temperature)=0.035, corr(year, rainfall)=0.036.
- DS16: corr(year, GHI)=0.019, corr(year, temperature)=0.035, corr(year, rainfall)=0.036.
- DS17: corr(year, GHI)=0.014, corr(year, temperature)=0.035, corr(year, rainfall)=0.036.
- DS18: corr(year, GHI)=0.022, corr(year, temperature)=0.035, corr(year, rainfall)=0.035.
- DS19: corr(year, GHI)=0.013, corr(year, temperature)=0.035, corr(year, rainfall)=0.036.
- DS20: corr(year, GHI)=0.011, corr(year, temperature)=0.035, corr(year, rainfall)=0.036.
- DS21: corr(year, GHI)=0.328, corr(year, temperature)=0.035, corr(year, rainfall)=0.035.

## Discussion

From a reader's perspective, the main message is that the baseline RF/RF DML run usually indicates **apparent performance loss after weather adjustment**, but the strength of that conclusion is not uniform across all systems.

First, the baseline results are highly significant for most systems, but **DS9** is not statistically distinguishable from zero at the 5% level. Second, **DS17** stands out because the baseline estimate is negative, which corresponds to an apparent performance gain rather than a loss. Third, the robustness section is informative: several **Yulara systems (DS15-DS21)** show very large divergences when Ridge is used in one or both nuisance models, whereas many DKASC systems remain much closer to the RF/RF baseline. For a reader, that means the baseline signal is not equally stable across all learner choices.

The gap between YoY and DML can also be substantial. The largest absolute DML-versus-YoY gap in this run occurs for **DS15**, where the baseline DML estimate is **15.353%/year** and the YoY comparator is **-1.663%/year**. This does not prove that DML is universally better, but it does show that weather adjustment materially changes the inferred trend for some systems.

Limitations are explicit in the code and outputs. The model controls only for **GHI**, **temperature**, and **rainfall**; it does not include direct proxies for soiling, maintenance interventions, hardware replacement, shading changes, or curtailment. In addition, some nuisance-model out-of-fold $R^2$ values are negative, and some robustness configurations are unstable, so the reader should treat the DML estimate as a weather-adjusted trend under the observed covariate set, not as a complete physical diagnosis of degradation mechanisms.

Future work that would directly improve interpretability includes adding richer operational covariates, testing alternative time encodings, and documenting why some Yulara systems are highly sensitive to linear nuisance models.

## Conclusions

The verified outputs support three direct conclusions. First, the pipeline produces a complete weather-adjusted PLR estimate for **21 systems** using the same DML procedure and the same three weather covariates. Second, the baseline RF/RF specification yields statistically significant apparent loss for most systems, with one non-significant case (**DS9**) and one apparent gain case (**DS17**). Third, the robustness tables show that the baseline conclusion is more stable for some systems than for others, especially when comparing DKASC systems with the more sensitive Yulara cases.

All numerical statements in this mini-paper are derived from the files written by the current workspace run, especially `outputs/tables/dml_results.csv`, `outputs/tables/robustness_results.csv`, `outputs/tables/qc_audit.csv`, and the structured results CSV generated alongside this document.
