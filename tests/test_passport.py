import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import passport

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "run-passport.json"
HASH = "a" * 64


class PassportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EX.read_text(encoding="utf-8"))

    def physical(self):
        d = copy.deepcopy(self.data)
        d["setup"].update(kind="DEVICE", player_build="build-123", device_model="reference test device",
                          route="USB Audio", point="P3")
        d["capture"].update(status="VALID", method="independent analyzer", completeness="VERIFIED",
                            independent_hardware=True, positive_control="PASS", negative_control="PASS")
        d["comparison"].update(verdict="PASS", reference="MATCHES_SELECTED_MANIFEST")
        for k in d["artifacts"]:
            d["artifacts"][k] = HASH
        d["path_result"].update(verdict="PASS_WIRE")
        return d

    def test_template_and_cli(self):
        passport.validate(self.data)
        p = subprocess.run([sys.executable, str(ROOT / "passport.py"), str(EX)],
                           capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["validation"], "VALID")

    def test_synthetic_cannot_claim_physical_pass(self):
        self.data["path_result"]["verdict"] = "PASS_WIRE"
        with self.assertRaises(ValueError):
            passport.validate(self.data)

    def test_complete_synthetic_document_of_physical_run(self):
        # Shape-and-consistency fixture, not a measured device run.
        passport.validate(self.physical())

    def test_detect_loss_missing_hash_and_missing_control(self):
        for group, key, value in (("capture", "completeness", "LOST"),
                                  ("artifacts", "raw_capture_sha256", None),
                                  ("capture", "independent_hardware", False),
                                  ("capture", "negative_control", "NOT_RUN"),
                                  ("comparison", "reference", "UNVERIFIED")):
            with self.subTest(key=key):
                d = self.physical()
                d[group][key] = value
                with self.assertRaises(ValueError):
                    passport.validate(d)

    def test_gain_wire_identity_is_not_a_valid_claim(self):
        d = self.physical()
        d["protocol"] = "GAIN-001"
        with self.assertRaisesRegex(ValueError, "reserved"):
            passport.validate(d)
        d["path_result"]["verdict"] = "CRITERION_MET"
        passport.validate(d)

    def test_joint_requires_expected_digest(self):
        d = self.physical()
        d["protocol"] = "JOINT-001"
        d["path_result"]["verdict"] = "CRITERION_MET"
        with self.assertRaises(ValueError):
            passport.validate(d)
        d["comparison"]["reference"] = "HASH_CHECKED"
        passport.validate(d)

    def test_bad_calendar_time_and_unexpected_personal_field(self):
        d = copy.deepcopy(self.data)
        d["started_utc"] = "2026-02-30T00:00:00Z"
        with self.assertRaises(ValueError):
            passport.validate(d)
        self.data["setup"]["serial_number"] = "wrong field"
        with self.assertRaisesRegex(ValueError, "unexpected"):
            passport.validate(self.data)

    def test_duplicate_and_non_json_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "invalid.json"
            for payload in ('{"x":1,"x":2}', '{"x":NaN}'):
                p.write_text(payload, encoding="utf-8")
                with self.subTest(payload=payload), self.assertRaises(ValueError):
                    passport.read_json(p)
