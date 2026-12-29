# Budget rules (from 2026-10-22)

Measured unit costs, Claude Opus 5.5, effort high, Batches API (half price), 16,000-token cap:

| arm | per item | basis |
| --- | ---: | --- |
| A, reading only | USD 0.12 | public run 1: 14.50 / 120 |
| B, simulate_pattern tool, round-batched | USD 0.27 | public run 1: 32.03 / 120 |
| B2, plus fit_and_residual, retired | USD 0.41 | public run 1: 49.33 / 120 |

Why the early estimates were low: 20,000 input tokens per item (numbers tokenise one per
token), 7,900 output tokens per item in arm A, and every tool round resends the whole
conversation. The dry run exposed the first; the other two were only visible after a run.

Rules for every future paid run:

1. **Pilot first.** `--pilot 5` (5 items per tier drawn at random with a
   fixed seed, 15 items) on any new arm, model or set. Its
   per-item cost x items x 1.2 is the estimate that goes into the registration. No full run
   without a pilot number.
2. **Hard stop in the runner.** `--budget` is checked before every round is submitted
   (tool runner) or before the single submission (arm A). The default is USD 40.
3. **One reason per dollar.** A run is submitted only when the registration names the product
   decision it informs. The held-out gate decides whether arm B is qualified (PRD FR12); a
   second model decides whether the harness result is model-specific; a tool change decides
   nothing until its harness lessons are built in.
4. **Report after every run** in this file: estimate, actual, ratio.

| run | estimate | actual | ratio |
| --- | ---: | ---: | ---: |
| arm A public | 8.5 | 14.50 | 1.7 |
| arm B public | 15-30 | 32.03 | 1.1-2.1 |
| arm B2 public | 32-51 (1.0-1.6x B) | 49.33 | inside, but the run was not worth it |
| arm B held-out | 19 (0.27 x 60 x 1.2) | 15.91 | 0.84 |

### P60-P68 pilots (2026-12-07, USD 100 approved in total)

| pilot | items | actual | per item | full-run estimate (per item x items x 1.2) | --budget |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sonnet 5.5, arm B, public | 15 | 2.76 | 0.184 | 0.184 x 120 x 1.2 = 26.45 | 30 |
| Haiku 5.5, arm B, public | 15 | 0.15 | 0.010 | 0.010 x 120 x 1.2 = 1.46 | 10 |
| Opus 5.5, arm B, t3ext | 5 | 0.91 | 0.182 | 0.182 x 60 x 1.2 = 13.09 | 35 |
| **pilots total** | | **3.82** | | **estimates total 41.00** | |

Pilots plus estimates: USD 44.82, inside the USD 100; all three full runs go ahead. Worst case
under the hard stops: 3.82 + 30 + 10 + 35 = 78.82.

Full runs (2026-12-07 01:45 UTC):

| run | estimate | actual | ratio | note |
| --- | ---: | ---: | ---: | --- |
| Sonnet 5.5, arm B, public | 26.45 | 24.00 | 0.91 | 105 of 120 answered |
| Haiku 5.5, arm B, public | 1.46 | 1.19 | 0.82 | 19 of 120 answered; 101 items spent the cap thinking |
| Opus 5.5, arm B, t3ext | 13.09 | 24.16 | 1.85 | the five pilot items were easier: median 3 tool calls and 4,551 output tokens in the pilot, 5 and 10,001 in the full run |
| **P60-P68 total, pilots included** | 44.82 | **53.17** | 1.19 | of USD 100 approved; nothing skipped |

Lesson: a five-item pilot taken from the head of one tier is not a sample of that tier. The Opus
t3ext pilot under-read the per-item cost by 1.85x; the 1.2 margin did not cover it. A pilot for
a single-tier set should draw its items at random (seeded) across the set, or take 10. Both batch
runners draw at random since 2026-12-28 (`speclab/pilot.py`); until then they took the first N.

Planned, not approved:

| run | pilot needed | estimate from measured unit cost | decision it informs |
| --- | --- | ---: | --- |
| Gemini 4 Argon, arm B, public | yes | pilot x 120 x 1.2 | whether the result is Opus-specific |
