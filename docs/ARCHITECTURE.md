# Requested module architecture — v0.6

The main menu order is Main, AS DB, S DB, Engine, S diagrams, AS diagrams, Live Graphs; AI is the final independent section retained from the earlier specification.

## File structure
```
main.py                         # root VS Code launcher
src/acdiag/
  main.py                       # app and Main case controller
  asynchronous_db.py            # AS database page and raw startup work
  synchronous_db.py             # S database page and generator import
  engine.py                     # engine interface, inverse fit and fields
  synchronous_diagrams.py       # S experiments and phasor methods
  asynchronous_diagrams.py      # AS circle
  live_graphs.py                # time series, replay and both X/Y labs
  ai.py                         # classifier UI and experiment management
  shared/
    ui.py                       # style/widgets/plot helpers
    database_browser.py         # common SQLite browser/import/export UI
    graph_workspace.py          # case overview, transfer and characteristic workspace
  core/
    catalog.py                  # common normalized database and source index
    electrical.py               # raw evidence, time-domain phasors, slip fit
    estimation.py               # constraint solver and experiment identification
    diagrams.py                 # pure diagram equations and MMF
    characteristics.py          # steady-state model sweeps
    time_series.py              # numeric series validation, equation-based time plots
    startup_ai.py               # data feature extraction, fitted models and validation
  data/                         # original workbook, recordings and trained model
  __main__.py                   # python -m acdiag
  diagnostic_app.py             # small v0.5 compatibility entrypoint
tests/
samples/
docs/
FEATURES.md
```

Dependencies flow from the page modules to shared helpers and the numerical core. Main composes the page classes (mixins) into one Tk application, with a common app state; only Main owns navigation and case editing. Pages are not independently launched programs. The catalog uses one SQLite schema and shared source data for both family-specific DB pages. Main sends raw input dictionary and measured curve data to the engine's pure estimate function; result dict holds known values, origin, formulas, findings, rated reference and case point. Diagram and live graph modules use those same results, never turn estimates into raw readings. AI has its separate domain and model validation; it does not override the physical diagnostic case.
