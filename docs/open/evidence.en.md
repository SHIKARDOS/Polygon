# 04 · Evidence log

[← Atlas](../../README.en.md) · [Русский](evidence.md) · [Run an experiment →](experiments.en.md)

## What exists

| Record | Kind of evidence | What it establishes |
|---|---|---|
| PURE and GAIN fixtures | Synthetic data and checksums | The generator provides repeatable inputs; this says nothing about an actual player output. |
| CLI self-test | Synthetic computation | Known controls distinguish PASS, FAIL and INVALID. See the [experiment guide](experiments.en.md) for the comparator’s limits. |
| Comparator 0.1 limits | Synthetic counterexamples | GAIN windows miss some faults outside those windows. Agreement between two modified files does not authenticate the reference. |
| Grain matrix | Engineering assessments | 231 relationships for building hypotheses, not 231 measurements. |
| Independent P3 bench run | Not published | The CLI alone cannot establish a named player's wire behavior. |

## Add the next result

1. Copy the [run record](../run-record.md) and state a testable claim **before** collecting the data.
2. Record observation point, player and tool versions, devices, format and settings. Include hashes and artifacts an independent engineer can reprocess.
3. Record capture validity, comparator verdict and path-level conclusion separately. Keep FAIL and INVALID as well as PASS. When comparing builds, hold other conditions fixed.
4. Increase the evidence scope one step at a time: **synthetic control → software capture → independent wire capture → independent replication**. Analog output and audibility have separate protocols.

The public [track transition investigation plan](https://github.com/SHIKARDOS/shikardos-engineering-hub/issues/2) is an experimental assignment, not a measurement record.
