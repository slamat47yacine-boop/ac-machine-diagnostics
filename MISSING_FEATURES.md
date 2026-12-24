# Missing Features — AC Machine Diagnostics (v0.9)

**Date:** 2026-12-24

## 1. Electrical Engineering & Modeling Gaps
- **No winding temperature correction** (e.g., adjusting cold DC `Rs` to rated insulation class temperature 75 °C / 115 °C).
- **No separation of core loss vs mechanical friction/windage loss** in the induction motor no-load test (requires multi-voltage no-load extrapolation to `V → 0`).
- **No full graphical loss-separation line** in the approximate induction circle diagram (Boughrara course method separating stator Cu, rotor Cu, and constant losses).
- **No nonlinear iterative saturation sweep** for synchronous machines (current `model_curves()` uses fixed reactances at constant excitation).
- **No deep-bar / double-cage rotor model** (skin effect at blocked rotor / starting is not modeled; `Rr'` is frequency-independent).
- **No transient / dynamic simulation** (direct-on-line startup, star-delta, soft starter, DC injection braking, counter-current braking are metadata only).
- **No single-phase or two-phase machine models** (explicitly rejected by `diagnose()` and `estimate()`).
- **No permanent-magnet synchronous machine (PMSM) specific back-EMF/flux-linkage model** (`Permanent magnet` is metadata only).
- **No frequency conversion for AC tests** (`test_frequency != frequency` withholds parameter transfer rather than scaling `X ∝ f`).
- **No automatic extraction of Potier/OCC/SCC curves from PDF/image plots.**
- **No unbalanced steady-state equivalent circuit solver** (symmetrical-component negative-sequence impedance model `Z1, Z2` is not implemented).
- **No harmonic analysis / THD / FFT spectrum** (only fundamental least-squares phasor fit on waveforms).

## 2. Diagnostic, Data & ML Gaps
- **No synchronous machine fault classifier** (only unlabelled UFFS generator CSVs exist).
- **No independent-machine validation for induction motor ML** (43 AGH startup files represent 4 motor/condition groups, 1 motor per class).
- **No sensor scaling / physical unit calibration** on the bundled AGH `.dat` and UFFS `.csv` files.
- **No calibrated prediction probabilities / formal OOD uncertainty** (only min/max bounding-box rejection on 6 features + voltage).
- **No bearing fault, eccentricity, or stator inter-turn short-circuit datasets or models.**
- **No live hardware / DAQ / Modbus / serial streaming** (Live Graphs is replay-based only).

## 3. UI & Reporting Gaps
- **No native LaTeX compiler bundled** (`pdflatex` is not installed on this Windows host; PDF fallback works).
- **No interactive plot zooming/panning in the Engine animated MMF panel** (`toolbar=False`).
- **No UI button wired to `load_bundled_startup()`, `import_time_series(reference=True)`, `circle_demo()`, `sync_demo()`, or `open_rec()`.**
- **No built-in LaTeX preview viewer or single-click "open generated PDF" button after export.**
- **No synchronous-specific X/Y preset buttons** (`Power vs load angle`, `Voltage vs excitation`, `Efficiency vs power`, `PF vs load` currently require manual dropdown selection).
- **No localization / French UI toggle** (despite French-curriculum engineering context).
