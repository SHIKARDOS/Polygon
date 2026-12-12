# JSON run passport · 1.0

[← Atlas](../../README.en.md) · [Русский](passport.md) · [First P3 bench card](p3-bench.en.md)

Copy the [example](../../examples/run-passport.json) to a working directory. It is an unused synthetic template, not a measurement. Fill it in using the [JSON Schema](../../schemas/run-passport.schema.json) and check it:

```sh
python passport.py run.json
```

Exit **0** means the document is internally consistent; **2** means it is invalid. The validator does not read the evidence files, authenticate a WAV, check that an analyzer exists, or issue a verdict. Use `null` or the provided `UNKNOWN` for missing observations. SHA-256 values are lowercase; track the schema and tool revision separately. Do not publish serial numbers, owner names, personal paths, or unrelated recordings.

| Field | Meaning |
|---|---|
| `capture.status` | Is the capture valid? Confirm format, boundaries and absence of recorder loss. |
| `comparison.verdict` | The comparator's raw answer, separate from capture validity. Keep its JSON and hash. |
| `path_result.verdict` | A bounded claim about a named device and route using a valid capture. |

Use `PASS_SW` and `PASS_WIRE` for PURE against a reference checked with a known manifest. `PASS_WIRE` also requires independently captured P3, verified completeness and the raw trace hash. For GAIN/JOINT, use `CRITERION_MET`; it does not mean bit transparency. A JOINT path conclusion requires the hash of an independently defined reference. An injected-fault control passes **when the fault is detected**. A synthetic run may yield `comparison.verdict: PASS` without validating a device path.

## Manifest-verified PURE

```sh
python polygon.py generate signals
python polygon.py pure signals/pure.wav signals/pure.wav --reference-manifest fixtures.sha256.json
```

Take the manifest from a pinned revision, not from an unknown folder next to the capture. The flag checks WAV and PCM SHA-256; a mismatch yields INVALID. Old invocations still work, but are labeled `ad_hoc_unverified`: they compare two files without authenticating the reference. A match between the markers does not prove silence or duration outside the comparison region.
