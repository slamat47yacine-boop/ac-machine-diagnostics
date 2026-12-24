"""Unit tests for transparent multi-evidence fault localization."""
import unittest

from acdiag.core.electrical import diagnose
from acdiag.core.estimation import estimate
from acdiag.core.fault_localizer import localize_fault


def _run(d, distances=None, resids=None, ml_result=None):
    cm = estimate(d)
    raw = dict(d, rs="", balanced=False)
    _, fnd = diagnose(raw)
    findings = [x for x in fnd if x["title"] not in ("No abnormality established", "Insufficient electrical data", "Balanced formulas withheld", "Active power sign disagrees with mode")]
    findings.extend(cm["findings"])
    return localize_fault(d, cm, findings, distances=distances, resids=resids, ml_result=ml_result)


class FaultLocalizationTests(unittest.TestCase):
    def test_single_phasing_localizes_open_phase_A(self):
        d = dict(
            machine_id="IM_SP", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=4.8,
            ia=0, ib=7, ic=7, speed_rpm=1405, rs=3.44, balanced=False, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "open_phase")
        self.assertIn("Phase A", loc["top_location"])
        self.assertTrue(any("Va/Vb/Vc" in m or "line voltages" in m for m in loc["hypotheses"][0]["missing"] + loc["next_tests"]))

    def test_upstream_voltage_imbalance_ranks_supply(self):
        d = dict(
            machine_id="IM_SUP", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=10,
            va=430, vb=370, vc=400, ia=12, ib=8.5, ic=9.5, balanced=False, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "supply_unbalance")

    def test_balanced_overload_ranks_mechanical(self):
        d = dict(
            machine_id="IM_OVL", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=10, rated_speed=1450,
            va=400, vb=400, vc=400, ia=13, ib=13, ic=13, speed_rpm=1390, rs=1.0, balanced=True, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "im_overload")

    def test_balanced_supply_unbalanced_current_ranks_stator_winding(self):
        d = dict(
            machine_id="IM_ST", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=10,
            va=400, vb=400, vc=400, ia=9.5, ib=13.5, ic=9.8, balanced=False, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "stator_winding")
        self.assertIn("Phase B", loc["top_location"])

    def test_contradictory_power_blocks_with_measurement_error(self):
        d = dict(
            machine_id="IM_BAD", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, va=400, vb=400, vc=400, ia=10, ib=10, ic=10,
            active_W=50000, balanced=True, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "measurement_error")
        self.assertIn("Blocked", loc["status"])

    def test_healthy_complete_readings(self):
        d = dict(
            machine_id="IM_OK", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=10, rated_speed=1450,
            va=400, vb=400, vc=400, ia=8, ib=8, ic=8, pf=0.84, reactive_direction="Inductive",
            speed_rpm=1460, rs=1.0, balanced=True, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "healthy")

    def test_ml_clue_fuses_into_rotor_hypothesis(self):
        d = dict(
            machine_id="IM_ML", family="Asynchronous", mode="Motor", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=10,
            va=400, vb=400, vc=400, ia=8, ib=8, ic=8, balanced=True, threshold=5,
        )
        loc_no_ml = _run(d)
        loc_ml = _run(d, ml_result={"prediction": "One broken bar", "note": "test"})
        s_no = next(h["score"] for h in loc_no_ml["hypotheses"] if h["key"] == "im_rotor")
        s_ml = next(h["score"] for h in loc_ml["hypotheses"] if h["key"] == "im_rotor")
        self.assertGreater(s_ml, s_no)

    def test_synchronous_speed_mismatch_ranks_synchronism(self):
        d = dict(
            machine_id="SM_SYNC", family="Synchronous", mode="Generator", connection="Y",
            frequency=50, pole_pairs=2, rated_voltage=400, rated_current=10,
            va=400, vb=400, vc=400, ia=8, ib=8, ic=8, speed_rpm=1420, balanced=True, threshold=5,
        )
        loc = _run(d)
        self.assertEqual(loc["hypotheses"][0]["key"], "sm_synchronism")


if __name__ == "__main__":
    unittest.main()
