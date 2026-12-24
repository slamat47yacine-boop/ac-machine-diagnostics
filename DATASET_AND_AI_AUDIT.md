# Dataset & AI Audit — AC Machine Diagnostics (v0.9)

**Date:** 2026-12-24

## 1. Datasets Present in Workspace

| Dataset | Location | Size / Count | Labels | Provenance & Limitations |
|---|---|---|---|---|
| `unified.xlsx` | `src/acdiag/data/unified.xlsx` | 3 sheets: `Records` (3,485 rows), `Experimental_features` (43 rows), `Schema` (8 rows) | Mixed roles (`reference`, `fault_knowledge`, `illustrative_nameplate`, `recording_catalog`, etc.) | Parameter-level records, **not** 3,485 measured machines. Provenance of older aggregated sheets not independently re-verified cell-by-cell. |
| AGH reduced-voltage IM startup | `src/acdiag/data/startup/*.dat` | 43 raw recordings (`Fs ≈ 1150.748 Hz`) | 4 classes: `Damaged ring` (13), `Healthy` (10), `One broken bar` (10), `Two broken bars` (10) | CC BY 4.0 (Zenodo 17048028). Current sensor scale unverified. **One physical motor per fault class.** |
| UFFS generator recordings | `src/acdiag/data/generator/*.csv` | 3 headerless CSVs | Unlabelled | Zenodo 3235668. Requires manual channel mapping, unit confirmation, and sign confirmation. Excluded from ML training. |

### `unified.xlsx` → `Records` Breakdown (Family × Role)
- **Asynchronous (1,136 rows):** `experimental_recording`: 430, `illustrative_nameplate`: 224, `reference`: 323, `fault_knowledge`: 110, `reference_source`: 49.
- **Synchronous (85 rows):** `fault_knowledge`: 44, `reference`: 41.
- **Unknown family (2,264 rows):** `recording_catalog`: 1,983, `source_metadata`: 131, `dataset_catalog`: 88, `reference_source`: 60, `fault_knowledge`: 1, `reference`: 1.

Fresh SQLite catalog total (including indexed raw recording metadata): **3,896 rows**.

## 2. Machine Learning Model Audit (`startup_ai.py` + `startup_model.json`)

- **Observations:** 43 usable recordings, **0 excluded**.
- **Duplicate feature vectors:** **0**.
- **Voltage range:** `110 V – 196 V` (33 distinct voltages across 43 files).
  - `Damaged ring`: `115–196 V` (mean `149.8 V`)
  - `Healthy`: `112–183 V` (mean `151.6 V`)
  - `One broken bar`: `110–190 V` (mean `154.5 V`)
  - `Two broken bars`: `112–182 V` (mean `148.6 V`)
- **Features (6, extracted from 0.4 s post-onset window):**
  1. `rms_per_test_V`
  2. `crest`
  3. `kurtosis`
  4. `rms_last_first`
  5. `mean_abs_diff_over_rms`
  6. `cycle_rms_cv`
- **Strong multicollinearity observed:**
  - `rms_last_first` vs `cycle_rms_cv`: `r = 0.935`
  - `kurtosis` vs `mean_abs_diff_over_rms`: `r = -0.833`
  - `mean_abs_diff_over_rms` vs `cycle_rms_cv`: `r = -0.781`

### Cross-Validation Metrics (5-fold Stratified Recording-Level CV)

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 | Bundled Match |
|---|---:|---:|---:|---:|---|
| Logistic regression (scaled, balanced) | **60.47%** | 60.74% | 58.65% | 59.55% | Exact match |
| Random forest (200 trees, depth 4, balanced) | **65.12%** | 63.65% | 63.08% | 63.27% | Exact match |

- **In-sample training accuracy of Random Forest:** **100.00%** — confirms overfitting risk and why recording-level CV (65.12%) must be reported, never training accuracy.
- **PortableForest vs scikit-learn RF agreement:** **100.00%** (43/43).

### Critical Confounding & Leakage Test
| Motor Group (`prefix`) | Damaged ring | Healthy | One broken bar | Two broken bars |
|---|---:|---:|---:|---:|
| `p0` | 0 | 10 | 0 | 0 |
| `p1` | 0 | 0 | 10 | 0 |
| `p2` | 0 | 0 | 0 | 10 |
| `pi` | 13 | 0 | 0 | 0 |

- **Leave-One-Motor-Group-Out accuracy:** **0.0%** (mathematically expected because removing a motor group removes its entire class from training).
- **Verdict:** The dataset **cannot** distinguish rotor-fault physics from motor-specific manufacturing/sensor differences. Stratified recording-level CV is **exploratory only** and must never be cited as cross-machine diagnostic accuracy. The application correctly marks `validated = False` and displays this limitation in the UI.

## 3. Applicability & Safety Checks
- **Machine family gating:** `ai.py:predict_file()` rejects synchronous candidates and unnamed candidates.
- **OOD protection:** `predict()` rejects test voltages outside `[min, max]` and feature vectors outside observed `[min, max]` bounds.
- **Separation of evidence types:** Physical screening findings (`diagnose`/`estimate`), current-shape similarity matching (`references09.py`), and startup ML hypotheses (`ai.py`) are strictly separated and labelled differently. ML output never overrides physical diagnosis.

## 4. Missing Datasets Required for V1.0
1. Multiple **independent induction motors** per health/fault class (healthy, 1 broken bar, 2 broken bars, cracked ring, eccentricity, bearing fault, stator inter-turn).
2. **Calibrated physical units** (amps, volts, sampling rate) with synchronized 3-phase voltage + current.
3. **Synchronous machine labelled fault dataset** (field winding shorts, damper bar damage, stator turn faults, loss of excitation) across multiple machines.
4. Matched **healthy baseline + confirmed fault** pairs under identical load, supply, and excitation conditions.
