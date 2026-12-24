# Test Results — AC Machine Diagnostics (v0.9)

**Date:** 2026-12-24  
**Command executed:**
```powershell
$env:PYTHONPATH = "$PWD\src"
& ".\.venv314\Scripts\python.exe" -m unittest discover -s tests -v
```

## 1. Automated Test Suite Summary

| Run | Total | Passed | Failed | Errors | Duration |
|---|---:|---:|---:|---:|---:|
| Baseline (pre-fix) | 34 | 34 | 0 | 0 | 19.462 s |
| Post-fix (including `test_v09_audit.py`) | **47** | **47** | **0** | **0** | **18.753 s** |

### Breakdown by Test File
- `tests/test_v04.py` — **14 passed**: waveform phasor fit, missing data, unbalanced screening, IM slip fit, IM generator sign/power balance, 3-phase power, circle diagram, Behn-Eschenburg/Kapp phasor, Potier/Blondel/Xs, field MMF, synchronous power balance, SQLite catalog roundtrip, 46 raw recordings index, ML train/predict/OOD.
- `tests/test_v05.py` — **13 passed**: partial balanced inference, no unjustified fills, generator sign, missing current from P/Q, unknown reactive sign, inconsistent P>S, unbalanced withholding, nameplate assumptions, per-unit delta conversion, IM no-load/blocked-rotor/circle/frequency mismatch, SM OCC/SCC/slip-test/Potier, IM slip fit + model point, salient-pole sweep matching Kapp.
- `tests/test_v05_workflow.py` — **1 passed**: headless callback integration test (live updates, clearing invalid input, model transfer, circle, Kapp, X/Y curves, reconstructed waveform, play/pause cursor, field animation, AS→SM isolation).
- `tests/test_v06_architecture_live.py` — **6 passed**: 8 module page boundaries, arbitrary numeric time channels, recorded instantaneous power, fundamental waveform reconstruction, derived balanced RMS channels, generator sign & missing samples.
- `tests/test_v09_audit.py` — **13 passed** (added during this audit):
  - `test_A_asynchronous_motor`
  - `test_B_synchronous_generator_zpf`
  - `test_C_single_phasing_fault`
  - `test_all_six_builtin_cases`
  - `test_case2_potier_and_blondel_match_zpf`
  - `test_decimal_comma_parsing`
  - `test_latex_escaping_accents_and_greek`
  - `test_excel_validation_and_decimal_comma`
  - `test_catalog_candidate_never_becomes_healthy_reference`
  - `test_hundred_calculation_cycles_performance`
  - `test_generator_slip_fit_and_power_balance`
  - `test_field_mmf_balanced_vs_single_phase`
  - `test_bundled_ml_matches_sklearn`

## 2. Reference Numerical Test Results

### Test A — Asynchronous Motor (`CALIS_CAKI_IM_2p2kW`)
| Quantity | Expected | Actual | Match |
|---|---:|---:|---|
| Synchronous speed `ns` | 1000 rpm | `1000.0` rpm | Pass |
| Locked resistance `R_locked` | 5.48467 Ω | `5.484671` Ω | Pass |
| Locked reactance `X_locked` | 4.80999 Ω | `4.809988` Ω | Pass |
| Referred rotor resistance `Rr'` | 2.72467 Ω | `2.724671` Ω | Pass |
| Leakage reactances `Xs = Xr'` | 2.405 Ω | `2.404994` Ω | Pass |
| Core-loss resistance `Rm` | ~656.8 Ω | `656.7999` Ω | Pass |
| Magnetizing reactance `Xm` | ~65.11 Ω | `65.1110` Ω | Pass |

### Test B — Synchronous Generator (`GHANIM_SM_2kVA`, ZPF)
| Quantity | Expected | Actual | Match |
|---|---:|---:|---|
| Synchronous speed `ns` | 1800 rpm | `1800.0` rpm | Pass |
| Apparent power `S` | ~1981.47 VA | `1981.4661` VA | Pass |
| Reactive power `Q` | ~-1981.47 var | `-1981.4661` var | Pass |
| Stator copper loss `Pcu` | ~159.72 W | `159.72` W | Pass |
| Active power `P` (sign normalized) | 0 W | `+0.0` W (was `-0.0`) | Pass |
| Blondel predicted `If` (with OCC/SCC) | ~1.38 A (meas.) | `1.3862` A | Pass |
| Potier predicted `If` (with OCC/SCC) | ~1.38 A (meas.) | `1.3865` A | Pass |

### Test C — Electrical Fault (`APPLSCI2024_IM_2p2kW`)
| Condition | Expected | Actual | Match |
|---|---|---|---|
| Healthy (`3.7 / 3.7 / 3.7 A`) | Imbalance ~0%, balanced enabled | `1.2e-14%`, `balanced=True`, `Pcu=141.2808 W` | Pass |
| Single-phase (`0 / 7 / 7 A`) | Imbalance 100%, B/C overcurrent ~45.83%, balanced withheld | `100.0%`, `+45.8333%`, `balanced=False`, `Pcu=337.12 W`, no `Apparent power` | Pass |

## 3. All 6 Built-In Cases & Report Exports (Real Tk)

| # | Case | Machine ID | `study.tex` | PDF Output | PNG Plots | Cross-ID Leaks |
|---:|---|---|---:|---|---:|---|
| 0 | AS \| No load + locked rotor | `CALIS_CAKI_IM_2p2kW` | 6,857 B | `preview.pdf` (fallback) | 5 | None |
| 1 | AS \| Loaded (mixed estimates) | `CALIS_CAKI_IM_2p2kW` | 8,468 B | `preview.pdf` (fallback) | 5 | None |
| 2 | SM \| Zero PF + OCC / SCC | `GHANIM_SM_2kVA` | 6,769 B | `preview.pdf` (fallback) | 6 | None |
| 3 | SM \| Linear simulation | `GHANIM_SM_2kVA` | 6,297 B | `preview.pdf` (fallback) | 6 | None |
| 4 | AS \| Healthy half load | `APPLSCI2024_IM_2p2kW` | 5,051 B | `preview.pdf` (fallback) | 4 | None |
| 5 | AS \| Phase A open | `APPLSCI2024_IM_2p2kW` | 6,328 B | `preview.pdf` (fallback) | 3 | None |

> **Limitation:** `pdflatex` and `xelatex` are not installed on this machine, so native LaTeX-to-PDF compilation is **Not tested**; the Matplotlib `PdfPages` fallback (`preview.pdf`) was executed and verified for all 6 cases.

## 4. Performance Checks

- 100 `estimate()` cycles: **278.71 ms** (`2.79 ms/cycle`).
- 100 live `App.run()` cycles (post-fix): **723.3 ms** (`7.23 ms/cycle`).
- Real Tk startup & full 9-page navigation: succeeded with no unhandled exceptions.

## 5. Final Verification Table

| Feature | Expected behaviour | Actual behaviour | Test performed | Status | Problem detected | Correction applied | Remaining limitation |
|---|---|---|---|---|---|---|---|
| Package import (`src` vs venv) | Imports v0.9 code from `src/` | Default `.venv314` import loads stale v0.6 copy | Python import path probe | Partial | Non-editable install in `site-packages` | Updated `pyproject.toml` to `0.9.0`; documented fix | Reinstall editable outside audit |
| Baseline + regression unit tests | All tests pass | 47/47 pass in 18.753 s | `unittest discover -s tests -v` | Pass | None remaining | Added `test_v09_audit.py` (13 tests) | — |
| Test A (IM motor) | Matches analytical circuit values | Exact match to 4–5 digits | `test_A_asynchronous_motor` | Pass | None | — | Lumped no-load branch |
| Test B (SM generator ZPF) | Matches S, Q, Pcu, ns; Blondel/Potier ~1.38 A | Exact match; `If=1.3862 A` (Blondel) | `test_B_synchronous_generator_zpf`, `test_case2_potier_and_blondel_match_zpf` | Pass | Negative zero `-0.0` | Normalized `-0.0` to `0.0` | — |
| Test C (Single-phasing) | 100% imbalance, +45.83% overcurrent, withhold balanced | Exact match; balanced withheld | `test_C_single_phasing_fault` | Pass | `estimate()` alone omits imbalance warnings (handled by `diagnose()` in `main.py`) | Documented | Callers must merge `diagnose()` + `estimate()` |
| Decimal comma input | Accepts `3,25`, rejects `1,2,3` | Previously crashed; now works everywhere | `test_decimal_comma_parsing`, live Tk probe | Pass | `float()` rejected commas | Added comma handling in `numeric()`, `value()`, `diagnose()`, `references09.py`, `studio.py`, `asynchronous_diagrams.py` | — |
| Candidate isolation | Switching clears previous OCC/SCC/ML/wave | All cleared; 0 cross-case leaks | Real Tk audit script | Pass | None | — | — |
| Magnetic field MMF | Rotating balanced / pulsating single-phase; clean pause | Works; timer leak fixed | Real Tk animation check + unit test | Pass | Overlapping `after()` loops | Tracked/cancelled `_field_after` | Normalized MMF, not Tesla/FEM |
| Graphs & X/Y workspace | Proper labels with units, active candidate | Showed raw column names | Code + Tk inspection | Pass | Raw identifiers on axes; dead `Figure()` | Added `AXIS_LABELS`; removed dead alloc | — |
| SQLite Catalog | Integrity, idempotent saves, candidate isolation | 3,896 rows; `candidate_unverified` role | Temporary DB tests | Pass | User DB blocked in sandbox | Documented | Real user `%LOCALAPPDATA%` DB not tested |
| Excel `AC_Records.xlsx` | Rejects bad rows; excludes candidates; safe origin | All invalid cases rejected | `test_excel_validation_and_decimal_comma` | Pass | `use_record()` forced `User measured`; `rank()` failed on comma | Changed origin to `Estimated`; added `_num()` | — |
| ML startup classifier | Matches bundled model; honest CV | 65.1% RF / 60.5% LR CV; 0.0% LOMO | `test_bundled_ml_matches_sklearn` + LOGO script | Partial | Motor/condition confounding | Documented rigorously | No unseen-machine validation; no SM classifier |
| UI layout (1280×720) | No horizontal page overflow | DB pages fixed (0 px); Main reduced 403→148 px | Real Tk geometry probe | Partial | Wide `Treeview` defaults | Reduced initial column widths | Main still +148 px; 1920×1080 clamped by monitor |
| Windows DPI scaling | Tested at multiple scales | Observed scaling `1.332` only | Real Tk `tk scaling` query | Not tested | Single display environment | Documented | Multi-DPI manual check needed |
| LaTeX report (`study.tex`) | Clean ASCII/LaTeX escaping, all plots included | Accents/Greek fixed; imported wave included | `test_latex_escaping_accents_and_greek` + 6-case export | Pass | `encode('replace')` produced `?`; skipped imported wave | Mapped Greek + `ignore`; added `elif self._time_frames:` | — |
| LaTeX compilation (`pdflatex`) | Compiles `study.tex` to `study.pdf` | `pdflatex` not installed; `preview.pdf` works | `Get-Command pdflatex` + 6 exports | Not tested | Missing TeX distribution | Fallback PDF verified | Install MiKTeX/TeX Live |
