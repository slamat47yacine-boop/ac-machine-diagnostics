# Technical Audit — AC Machine Diagnostics (v0.9)

**Date:** 2026-12-24  
**Environment:** Windows, Python 3.14.3 (`.venv314`), Tk 8.6, NumPy 2.5.5, SciPy 1.18.1, Pandas 3.1.2, OpenPyXL 3.1.5, scikit-learn 1.10.0, Matplotlib 3.11.2  
**Backup created before edits:** `.acdiag_patch_backups/audit_backup_20261224_115032`

## 1. Architecture Overview

The application uses a single-window Tkinter mixin architecture rooted at `App` (`src/acdiag/main.py`) with 9 navigation pages:

| Page | Module | Responsibility |
|---|---|---|
| Main / diagnosis | `acdiag.main` + `acdiag.studio` | Active candidate form, nameplate, measurements, experiments, live diagnosis, session save/restore, LaTeX/PDF export |
| Evidence & data | `acdiag.references09` | Local Excel workbook (`AC_Records.xlsx`) management, healthy comparison, current-shape ranking |
| AS DB | `acdiag.asynchronous_db` | SQLite catalog browser filtered to asynchronous records, raw startup trace preview |
| S DB | `acdiag.synchronous_db` | SQLite catalog browser filtered to synchronous records, headerless generator CSV preview/import |
| Engine / fields | `acdiag.engine` | Slip/speed inverse fit UI and animated radial/axial normalized MMF visualization |
| S diagrams | `acdiag.synchronous_diagrams` | Overview, OCC/SCC import, synchronous reactance identification, Potier triangle, Behn-Eschenburg/Kapp/Potier/Blondel phasors |
| AS diagrams | `acdiag.asynchronous_diagrams` | Overview, test-based circle diagram and torque vs slip curve |
| Live graphs | `acdiag.live_graphs` | Recorded/reconstructed time-series replay, CSV/XLSX import, RMS derivation, configurable X/Y lab |
| AI / experiments | `acdiag.ai` | Active-candidate startup classification and reference model validation (43 AGH `.dat` recordings) |

Core numerical modules under `src/acdiag/core/`: `catalog.py`, `characteristics.py`, `comparison.py`, `diagrams.py`, `electrical.py`, `estimation.py`, `startup_ai.py`, `time_series.py`.  
Shared UI helpers under `src/acdiag/shared/`: `ui.py`, `scroll_page.py`, `database_browser.py`, `graph_workspace.py`.

## 2. Key Architectural Findings

### Critical / High
1. **Stale non-editable package in `.venv314\Lib\site-packages\acdiag`** — Importing `acdiag` without `PYTHONPATH=src` loads an older v0.6 copy instead of `src/acdiag` (v0.9). `main.py` works around this via `sys.path.insert(0, .../src)`, and the `.bat` launchers set `PYTHONPATH=%CD%\src`, but invoking the installed `acdiag` entry point directly runs stale code.
2. **Version mismatch in `pyproject.toml`** — Was `0.6.0` (fixed to `0.9.0`).
3. **Unverified Excel candidate provenance** — `references09.py:use_record()` previously forced `origin='User measured'` on any loaded Excel candidate row, which could allow an unverified row to pass the `capture()` healthy-reference gate. Fixed to `origin='Estimated'`.
4. **Imported time series excluded from LaTeX/PDF export** — `studio.py:write_study()` skipped the time-series figure whenever `self._time_imported` was `True`. Fixed.

### Medium
5. **Decimal comma rejected in numerical paths** — `shared/ui.py:numeric()`, `core/electrical.py:diagnose()`, `core/estimation.py:value()`, `references09.py`, `studio.py:hints()`, `asynchronous_diagrams.py:circle_draw()`, and `main.py` threshold parsing raised `ValueError` on `"3,25"` / `"400,5"`. Fixed.
6. **Overlapping animation timer in `engine.py`** — `tick()` scheduled `root.after(150, self.tick)` without storing or cancelling the timer ID, causing multiple concurrent loops on rapid Play/Pause/Play and uncancelled callbacks on exit. Fixed.
7. **Horizontal UI overflow at 1280×720 / 1366×768** — Default `Treeview` column widths forced `Main / diagnosis` to `1468 px` (+403 px overflow) and both DB pages to `1184 px` (+119 px overflow). Reduced default column widths (keeping inner horizontal scrollbars): DB overflow reduced to `0 px`, Main overflow reduced to `+148 px`.
8. **LaTeX escaping corrupted French accents and Greek symbols** — `studio.py:esc()` used `.encode('ascii', 'replace')` after NFKD normalization, turning `é` into `e?` and `α` into `?`. Fixed with explicit Greek symbol mapping and `.encode('ascii', 'ignore')`.

### Low / Code Hygiene / Dead Code
9. **Dead/unwired methods**:
   - `asynchronous_diagrams.py:circle_demo()` — never wired to UI.
   - `synchronous_diagrams.py:sync_demo()` — never wired to UI.
   - `live_graphs.py:load_bundled_startup()` — never wired to UI.
   - `live_graphs.py:import_time_series(reference=True)` — only ever called with `reference=False`.
   - `shared/database_browser.py:open_rec()` — defined but never bound to a button.
   - `shared/graph_workspace.py` line 103 created an unused `Figure()` immediately overwritten on line 189 (removed).
10. **Duplicated / redundant logic**:
    - `open_case_field()` calls `go('Engine / fields')` (which already calls `refresh_engine()` → `copy_field()`) and then calls `copy_field()` a second time.
    - `estimate()` and `diagnose()` both compute `ns`, `imbalance`, `P`, `Q`, `S`, `stator_loss_W`; `main.py` merges both outputs.
    - Decimal parsing helper logic is duplicated in `shared/ui.py`, `core/electrical.py`, `core/estimation.py`, and `references09.py`.
11. **Hardcoded demonstration values**:
    - `demo()` (`main.py`), `circle_demo()`, `sync_demo()`, and `examples08.json` are clearly labelled as illustrative examples or published literature cases. No silent fake data injection was found in diagnostic calculations.
12. **Minor cosmetic issue**:
    - IEEE-754 negative zero (`-0.0`) appeared for zero active power and terminal resistance in generator PF=0 mode (normalized to `+0.0` in `estimation.py`).
    - `graph_workspace.py` used raw variable identifiers (`current_A`, `active_W`, etc.) as axis labels (fixed with `AXIS_LABELS` mapping with physical units).

## 3. Active Candidate Integration & Isolation

Verified programmatically and in real Tkinter:
- `case_scope(d)` keys on `(machine_id, family, mode, connection, frequency, pole_pairs, rotor, network, saturation, phase_system, sequence)`.
- Switching `SM` (with OCC/SCC curves) → `AS` (without OCC/SCC) via `load_candidate_snapshot()` calls `reset_case_views()`, clearing `occ`, `scc`, `wave`, `wave_summary`, `wave_snapshot`, `_candidate_ml`, `_graph_signatures`, `_time_frames`, `circle_data`, and stopping both animations.
- Navigating to `S diagrams` while an `Asynchronous` candidate is active redirects cleanly to `AS diagrams`.
- All 6 exported LaTeX/PDF reports were checked for cross-candidate `machine_id` strings: **0 leaks across all 6 cases**.
- All 100 rapid `app.run()` cycles completed in **723.3 ms** (`7.23 ms/cycle`).

## 4. Database, Excel & Security Integrity

- Syntax check (`compileall.compile_dir('src/acdiag')`): **passed**.
- `unified.xlsx`: 3 sheets (`Records`: 3,485×8, `Experimental_features`: 43×10, `Schema`: 8×2).
- Fresh SQLite `Catalog`: **3,896 rows** (`asynchronous`: 1,523; `synchronous`: 109; `unknown`: 2,264).
- Saved candidates are stored with role `candidate_unverified` (or `candidate_illustrative` for illustrative examples), never `healthy` or `reference`.
- Duplicate saves are idempotent (`INSERT OR IGNORE` with SHA-256 content-addressed `record_id`).
- `AC_Records.xlsx` validation correctly rejects duplicate `record_id`, missing `fault_label`, formula cells (`=...`), negative magnitudes, invalid pole pairs, zero frequency, invalid enums, and inconsistent `P > S`.
- `pdflatex` is invoked with `-no-shell-escape -interaction=nonstopmode -halt-on-error` (safe against shell injection).
- Real user database `%LOCALAPPDATA%\ACDiagnostics\catalog.sqlite` could not be opened inside the restricted sandbox (`sqlite3.OperationalError: unable to open database file`); it was NOT modified or deleted. All destructive tests used temporary directories.
