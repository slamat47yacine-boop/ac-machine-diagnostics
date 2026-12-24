# UI Validation — AC Machine Diagnostics (v0.9)

**Date:** 2026-12-24  
**Environment:** Real Tkinter (`tk 8.6`) on Windows host  
**Detected display resolution:** `1280 × 720`  
**Detected Tk scaling factor:** `1.3320` (~128 DPI effective)

> **Environment limitation:** Because the host display is `1280 × 720`, Windows clamped `root.geometry("1920x1080")` and `root.geometry("1366x768")` down to the physical screen bounds (`view ≈ 1069 × 612` inside the 180 px sidebar). Multi-DPI Windows display-scaling tests (100% / 125% / 150%) and visual screenshot capture could not be executed in this headless shell session.

## 1. Page Overflow Measurements (Before vs After Fix)

| Page | View Size (1280×720) | Req Size (Before) | H-Overflow (Before) | Req Size (After) | H-Overflow (After) | V-Scroll |
|---|---:|---:|---:|---:|---:|---:|
| Main / diagnosis | `1065 × 612` | `1468 × 833` | **+403 px** | `1213 × 833` | **+148 px** | 221 px |
| Evidence | `1065 × 612` | `725 × 697` | 0 px | `725 × 697` | **0 px** | 85 px |
| Asynchronous DB | `1065 × 612` | `1184 × 466` | **+119 px** | `884 × 466` | **0 px** | 0 px |
| Synchronous DB | `1065 × 612` | `1184 × 466` | **+119 px** | `884 × 466` | **0 px** | 0 px |
| Engine / fields | `1065 × 612` | `1006 × 887` | 0 px | `1006 × 887` | **0 px** | 275 px |
| Synchronous graphs | `1005 × 531` | `974 × 900` | 0 px | `974 × 900` | **0 px** | 369 px |
| Asynchronous graphs | `1065 × 612` | `974 × 814` | 0 px | `974 × 814` | **0 px** | 202 px |
| Live graphs | `1065 × 612` | `1024 × 730` | 0 px | `1024 × 730` | **0 px** | 118 px |
| AI / experiments | `1065 × 612` | `772 × 752` | 0 px | `772 × 752` | **0 px** | 140 px |

## 2. Interactive Checks Executed in Real Tk
- All 9 navigation pages opened cleanly with zero unhandled exceptions.
- Active-candidate family redirect verified: opening `S diagrams` while an `Asynchronous` case is active correctly redirected to `AS diagrams`.
- Magnetic field animation `play()` / `pause()` verified; changing `pole_pairs` (`3 → 4`) and single-phase currents (`ia=0, ib=5, ic=5`) updated `field_config` live.
- Candidate switching isolation verified (`SM` with OCC/SCC → `AS` without OCC/SCC cleared `occ`, `scc`, `wave`, `_candidate_ml`, and updated `active_title`).
- Decimal comma live input verified: `ia = "3,25"` now updates cleanly (`Live diagnosis • 29 known or derived values • 0 warning(s)`) instead of clearing results with `Input needs attention`.
- Performance responsiveness: **100 consecutive `App.run()` cycles completed in 723.3 ms (7.23 ms/cycle)** — no UI freeze.
- Clean shutdown (`app.close()`) cancels pending `_after_run`, `_field_after`, and `_time_after` timers and closes SQLite cleanly.

## 3. Remaining Usability Defects
1. **`Main / diagnosis` still has +148 px horizontal overflow** at `1280 × 720` due to the horizontal `Panedwindow` containing both the `Evidence` text box and the 5-column `result` table side by side (plus the 5-column input form). Stacking or reducing `Evidence` width / using 4 input columns would eliminate this completely without changing functionality.
2. **Screenshots** of visual alignment/overlapping text at 1920×1080 and 150% Windows scaling require manual inspection on a desktop display.
3. **`Synchronous graphs` measurement** occurred while hidden because the active case was Asynchronous (redirect active); inspect directly with a Synchronous case loaded on desktop.
