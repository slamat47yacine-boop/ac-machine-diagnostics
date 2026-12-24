# AC Machine Diagnostics v0.6 — complete feature inventory

## 1. Main — main.py
- Machine classification: synchronous or asynchronous; motor, generator or synchronous compensator; Y/Delta; radial/axial construction; squirrel-cage, wound/slip-ring, cylindrical, salient or permanent-magnet rotor; grid/isolated; saturated/unsaturated.
- Optional metadata: single/two/three phase, sequence, winding and pole-winding style, armature/inductor arrangement, excitation type, wound rotor circuit, starting/braking type. These labels describe a case; they are not separate transient simulation engines.
- Nameplate: rated line voltage/current, electrical/shaft power type, apparent power, PF and direction, frequency, pole pairs, rated field current, speed and optional efficiency. Load/save nameplate by machine ID.
- Actual measurements: three line voltages/currents, total passive P/Q/S and PF, optional speed, field current, shaft power/torque; instrument, source, conditions; source type; balanced-operation declaration; optional explicit rated V/PF assumptions.
- Experiment forms: DC resistance or voltage/current; induction no-load and blocked rotor, including optional approximate leakage split; synchronous OCC/SCC point or imported curves, slip and zero-PF experiments; independently known electrical parameters in ohms or per-unit.
- Automatic diagnostic refresh after editing. Phase-specific excess-current and imbalance screening; voltage rating deviations, operational power/slip sign and consistency checks, measured negative sequence when waveform data are available, matched healthy baseline residuals and missing-data notices. Results display numbers, origin, units, equations/prerequisites, and unknowns. Input changes invalidate stale results.
- Case JSON save/open, healthy reference capture, synchronized waveform CSV/XLSX import (Y phase-neutral voltage and inward current; manual mapping verification for headerless source files), illustrative balanced/unbalanced cases and direct links to diagrams and Live Graphs.

## 2. AS DB — asynchronous_db.py
- Persistent common database, asynchronous/unknown/all filters, search, provenance and unit columns.
- Excel all-sheet and CSV import; standard schema and exact-duplicate suppression; canonical CSV export.
- 43 original reduced-voltage induction motor startup records (source labels: healthy, one broken bar, two broken bars, damaged ring). Browse, inspect raw current traces, and transfer recorded data to AI.
- Raw recording scale is unverified; no automatic reinterpretation as calibrated amperes.

## 3. S DB — synchronous_db.py
- Same persistent catalog/schema; synchronous/unknown/all filter; browse, search, Excel/CSV imports and export.
- Three original unlabelled synchronous generator CSVs. Raw channel preview, manual frequency/channel-map/units/sign confirmation before synchronized Main waveform analysis.
- Shared catalog: 3,896 unique parameter rows on fresh seed, not 3,896 physical machines. Source roles retained (reference, prior workbook, illustrative, experimental, catalog). Unknown families/units remain unknown.

## 4. Engine — engine.py and core/
- Balanced three-phase algebra: line/phase conversion, S, P, Q, PF, phase angle, terminal R/X/Z, per-unit base and power consistency checks. Missing independent quantities remain unknown.
- Time-domain phasors, positive/negative/zero sequence, RMS and synchronized instantaneous phase-power computation; distinction between fundamental Q and general unbalanced apparent-power sum.
- Stator resistance from DC line test with Y/Delta conversion; stator copper loss (including same-R unbalanced Y loss); fundamental winding flux-linkage estimate from known Rs and synchronized voltage/current.
- No-load effective parallel branch, blocked-rotor R/X/Z; approximate test-derived IM circuit with independently supplied leakage ratio and explicitly lumped rotational/core losses.
- Xs from matched-excitation OCC/SCC, Xd/Xq from compatible slip test, Potier parameters from measured OCC/SCC/ZPF. No AC parameter transfer at mismatched test/operating frequency.
- Synchronous speed and slip; conditional inverse slip/speed fit with identified induction circuit, V/I/P and residual/ambiguity checks. Electromagnetic torque, converted power, copper and modeled branch losses from compatible circuit. Shaft power/torque and efficiency only when sufficient independent electrical/shaft inputs exist.
- Animated dimensionless winding MMF comparison: radial annulus and unfolded uniform axial stack, shared color scale, reference from rating or verified matched healthy baseline; measured/fundamental current estimates; assumed phase angles labelled. No geometry-derived tesla or axial leakage.

## 5. S diagrams — synchronous_diagrams.py
- Auto-filled case overview: phase RMS vs rated, signed power and terminal impedance triangles; waveform phase vectors when available.
- Smooth pole linear Behn–Eschenburg; salient linear Kapp; smooth saturated Potier; salient saturated Blondel.
- Synchronous phasor voltage/EMF vectors; OCC/SCC measured graphs and interpolation, identified Xs, Potier triangle and parameter results. Compatible rotor/saturation selection and explanatory missing prerequisites.
- Independent hand-entered diagrams and clear illustrative examples.

## 6. AS diagrams — asynchronous_diagrams.py
- Common case overview.
- Test-based approximate circle from actual no-load and locked-rotor U/I/P, Rs, frequency and connection. Shows geometric locus, motoring arc, no-load/locked endpoints, applicable operating point, torque-slip and estimated maximum sampled motoring torque.
- Independent hand-entered circle examples and transfer to Live Graphs.

## 7. Live Graphs — live_graphs.py
- **Time series:** CSV/XLSX with time_s and any numeric columns, separate comparison/reference import, selectable numeric channel, animated playback cursor/play/pause/reset, source-preserving export; raw bundled startup channel replay.
- Main case transfer: original synchronized phase voltage/current and instantaneous power traces when actually provided; five-period ideal fundamental reconstruction from confirmed balanced RMS inputs, actual frequency and known phase angle. Current-only trace with arbitrary independent phase if relative angle unavailable. Nameplate sinusoidal reference is a model, not certified healthy data.
- From confirmed balanced sampled RMS rows, derive additional P/Q/S, PF, current or voltage where solvable, slip from speed/f/p, shaft power from measured shaft torque/speed. Preserve missing samples and original columns. No invented dynamic speed or torque trace.
- X/Y characteristic labs for SM and IM, independent reference circuit inputs, axis dropdowns and presets: torque vs speed, speed vs current, P vs current, Q vs P. Other supported combinations include slip, angle, n, V, I, P, Q, S, PF, torque, converted/shaft power, winding/rotor/core losses, R/X/Z and arbitrary imported numeric columns. A time import can transfer its actual channels into the X/Y lab, including time_s.
- Models: induction equivalent circuit (motor/generator/plugging ranges), single-reactance synchronous model and unsaturated salient two-reactance model. A fallback approximate motoring curve from circle parameters. Rated/selected-voltage reference model, second case-voltage model when different, nameplate point, matched healthy point, actual measured or conditional case point and imported measured points. Export reference curve to CSV.
- Saturated SM methods are supported as phasor operating points, not complete saturated sweeps. For grid-connected SM at fixed frequency, speed is constant in the steady-state model, so angle characteristics are more informative than variable-speed curves.

## 8. AI — ai.py and core/startup_ai.py
- Fitted random forest bundled with training dataset, original 43 recordings retained, six time-domain input features and portable data-only serialized model.
- Train/retrain forest and logistic regression, recording-level fivefold cross-validation, confusion matrices and accuracy, macro F1, precision and recall. Current recording CV: random forest 65.12%, logistic regression 60.47%.
- Classify compatible new startup recordings using in-domain voltage/feature-range gate; source labels and model predictions kept distinct. No false held-out evaluation of the fitted model on training cases.
- No independent-machine validation or labelled synchronous fault model. This is exploratory classification, not proven universal fault certainty, severity or remaining life.

## Sources and scope
Boughrara AC Electrical Machines (course supplied by user), prior unified workbook, original AGH startup DOI 10.5281/zenodo.17048028, UFFS generator DOI 10.5281/zenodo.3235668. Compact archive includes original data and trained model; no multi-gigabyte library. See docs/REFERENCES.md for equations and provenance. No compulsory mechanical dimensions. Diagnostic screening and estimates, not repair instructions.
 
## Explicit limitations
Three-phase electrical models are implemented; one/two-phase classes, rotor construction and starting/braking labels are metadata except the compatible steady-state models. No hardware acquisition driver. Playback is time-domain replay or reconstructed fundamental, not physical sensor streaming. No general transient mechanical dynamics, actual spatial B-field, full saturated sweep, verified universal ML diagnosis or PDF report engine. Native Windows/Python 3.14 verification still required; automated numerical and headless workflows tested on Python 3.12 Linux.
