# First independent P3 · bench card

[← Atlas](../../README.en.md) · [Русский](p3-bench.md) · [JSON passport](passport.en.md) · [Protocols](experiments.en.md)

**Status: NOT RUN.** Scope: one identified SHIKARDOS AUDIO build, Android VULAN, one USB DAC, stereo **24 significant bits / 48 kHz** PCM. Start with PURE; separately evaluate a normalized track transition on the same setup. Both require a genuine capture, not player logs.

| Step | Keep |
|---|---|
| Identify the build, route, negotiated mode and settings. Disable processing, digital level and crossfade for PURE. | Build hash, device/DAC models, capture software version, settings and acceptance rule. |
| Attach an independent USB analyzer in that physical link. Do not substitute loopback, host logs or a different link through a converter. Do not listen to full-scale test signals. | Exact acquisition location, loss-detection method and a run ID without serial numbers. |
| Check the acquisition chain on a known signal. Verify that incomplete acquisition or dropped frames are detected and channels are not swapped. | Positive and negative controls, analyzer configuration and evidence of completeness. |
| Record from before playback until after the tail. Extract PCM without changing the order, significant bits or sample rate. | Raw trace, negotiated format, capture events and SHA-256 of both the trace and extracted WAV. |
| Compare using the manifest. Run three cold starts and have another operator repeat independently. | Raw comparator JSON, filled passport, verdict and unsuccessful runs. |

```sh
python polygon.py pure signals/pure.wav captures/P3-01.wav --reference-manifest fixtures.sha256.json
python passport.py captures/P3-01.passport.json
```

PURE `PASS_WIRE` requires zero differences in the checked region and verified capture completeness. A single wrong sample in a valid capture is FAIL; ambiguous alignment, absent controls or recorder loss make the run INVALID. For transitions, record expected and actual track-B boundary markers separately and compare a continuous region against an independently produced expected digital output. A pause, wrong samples and a transport interruption are distinct findings.
