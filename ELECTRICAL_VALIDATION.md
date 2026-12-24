# Electrical Validation — AC Machine Diagnostics (v0.9)

**Date:** 2026-12-24  
**Primary Reference:** Kamel Boughrara, *AC Electrical Machines*, National Polytechnic School, Algiers (as documented in `docs/REFERENCES.md`). Note: The PDF itself is not present in the workspace, so equations were independently verified from first principles of AC electrical machine theory and checked against the documented section references.

## 1. Conventions Verified

| Convention | Implementation | Verification |
|---|---|---|
| Passive sign convention | `P > 0`, `Q > 0` entering machine (inductive absorption). Generator export: `P < 0`, lagging generator outward `Q < 0` (passive capacitive). | Verified in `electrical.py`, `estimation.py`, `diagrams.py`, `characteristics.py`. |
| Star (`Y`) conversion | `Vphase = Vline / √3`, `Iphase = Iline`. `3 Vph Iph = √3 Vline Iline`. | `400 V, 10 A` → `230.9401 V, 10.0 A`, `S = 6928.2032 VA`. Pass. |
| Delta (`Δ`) conversion | `Vphase = Vline`, `Iphase = Iline / √3`. `3 Vph Iph = √3 Vline Iline`. | `400 V, 10 A` → `400.0 V, 5.7735 A`, `S = 6928.2032 VA`. Pass. |
| DC resistance test | `Y`: `Rs = Rdc_line / 2`. `Δ`: `Rs = 3 × Rdc_line / 2` (parallel `Rs || 2Rs = 2Rs/3`). | `U=10 V, I=5 A` (`Rline=2 Ω`) → `Y: 1.0 Ω`, `Δ: 3.0 Ω`. Pass. |
| Per-unit impedance base | `Zbase = 3 Vphase,rated² / Srated`. | Verified for Delta `400 V, 24 A` in `test_per_unit_delta`. Pass. |
| Terminal vs winding impedance | `Rt = P / (3 Iph²)`, `Xt = Q / (3 Iph²)`, `|Z| = Vph / Iph`. Explicitly separated from `Rs, Xs`. | Confirmed in `INFO` labels and `estimation.py` basis strings. Pass. |
| Symmetrical components | `V0=(Va+Vb+Vc)/3`, `V1=(Va+aVb+a²Vc)/3`, `V2=(Va+a²Vb+aVc)/3`, `a=e^{j2π/3}`. | Verified by `test_waveform` (`|V1|=230 V`, neg seq `< 1e-9%`). Pass. |
| Synchronous speed & slip | `ns = 60 f / p`, `s = (ns − n) / ns`, `ωs = 2π f / p`. | Exact for `50 Hz / p=3` (`1000 rpm`) and `60 Hz / p=2` (`1800 rpm`). Pass. |
| Power balance (IM) | `Pin = Pcu_s + Pcu_r + Pcore + Pconv`, `Pag = 3|Ir|²Rr'/s`, `Tem = Pag/ωs`, `Pconv = (1−s)Pag`. | Error `9.095e-13 W` in exact sweep (`s=0.04`). Pass. |
| Power balance (SM) | `P = Pconv + 3 Rs Iph²` (passive sign; generator `P<0` ⇒ `Pconv = P − Pcu < 0`). | Verified: `P=-8475.50 W`, `Pcu=470.30 W`, `Pconv=-8945.80 W`. Pass. |

## 2. Asynchronous Machine Experiments Status

| Method / Test | Status | Notes & Limitations |
|---|---|---|
| DC resistance test | Fully implemented | Assumes identical windings at test temperature; no temperature correction (e.g., to 75 °C). |
| No-load test (*essai à vide*) | Fully implemented (lumped) | Computes parallel `R0, X0` and approximate `Rm, Xm` after `Rs + jXs` drop. Rotational friction/windage losses are **not** separated from core loss. |
| Blocked-rotor test (*essai à rotor bloqué*) | Fully implemented | Computes `Z_locked, R_locked, X_locked` at `test_frequency`. Requires `test_frequency == frequency` to populate circuit estimates. |
| Equivalent circuit identification | Fully implemented (conditional) | Requires explicit `leakage_split` fraction (or known `Xs`/`Xr'`) and `Rs`. Refuses to invent unique split when underdetermined. |
| Circle diagram | Partially implemented | Uses approximate fixed no-load branch and linear voltage scaling. Does not reproduce the full graphical loss-separation line (copper + friction + core) from Boughrara's course. |
| Loaded operation & slip fit | Fully implemented | `fit_slip()` solves balanced 2-equation (`|I|`, `P`) inverse problem over motor `(0,1)` or generator `(-1,0)` range; rejects boundary hits, >10% residuals, and non-unique minima. |

## 3. Synchronous Machine Experiments Status

| Method / Test | Status | Notes & Limitations |
|---|---|---|
| Open-circuit characteristic (OCC) | Fully implemented | Requires strictly increasing `excitation_A, emf_phase_V` CSV/XLSX; linear interpolation only, **no extrapolation**. |
| Short-circuit characteristic (SCC) | Fully implemented | Same monotonic validation; computes `Xs = √((Eoc/Isc)² − Rs²)` at matched excitation. |
| Zero power factor (ZPF) test | Fully implemented | Used directly in Potier triangle construction (`Jd, Vd, Id`). |
| Potier method | Fully implemented | Unique intersection of OCC with translated air-gap line; yields `alpha` (A/A) and `leakage` (Ω). Small-`Rs` approximation during identification. Verified on Case 2: predicted `If = 1.3865 A` vs measured `1.38 A`. |
| Slip test | Fully implemented | `Xd = √((Vph/Imin)² − Rs²)`, `Xq = √((Vph/Imax)² − Rs²)`, constant voltage, linear regime. |
| Behn-Eschenburg method | Fully implemented | Linear unsaturated cylindrical-rotor phasor `E = V + (Rs + jXs) I` (generator outward). |
| Kapp method | Fully implemented | Linear unsaturated salient-pole two-reactance phasor; verified exact agreement with `salient_sweep()`. |
| Blondel method | Fully implemented | Saturated salient-pole model using OCC on direct axis and linear `Xq` on quadrature axis. Verified on Case 2: predicted `If = 1.3862 A` vs measured `1.38 A`. |
| Saturated vs unsaturated operation | Partially implemented | Phasors handle saturation via OCC lookup; steady-state angle **sweeps** in `model_curves()` still use fixed reactances at constant excitation (not full nonlinear saturation iteration). |

## 4. Subtle Discrepancies & Validity Notes

1. **Test A `circle_rr` vs `rr`:** `circle_rr = 3.578 Ω` vs approximate blocked-rotor `rr = 2.725 Ω`. Both are mathematically correct for their respective models (the circle model retains the parallel no-load current `A` inside `I_sc - A`, shifting `Re(1/(B-A))` upward relative to `R_sc`). Both are clearly distinguished with separate keys and origin labels.
2. **Case 1 (`CALIS_CAKI_IM_2p2kW` loaded) power residual:** Rounded published Table 3 parameters yield `Pcu_s + Pcu_r + Pcore + Pconv = 2738.24 W` vs entered `P = 2701 W` (`1.38%` difference, within `fit_slip`'s 10% tolerance).
3. **Unbalanced Delta copper loss:** Withheld when only line current magnitudes are entered because winding phase currents cannot be uniquely recovered without phase angles/waveforms. Correct physical behavior.
4. **SM `Rs = 0` Behn-Eschenburg sweep:** `model_curves()` requires `rs > 0` for `sweep('Synchronous', ...)`, though `salient_sweep()` allows `rs >= 0`.
5. **Magnetic field MMF:** Generated analytically from `F(θ, t) = (2/3) Σ A_k cos(ωt + φ_k) cos(pθ − 2πk/3)`. Normalized to dimensionless MMF — **never** labelled as flux density in tesla and explicitly labelled as a schematic uniform-stack model rather than FEM.
