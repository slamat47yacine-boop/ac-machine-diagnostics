# Recommendations for v1.0 — AC Machine Diagnostics

**Date:** 2026-12-24

## Priority 1 — Engineering & Packaging Integrity
1. **Replace the non-editable venv install with editable mode** so `acdiag` always loads `src/acdiag` (v0.9+):
   ```powershell
   & ".\.venv314\Scripts\python.exe" -m pip install -e . --no-build-isolation --no-deps
   ```
   Update `Install_and_Run_Windows.bat` and `Run_Python314.bat` to use `pip install -e .`.
2. **Centralize numeric parsing** into a single helper in `src/acdiag/core/numparse.py` imported by `ui.py`, `estimation.py`, `electrical.py`, `references09.py`, and `comparison.py` (removing duplicated comma-handling code).
3. **Consolidate `diagnose()` and `estimate()`** so callers outside `main.py` automatically receive imbalance, near-zero current, and overcurrent findings without having to call both functions manually.

## Priority 2 — UI & Usability Polish (for 1280×720 laptops)
4. **Eliminate the remaining +148 px horizontal overflow on `Main / diagnosis`** by switching the `Evidence` / `Electrical values` `Panedwindow` to a vertical split on narrow windows (`width < 1300`) or using 4 input columns instead of 5.
5. **Add synchronous-specific X/Y plot presets** (`P vs load angle`, `Q vs P`, `V vs excitation`, `PF vs load`) when the active family is `Synchronous`.
6. **Wire or remove dead UI methods** (`circle_demo`, `sync_demo`, `load_bundled_startup`, `import_time_series(reference=True)`, `open_rec`).
7. **Install MiKTeX or TeX Live** on presentation/lab machines so `study.tex` compiles natively to `study.pdf` instead of falling back to `preview.pdf`.

## Priority 3 — Electrical Modeling Enhancements
8. **Add winding temperature correction** (`Rs(T) = Rs(T0) × (234.5 + T)/(234.5 + T0)` for copper) in DC resistance and blocked-rotor tests.
9. **Add multi-voltage no-load loss separation** (fitting `P0(V²)`) to separate core loss from mechanical friction/windage loss.
10. **Add harmonic / FFT spectrum tab** to `Live graphs` for imported synchronized waveforms (THD, 3rd/5th/7th harmonics, sidebands for broken rotor bar screening `f(1 ± 2s)`).
11. **Add negative-sequence impedance model** to analyze unbalanced steady-state operation quantitatively instead of only withholding balanced equations.
12. **Add iterative nonlinear saturation sweep** for synchronous machines using the imported OCC curve.

## Priority 4 — Scientific ML & Validation Roadmap
13. **Collect multi-machine datasets** (minimum 3–5 independent physical machines per class) with calibrated sensor scaling before claiming transferable fault classification accuracy.
14. **Add GroupKFold / Leave-One-Machine-Out validation** directly in `startup_ai.py` whenever multiple physical machines are present per class.
15. **Reduce feature multicollinearity** (e.g., drop one of `rms_last_first` / `cycle_rms_cv`, `r = 0.935`) and consider frequency-domain MCSA features (`f(1 ± 2s)` sideband amplitudes) once steady-state recordings with known slip are available.
16. **Add a regression test for the real Tk UI** (with `xvfb` on Linux or desktop runner on Windows) covering all 3 target resolutions and verifying zero overflow across all 9 pages.
