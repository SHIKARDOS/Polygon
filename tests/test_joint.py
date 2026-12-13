"""Synthetic JOINT-001 controls. No device, sound driver or network is involved."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

from joint import joint


ROOT = Path(__file__).resolve().parents[1]
RATE = 48000
B = 30000
ZERO = bytes(6)


def frame(i, left_gain=1, right_gain=1):
    # Independent, unique frame codes. B before correction is 4x the target.
    left = 100000 + (i * 7919) % 700001
    right = -200000 - (i * 3571) % 500009
    return ((left * left_gain).to_bytes(3, "little", signed=True) +
            (right * right_gain).to_bytes(3, "little", signed=True))


def write(path, data, rate=RATE):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 3, rate, 0, "NONE", "not compressed"))
        wav.writeframes(data)


class JointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = b"".join(frame(i) for i in range(B))
        cls.b = b"".join(frame(i) for i in range(B, B + 42000))
        cls.target = cls.a + cls.b

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ref = Path(tmp.name) / "reference.wav"
        self.cap = Path(tmp.name) / "capture.wav"
        write(self.ref, self.target)
        self.sha = hashlib.sha256(self.ref.read_bytes()).hexdigest()

    def cli(self, code, *options, boundary=B):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "joint.py"), str(self.ref), str(self.cap),
             "--boundary-frame", str(boundary), *options],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, code, proc.stderr or proc.stdout)
        report = json.loads(proc.stdout)
        self.assertEqual(report["protocol"], "JOINT-001")
        self.assertEqual(report["verdict"], ("PASS", "FAIL", "INVALID")[code])
        return report

    def compare(self, data, measured=None):
        write(self.cap, data)
        result = joint(self.ref, self.cap, B, measured, self.sha)
        self.assertEqual(result["verdict"], "FAIL")
        return result

    def test_cli_identical_and_hash(self):
        write(self.cap, self.target)
        result = self.cli(0, "--reference-sha256", self.sha)
        self.assertEqual(result["scope"], "pcm_only")
        self.assertEqual(result["reference_verification"]["status"], "hash_checked")
        self.assertEqual(result["capture_sha256"], self.sha)
        self.assertEqual(result["continuous"]["frames_compared"], 72000)
        self.assertEqual(result["continuous"]["mismatched_frames"], 0)
        self.assertIsNone(result["continuous"]["first_bad_frame"])
        self.assertIsNone(result["capture_boundary_frame"])
        self.assertEqual(result["edit"]["kind"], "identical")
        self.assertEqual(self.cli(0)["reference_verification"]["status"], "ad_hoc_unverified")

    def test_cli_combined_gap_and_three_wrong_frames(self):
        early = b"".join(frame(i, 4, 4) for i in range(B, B + 3))
        write(self.cap, self.a + ZERO * 4800 + early + self.b[18:])
        report = self.cli(1, "--capture-boundary-frame", str(B + 4800))
        self.assertEqual(report["continuous"]["first_bad_frame"], B)
        self.assertEqual(report["edit"]["kind"], "unresolved")
        self.assertEqual(report["before_measured_boundary_edit"]["gap_frames"], 4800)
        self.assertEqual(report["post_boundary"]["mismatched_frames"], 3)
        self.assertEqual(report["post_boundary"]["mismatched_samples"], 6)
        self.assertEqual(report["post_boundary"]["first_bad_frame"], 0)
        self.assertIsNone(self.cli(1)["before_measured_boundary_edit"])

    def test_gaps_and_replacement_in_blind_window(self):
        for size in (1, 4800, 12000):
            with self.subTest(frames=size):
                report = self.compare(self.a + ZERO * size + self.b)
                self.assertEqual(report["edit"], {"kind": "inserted_zeros", "gap_frames": size, "at_frame": B})
        bad = self.a + self.b[:4800 * 6] + ZERO * 7200 + self.b[12000 * 6:]
        report = self.compare(bad)
        self.assertEqual(report["continuous"]["mismatched_frames"], 7200)
        self.assertEqual(report["post_boundary"]["first_bad_frame"], 4800)
        self.assertEqual(report["edit"]["kind"], "unresolved")

    def test_one_drop_and_one_repeat(self):
        drop = self.compare(self.a + self.b[6:])
        self.assertEqual(drop["edit"], {"kind": "missing_block", "dropped_frames": 1, "at_frame": B})
        dup = self.compare(self.a + self.b[:6] + self.b)
        self.assertEqual(dup["edit"], {"kind": "tandem_repeat", "block_start_frame": B, "repeated_frames": 1})
        both = self.compare(self.a + self.b[6:60] + self.b[54:])
        self.assertEqual(both["continuous"]["length_delta_frames"], 0)
        self.assertEqual(both["continuous"]["mismatched_frames"], 9)
        self.assertEqual(both["edit"]["kind"], "unresolved")

    def test_wrong_gain_one_channel_and_single_lsb(self):
        for count in (1, 3, 4, 48):
            with self.subTest(count=count):
                bad = b"".join(frame(i, 1, 4) for i in range(B, B + count))
                report = self.compare(self.a + bad + self.b[6 * count:], B)
                stats = report["post_boundary"]
                self.assertEqual(stats["mismatched_frames"], count)
                self.assertEqual(stats["channels"]["R"]["first_bad_frame"], 0)
                self.assertEqual(stats["channels"]["L"]["mismatches"], 0)
                self.assertGreater(stats["channels"]["R"]["peak_abs_error_lsb"], 0)
        wrong = bytearray(self.target)
        wrong[-6] ^= 1
        stats = self.compare(wrong)["continuous"]
        self.assertEqual(stats["first_bad_frame"], 71999)
        self.assertEqual(stats["channels"]["L"]["peak_abs_error_lsb"], 1)

    def test_ambiguous_location_and_boundary_cannot_pass(self):
        # Removing one of several identical frames cannot identify which one.
        fixed = self.a + self.b[:600] + ZERO * 4 + self.b[600:]
        write(self.ref, fixed)
        write(self.cap, self.a + self.b[:600] + ZERO * 3 + self.b[600:])
        self.assertEqual(self.cli(1)["edit"], {"kind": "unresolved"})
        write(self.cap, fixed)
        self.assertEqual(self.cli(1, "--capture-boundary-frame", str(B + 1))["boundary_delta_frames"], 1)
        periodic = frame(42) * 72000
        write(self.ref, periodic)
        write(self.cap, periodic)
        self.assertIn("ambiguous", self.cli(2)["reason"])

    def test_invalid_hash_format_and_coverage(self):
        modified = self.a + ZERO + self.b[6:]
        write(self.ref, modified)
        write(self.cap, modified)
        self.cli(2, "--reference-sha256", self.sha)
        self.cli(2, boundary=-1)
        self.cli(2, "--capture-boundary-frame", "60000")
        write(self.cap, self.target, rate=44100)
        self.cli(2)
        write(self.cap, self.target[:32000 * 6])
        self.cli(2)


if __name__ == "__main__":
    unittest.main()
