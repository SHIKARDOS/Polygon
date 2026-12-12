# POLYGON

**A measurement method for digital audio paths**

Protocol **0.1** · SHIKARDOS · [Русский](README.md)

[Roadmap and research map](docs/roadmap.md#english-summary)

POLYGON helps determine where a player changes a signal and verify the effect of a configuration change. It applies to SHIKARDOS and other players whenever output can be captured at a known point.

| Protocol | Question | Criterion |
|---|---|---|
| **PURE-001** | Does the path preserve PCM with processing disabled? | Every sample in the declared comparison region matches. |
| **GAIN-001** | Does loudness correction arrive at the quiet-to-loud track boundary? | The first windows match the settled level and the two tracks reach similar levels. |

## Run an experiment

1. Record the player build, device, output route, format, settings and capture point.
2. Generate synthetic fixtures with Python 3.10+.

   ```sh
   python polygon.py generate signals
   ```

3. Start with a controlled digital capture. Use a known safe listening level. Check positive and negative controls before making a claim about a player.
4. For PURE, compare the complete reference between the START and END markers. For GAIN, record the quiet track followed by the loud track, mark the capture frame where the loud track starts, and run the window comparison.
5. Preserve source files, the capture, configuration and the comparator's JSON. Change one setting and repeat.

**P0** is the reference, **P1** the decoder output, **P2** the buffer before output, **P3** a capture of the physical digital line. Name loopback captures separately. A software capture cannot establish what reached the digital line, and a digital capture cannot establish the quality of an analog output.

See [protocol instructions](docs/method.md#english-commands) and the [run record](docs/run-record.md). This release ships fixtures and a comparator. It includes no measured results for any player.
