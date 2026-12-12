# SHIKARDOS POLYGON

![SHIKARDOS POLYGON — a dark-blue engineering plate with orbital traces and four numbered observation points](docs/open/assets/polygon-cover.svg)

**An open engineering lab for digital audio** · [Русский](README.md)

Where does a player change the signal? Was the change intended? What actually reached the digital output? POLYGON turns those questions into experiments another engineer can repeat. The method is not limited to one player.

- **[01 · Run an experiment](docs/open/experiments.en.md)** — PCM identity and track transitions.
- **[02 · Understand the method](docs/open/architecture.en.md)** — P0–P3, mathematics and 12 principles.
- **[03 · Explore the research map](docs/open/research.en.md)** — 22 grains and 231 assessments.
- **[04 · Inspect the evidence](docs/open/evidence.en.md)** — findings, limits and upcoming experiments.

## What you can verify today

| Protocol 0.1 | Question | Current state |
|---|---|---|
| **PURE-001** | Does PCM match the reference at the stated observation point? | Fixture generator and comparator work on synthetic 24-bit / 48 kHz stereo PCM. |
| **GAIN-001** | Was level correction applied at the track boundary? | Pilot RMS-window comparison is runnable. It is a quick indicator, not full transition analysis. |
| **Physical P3** | Which samples actually crossed a particular digital link? | No public player measurement bundle yet. A diagram and protocol do not replace an independent capture. |

![Signal flow P0 → P1 → P2 → P3, with an evidence boundary between the software buffer and the physical digital link](docs/open/assets/audio-path.svg)

**A result applies to one observation point and one tested configuration.** Buffer identity does not prove wire identity. A digital capture does not measure the DAC’s analog output.

[Protocol 0.1](docs/method.md#english-commands) · [Run record](docs/run-record.md) · [Roadmap](docs/roadmap.md#english-summary) · [Documentation checkpoint](CHECKPOINT.md)

[JSON run passport](docs/open/passport.en.md) · [First P3 bench card](docs/open/p3-bench.en.md)

[JOINT-001: continuous track boundary](docs/open/joint.en.md)
