"""POLYGON 0.1 reference generator and digital audio comparator."""
import argparse
import hashlib
import json
import math
import wave
from pathlib import Path

VERSION = "0.1"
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


def read_wave(path):
    with wave.open(str(path), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (CHANNELS, WIDTH, RATE):
            raise ValueError("expected stereo 24-bit 48 kHz PCM WAV")
        frames = wav.getnframes()
        if wav.getcomptype() != "NONE" or frames > RATE * 120:
            raise ValueError("expected uncompressed PCM and a capture of at most 120 seconds")
        data = wav.readframes(frames)
        if len(data) != frames * FRAME_BYTES:
            raise ValueError("truncated WAV payload")
    return data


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


def pure(reference, capture, start_frame):
    ref, observed = read_wave(reference), read_wave(capture)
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
        "reference_sha256": sha(reference.read_bytes()), "capture_sha256": sha(capture.read_bytes()),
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
    data = read_wave(capture)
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
        "capture_sha256": sha(capture.read_bytes()), "boundary_frame": boundary,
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
            report = pure(args.reference, args.capture, args.capture_start_frame)
        else:
            report = gain(args.capture, args.boundary_frame, args.switch_max_db, args.match_max_db)
    except (OSError, ValueError, EOFError, wave.Error) as error:
        report = {"version": VERSION, "verdict": "INVALID", "reason": str(error)}
    print(json.dumps(report, indent=2))
    return {"PASS": 0, "GENERATED": 0, "FAIL": 1, "INVALID": 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
