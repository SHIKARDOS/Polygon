# POLYGON · Testing a digital audio path

[Русский](experiments.md) · [Method 0.1](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/docs/method.md) · [Run record](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/docs/run-record.md) · [Research roadmap](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/docs/roadmap.md)

**Check the instrument first, then the player.** You can reproduce eight controls on a computer now. A claim about a player needs something else: an independent recording of its output at a verified capture point.

| Question | Experiment | What provides the answer |
|---|---|---|
| Are the samples preserved with processing off? | PURE-001 | An exact comparison of both channels between and including the markers. |
| Is normalization in effect when the loud track starts? | GAIN-001 | A comparison of levels before the transition, during the first 100 ms and after the level settles. |

Both experiments refer to [public revision 0.1](https://github.com/SHIKARDOS/Polygon/tree/f13e755dc5d6b6c031baf210da40912c13839e2e). The pilot accepts uncompressed stereo integer PCM WAV at **24 bits, 48 kHz, up to 120 seconds**. This is a limit of the tool, not a list of player formats.

## 1. Quick start without hardware

Put [polygon.py](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/polygon.py) and [fixtures.sha256.json](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/fixtures.sha256.json) from the same revision in a fresh folder. Open a terminal there. You need Python 3.10 or newer and no third-party packages. If your launcher is `python3` or `py -3`, substitute it for `python` throughout.

> **Do not listen to the test signals.** PURE includes full-scale samples. The first checks use files only. On a bench, disconnect headphones and speakers from the analog output in advance, without changing the digital level.

```sh
python --version
python polygon.py generate signals
python polygon.py pure signals/pure.wav signals/pure.wav
```

The generator creates `pure.wav`, `quiet.wav` and `loud.wav`. It will not overwrite existing files; repeat in a fresh working folder. Expect `PASS`, `frames_compared: 262160` and `mismatched_samples: 0`. You compared the reference to itself, not to player output.

Next, verify that the tool detects an error and rejects unusable input. Save the example below as `signals/check.py`. Run this from the **original working folder**:

```sh
python signals/check.py
```

<details>
<summary>Show the PURE and GAIN self-check script (Python standard library)</summary>

```python
import hashlib, json, subprocess, sys, tempfile, wave
from pathlib import Path

s = Path("signals")
def digest(data):
    return hashlib.sha256(data).hexdigest()

def read(name):
    path = s / name
    with wave.open(str(path), "rb") as wav:
        if wav.getparams()[:3] != (2, 3, 48000):
            raise SystemExit(f"Unexpected format: {name}")
        data = wav.readframes(wav.getnframes())
    h = manifest["files"][name]
    pcm32 = b"".join(b"\0" + data[i:i+3] for i in range(0, len(data), 3))
    if (digest(path.read_bytes()), digest(pcm32)) != (h["wav_sha256"], h["pcm_le32_sha256"]):
        raise SystemExit(f"Fixture mismatch: {name}")
    return data

def check(label, expected, *args):
    run = subprocess.run([sys.executable, "polygon.py", *map(str, args)],
                         stdout=subprocess.PIPE)
    result = json.loads(run.stdout)
    print(label, result["verdict"], run.returncode)
    if (result["verdict"], run.returncode) != (expected, {"PASS": 0, "FAIL": 1, "INVALID": 2}[expected]):
        raise SystemExit(result)
    return result

manifest = json.loads(Path("fixtures.sha256.json").read_text(encoding="utf-8"))
pure, quiet, loud = map(read, ("pure.wav", "quiet.wav", "loud.wav"))
print("3 WAV + 3 PCM hashes OK")
with tempfile.TemporaryDirectory() as folder:
    def save(name, data):
        p = Path(folder) / (name + ".wav")
        with wave.open(str(p), "wb") as wav:
            wav.setparams((2, 3, 48000, 0, "NONE", "not compressed"))
            wav.writeframes(data)
        return p

    ref = s / "pure.wav"
    check("PURE-self", "PASS", "pure", ref, ref)
    changed = bytearray(pure)
    changed[(48000 + 8) * 6] ^= 1
    report = check("PURE-bit", "FAIL", "pure", ref, save("bit", changed))
    if report["mismatched_samples"] != 1:
        raise SystemExit(report)
    cut = (48000 + 8 + 262144) * 6
    check("PURE-no-end", "INVALID", "pure", ref, save("cut", pure[:cut]))
    check("PURE-tail", "PASS", "pure", ref, save("tail", pure[:-6]))
    n = len(quiet) // 6
    k = 960 * 6
    for label, verdict, data, frame in [
        ("G1-level", "PASS", quiet + quiet, n),
        ("G2-raw", "FAIL", quiet + loud, n),
        ("G3-late", "FAIL", quiet + loud[:k] + quiet[k:], n),
        ("G4-no-window", "INVALID", quiet + quiet, 0),
    ]:
        check(label, verdict, "gain", save(label, data), "--boundary-frame", frame)
```

</details>

The script checks three file hashes and three canonical PCM hashes against the manifest. It creates temporary WAVs separately. An unexpected verdict or exit code stops the script.

| Control | Input | Expected |
|---|---|---|
| `PURE-self` | Reference against itself | `PASS 0` |
| `PURE-bit` | Flipped the least significant bit of the first left-channel data sample | `FAIL 1`, exactly one mismatch |
| `PURE-no-end` | Capture cut immediately before END | `INVALID 2` |
| `PURE-tail` | Removed one silent frame **after** END | `PASS 0` |
| `G1-level` | Same synthetic level on both sides of the boundary | `PASS 0` |
| `G2-raw` | Original quiet and loud files without leveling | `FAIL 1` |
| `G3-late` | First 20 ms louder, then level matched | `FAIL 1` |
| `G4-no-window` | Boundary set to frame 0, no preceding window | `INVALID 2` |

**Observed self-check:** Linux, Python 3.12.16, revision `f13e755dc5d6b6c031baf210da40912c13839e2e`. All six hashes and all eight expected outcomes matched. Here, an expected `FAIL` means the instrument detected an injected error. None of these WAVs is an independent capture of a player.

## 2. Choose the measurement

- **P0** is a verified reference. Preserve separate hashes of the source WAV and PCM.
- **P1** is decoder output; **P2** is the software buffer before output. For each, establish exactly where the tap sits relative to normalization and other processing. These are definitions, not a claim that capture is built in.
- **P3** is an independent capture of a physical digital line. Label post-mixer system loopback separately. Neither loopback nor an application log of submitted USB packets substitutes for P3.

With only P0 and P3, a difference reveals **what** changed, not which stage caused it. Localization needs intermediate observations. A digital comparison says nothing about DAC analog quality or audibility.

### First physical P3 experiment · plan, not a result

**Question:** Does one identified Android build of SHIKARDOS using VULAN and one USB DAC preserve the selected PCM region? This experiment still requires a bench. The [PURE comparison scope](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/docs/method.md#L11-L23) and [comparator implementation](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/polygon.py#L111-L136) cover different parts of the test.

1. **Before the run.** Assign a run ID. Enter the build hash, device, OS, DAC version, route, analyzer, extractor version and P3 capture point in the [run record](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/docs/run-record.md#L3-L15). Select stereo at 48 kHz with 24 valid bits. Disable effects, EQ, normalization, crossfade, speed changes and digital gain adjustments. Predeclare zero differences and verified continuity as the acceptance criteria.
2. **Validate the bench.** Use an independent USB analyzer that supports the speed and isochronous transfers of this configuration. Use a known digital source to verify channel order and recovery of valid bits. Confirm that analyzer data loss is detectable. Do not assign `PASS WIRE` without these controls.
3. **Capture the transmission.** Begin before playback of `pure.wav` and stop after the trailing silence. Keep the original trace, negotiated format, packet numbers and lengths, timestamps, errors and overflow indicators. Variable packet lengths alone are not evidence of missing frames.
4. **Extract PCM independently.** Version 0.1 does not decode USB traces. Document the selected output endpoint, container size, alignment and channel order. Remove only proven padding. Do not change rate, gain, data bits or frame order. Never fill gaps with silence. Hash both the trace and extracted WAV with SHA-256.
5. **Compare.** The capture filename below is an example. Preserve the raw JSON, exit code and first discrepancy location.

```sh
python polygon.py pure signals/pure.wav captures/P3-01.wav
```

The comparison covers 262,144 data frames and two 8-frame markers. Automatic alignment requires one exact START. For a damaged marker, use `--capture-start-frame` only with an independently established offset, not the shift giving the best match. An unknown boundary, analyzer data loss or ambiguous unpacking invalidates the run.

**Proposed replication:** three cold starts, a separate record for each, then an independent repeat by a second operator. Retain unsuccessful attempts. The [18-mode PURE plan (CSV)](data/pure-planned-matrix.csv) spans 16/24/32 valid bits × 44.1/48/96 kHz × Android VULAN and Windows WASAPI Exclusive. That is up to 54 primary runs at three starts per supported mode; count independent repeats separately. One route does not cover the matrix. DSD/DoP is outside this plan.

## 3. GAIN-001 · a track transition

Enable only normalization. Record the target level. Play `quiet.wav` followed by `loud.wav`. Record independently whether the correction factor was ready in advance, whether the same output stream stayed open, and whether the transition was manual or automatic. **An unchanged USB stream does not prove that the gain factor was ready.** Mark unobserved conditions as unknown.

Use an independent frame marker for the boundary, not a jump in level. Retain at least 500 ms before it and 750 ms after it. The number `144000` applies **only** to a capture beginning with the first frame of the three-second quiet signal at 48 kHz, with no pause before the loud track. Otherwise use the frame number measured in your capture.

```sh
python polygon.py gain captures/transition.wav --boundary-frame 144000
```

[Criteria in 0.1](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/docs/method.md#L25-L35) and [calculation](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/polygon.py#L139-L172): in each channel, compare RMS against the settled level at 250–750 ms. The 0–20 and 20–100 ms windows must each be within 0.5 dB. The quiet window from −500 to −250 ms must be within 1 dB. Every window on both channels must meet its criterion. Fix tolerances before the run.

This is not a sample-by-sample gain check, a measure of integrated loudness or an audibility threshold. Two identical signals pass without a normalizer: that is why negative controls and verified capture provenance matter.

## 4. Verdict register and limits

[CLI 0.1](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/polygon.py#L175-L200) returns `GENERATED` for generation and `PASS`, `FAIL` or `INVALID` for comparison. The extended labels below belong to the **human report**, not CLI output. Keep the original result separate from the final decision.

| Report status | What you may claim |
|---|---|
| `NOT RUN` | The hardware or software experiment has not been run yet. |
| `SKIP` | The experiment was deliberately omitted, with a documented reason. |
| `UNSUPPORTED` | The mode is independently confirmed unavailable on this configuration. |
| `INVALID` | The point or boundary is unknown, the capture is unreliable or controls failed. This overrides a numerical `PASS`. |
| `FAIL` | A verified capture violates the declared criterion. Cite the protocol and position or window. |
| `PASS SW` | The criterion holds at a named software point. It does not extend to P3. |
| `PASS WIRE` | For PURE, the physical line, capture completeness, unpacking and exact match of the tested region are verified. |

For GAIN, report “level criterion met / not met” and the capture point. Successful normalization does not demonstrate bit identity. `GENERATED` is not a measurement.

**Version 0.1 limits.** The comparator does not establish the source of a WAV or automatically verify the reference against the [manifest](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/fixtures.sha256.json). Silence outside the markers, startup latency and transport errors need separate checks. The [WAV reader](https://github.com/SHIKARDOS/Polygon/blob/f13e755dc5d6b6c031baf210da40912c13839e2e/polygon.py#L84-L108) rejects unsupported formats: determine whether the player or recorder changed the format. A CLI rejection alone does not establish incompatibility.

**Public evidence status:** the synthetic instrument controls are verified. This revision contains no published player run with independent P3 capture. A first report should include versions and settings, a completed record, predefined criteria, file provenance and hashes, CLI output, completeness checks and an independent repeat. Publish only test data cleared for release; exclude device identifiers and unrelated traffic.
