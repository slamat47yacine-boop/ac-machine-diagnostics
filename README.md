# AC Machine Diagnostics — v0.6.0
University electrical machine diagnosis and estimation project. Offline, source-editable, compact. The v0.4 design, requested modular navigation sections, existing datasets, and exploratory trained model remain. The new main case links electrical calculations to all graph pages.

## Run on Windows (Python 3.14)
Extract the archive, then double-click Run_Python314.bat. The first launch creates a virtual environment and installs dependencies. Alternatively open PowerShell in the extracted folder:
```powershell
py -3.14 -m venv .venv314
.\.venv314\Scripts\python.exe -m pip install --upgrade pip
.\.venv314\Scripts\python.exe -m pip install .
$env:PYTHONPATH = "$PWD\src"
.\.venv314\Scripts\python.exe -m acdiag
```
Open the directory in VS Code and choose .venv314\Scripts\python.exe as interpreter. The release targets Windows CPython 3.14; automated verification here used Linux Python 3.12.16. Desktop visual inspection on Windows is still required.

## Requested architecture
Main → AS DB → S DB → Engine → S diagrams → AS diagrams → Live Graphs → AI. The actual source is separated into those page modules under src/acdiag, with common helpers and a pure numerical core. Open root main.py in VS Code for direct execution after dependencies are installed. See docs/ARCHITECTURE.md and FEATURES.md for every module and included feature.

## What's new
- Main workspace: independent nameplate, actual measurements, and experiment inputs, with persistent nameplates and case JSON.
- Automatic diagnostic refresh after each input change, with explicit numeric evidence, phase-specific warnings and stale-result clearing for invalid input.
- Electrical equation solver: partial readings under confirmed balanced sinusoidal conditions, P, Q, S, PF, phase quantities, terminal R/X/Z, winding resistance, speed/slip and conditional torque/power estimates. Each known or unknown value has provenance and an equation or prerequisite. Double-click a table entry to read its details.
- Optional, explicit nameplate voltage/PF assumptions; never silently replace missing observations with ratings.
- DC resistance, no-load, blocked-rotor, OCC/SCC, slip and zero-PF tests. AC tests must match operating frequency for model transfer. Optional approximate induction circuit identification with user-specified leakage split and explicit lumped no-load branch limitations. Circuit values can use ohms or per-unit.
- Generate case graphs: automatic family-specific graph transfer. Main values produce phase-vs-rating plots, power and impedance triangles (or fundamental waveform phasors for unbalanced recorded data), appropriate synchronous vector diagram, induction circle, and configurable X/Y characteristics in the separate Live Graphs page when prerequisites are met. Model reference and case-voltage curves are distinct from case/rated/healthy operating points. Fields can use main data directly. Live Graphs also includes time-domain playback, measured/reference imports, ideal fundamental traces, and selectable parameter plots.
- Existing source-backed SQLite/Excel database, recording import, supervised startup experiment, healthy baseline comparison, and field animations are retained.

## Quick test
1. On Main, click Balanced example. P, Q, S, terminal R/X, Rs from DC and speed/slip should appear automatically.
2. Click Generate case graphs. Asynchronous graphs opens, including the case overview, circle from the illustrative test points, and the corresponding X/Y laboratory under Live Graphs.
3. Return to Main; select Unbalanced example. Phase-specific warning and summary change. Change a current RMS value: diagnosis updates without the button.
4. Open Live Graphs: choose Time series, then Play; switch to Asynchronous X/Y and select Torque vs speed or Speed vs current.
5. Enter your real nameplate / readings / tests in their own tabs. Blank means unknown. Select balanced ONLY when observed conditions support balanced sinusoidal modeling.

## Scientific limits
No guessed physical winding parameters or automatic fault certainty. Terminal equivalent resistance is not the winding resistance. Built-in screening limits and consistency thresholds are transparent engineering criteria, not standards. A nameplate is not a verified healthy baseline. Actual flux density / leakage and machine-specific axial geometry need additional data. Graphs are analytical models or observed points; no measured curve is fabricated from a single point. The AI remains exploratory (43 induction startup records, recording-level validation only), no independent-machine or synchronous fault-classifier validation. Existing database unknowns stay unknown; import new sheets under the same structure. No mandatory dimensions; shaft data are optional. No reporting priority. See USER_GUIDE.md and docs/REFERENCES.md. Complete implemented features and limitations are listed in FEATURES.md.

## Tests
```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv314\Scripts\python.exe -m unittest discover -s tests -p "test_v0*.py" -v
```
