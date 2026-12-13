# JOINT-001 · continuous track-transition check

[Русский](joint.md) · [Atlas](../../README.en.md) · [Code](../../joint.py) · [Tests](../../tests/test_joint.py)

**Question:** does a continuous two-track recording match an independently calculated output, including the last frames of A and the first frames of B? [GAIN-001](experiments.en.md) measures level in four windows. JOINT-001 revision 1 compares **every** stereo frame. It cannot tell you whether a difference is audible, why it occurred or what crossed a USB link.

## 1. Run a control without a device

From the repository root, using Python 3 and the standard library only:

```sh
python -m unittest discover -s tests -p test_joint.py -v
```

The [combined synthetic test](../../tests/test_joint.py) inserts 4,800 zero frames and multiplies the amplitude of the first three frames of B by four. B should start at frame 30,000; in this model it starts at 34,800. The comparator should return `FAIL`: 100 ms of inserted silence before the known start of B and 3 mismatched frames after it (6 samples). A passing test means the tool detected the injected defect, not that a player produced it.

## 2. Compare your own files

1. Prepare two distinguishable, non-periodic stereo signals. The eight frames **immediately on each side** of the reference boundary must form two unique sequences. Both channels must be active and L/R must differ in each sequence. The periodic GAIN fixtures `quiet.wav` and `loud.wav` are unsuitable here.
2. Before recording, independently compute `expected.wav`: A+B with the specified gain, rounding and transition envelope. Save its SHA-256 in advance. Never fit it to the observed output. If the algorithm is non-deterministic, for instance due to unpredictable dither, exact comparison cannot validate its statistical model.
3. Prepare `capture.wav` with the same frame origin and an independently established end. Both inputs: PCM WAV, two channels L/R, 24-bit, 48 kHz, at most 120 seconds. Include at least 500 ms before B and 750 ms after it. Do not trim extra frames to equalize the lengths, fill missing samples or align tracks separately.
4. Supply `--boundary-frame`: the expected first frame of B, counted from zero. Supply `--capture-boundary-frame` only if you independently marked the actual start of B, not from a level jump. The numbers below refer to the synthetic example; replace `HEX64` with the previously recorded WAV hash.

```sh
python joint.py expected.wav capture.wav --boundary-frame 30000 --capture-boundary-frame 34800 --reference-sha256 HEX64
```

Without a second marker, diagnostics for B use the expected position (`nominal`). Without a hash, this is an exploratory comparison only (`ad_hoc_unverified`). A hash match (`hash_checked`) establishes agreement with the supplied digest, not the file's provenance.

## 3. Read the JSON

| Field | Meaning |
|---|---|
| `continuous` | One timeline from the shared origin. Counts of differing frames and samples in the overlap, first bad frame, per-channel errors and peaks in least-significant-bit units. `length_delta_frames` is capture length minus reference length. Unpaired frames are separate from mismatches. |
| `edit` | A single insertion or loss with exact agreement elsewhere. `inserted_zeros`: extra zero frames; `extra_block`: another added block; `missing_block`: absent block; `tandem_repeat`: two adjacent copies of one block without deciding which is the original. |
| `before_measured_boundary_edit` | The same diagnostic before the measured start of B. Without an independent marker this is `null`. A boundary offset alone does not prove a pause. |
| `post_boundary` | Residual error relative to B: frame 0 is the start of B. This diagnoses the signal, not the gain coefficient. It can never override a mismatch on the continuous timeline. |

If there are multiple possible locations, compound changes, or substitutions with no length change, `unresolved` does not mean “no gaps”. Check the raw trace for alternatives. A delay that adds no PCM frames may be invisible in the WAV.

- **PASS / 0:** all PCM agrees, lengths match and any measured B position agrees with the expected position.
- **FAIL / 1:** at least one difference or a confirmed shift of B. Even a single least-significant bit matters in this exact comparison.
- **INVALID / 2:** unsuitable file, out-of-range boundary, ambiguous reference or incorrect hash.

Retain the JSON and [run passport](passport.en.md). A conclusion about a real path requires separate controls, a verified reference and a trustworthy recording. Unconfirmed boundaries or recorder loss invalidate an experiment even after a numerical PASS. Use `CRITERION_MET` for JOINT, never `PASS_WIRE`. Qualify the [P3 bench](p3-bench.en.md) separately.
