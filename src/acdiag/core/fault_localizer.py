# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Transparent multi-evidence fault localization and gap-filling advisor.

Fuses physical screening findings, equivalent-circuit/test estimates, Excel/DB
similarity evidence, and optional exploratory startup-ML output into ranked
fault-location hypotheses with explicit supporting evidence, contradicting
evidence, and recommended next measurements to close diagnostic gaps.

Scores are deterministic heuristic evidence-support indices (0-100), NOT
calibrated fault probabilities.
"""
from __future__ import annotations

import math
from typing import Any


def _num(x: Any) -> float | None:
    if x is None or str(x).strip() == "":
        return None
    s = str(x).strip()
    if "," in s and "." not in s and s.count(",") == 1:
        s = s.replace(",", ".")
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _phase_stats(d: dict[str, Any], prefix: str) -> dict[str, Any]:
    vals = [_num(d.get(f"{prefix}{p}")) for p in ("a", "b", "c")]
    present = [v for v in vals if v is not None]
    if len(present) < 3:
        return {"complete": False, "vals": vals, "count": len(present), "imb": None, "mean": None}
    mean = sum(present) / 3.0
    imb = 100.0 * max(abs(v - mean) for v in present) / mean if mean > 0 else 0.0
    return {
        "complete": True,
        "vals": vals,
        "count": 3,
        "mean": mean,
        "imb": imb,
        "min_idx": int(vals.index(min(vals))),
        "max_idx": int(vals.index(max(vals))),
        "min_val": min(vals),
        "max_val": max(vals),
    }


def _imbalance_pct(vals: list[float]) -> float:
    m = sum(vals) / len(vals)
    return 100.0 * max(abs(x - m) for x in vals) / m if m > 0 else 0.0


def localize_fault(
    d: dict[str, Any],
    cm: dict[str, Any],
    findings: list[dict[str, Any]],
    *,
    distances: list[Any] | None = None,
    resids: list[Any] | None = None,
    ml_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Rank candidate fault locations and identify missing diagnostic tests.

    Parameters
    ----------
    d : dict
        Active candidate form inputs.
    cm : dict
        Output from `estimation.estimate(d, occ, scc)`.
    findings : list[dict]
        Combined diagnostic findings from `diagnose()` and `estimate()`.
    distances : list, optional
        Normalized current-shape similarity rankings from `references09.rank()`.
    resids : list, optional
        Matched healthy baseline residuals from `references09.compare()`.
    ml_result : dict, optional
        Scoped exploratory startup ML result (`prediction`, `note`).
    """
    family = str(d.get("family", "Asynchronous"))
    mode = str(d.get("mode", "Motor"))
    conn = str(d.get("connection", "Y"))
    threshold = _num(d.get("threshold"))
    if threshold is None or threshold <= 0:
        threshold = 5.0

    v = cm.get("values", {})
    vs = _phase_stats(d, "v")
    cs = _phase_stats(d, "i")
    rated_i = v.get("rated_I")
    rated_v = v.get("rated_V")

    titles = " | ".join(str(x.get("title", "")).lower() for x in findings)
    invalid_titles = [str(x.get("title", "")) for x in findings if x.get("level") == "Invalid"]
    abnormal_titles = [str(x.get("title", "")) for x in findings if x.get("level") == "Abnormal"]

    v_neg = _num(d.get("voltage_negative_pct"))
    i_neg = _num(d.get("current_negative_pct"))
    has_wave = v_neg is not None or i_neg is not None

    vu = vs["imb"]
    iu = cs["imb"]
    v_imb = (vu is not None and vu > threshold) or (v_neg is not None and v_neg > threshold)
    i_imb = (iu is not None and iu > threshold) or (i_neg is not None and i_neg > threshold)
    v_bal = vs["complete"] and vu is not None and vu <= threshold and (v_neg is None or v_neg <= threshold)
    i_bal = cs["complete"] and iu is not None and iu <= threshold and (i_neg is None or i_neg <= threshold)

    near_zero = cs["complete"] and cs["mean"] and cs["mean"] > 0 and cs["min_val"] <= 0.05 * cs["max_val"]
    low_phase = "ABC"[cs["min_idx"]] if cs["complete"] else None
    high_phase = "ABC"[cs["max_idx"]] if cs["complete"] else None
    all_over_rated = bool(rated_i and cs["complete"] and all(x > rated_i * (1 + threshold / 100) for x in cs["vals"]))
    some_over_rated = bool(rated_i and cs["complete"] and any(x > rated_i * (1 + threshold / 100) for x in cs["vals"]))
    over_phases = [p for p, x in zip("ABC", cs["vals"]) if x is not None and rated_i and x > rated_i * (1 + threshold / 100)]

    # Data-completeness ratio (8 key diagnostic observables)
    checks = [
        vs["complete"],
        cs["complete"],
        rated_i is not None,
        rated_v is not None,
        v.get("active_W") is not None or v.get("pf") is not None,
        v.get("speed_rpm") is not None,
        v.get("rs") is not None,
        bool(resids),
    ]
    coverage_pct = round(100.0 * sum(bool(x) for x in checks) / len(checks), 1)

    # Candidate fault locations builder
    hyps: list[dict[str, Any]] = []

    def add_hyp(
        key: str,
        location: str,
        subsystem: str,
        support: list[tuple[float, str]],
        contra: list[tuple[float, str]],
        missing: list[str],
        next_tests: list[str],
    ) -> None:
        pos = sum(w for w, _ in support)
        neg = sum(w for w, _ in contra)
        # Heuristic evidence support index in [0, 100]: saturating positive net evidence
        net = max(0.0, pos - 0.65 * neg)
        score = round(100.0 * (1.0 - math.exp(-net / 45.0)), 1) if net > 0 else 0.0
        hyps.append({
            "key": key,
            "location": location,
            "subsystem": subsystem,
            "score": score,
            "raw_support": round(pos, 1),
            "raw_contradict": round(neg, 1),
            "supporting": [msg for _, msg in support],
            "contradicting": [msg for _, msg in contra],
            "missing": missing,
            "next_tests": next_tests,
        })

    # --- 1. Measurement / sensor / data-entry inconsistency ---
    m_sup: list[tuple[float, str]] = []
    m_con: list[tuple[float, str]] = []
    m_mis: list[str] = []
    m_tst: list[str] = []
    if invalid_titles:
        for t in invalid_titles[:4]:
            m_sup.append((32.0, f"Invalid/contradictory reading: {t}"))
        m_tst.append("Verify instrument polarity, units (W vs kW, line vs phase), and simultaneous capture.")
    else:
        m_con.append((10.0, "No algebraic or sign contradictions detected in entered readings."))
    if near_zero and v_bal:
        m_sup.append((12.0, f"Near-zero current on phase {low_phase} despite balanced line voltages — rule out open CT/clamp."))
        m_tst.append(f"Swap/check current probe on phase {low_phase} to exclude sensor disconnection.")
    add_hyp(
        "measurement_error",
        "Measurement / sensor / sign / entry error",
        "Instrumentation",
        m_sup, m_con, m_mis, m_tst,
    )

    # --- 2. Open phase / blown fuse / high-resistance terminal connection ---
    op_sup: list[tuple[float, str]] = []
    op_con: list[tuple[float, str]] = []
    op_mis: list[str] = []
    op_tst: list[str] = []
    if near_zero:
        op_sup.append((58.0, f"Near-zero current in phase {low_phase} ({cs['min_val']:.3g} A vs max {cs['max_val']:.3g} A)."))
        if iu is not None and iu >= 50:
            op_sup.append((25.0, f"Extreme current magnitude imbalance ({iu:.1f}%)."))
        if over_phases:
            op_sup.append((20.0, f"Healthy/remaining phase(s) {', '.join(over_phases)} overloaded above rated {rated_i:.3g} A."))
        if distances and distances[0][0] <= 0.15 and "open" in str(distances[0][1]).lower():
            op_sup.append((18.0, f"Current pattern matches reference '{distances[0][1]}' (distance {distances[0][0]:.3g})."))
    elif cs["complete"] and iu is not None and iu > max(20.0, 2 * threshold):
        op_sup.append((22.0, f"Severe current asymmetry ({iu:.1f}%), lowest phase {low_phase} ({cs['min_val']:.3g} A)."))
    elif i_bal:
        op_con.append((40.0, f"All three phase currents are balanced ({iu:.2f}% <= {threshold:g}%)."))
    if not vs["complete"]:
        op_mis.append("Line voltages Va/Vb/Vc missing — cannot confirm upstream fuse/supply loss vs terminal open.")
        op_tst.append("Measure all three line voltages (AB, BC, CA) at the machine terminals.")
    if near_zero:
        op_tst.append(f"Check fuse, contactor pole, terminal lug, and phase {low_phase} continuity (DC resistance).")
        op_tst.append("Measure phase-to-phase DC resistances (AB, BC, CA) to distinguish open winding vs supply/fuse.")
    add_hyp(
        "open_phase",
        f"Open phase / blown fuse / loose connection (Phase {low_phase})" if near_zero else "Open phase / high-resistance terminal connection",
        "Terminals / Connection",
        op_sup, op_con, op_mis, op_tst,
    )

    # --- 3. Upstream supply voltage asymmetry ---
    sp_sup: list[tuple[float, str]] = []
    sp_con: list[tuple[float, str]] = []
    sp_mis: list[str] = []
    sp_tst: list[str] = []
    if v_imb:
        if vu is not None:
            sp_sup.append((42.0, f"Supply voltage magnitude imbalance ({vu:.2f}% > {threshold:g}%)."))
        if v_neg is not None and v_neg > threshold:
            sp_sup.append((35.0, f"Voltage negative-sequence ratio {v_neg:.2f}% > {threshold:g}%."))
        if i_imb:
            sp_sup.append((22.0, "Current imbalance accompanies measured voltage imbalance."))
    elif v_bal:
        sp_con.append((35.0, f"Line voltages are balanced ({vu:.2f}% <= {threshold:g}%)."))
    else:
        sp_mis.append("Complete 3-phase line voltages (Va, Vb, Vc) are missing.")
        sp_tst.append("Measure all three line voltages (AB, BC, CA) under load.")
    if rated_v and vs["complete"]:
        dev_v = 100.0 * (vs["mean"] - rated_v) / rated_v
        if abs(dev_v) > threshold:
            sp_sup.append((20.0, f"Mean line voltage deviates {dev_v:+.1f}% from nameplate {rated_v:.3g} V."))
            sp_tst.append("Inspect feeder tap, transformer regulation, and upstream voltage drop.")
    if not has_wave and v_imb:
        sp_mis.append("No synchronized voltage waveform — phase sequence (V2/V1) unverified.")
        sp_tst.append("Import synchronized 3-phase waveform to compute negative-sequence voltage V2/V1.")
    add_hyp(
        "supply_unbalance",
        "Upstream supply voltage asymmetry / level deviation",
        "Power Supply",
        sp_sup, sp_con, sp_mis, sp_tst,
    )

    # --- 4. Stator winding asymmetry / inter-turn fault ---
    sw_sup: list[tuple[float, str]] = []
    sw_con: list[tuple[float, str]] = []
    sw_mis: list[str] = []
    sw_tst: list[str] = []
    if i_imb and not near_zero:
        if iu is not None:
            sw_sup.append((28.0, f"Current imbalance ({iu:.2f}%) present without total phase loss."))
        if v_bal:
            sw_sup.append((34.0, "Balanced supply voltages point toward internal winding/connection asymmetry."))
        if i_neg is not None and i_neg > threshold:
            sw_sup.append((26.0, f"Current negative-sequence ratio {i_neg:.2f}% > {threshold:g}%."))
    elif near_zero:
        sw_con.append((12.0, "Complete phase loss is better explained by an open phase/connection than a mild inter-turn short."))
    elif i_bal:
        sw_con.append((35.0, "Balanced line currents argue against significant stator winding asymmetry."))
    if v_imb:
        sw_con.append((18.0, "Upstream voltage imbalance can cause similar current asymmetry."))
    if resids:
        cur_res = [r for r in resids if r[0] in ("ia", "ib", "ic") and r[4] is not None and abs(r[4]) > 2.0]
        if cur_res:
            sw_sup.append((20.0, f"Healthy-baseline z-score > 2 on: {', '.join(r[0].upper() for r in cur_res)}."))
    if v.get("rs") is None:
        sw_mis.append("Winding resistance Rs / DC test missing.")
    sw_tst.append("Measure per-phase DC winding resistance (all 3 line pairs) and compare balance (<1–2%).")
    sw_tst.append("Perform insulation resistance (megger) and/or surge comparison test to confirm turn-to-turn fault.")
    add_hyp(
        "stator_winding",
        f"Stator winding asymmetry / turn-to-turn fault (highest deviation: Phase {high_phase})" if (i_imb and not near_zero and high_phase) else "Stator winding asymmetry / inter-turn fault",
        "Stator Winding",
        sw_sup, sw_con, sw_mis, sw_tst,
    )

    # --- 5. Family-specific subsystems ---
    if family == "Asynchronous":
        # Rotor cage / bar / end-ring fault
        rt_sup: list[tuple[float, str]] = []
        rt_con: list[tuple[float, str]] = []
        rt_mis: list[str] = []
        rt_tst: list[str] = []
        if ml_result and str(ml_result.get("prediction", "")).lower() not in ("", "healthy"):
            rt_sup.append((34.0, f"Exploratory startup ML flagged '{ml_result['prediction']}' (single-motor-per-class training caveat)."))
        elif ml_result and str(ml_result.get("prediction", "")).lower() == "healthy":
            rt_con.append((18.0, "Exploratory startup ML classified attached recording as 'Healthy'."))
        else:
            rt_mis.append("No reduced-voltage startup recording attached for rotor-bar ML screening.")
            rt_tst.append("Acquire steady-state high-resolution current for MCSA sidebands f(1 ± 2s) or a compatible startup trace.")
        if "slip sign differs" in titles:
            rt_sup.append((25.0, "Slip sign conflicts with selected operating mode."))
        if v.get("rr") is not None and v.get("circle_rr") is not None and v["rr"] > 0:
            diff_rr = abs(v["circle_rr"] - v["rr"]) / v["rr"]
            if diff_rr > 0.35:
                rt_sup.append((10.0, f"Circle-model Rr' ({v['circle_rr']:.3g} Ω) differs from entered/approx Rr' ({v['rr']:.3g} Ω) — verify rotor/test model."))
        if v.get("speed_rpm") is not None and v.get("ns") and _num(d.get("rated_speed")) is not None:
            s_act = 1.0 - v["speed_rpm"] / v["ns"]
            s_rat = 1.0 - _num(d["rated_speed"]) / v["ns"]
            if s_act > 1.25 * s_rat and not all_over_rated:
                rt_sup.append((20.0, f"Slip ({s_act:.4f}) exceeds 125% of rated slip ({s_rat:.4f}) without uniform overcurrent."))
        if not rt_sup:
            rt_mis.append("Steady-state current FFT / torque-ripple / startup trace unavailable to detect broken bars directly.")
        add_hyp(
            "im_rotor",
            "Rotor cage / broken bar / end-ring fault",
            "Rotor",
            rt_sup, rt_con, rt_mis, rt_tst,
        )

        # Mechanical overload / driven load
        ld_sup: list[tuple[float, str]] = []
        ld_con: list[tuple[float, str]] = []
        ld_mis: list[str] = []
        ld_tst: list[str] = []
        if all_over_rated:
            ld_sup.append((48.0, f"All three phases balanced and above rated {rated_i:.3g} A."))
        if i_bal and some_over_rated:
            ld_sup.append((22.0, "Uniform current elevation across all three phases."))
        if v.get("speed_rpm") is not None and _num(d.get("rated_speed")) is not None and v["speed_rpm"] < _num(d["rated_speed"]):
            ld_sup.append((24.0, f"Measured speed ({v['speed_rpm']:.4g} rpm) below rated speed ({_num(d['rated_speed']):.4g} rpm)."))
        if v.get("efficiency") is not None and v["efficiency"] < 65:
            ld_sup.append((12.0, f"Estimated efficiency ({v['efficiency']:.1f}%) is low for loaded operation."))
        if i_imb or near_zero:
            ld_con.append((22.0, "Strong phase asymmetry is not typical of pure symmetric mechanical overload."))
        if rated_i is None:
            ld_mis.append("Rated current missing — cannot evaluate overload ratio.")
            ld_tst.append("Enter nameplate rated current (A).")
        if v.get("shaft_W") is None and v.get("shaft_torque_Nm") is None:
            ld_mis.append("No shaft torque/power measurement to confirm mechanical load demand.")
            ld_tst.append("Check driven load / shaft torque / bearing drag (decoupled no-load run).")
        add_hyp(
            "im_overload",
            "Mechanical overload / driven-load or bearing drag",
            "Mechanical / Load",
            ld_sup, ld_con, ld_mis, ld_tst,
        )

        # Core / magnetizing branch issue
        mg_sup: list[tuple[float, str]] = []
        mg_con: list[tuple[float, str]] = []
        mg_mis: list[str] = []
        mg_tst: list[str] = []
        if v.get("R0") is None or v.get("X0") is None:
            mg_mis.append("No-load test (V0, I0, P0) missing — cannot assess core/magnetizing branch.")
            mg_tst.append("Perform no-load test (essai à vide) at rated voltage and frequency.")
        else:
            if rated_i and _num(d.get("i0")) and _num(d["i0"]) > 0.65 * rated_i:
                mg_sup.append((26.0, f"No-load current ({_num(d['i0']):.3g} A) is high relative to rated ({rated_i:.3g} A)."))
            elif rated_i and _num(d.get("i0")):
                mg_con.append((15.0, f"No-load current ({_num(d['i0']):.3g} A) is in a typical range relative to rated ({rated_i:.3g} A)."))
            if _num(d.get("p0")) is not None and _num(d.get("rated_power_W")):
                if _num(d["p0"]) > 0.25 * _num(d["rated_power_W"]):
                    mg_sup.append((22.0, f"No-load power ({_num(d['p0']):.3g} W) exceeds 25% of rated power."))
            mg_tst.append("Run multi-voltage no-load test to separate core loss from friction/windage loss.")
        add_hyp(
            "im_core_mag",
            "Core loss / air-gap / magnetizing branch issue",
            "Magnetic Circuit",
            mg_sup, mg_con, mg_mis, mg_tst,
        )
    else:
        # Synchronous: Excitation / AVR / field winding
        ex_sup: list[tuple[float, str]] = []
        ex_con: list[tuple[float, str]] = []
        ex_mis: list[str] = []
        ex_tst: list[str] = []
        if v.get("field_A") is not None and _num(d.get("rated_field_A")):
            dev_f = 100.0 * (v["field_A"] - _num(d["rated_field_A"])) / _num(d["rated_field_A"])
            if abs(dev_f) > max(10.0, threshold):
                ex_sup.append((26.0, f"Field current ({v['field_A']:.3g} A) deviates {dev_f:+.1f}% from rated ({_num(d['rated_field_A']):.3g} A)."))
        else:
            ex_mis.append("Measured field current and/or rated field current missing.")
            ex_tst.append("Record DC field current If and compare with OCC/Potier/Blondel target.")
        if "reactive direction disagrees" in titles or "potier parameters unavailable" in titles:
            ex_sup.append((22.0, "Reactive power / saturation model warning requires excitation check."))
        if v.get("voltage_V") is not None and rated_v and abs(v["voltage_V"] - rated_v) / rated_v > threshold / 100 and i_bal:
            ex_sup.append((24.0, "Balanced terminal voltage deviates from rated — check AVR / field excitation."))
        ex_tst.append("Compare measured If against OCC/SCC/ZPF (Potier or Blondel) at the same load and PF.")
        add_hyp(
            "sm_excitation",
            "Field excitation / AVR / rotor field winding issue",
            "Excitation / Rotor",
            ex_sup, ex_con, ex_mis, ex_tst,
        )

        # Synchronous: Synchronism / prime mover / load angle
        sy_sup: list[tuple[float, str]] = []
        sy_con: list[tuple[float, str]] = []
        sy_mis: list[str] = []
        sy_tst: list[str] = []
        if "speed not synchronous" in titles:
            sy_sup.append((55.0, "Measured speed deviates from synchronous speed ns = 60f/p."))
            sy_tst.append("Verify prime-mover governor, tachometer, pole pairs, and grid frequency.")
        elif v.get("speed_rpm") is not None and v.get("ns") and abs(v["speed_rpm"] - v["ns"]) / v["ns"] <= 0.01:
            sy_con.append((25.0, "Rotor speed matches synchronous speed within 1%."))
        else:
            sy_mis.append("Measured rotor speed missing — synchronism assumed, not confirmed.")
            sy_tst.append("Measure actual shaft speed (rpm) independently of line frequency.")
        if v.get("load_angle_deg") is not None and abs(v["load_angle_deg"]) > 65:
            sy_sup.append((28.0, f"High estimated load angle ({v['load_angle_deg']:.1f}°) — reduced stability margin."))
        add_hyp(
            "sm_synchronism",
            "Synchronism / prime mover / stability-margin issue",
            "Prime Mover / Shaft",
            sy_sup, sy_con, sy_mis, sy_tst,
        )

    # --- 6. Healthy / no abnormality indicated ---
    hl_sup: list[tuple[float, str]] = []
    hl_con: list[tuple[float, str]] = []
    hl_mis: list[str] = []
    hl_tst: list[str] = []
    if vs["complete"] and cs["complete"] and not abnormal_titles and not invalid_titles:
        hl_sup.append((55.0, f"All 6 RMS channels measured; no abnormal findings exceed {threshold:g}%."))
    elif cs["complete"] and not abnormal_titles and not invalid_titles and not vs["complete"]:
        hl_sup.append((22.0, "Measured currents show no abnormality; line voltages are still missing."))
        hl_mis.append("Incomplete measurement set cannot confirm healthy status.")
        hl_tst.append("Complete Va, Vb, Vc readings and attach a matched healthy baseline.")
    else:
        for t in (invalid_titles + abnormal_titles)[:4]:
            hl_con.append((25.0, f"Active warning prevents healthy conclusion: {t}"))
    if resids and all(r[4] is None or abs(r[4]) <= 2.0 for r in resids):
        hl_sup.append((20.0, "Matched healthy-baseline residuals remain within ±2 sample SD."))
    if not resids:
        hl_mis.append("No matched healthy baseline in Excel for identical machine/conditions.")
        hl_tst.append("Log at least 5 verified healthy readings in AC_Records.xlsx for z-score baselines.")
    add_hyp(
        "healthy",
        "No fault indicated (within screening limits)",
        "Overall",
        hl_sup, hl_con, hl_mis, hl_tst,
    )

    hyps.sort(key=lambda h: (h["score"], h["raw_support"] - h["raw_contradict"]), reverse=True)
    top = hyps[0] if hyps else None
    runner = hyps[1] if len(hyps) > 1 else None

    # Deduplicated prioritized "gap-filling" next-test list
    next_tests: list[str] = []
    for h in hyps[:3]:
        for t in h["next_tests"]:
            if t not in next_tests:
                next_tests.append(t)
    if not next_tests and coverage_pct < 100:
        next_tests.append("Complete remaining nameplate, voltage, power, speed, and resistance readings.")

    # Determine localization confidence label honestly
    if not vs["complete"] and not cs["complete"]:
        status = "Insufficient data — localize after entering 3-phase readings"
    elif invalid_titles:
        status = "Blocked by inconsistent/invalid readings — verify measurements first"
    elif top and top["key"] == "healthy" and coverage_pct >= 62.5:
        status = "No abnormal location indicated (not proof of absence of incipient faults)"
    elif top and runner and top["score"] > 0 and (top["score"] - runner["score"]) >= 18.0:
        status = f"Leading location: {top['location']} ({top['subsystem']})"
    elif top and top["score"] > 0:
        status = f"Ambiguous between '{top['location']}' and '{runner['location'] if runner else 'other'}' — run gap-filling tests"
    else:
        status = "Inconclusive — insufficient diagnostic clues"

    return {
        "status": status,
        "coverage_pct": coverage_pct,
        "top_location": top["location"] if top else None,
        "top_subsystem": top["subsystem"] if top else None,
        "top_score": top["score"] if top else 0.0,
        "hypotheses": hyps,
        "next_tests": next_tests[:6],
        "disclaimer": (
            "Heuristic multi-evidence support score (0–100), NOT a calibrated probability. "
            "Fuses physical rules, test estimates, Excel/DB similarity, and optional exploratory startup ML. "
            "Use recommended next tests to close evidence gaps and confirm the physical fault location."
        ),
    }
