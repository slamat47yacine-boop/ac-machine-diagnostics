"""Comprehensive v0.9 audit regression and integration tests."""
import math
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from acdiag.core.catalog import Catalog, DATA, recording_index
from acdiag.core.characteristics import sweep, salient_sweep
from acdiag.core.diagrams import circle, field_mmf, phasor, potier_parameters, synchronous_reactance
from acdiag.core.electrical import diagnose, fit_slip, seq, waveform_summary
from acdiag.core.estimation import estimate
from acdiag.core.startup_ai import collect, load_bundle, load_raw, predict, train, FEATURES
from acdiag.core.time_series import balanced_operating_estimates, fundamental_waveform, normalize_time_series
from acdiag.references09 import compare as xl_compare, create as xl_create, headers as xl_headers, rank as xl_rank, read as xl_read
from acdiag.shared.ui import numeric
from acdiag.studio import esc, names, samples


class ReferenceNumericalTests(unittest.TestCase):
    def test_A_asynchronous_motor(self):
        d = dict(
            machine_id="TEST_A_IM", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=3, rated_voltage=380, rated_power_W=2200,
            rated_power_kind="Shaft output (motor)", rs=2.76,
            test_frequency=50, v0=380, i0=3.25, p0=290,
            vsc=70, isc=5.54, psc=505,
            test_circuit_model="Approximate test circuit", leakage_split=0.5,
            balanced=True, va=380, ia=3.25, active_W=290, reactive_direction="Inductive",
        )
        r = estimate(d)
        v = r["values"]
        self.assertAlmostEqual(v["ns"], 1000.0, places=6)
        self.assertAlmostEqual(v["R_locked"], 5.48467, places=4)
        self.assertAlmostEqual(v["X_locked"], 4.80999, places=4)
        self.assertAlmostEqual(v["rr"], 2.72467, places=4)
        self.assertAlmostEqual(v["xs"], 2.40500, places=3)
        self.assertAlmostEqual(v["xr"], 2.40500, places=3)
        self.assertAlmostEqual(v["rm"], 656.8, delta=0.2)
        self.assertAlmostEqual(v["xm"], 65.11, delta=0.05)

    def test_B_synchronous_generator_zpf(self):
        d = dict(
            machine_id="TEST_B_SM", family="Synchronous", mode="Generator",
            rotor="Salient pole", saturation="Saturated", connection="Y",
            frequency=60, pole_pairs=2, rated_apparent_VA=2000,
            rated_voltage=208, rated_current=5.5,
            va=208, ia=5.5, pf=0, field_A=1.38,
            reactive_direction="Capacitive",
            rs=1.76, xd=14.32, xq=9.02, balanced=True,
        )
        r = estimate(d)
        v = r["values"]
        self.assertAlmostEqual(v["ns"], 1800.0, places=6)
        self.assertAlmostEqual(v["apparent_VA"], 1981.47, delta=0.05)
        self.assertAlmostEqual(v["reactive_var"], -1981.47, delta=0.05)
        self.assertAlmostEqual(v["stator_loss_W"], 159.72, delta=0.02)
        # Ensure negative zero (-0.0) is normalized to +0.0
        self.assertEqual(math.copysign(1.0, v["active_W"]), 1.0)
        self.assertEqual(math.copysign(1.0, v["terminal_r"]), 1.0)

    def test_C_single_phasing_fault(self):
        healthy = dict(
            machine_id="TEST_C", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=4.8,
            ia=3.7, ib=3.7, ic=3.7, speed_rpm=1440, rs=3.44, balanced=True, threshold=5,
        )
        fault = dict(healthy, ia=0.0, ib=7.0, ic=7.0, speed_rpm=1405, balanced=False)
        h_rows, h_findings = diagnose(healthy)
        f_rows, f_findings = diagnose(fault)
        h_map = {r["quantity"]: r["value"] for r in h_rows}
        f_map = {r["quantity"]: r["value"] for r in f_rows}
        self.assertLess(h_map["Current magnitude imbalance"], 1e-6)
        self.assertAlmostEqual(f_map["Current magnitude imbalance"], 100.0, places=6)
        self.assertAlmostEqual(100 * (7.0 / 4.8 - 1), 45.8333, delta=0.01)
        self.assertTrue(any(x["title"] == "Current magnitude imbalance" for x in f_findings))
        self.assertTrue(any(x["title"] == "Near-zero current in one phase" for x in f_findings))
        self.assertTrue(any(x["title"] == "Current above nameplate" for x in f_findings))
        self.assertFalse(any(x["quantity"] == "Apparent power" for x in f_rows))

    def test_all_six_builtin_cases(self):
        cases = samples()
        self.assertEqual(len(cases), 6)
        for nm, case in zip(names, cases):
            d = dict(case["inputs"])
            curves = {k: tuple(np.asarray(x, float) for x in v) for k, v in case.get("curves", {}).items()}
            r = estimate(d, curves.get("occ"), curves.get("scc"))
            self.assertIn("values", r, f"Case failed: {nm}")
            self.assertGreater(len(r["values"]), 10, f"Too few values for: {nm}")
            # Ensure no Invalid findings in reference built-in cases
            invalid = [f["title"] for f in r["findings"] if f["level"] == "Invalid"]
            self.assertEqual(invalid, [], f"Unexpected invalid finding in {nm}: {invalid}")

    def test_case2_potier_and_blondel_match_zpf(self):
        case2 = samples()[2]
        occ = tuple(np.asarray(x, float) for x in case2["curves"]["occ"])
        scc = tuple(np.asarray(x, float) for x in case2["curves"]["scc"])
        r = estimate(case2["inputs"], occ, scc)
        v = r["values"]
        ph_bl = phasor("Blondel", 208, 5.5, 0, 1.76, 0, 14.32, 9.02, v["leakage"], v["alpha"], "Y", "Generator", "Inductive", occ)
        ph_po = phasor("Potier", 208, 5.5, 0, 1.76, 0, 0, 0, v["leakage"], v["alpha"], "Y", "Generator", "Inductive", occ)
        self.assertAlmostEqual(ph_bl["excitation_A"], 1.38, delta=0.02)
        self.assertAlmostEqual(ph_po["excitation_A"], 1.38, delta=0.02)


class AuditBugFixes(unittest.TestCase):
    def test_decimal_comma_parsing(self):
        self.assertAlmostEqual(numeric("3,25"), 3.25)
        self.assertAlmostEqual(numeric("400,5"), 400.5)
        with self.assertRaises(ValueError):
            numeric("1,2,3")
        with self.assertRaises(ValueError):
            numeric("1,2.3")
        r = estimate(dict(balanced=True, va="400,5", ia="10,2", pf="0,85", reactive_direction="Inductive"))
        self.assertAlmostEqual(r["values"]["voltage_V"], 400.5)
        self.assertAlmostEqual(r["values"]["current_A"], 10.2)
        self.assertAlmostEqual(r["values"]["pf"], 0.85)
        rows, _ = diagnose(dict(va="400,5", vb="400,5", vc="400,5", ia="10,2", ib="10,2", ic="10,2", threshold="5,5"))
        self.assertIsNotNone(next(x["value"] for x in rows if x["quantity"] == "Current magnitude imbalance"))

    def test_latex_escaping_accents_and_greek(self):
        self.assertEqual(esc("essai à vide"), "essai a vide")
        self.assertEqual(esc("équilibré"), "equilibre")
        self.assertNotIn("?", esc("é à è ê ü ç α β ω Ω Δ μ η θ"))
        self.assertIn("alpha", esc("α"))
        self.assertIn("ohm", esc("Ω"))
        self.assertIn(r"\%", esc("100%"))
        self.assertIn(r"\$", esc("$x_1$"))
        self.assertIn(r"\_", esc("active_W"))
        self.assertIn(r"\textbackslash{}", esc(r"a\b"))

    def test_excel_validation_and_decimal_comma(self):
        with tempfile.TemporaryDirectory() as tmp:
            def make_wb(name, rows):
                p = Path(tmp) / name
                xl_create(p)
                wb = load_workbook(p)
                ws = wb["Records"]
                for row in rows:
                    ws.append([row.get(k) for k in xl_headers])
                wb.save(p)
                return p

            base = dict(
                record_id="R1", machine_id="M1", family="Asynchronous", mode="Motor",
                connection="Y", frequency=50, pole_pairs=2, conditions="half_load",
                role="healthy", source="lab", va=400, vb=400, vc=400, ia=4, ib=4, ic=4,
            )
            valid = xl_read(make_wb("ok.xlsx", [base, dict(base, record_id="R2", role="fault", fault_label="Open A", ia=0, ib=7, ic=7)]))
            self.assertEqual(len(valid), 2)
            # Decimal comma row accepted
            comma = xl_read(make_wb("comma.xlsx", [dict(base, ia="4,5", frequency="50,0")]))
            self.assertEqual(len(comma), 1)
            self.assertEqual(len(xl_rank(dict(base, frequency="50,0"), valid)), 2)
            # Candidate rows excluded from healthy comparison and fault ranking
            cand = xl_read(make_wb("cand.xlsx", [dict(base, record_id="C1", role="candidate", ia=9, ib=9, ic=9)]))
            self.assertEqual(xl_compare(base, cand), [])
            self.assertEqual(xl_rank(base, cand), [])
            # Reject invalid records
            for label, bad_rows in [
                ("dup.xlsx", [base, dict(base)]),
                ("nolabel.xlsx", [dict(base, role="fault")]),
                ("formula.xlsx", [dict(base, ia="=2+2")]),
                ("neg.xlsx", [dict(base, ia=-1)]),
                ("pp.xlsx", [dict(base, pole_pairs=2.5)]),
                ("f0.xlsx", [dict(base, frequency=0)]),
                ("ps.xlsx", [dict(base, balanced="Yes", active_W=50000)]),
            ]:
                with self.assertRaises(ValueError, msg=f"Should reject {label}"):
                    xl_read(make_wb(label, bad_rows))

    def test_catalog_candidate_never_becomes_healthy_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Catalog(Path(tmp) / "test.sqlite")
            try:
                d = dict(machine_id="NEW_M", family="Asynchronous", mode="Motor", connection="Y",
                         frequency=50, pole_pairs=2, va=400, ia=5, origin="User measured")
                r = estimate(d)
                snap = {"inputs": d, "results": r["rows"], "findings": r["findings"], "curves": {}}
                rid = db.save_candidate(snap)
                roles = [x[0] for x in db.db.execute("SELECT DISTINCT role FROM records WHERE record_id=?", (rid,)).fetchall()]
                self.assertEqual(roles, ["candidate_unverified"])
                # Duplicate save must be idempotent
                before = len(db.rows())
                self.assertEqual(db.save_candidate(snap), rid)
                self.assertEqual(len(db.rows()), before)
            finally:
                db.close()

    def test_hundred_calculation_cycles_performance(self):
        d1 = samples()[0]["inputs"]
        d2 = samples()[2]["inputs"]
        t0 = time.perf_counter()
        for k in range(100):
            r = estimate(d1 if k % 2 == 0 else d2)
            self.assertIn("values", r)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 5.0, f"100 cycles too slow: {elapsed:.2f}s")

    def test_generator_slip_fit_and_power_balance(self):
        row = sweep("Induction", 400, 50, 2, "Y", 1, 2, 1, 2, 500, 40, 0, -0.05, -0.05, 1).iloc[0]
        fit = fit_slip(400 / math.sqrt(3), row.current_A, row.active_W, 1, 2, 1, 2, 500, 40, 50, 2, "Generator")
        self.assertAlmostEqual(fit["slip"], -0.05, places=5)
        self.assertAlmostEqual(row.active_W, row.stator_loss_W + row.rotor_loss_W + row.core_loss_W + row.converted_W, places=9)

    def test_field_mmf_balanced_vs_single_phase(self):
        th = np.linspace(0, 2 * np.pi, 360, endpoint=False)
        bal0 = np.max(np.abs(field_mmf(th, 0.0, 2, [1, 1, 1])))
        bal90 = np.max(np.abs(field_mmf(th, np.pi / 2, 2, [1, 1, 1])))
        self.assertAlmostEqual(bal0, bal90, places=6)
        sp0 = np.max(np.abs(field_mmf(th, 0.0, 2, [0, 1.5, 1.5])))
        sp90 = np.max(np.abs(field_mmf(th, np.pi / 2, 2, [0, 1.5, 1.5])))
        self.assertNotAlmostEqual(sp0, sp90, places=2)  # pulsating envelope under single-phasing

    def test_bundled_ml_matches_sklearn(self):
        bundled_model, bundled_df, bundled_metrics = load_bundle()
        sk_model, sk_df, sk_metrics = train()
        self.assertEqual(len(sk_df), 43)
        self.assertEqual(len(bundled_df), 43)
        p_sk = sk_model.predict(sk_df[FEATURES].to_numpy())
        p_pt = bundled_model.predict(sk_df[FEATURES].to_numpy())
        self.assertTrue(np.array_equal(p_sk, p_pt))
        for clf in ("Logistic regression", "Random forest"):
            self.assertAlmostEqual(
                bundled_metrics["metrics"][clf]["report"]["accuracy"],
                sk_metrics["metrics"][clf]["report"]["accuracy"],
                places=10,
            )


if __name__ == "__main__":
    unittest.main()
