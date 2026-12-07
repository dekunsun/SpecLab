# SpecLab: program overview

As of 2026-12-07 · one page for a program review · details in the [README](../README.md), [PRD](prd.md) and [registration log](registration.md)

**Goal.** Turn an industrial customer's material spec (here a next-generation high-k gate
dielectric) into a short candidate list where every number says how far its evidence goes, and
qualify the characterisation step (XRD phase identification) that an automated lab would use to
check what it made. Built with Claude Code as the engineer; the author owned scope, the rules
(register predictions before every run, keep every run) and every spending decision.

## Milestones

| date | milestone | outcome |
| --- | --- | --- |
| 2026-10-21 | Spec, funnel v0.1 (45k structures) | 6/6 known positives kept, 7/7 negatives removed at the expected stage |
| 2026-10-21 | Funnel v0.2-v0.3 on JARVIS (94k entries) | 20 grade-A oxides, each with its evidence and its gaps |
| 2026-10-21 | XRD eval: 120 public items, 4 baselines | rule-based ceiling measured before any model ran |
| 2026-10-21/22 | Four Opus 5.5 runs (arms A, B, B2, held-out) | tool-using arm qualified on one run; residual-tool arm retired |
| 2026-12-07 | Trace audit of stored runs | two failure modes found; registered forward for replication |

## Decisions and what drove them

| decision | evidence | alternative not taken |
| --- | --- | --- |
| A cheap dielectric estimate flags, never removes | recall 0.45 against 765 DFT values | lowering its threshold, which kept two thirds of everything |
| Database stability field replaced by a recomputed one | the field put the industry's standard material 1.78 eV/atom above hull | trusting the field |
| Every threshold carries the method's error, declared first | a known material (ZrO2) lost by 0.04 eV, accepted as the stated cost | tuning the threshold after seeing who failed |
| A phonon check is required for the top grade | 9 of 29 top-grade entries were computed at unstable structures | reporting the divergent values |
| Residual-tool arm retired | the model looped on the tool; 40 of 120 items never answered | patching the run mid-flight |
| Qualification on one run, repeat only on a shortfall | item count, not run count, limits the two-phase estimate | three runs at three times the cost |
| A leaked held-out set disclosed, not quietly reused | committed by mistake; unseen by the model but public | calling it private |
| Model confidence not used to route two-phase items | AUROC 0.24-0.34 on two-phase answers | a confidence threshold for human review |

## Budget

| run | estimate (USD) | actual | ratio |
| --- | ---: | ---: | ---: |
| arm A, public | 8.5 | 14.50 | 1.7 |
| arm B, public | 15-30 | 32.03 | 1.1-2.1 |
| arm B2, public | 32-51 | 49.33 | in range, result not worth it |
| arm B, held-out | 19 | 15.91 | 0.84 |
| **total** | | **111.77** | |

Early estimates ran low because numbers tokenise one per token (20k input tokens per item) and
every tool round resends the conversation. Since then: a 15-item pilot before any full run, a
hard stop checked before every batch round, and each run names the decision it informs
([budget rules](budget.md)). The held-out run, the first under these rules, landed at 0.84x.

## Scoreboard

59 registered predictions resolved: 31 held, 24 failed, 4 unreadable. Failures are logged with
their direction; the ones that changed the design are in the table above.

## Open risks and next step

| risk | response |
| --- | --- |
| The gate is qualified on one model | P60-P68: Sonnet 5.5 and Haiku 5.5 on the same items (cost per correct answer by model size) |
| Two-phase capability is 50-80 % on 58 items | 60 new two-phase items (P66-P67); rule-based baseline already scored on them |
| The model stops searching early and is surest when wrong | replicate first (P63-P64); then a harness arm that requires every candidate ruled out |
| Funnel stops before device-relevant checks (band offset to Si, reaction with Si, precursors) | declared in the spec as not screened; next funnel version |
| No material has been made | v1.0 needs one partner lab; the product's claims stop at "computed" until then |
