"""POLYGON 0.1 reference generator and digital audio comparator."""
import argparse
import hashlib
import json
import math
import struct
import wave
from pathlib import Path

VERSION = "0.1"  # compatible protocol/result field
TOOL_VERSION = "0.2-dev"
RATE = 48_000
WIDTH = 3
CHANNELS = 2
FRAME_BYTES = WIDTH * CHANNELS
SCALE = 1 << 23
DATA_FRAMES = 262_144
START = [(3, -5), (-7, 2), (9, 1), (-4, 10), (11, -8), (-2, -6), (5, 7), (-10, -3)]
END = [(-6, 4), (8, -9), (-11, -1), (2, -7), (-5, 10), (-1, 3), (7, -2), (4, 6)]
PILOT_FRAMES = len(START) + DATA_FRAMES + len(END)


def pcm(frames):
    return b"".join(
        sample.to_bytes(WIDTH, "little", signed=True)
        for frame in frames for sample in frame
    )


def marker(values):
    return pcm((a * (SCALE // 16), b * (SCALE // 16)) for a, b in values)


def next_state(value):
    value ^= (value << 13) & 0xFFFFFFFF
    value ^= value >> 17
    value ^= (value << 5) & 0xFFFFFFFF
    return value


def pure_frames():
    yield from [
        (-SCALE, SCALE - 1), (-SCALE + 1, SCALE - 2), (-1, 1), (0, -1),
        (1, 0), (SCALE - 1, -SCALE), (2, -2), (-2, 3),
    ]
    left, right = 0x6D2B79F5, 0xA5C3D279
    for _ in range(DATA_FRAMES - 8):
        left, right = next_state(left), next_state(right)
        yield (left >> 8) - SCALE, (right >> 8) - SCALE


def tone(peak):
    # Exactly 1 kHz with integer construction. Every measurement window has
    # a whole number of cycles at the supported sample rate.
    period = pcm((peak * (12 - abs(i - 24)) // 12,) * CHANNELS for i in range(48))
    return period * 3000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical_sha(data):
    # Sign-extended 24-bit values shifted left by 8 in little-endian int32.
    return sha(b"".join(b"\0" + data[i:i + WIDTH] for i in range(0, len(data), WIDTH)))


def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    padding = b"\0" * (RATE * FRAME_BYTES)
    files = {
        "pure.wav": padding + marker(START) + pcm(pure_frames()) + marker(END) + padding,
        "quiet.wav": tone(800_000),
        "loud.wav": tone(3_200_000),
    }
    hashes = {}
    for name, samples in files.items():
        file = folder / name
        with file.open("xb") as output, wave.open(output, "wb") as wav:
            wav.setparams((CHANNELS, WIDTH, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(samples)
        hashes[name] = {"wav_sha256": sha(file.read_bytes()), "pcm_le32_sha256": canonical_sha(samples)}
    return {"version": VERSION, "protocol": "FIXTURES", "verdict": "GENERATED", "files": hashes}


# Bound metadata independently of the maximum 120 seconds of 24/48 PCM.
MAX_WAVE_BYTES = RATE * FRAME_BYTES * 120 + 1024 * 1024
PCM_GUID = bytes.fromhex("0100000000001000800000aa00389b71")


def read_wave_with_digest(path):
    """Read homogeneous, framed PCM and hash the exact bytes that were parsed."""
    with path.open("rb") as stream:
        raw = stream.read(MAX_WAVE_BYTES + 1)
    if len(raw) > MAX_WAVE_BYTES:
        raise ValueError("WAV exceeds the supported size")
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("expected a little-endian RIFF WAVE file")
    if struct.unpack_from("<I", raw, 4)[0] + 8 != len(raw):
        raise ValueError("RIFF size does not match file length")
    fmt = data = None
    i = 12
    while i < len(raw):
        if i + 8 > len(raw):
            raise ValueError("truncated WAV chunk header")
        kind, size = struct.unpack_from("<4sI", raw, i)
        start, stop = i + 8, i + 8 + size
        i = stop + (size % 2)
        if i > len(raw):
            raise ValueError("truncated WAV chunk or missing pad byte")
        if kind == b"fmt ":
            if fmt is not None or size < 16:
                raise ValueError("duplicate or short fmt chunk")
            fmt = raw[start:stop]
        elif kind == b"data":
            if fmt is None or data is not None:
                raise ValueError("data must follow a unique fmt and occur once")
            data = raw[start:stop]
    if fmt is None or data is None:
        raise ValueError("fmt and data are required")

    mode, channels, rate, byte_rate, alignment, bits = struct.unpack_from("<HHIIHH", fmt)
    if (channels, rate, byte_rate, alignment, bits) != (
        CHANNELS, RATE, RATE * FRAME_BYTES, FRAME_BYTES, WIDTH * 8
    ):
        raise ValueError("expected consistent stereo 24-bit 48 kHz PCM framing")
    if mode == 1:
        if len(fmt) != 16 and fmt[16:] != b"\0\0":
            raise ValueError("unexpected PCM fmt extension")
    elif mode == 0xfffe:
        if len(fmt) != 40 or struct.unpack_from("<HHI", fmt, 16) != (22, 24, 3) or fmt[24:] != PCM_GUID:
            raise ValueError("expected 24 valid bits, L/R mask and PCM subtype in extensible WAV")
    else:
        raise ValueError("expected integer PCM")
    if not data or len(data) % FRAME_BYTES or len(data) > RATE * 120 * FRAME_BYTES:
        raise ValueError("PCM must cover whole stereo frames and at most 120 seconds")
    return data, sha(raw)


def read_wave(path):
    return read_wave_with_digest(path)[0]


def verify_fixture_manifest(manifest_path, raw_sha, reference_pcm):
    """Check a caller-selected fixture manifest; do not infer its provenance."""
    try:
        with manifest_path.open("rb") as stream:
            raw = stream.read(131073)
        if len(raw) > 131072:
            raise ValueError("fixture manifest exceeds the supported size")
        manifest = json.loads(raw)
        entry = manifest["files"]["pure.wav"]
        if manifest["protocol"] != "FIXTURES":
            raise ValueError("expected the FIXTURES manifest")
        if raw_sha != entry["wav_sha256"] or canonical_sha(reference_pcm) != entry["pcm_le32_sha256"]:
            raise ValueError("reference WAV or PCM SHA-256 does not match the manifest")
    except (TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid fixture manifest") from error
    return {"status": "matches_selected_manifest", "manifest_sha256": sha(raw), "entry": "pure.wav"}


def find_marker(audio, signature):
    first = None
    offset = audio.find(signature)
    while offset >= 0:
        if offset % FRAME_BYTES == 0:
            if first is not None:
                raise ValueError("multiple aligned START markers; record an independent frame offset")
            first = offset // FRAME_BYTES
        offset = audio.find(signature, offset + 1)
    if first is None:
        raise ValueError("START marker not found; record an independent frame offset")
    return first


def pure(reference, capture, start_frame, reference_manifest=None):
    ref, ref_sha = read_wave_with_digest(reference)
    observed, capture_sha = read_wave_with_digest(capture)
    verification = (verify_fixture_manifest(reference_manifest, ref_sha, ref)
                    if reference_manifest is not None else {"status": "ad_hoc_unverified"})
    signature = marker(START)
    left = find_marker(ref, signature)
    right = find_marker(observed, signature) if start_frame is None else start_frame
    end = (left + PILOT_FRAMES) * FRAME_BYTES
    if end > len(ref) or ref[end - len(marker(END)):end] != marker(END):
        raise ValueError("reference END marker is missing at the expected frame")
    if right < 0 or (right + PILOT_FRAMES) * FRAME_BYTES > len(observed):
        raise ValueError("capture does not cover the declared comparison region")

    a = ref[left * FRAME_BYTES:end]
    b = observed[right * FRAME_BYTES:(right + PILOT_FRAMES) * FRAME_BYTES]
    mismatched = 0
    first = None
    for offset in range(0, len(a), WIDTH):
        if a[offset:offset + WIDTH] != b[offset:offset + WIDTH]:
            mismatched += 1
            if first is None:
                first = {"frame_in_region": offset // FRAME_BYTES, "channel": "LR"[offset // WIDTH % CHANNELS]}
    return {
        "version": VERSION, "protocol": "PURE-001", "verdict": "FAIL" if mismatched else "PASS",
        "frames_compared": PILOT_FRAMES, "reference_start_frame": left, "capture_start_frame": right,
        "reference_sha256": ref_sha, "capture_sha256": capture_sha,
        "reference_verification": verification,
        "scope": "declared marker-to-marker PCM region only",
        "mismatched_samples": mismatched, "first_mismatch": first,
    }


def rms_db(data, first, last):
    if first < 0 or last * FRAME_BYTES > len(data):
        raise ValueError("capture does not cover all measurement windows")
    sums = [0] * CHANNELS
    for frame in range(first, last):
        for c in range(CHANNELS):
            i = frame * FRAME_BYTES + c * WIDTH
            sample = int.from_bytes(data[i:i + WIDTH], "little", signed=True)
            sums[c] += sample * sample
    if not all(sums):
        raise ValueError("a measurement window has a silent channel")
    return [10 * math.log10(s / ((last - first) * SCALE * SCALE)) for s in sums]


def gain(capture, boundary, switch_max, match_max):
    if not all(math.isfinite(v) and v >= 0 for v in (switch_max, match_max)):
        raise ValueError("tolerances must be finite nonnegative numbers")
    data, capture_sha = read_wave_with_digest(capture)
    windows = {"quiet": (-500, -250), "first": (0, 20), "early": (20, 100), "steady": (250, 750)}
    levels = {
        name: rms_db(data, boundary + left * RATE // 1000, boundary + right * RATE // 1000)
        for name, (left, right) in windows.items()
    }
    checks = {
        name: [current - steady for current, steady in zip(levels[name], levels["steady"])]
        for name in ("quiet", "first", "early")
    }
    passed = all(abs(d) <= (match_max if name == "quiet" else switch_max) for name, ds in checks.items() for d in ds)
    return {
        "version": VERSION, "protocol": "GAIN-001", "verdict": "PASS" if passed else "FAIL",
        "capture_sha256": capture_sha, "boundary_frame": boundary,
        "windows_ms": windows, "rms_dbfs_by_channel": levels, "difference_from_steady_db": checks,
        "switch_max_db": switch_max, "match_max_db": match_max,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="protocol", required=True)
    gen = commands.add_parser("generate")
    gen.add_argument("folder", type=Path)
    exact = commands.add_parser("pure")
    exact.add_argument("reference", type=Path)
    exact.add_argument("capture", type=Path)
    exact.add_argument("--capture-start-frame", type=int)
    exact.add_argument("--reference-manifest", type=Path, help="verify the reference WAV/PCM against the selected FIXTURES manifest")
    transition = commands.add_parser("gain")
    transition.add_argument("capture", type=Path)
    transition.add_argument("--boundary-frame", type=int, required=True)
    transition.add_argument("--switch-max-db", type=float, default=0.5)
    transition.add_argument("--match-max-db", type=float, default=1.0)
    args = parser.parse_args()
    try:
        if args.protocol == "generate":
            report = generate(args.folder)
        elif args.protocol == "pure":
            report = pure(args.reference, args.capture, args.capture_start_frame, args.reference_manifest)
        else:
            report = gain(args.capture, args.boundary_frame, args.switch_max_db, args.match_max_db)
    except (OSError, ValueError, EOFError, wave.Error) as error:
        report = {"version": VERSION, "verdict": "INVALID", "reason": str(error)}
    report["tool_version"] = TOOL_VERSION
    print(json.dumps(report, indent=2))
    return {"PASS": 0, "GENERATED": 0, "FAIL": 1, "INVALID": 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
