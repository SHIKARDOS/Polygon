import json
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import polygon as pol

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "fixtures.sha256.json"


class PolygonRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.dir = Path(cls.temp.name)
        cls.fixtures = cls.dir / "signals"
        cls.generated = pol.generate(cls.fixtures)
        cls.ref = cls.fixtures / "pure.wav"
        cls.pure_pcm = pol.read_wave(cls.ref)
        cls.quiet, cls.loud = (pol.read_wave(cls.fixtures / f"{n}.wav") for n in ("quiet", "loud"))

    def call(self, status, *args):
        p = subprocess.run([sys.executable, str(ROOT / "polygon.py"), *map(str, args)],
                           check=False, capture_output=True, text=True, timeout=15)
        self.assertEqual(p.returncode, status, (p.stdout, p.stderr))
        return json.loads(p.stdout)

    def wave(self, name, samples):
        f = self.dir / f"{name}.wav"
        with wave.open(str(f), "wb") as writer:
            writer.setparams((2, 3, 48000, 0, "NONE", "not compressed"))
            writer.writeframes(samples)
        return f

    def test_fixture_hashes(self):
        self.assertEqual(self.generated, json.loads(MANIFEST.read_text(encoding="utf-8")))

    def test_manifest_pure_and_alias(self):
        p = self.call(0, "pure", self.ref, self.ref, "--reference-manifest", MANIFEST)
        self.assertEqual(p["mismatched_samples"], 0)
        self.assertEqual(p["frames_compared"], 262160)
        self.assertEqual(p["reference_verification"]["status"], "matches_selected_manifest")

    def test_substituted_reference_is_not_a_verified_pass(self):
        raw = bytearray(self.pure_pcm)
        raw[(pol.RATE + len(pol.START)) * pol.FRAME_BYTES] ^= 1
        f = self.wave("substituted", raw)
        self.assertEqual(self.call(0, "pure", f, f)["reference_verification"]["status"], "ad_hoc_unverified")
        self.assertIn("SHA-256", self.call(2, "pure", f, f, "--reference-manifest", MANIFEST)["reason"])
        result = self.call(1, "pure", self.ref, f, "--reference-manifest", MANIFEST)
        self.assertEqual(result["first_mismatch"], {"frame_in_region": len(pol.START), "channel": "L"})
        self.assertEqual(result["mismatched_samples"], 1)

    def test_dropped_frame_inside_interval_is_fail_when_capture_covers_region(self):
        i = (pol.RATE + len(pol.START) + 9) * pol.FRAME_BYTES
        f = self.wave("one-frame-drop", self.pure_pcm[:i] + self.pure_pcm[i + pol.FRAME_BYTES:])
        self.assertEqual(self.call(1, "pure", self.ref, f)["verdict"], "FAIL")

    def test_missing_end_coverage_and_tail_scope_are_distinct(self):
        cut = (pol.RATE + len(pol.START) + pol.DATA_FRAMES) * pol.FRAME_BYTES
        f = self.wave("ends-too-early", self.pure_pcm[:cut])
        self.assertIn("does not cover", self.call(2, "pure", self.ref, f)["reason"])
        f = self.wave("tail-scope", self.pure_pcm[:-pol.FRAME_BYTES])
        self.assertIn("marker-to-marker", self.call(0, "pure", self.ref, f)["scope"])

    def test_ambiguous_start_is_invalid(self):
        f = self.wave("duplicate-marker", pol.marker(pol.START) + self.pure_pcm)
        self.assertIn("multiple aligned START", self.call(2, "pure", self.ref, f)["reason"])

    def test_offset_can_record_external_frame_reference(self):
        f = self.wave("offset", b"\0" * 12 + self.pure_pcm)
        p = self.call(0, "pure", self.ref, f)
        self.assertEqual(p["capture_start_frame"] - p["reference_start_frame"], 2)
        self.call(0, "pure", self.ref, f, "--capture-start-frame", pol.RATE + 2)

    def test_wav_rejects_inconsistent_container(self):
        for pos, fmt, value in ((32, "<H", 4), (34, "<H", 20), (28, "<I", 123456), (4, "<I", 36)):
            with self.subTest(pos=pos):
                raw = bytearray(self.ref.read_bytes())
                struct.pack_into(fmt, raw, pos, value)
                path = self.dir / "invalid-container.wav"
                path.write_bytes(raw)
                self.call(2, "pure", path, path)

    def test_wav_accepts_stereo_extensible_and_rejects_wrong_valid_bits_or_mask(self):
        frames = self.pure_pcm
        def make(valid_bits, mask):
            fmt = struct.pack("<HHIIHHHHI", 0xfffe, 2, 48000, 288000, 6, 24, 22, valid_bits, mask) + pol.PCM_GUID
            body = b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(frames)) + frames
            f = self.dir / "extensible.wav"
            f.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
            return f
        self.call(0, "pure", self.ref, make(24, 3))
        self.call(2, "pure", self.ref, make(20, 3))
        self.call(2, "pure", self.ref, make(24, 12))

    def test_wav_rejects_fractional_stereo_frame(self):
        raw = bytearray(self.ref.read_bytes())
        raw += b"\x01\0"
        struct.pack_into("<I", raw, 4, len(raw) - 8)
        struct.pack_into("<I", raw, 40, len(self.pure_pcm) + 1)
        path = self.dir / "fractional-frame.wav"
        path.write_bytes(raw)
        self.assertIn("whole stereo frames", self.call(2, "pure", path, path)["reason"])

    def test_legacy_gain_cli_controls(self):
        n = len(self.quiet) // pol.FRAME_BYTES
        stride = 960 * pol.FRAME_BYTES
        cases = ((0, self.quiet + self.quiet, n),
                 (1, self.quiet + self.loud, n),
                 (1, self.quiet + self.loud[:stride] + self.quiet[stride:], n),
                 (2, self.quiet + self.quiet, 0))
        for i, (status, data, frame) in enumerate(cases):
            with self.subTest(i=i):
                self.call(status, "gain", self.wave(f"gain-{i}", data), "--boundary-frame", frame)


if __name__ == "__main__":
    unittest.main()
