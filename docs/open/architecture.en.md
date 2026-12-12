# 02 · Measurement architecture

[← Atlas](../../README.en.md) · [Русский](architecture.md) · [Run an experiment →](experiments.en.md)

![P0–P3 measurement drawing, not an actual measurement recording](assets/audio-path.svg)

## Four observation points

| Point | What we compare | What it cannot prove |
|---|---|---|
| **P0** · Reference | Independently established known samples; hash, format and channel order are recorded. | Does not observe a player. |
| **P1** · Decoder | PCM directly after decoding. Checks decoding and sample representation. | Does not cover DSP or later output. |
| **P2** · Software output | PCM after selected processing or bypass, before handing it to the output mechanism. | Does not confirm what crossed the physical link. |
| **P3** · Physical digital link | Independent transport capture with format, channel order and capture completeness checked. | Does not measure DAC analog output or audibility. |

Log system loopback separately at its actual observation point. Do not rename it P2 or P3. An endpoint can establish whether a change is present; adjacent observations are needed to locate its cause. The diagram does not assert that capture tools exist at every point today.

## When is a change an error?

With processing bypassed, PURE compares a source reference against captured PCM. After channel and frame alignment, let the reference be `x[n]` and the capture `y[n]`. Error is `e[n] = y[n] − x[n]`, peak error is `max(|e[n]|)`, RMS error is `sqrt(sum(e[n]²)/N)`, and mismatch count is the number of nonzero values. All three are zero for identity. Log insertions, drops, channel permutations and incomplete capture separately instead of averaging them away.

With processing enabled, compare against the independently calculated expected transform and a predefined tolerance. Keep digital transport, calibrated analog measurement and blind listening separate.

## POLYGON-001 engineering constitution

This is an open edition of the original design principles. These are requirements for future conclusions, not verified player characteristics.

| Code | Principle |
|---|---|
| PC-01 | In a declared bit-perfect mode, tested digital samples do not change. |
| PC-02 | The player under test does not determine its own reference of correctness. |
| PC-03 | Another engineer can repeat the experiment under stated conditions and the same rule. |
| PC-04 | Publish the method, conditions and decision criteria. |
| PC-05 | Test each processing stage separately first. |
| PC-06 | An end-to-end claim requires coverage of the entire claimed path. |
| PC-07 | Preserve failed runs and invalid runs. |
| PC-08 | Set acceptance criteria before inspecting results. |
| PC-09 | Tie each finding to a build, reference and protocol. |
| PC-10 | Turn verified defects into regression checks. |
| PC-11 | Listening complements objective evidence rather than replacing it. |
| PC-12 | Do not issue an evidence record as proof on the strength of a plan or synthetic self-test alone. |

**PURE** checks digital identity; initial tools exist. **PRECISION** checks agreement with an expected transformation; its separate protocols are being designed. **MASTER** concerns stability and interaction in a named build and configuration; it is a future research direction, not an awarded status. Calibrated analog measurements and audibility research keep separate records.

References: [JCGM VIM metrology vocabulary](https://jcgm.bipm.org/vim/en/), [WASAPI loopback](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording). Basic bitwise comparison is not claimed as a new invention.
