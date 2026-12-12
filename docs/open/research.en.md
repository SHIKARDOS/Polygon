# 03 · Research map

[← Atlas](../../README.en.md) · [Русский](research.md) · [Inspect the evidence →](evidence.en.md)

## The Grain Principle: 集 → 合 → 生

**Collection:** extract a concrete mechanism from each discipline, not merely a name. **Synthesis:** test whether mechanisms reinforce, duplicate or constrain one another. **Birth:** state a candidate design so it can be compared against a baseline and disproved. A synthesis diagram alone establishes neither effectiveness nor novelty.

[Original SHIKARDOS Grain Principle](https://github.com/SHIKARDOS/shikardos-zerno).

![22 by 22 grain synthesis matrix; letters encode five conceptual assessment types](assets/matrix.svg)

[Full-size matrix](assets/matrix.svg) · [22 × 22 table (CSV)](data/compatibility-matrix.csv) · [231 pair assessments with original Russian notes (CSV)](data/pair-assessments.ru.csv)

[Original registry and public references (CSV)](data/grain-registry.ru.csv)

The diagonal is blank. The class is symmetric; the separate `direction` field records directed dependencies. This is the technical edition of POLYGON-ZERNO-004, with private conversation links and working files excluded. Historical totals exist for 16 preliminary assessments, but the exact coordinates are documented for only four. The remaining 12 coordinates were not recovered; the current matrix must not be presented as the intact earlier version. Only the four documented pairs carry `confirmed_previous_note_ru`.

| Code | Meaning | Pairs |
|---|---|---:|
| **S** | Reinforcement or complement | 141 |
| **U** | Useful under conditions or dependent on another mechanism | 76 |
| **X** | Tension requiring resolution | 6 |
| **O** | Functional overlap; do not count twice | 5 |
| **N** | No direct combined value established | 3 |

### The 22 grains

| ID | Function |
|---|---|
| G01 | Compare original and captured signals |
| G02 | Analyze deviations mathematically |
| G03 | Evaluate measurement validity and uncertainty |
| G04 | Decompose an audio path into stages |
| G05 | Locate the source of an error |
| G06 | Check data integrity |
| G07 | Repeat independently |
| G08 | Check subsystems in sequence |
| G09 | Evaluate perceptual significance |
| G10 | Study parameter interactions |
| G11 | Prevent recurrence with regression checks |
| G12 | Improve through feedback |
| G13 | Use a known-sample reference |
| G14 | Document metrological traceability to a reference |
| G15 | Bound reported uncertainty |
| G16 | Correlate stages throughout a run |
| G17 | Enable independent artifact-based evaluation |
| G18 | Introduce controlled signal faults to test diagnosis |
| G19 | Document evidence provenance |
| G20 | Separate the effects of experimental factors |
| G21 | Check expected relationships between related runs |
| G22 | Identify gaps in diagnostic coverage |

### Six hypotheses, not six findings

| ID | Testable question | Control |
|---|---|---|
| H1 | Do multiple points and stage correlation improve exact localization by at least 15 percentage points? | Blinded randomized fault and clean cases; baseline sees endpoints only. |
| H2 | Does a versioned evidence bundle improve independent verdict reproduction? | Matched cases: full bundle versus final report alone. |
| H3 | Does a regression check based on independently reproduced faults catch recurrences better than the original smoke suite? | Held-out set with clean, recurrent and new fault cases. |
| H4 | Do DSP invariants reveal more defects without increasing false alarms? | Same reference comparator and test cases, with and without invariants. |
| H5 | Does accounting for uncertainty reduce incorrect decisions around the acceptance limit? | Blinded levels on either side; independent calibrated control. |
| H6 | Does a digital-error metric predict audibility better than a baseline? | Blinded level-matched ABX with held-out stimuli. |

Declare boundaries, metric and threshold before measuring. See [NIST design of experiments](https://www.itl.nist.gov/div898/handbook/pri/section3/pri3.htm), [JCGM VIM](https://jcgm.bipm.org/vim/en/) and [W3C PROV-DM](https://www.w3.org/TR/prov-dm/).
