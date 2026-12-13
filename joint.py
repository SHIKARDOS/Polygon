"""JOINT-001: exact, continuous PCM comparison across a declared track boundary."""
import argparse
import json
from pathlib import Path

from polygon import FRAME_BYTES as FRAME, RATE, WIDTH, read_wave_with_digest

PROTOCOL = "JOINT-001"
REVISION = "1"


def _check_reference(data, boundary):
    """Require identifiable, active stereo test material either side of B."""
    edge = boundary * FRAME
    for start in (edge - 8 * FRAME, edge):
        key = data[start:start + 8 * FRAME]
        offset = data.find(key)
        while offset >= 0:
            if offset % FRAME == 0 and offset != start:
                raise ValueError("ambiguous reference: use unique eight-frame guards around B")
            offset = data.find(key, offset + 1)
        pairs = [(key[i:i + WIDTH], key[i + WIDTH:i + FRAME]) for i in range(0, len(key), FRAME)]
        if not all(any(any(sample) for sample in channel) for channel in zip(*pairs)):
            raise ValueError("expected active reference channels on both sides of B")
        if all(left == right for left, right in pairs):
            raise ValueError("use distinguishable reference channels around B")


def _difference(expected, actual):
    """Indices are local to the supplied region. Never shift or fill the data."""
    overlap = min(len(expected), len(actual)) // FRAME
    channels = {c: {"mismatches": 0, "first_bad_frame": None, "peak_abs_error_lsb": 0}
                for c in "LR"}
    failures = 0
    first = None
    if expected != actual:
        for frame in range(overlap):
            start = frame * FRAME
            if expected[start:start + FRAME] == actual[start:start + FRAME]:
                continue
            failures += 1
            if first is None:
                first = frame
            for i, c in enumerate("LR"):
                p = start + i * WIDTH
                target, seen = expected[p:p + WIDTH], actual[p:p + WIDTH]
                if target != seen:
                    ch = channels[c]
                    error = int.from_bytes(seen, "little", signed=True) - int.from_bytes(target, "little", signed=True)
                    ch["peak_abs_error_lsb"] = max(ch["peak_abs_error_lsb"], abs(error))
                    if ch["first_bad_frame"] is None:
                        ch["first_bad_frame"] = frame
                    ch["mismatches"] += 1
    delta = (len(actual) - len(expected)) // FRAME
    return {
        "frames_compared": overlap, "length_delta_frames": delta,
        "mismatched_frames": failures, "mismatched_samples": sum(v["mismatches"] for v in channels.values()),
        "first_bad_frame": overlap if first is None and delta else first, "channels": channels,
    }


def _common_frames(short, long, reverse=False):
    """Length of the matching prefix or suffix, in complete stereo frames."""
    size = len(short) // FRAME
    for i in range(size):
        a = len(short) - (i + 1) * FRAME if reverse else i * FRAME
        b = len(long) - (i + 1) * FRAME if reverse else a
        if short[a:a + FRAME] != long[b:b + FRAME]:
            return i
    return size


def _edit(expected, actual, end_anchor=False):
    """Describe a single exact PCM edit, not a cause or a USB time interval."""
    if expected == actual:
        return {"kind": "identical"}
    unknown = {"kind": "unresolved"}
    if len(expected) == len(actual):
        return unknown
    short, long = (expected, actual) if len(expected) < len(actual) else (actual, expected)
    n = len(short) // FRAME
    count = (len(long) - len(short)) // FRAME
    # All possible edit sites form [n - suffix_length, prefix_length].
    lo, hi = n - _common_frames(short, long, True), _common_frames(short, long)
    if lo > hi or lo == 0 or (hi == n and not end_anchor):
        return unknown
    if hi != lo:
        # The two copies are indistinguishable. Only report an exact tandem
        # repeat with both flanks, not an arbitrary location inside a run.
        if len(actual) > len(expected) and hi - lo == count:
            return {"kind": "tandem_repeat", "block_start_frame": lo, "repeated_frames": count}
        return unknown
    if len(actual) < len(expected):
        return {"kind": "missing_block", "at_frame": lo, "dropped_frames": count}
    if not any(actual[lo * FRAME:(lo + count) * FRAME]):
        return {"kind": "inserted_zeros", "at_frame": lo, "gap_frames": count}
    return {"kind": "extra_block", "at_frame": lo, "inserted_frames": count}


def joint(reference, capture, boundary_frame, capture_boundary_frame=None, reference_sha256=None):
    """The two files share one origin. A measured B index is diagnostic only."""
    expected, ref_sha = read_wave_with_digest(reference)
    if reference_sha256 is not None and ref_sha != reference_sha256.lower():
        raise ValueError("expected-output WAV does not match the supplied SHA-256")
    actual, cap_sha = read_wave_with_digest(capture)
    b = boundary_frame
    measured = capture_boundary_frame is not None
    c = capture_boundary_frame if measured else b
    for audio, position in ((expected, b), (actual, c)):
        if type(position) is not int or not RATE // 2 <= position <= len(audio) // FRAME - 3 * RATE // 4:
            raise ValueError("need at least 500 ms before and 750 ms after the boundary in both files")
    _check_reference(expected, b)
    whole = _difference(expected, actual)
    verdict = "PASS" if expected == actual and b == c else "FAIL"
    # Additional B-relative metrics cannot turn a continuous mismatch into PASS.
    before = _edit(expected[:b * FRAME], actual[:c * FRAME], end_anchor=True) if measured else None
    after = _difference(expected[b * FRAME:], actual[c * FRAME:])
    return {
        "protocol": PROTOCOL, "revision": REVISION, "verdict": verdict,
        "scope": "pcm_only", "reference_sha256": ref_sha, "capture_sha256": cap_sha,
        "reference_verification": {"status": "hash_checked" if reference_sha256 is not None else "ad_hoc_unverified"},
        "boundary_frame": b, "capture_boundary_frame": capture_boundary_frame,
        "boundary_delta_frames": c - b if measured else None,
        "continuous": whole, "edit": _edit(expected, actual),
        "before_measured_boundary_edit": before,
        "post_boundary_origin": "measured" if measured else "nominal",
        "post_boundary": after,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="independently computed expected output (A+B)")
    parser.add_argument("capture", type=Path, help="continuous recording with the same frame origin")
    parser.add_argument("--boundary-frame", type=int, required=True, help="expected first frame of B (zero-based)")
    parser.add_argument("--capture-boundary-frame", type=int, help="independently measured first frame of B")
    parser.add_argument("--reference-sha256", help="predeclared SHA-256 of the expected-output WAV")
    args = parser.parse_args()
    try:
        report = joint(**vars(args))
    except (OSError, ValueError) as error:
        reason = "cannot read input file" if isinstance(error, OSError) else str(error)
        report = {"protocol": PROTOCOL, "revision": REVISION, "verdict": "INVALID", "reason": reason}
    print(json.dumps(report, indent=2))
    return {"PASS": 0, "FAIL": 1, "INVALID": 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
