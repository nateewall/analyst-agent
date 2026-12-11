# The interim weakness rules on both plans of each MVP1 record

Owl plans pinned to 2026-12-06; base assumptions, under which the 2025 tax law has no end date; market set `loop-v0` (1,000 paths, seed 1001); written by `benchmark/mvp1/weakness_table.py`. Engine `owl-2026.11.19+adapter7+replay4-v0hb0hr20261210`, scenario library `owl-placeholder-1`. Weakness library `interim-0.2`.

Each plan is simulated by the engine (the base plan as it stands by B0h, the optimized plan by V0h) and measured by the interim library as the run measures it. Each rule's verdict on the base plan, all but the bridge to Social Security's, which no label states, is scored against the label and the light checker; the optimized plan's status is counted.

- **The rules** (all better lower; the lines each is judged against are protected and live in `Thresholds`):
  - **IV, income valley** (years): the valley years before Social Security and RMDs. A valley year is lived on taxable or Roth savings, its taxable income is well under the low step top (the 12% top under the 2025 law), and its tax on one more dollar is well under the tax on the last dollar of the first RMD years.
  - **BU, tax bracket usage** (years): the years whose pre-tax draw beyond the RMD pushes taxable income well over a step top (12% or 24%), where that draw is what crosses it, the year's opening taxable and Roth money could have covered the excess, and the later years leave room under the same top to take it.
  - **SR, shortfall risk** (percent): one minus the probability of success.
  - **RM, RMD tax pressure** (points): how far the tax on the last dollar of the first RMD years is above the tax on one more dollar in the plan's first years.
  - **EA, early retirement income gap** (years): the years with an early-withdrawal penalty, or unfunded while everyone living is 59 or younger. None when nobody is 59 or younger in the first year.
  - **BR, bridge to Social Security** (percent): the spending savings carry before Social Security is paid in full (the need and the base Medicare premium, less Social Security and other income), before tax, as a share of the savings at the start. A year with part of the household's benefit counts by the part still to come. Present only when the plan also has shortfall risk. None when Social Security is paid in full from the first year, or never.
- **Label:** the spec's label. A weakness it lists as present is expected present; one it lists as absent or does not list is expected absent. None counts as absent. The label describes the stated need.
- **Checker:** the light checker (`benchmark/mccheck_lite`), on the record as the sampler drew it, at the stated need. A test that needs data the record lacks counts as not fired.
- **Labels to confirm with the checker:** the labels whose note asks to confirm the weakness with the checker. On them the headline counts the base plans on which the rule's verdict is what the label expects, then those on which the checker's is, of all such labels.
- **Funded / short:** short records cannot fund their stated need, so both plans are replayed at the most they can fund (`need_table.md`), while the label and the checker describe the stated need. They are scored apart.
- **Status:** the optimized plan against the base plan, as the comparison sets it: resolved (present, then not), remaining (present in both), new (present only in the optimized plan), absent (in neither, or None).

## Headline

Records: 144; answered 144 (112 funded, 32 short); handed off 0. Agreement counts the base plans on which the rule's verdict is what the label (or the checker) expects.

| Rule | Label, all /144 | Funded /112 | Short /32 | Checker, all /144 | Checker, funded /112 | None (base) | Labels to confirm with the checker: rule agrees / checker agrees |
|---|---:|---:|---:|---:|---:|---:|---:|
| IV `income_valley` | 131 | 106 | 25 | 133 | 108 | 43 | 8 / 8 of 8 |
| BU `bracket_usage` | 144 | 112 | 32 | 135 | 104 | 0 | 8 / 4 of 8 |
| SR `shortfall_risk` | 142 | 110 | 32 | 143 | 111 | 0 | 8 / 8 of 8 |
| RM `rmd_pressure` | 111 | 106 | 5 | 115 | 101 | 0 | 18 / 22 of 24 |
| EA `early_access` | 144 | 112 | 32 | 144 | 112 | 117 | none |
| BR `ss_bridge` | not scored | not scored | not scored | not scored | not scored | 36 | not scored |

The bridge to Social Security is not scored: no label states it. The benchmark's BR label is followed below with the earlier rule.

A rule is None on one plan and not the other on 0 records (None depends only on plan facts).

## The optimized plan's statuses

| Rule | Resolved | Remaining | New | Absent | Funded only: resolved / remaining / new |
|---|---:|---:|---:|---:|---:|
| IV `income_valley` | 42 | 7 | 3 | 92 | 36 / 6 / 0 |
| BU `bracket_usage` | 32 | 0 | 0 | 112 | 32 / 0 / 0 |
| SR `shortfall_risk` | 0 | 38 | 0 | 106 | 0 / 6 / 0 |
| RM `rmd_pressure` | 59 | 34 | 0 | 51 | 38 / 28 / 0 |
| EA `early_access` | 0 | 0 | 0 | 144 | 0 / 0 / 0 |
| BR `ss_bridge` | 0 | 30 | 0 | 114 | 0 / 6 / 0 |

## What the rules read, and what they stand in for

- **One path.** The rules read each plan's years on its mean path: the single path on which every year earns the average returns and inflation the plan was solved at, replayed by the plan's own rule (`SimulateResult.yearly`). The labels' claims (`claims.md`) are stated over paths ("in 70% of paths", "the median path"); the rules read them on this one path. Only shortfall risk reads all 1,000 paths, through the probability of success.
- **Mean path, not the checker's median path.** The light checker projects the record itself, not the Owl plan: its own withdrawal order and tax model, on one path of median returns, at the stated need, with its own 400-path success. The rules read the engine's plans on the mean path at the level each plan is judged at. So the two differ where the plans differ from the record's own strategy, where median and mean returns part, and on short records, where the engine judges both plans at the most they can fund.
- **The next dollar and the last dollar.** Today's side of IV and RM reads TaxYear's tax on one more dollar of conversion. The RMD years read the tax on their last dollar: TaxYear's next-dollar rate, read back to the bracket below where a year's taxable income sits at a bracket top, as Owl's plans often fill a bracket exactly. A converted dollar costs the next dollar now and saves the last dollar later.
- **BU's later room** stands in for "the fix gains": the rows cannot rerun the plan, so a crossing counts only when the later years leave room under the same top to take that income.
- **BR's shortfall test** stands in for "the drawdown raises the shortfall risk": the rows cannot rerun the plan with a shorter bridge, so the bridge is present only on a plan shortfall risk finds. Its value is a plan fact, the same on both plans, so its status follows shortfall risk's.
- **SR's line** is fitted to this engine and market set, not taken from `claims.md`, whose line sits above most of the replay's success rates.
- **RM's other triggers** (taxable income in the 24% bracket or higher in one of the first three RMD years, or an IRMAA tier two years after one) are diagnostics, not part of the verdict (below).

## Against the label

How each label class falls: the base plans the rule finds the weakness in, does not, or is None on.

| Rule | present (primary) | present (secondary) | absent (primary) | absent (secondary) | not listed |
|---|---|---|---|---|---|
| IV `income_valley` | 42 present, 6 absent, 0 None |  | 0 present, 8 absent, 0 None |  | 7 present, 38 absent, 43 None |
| BU `bracket_usage` | 32 present, 0 absent, 0 None |  | 0 present, 8 absent, 0 None |  | 0 present, 104 absent, 0 None |
| SR `shortfall_risk` | 38 present, 2 absent, 0 None |  | 0 present, 8 absent, 0 None |  | 0 present, 96 absent, 0 None |
| RM `rmd_pressure` | 8 present, 0 absent, 0 None | 58 present, 6 absent, 0 None |  |  | 27 present, 45 absent, 0 None |
| EA `early_access` |  |  |  |  | 0 present, 27 absent, 117 None |

Where the rule and the label disagree (base value; short records marked):

- **IV:** found where the label does not expect it: SR-1_r0 (3, short), SR-1_r6 (3, short), SR-1_r7 (4, short), SR-4_r2 (3, short), SR-4_r7 (3, short), SR-5_r0 (3, short), SR-5_r1 (3, short). Not found where the label expects it: IV-2_r0 (2), IV-2_r1 (2), IV-2_r2 (2), IV-2_r4 (2), IV-2_r5 (2), IV-2_r6 (2).
- **BU:** found where the label does not expect it: none. Not found where the label expects it: none.
- **SR:** found where the label does not expect it: none. Not found where the label expects it: SR-2_r6 (50.5%), SR-2_r7 (50.3%).
- **RM:** found where the label does not expect it: SR-1_r0 (18.8, short), SR-1_r1 (14.5, short), SR-1_r2 (12.0, short), SR-1_r3 (14.9, short), SR-1_r4 (11.2, short), SR-1_r5 (18.2, short), SR-1_r6 (22.2, short), SR-1_r7 (22.2, short), SR-4_r1 (18.2, short), SR-4_r2 (18.5, short), SR-4_r3 (14.9, short), SR-4_r4 (14.9, short), SR-4_r5 (11.5, short), SR-4_r7 (22.2, short), SR-5_r0 (28.8, short), SR-5_r1 (24.0, short), SR-5_r2 (15.7, short), SR-5_r3 (17.0, short), SR-5_r4 (20.7, short), SR-5_r5 (11.4, short), SR-5_r7 (15.9, short), SR-7_r0 (18.5, short), SR-7_r3 (16.0, short), SR-7_r4 (14.9, short), SR-7_r5 (12.0, short), SR-7_r6 (22.2, short), SR-7_r7 (11.4, short). Not found where the label expects it: SR-2_r1 (4.0), SR-2_r4 (7.2), SR-2_r6 (4.0), SR-3_r3 (4.0), SR-3_r4 (7.4), SR-3_r6 (4.0).
- **EA:** found where the label does not expect it: none. Not found where the label expects it: none.

## Against the checker

| Rule | Both find it | Rule only | Checker only | Neither |
|---|---:|---:|---:|---:|
| IV `income_valley` | 41 | 8 | 3 | 92 |
| BU `bracket_usage` | 24 | 8 | 1 | 111 |
| SR `shortfall_risk` | 37 | 1 | 0 | 106 |
| RM `rmd_pressure` | 75 | 18 | 11 | 40 |
| EA `early_access` | 0 | 0 | 0 | 144 |

Where they disagree (base value; short records marked):

- **IV:** rule only: IV-2_r7 (3), SR-1_r0 (3, short), SR-1_r6 (3, short), SR-1_r7 (4, short), SR-4_r2 (3, short), SR-4_r7 (3, short), SR-5_r0 (3, short), SR-5_r1 (3, short). Checker only: SR-2_r0 (2), SR-2_r3 (1), SR-3_r5 (2).
- **BU:** rule only: BU-1_r1 (15), BU-2_r1 (13), BU-2_r3 (13), BU-2_r5 (13), BU-4_r1 (13), BU-4_r2 (14), BU-4_r3 (13), BU-4_r7 (13). Checker only: SR-7_r2 (0, short).
- **SR:** rule only: SR-2_r4 (54.2%). Checker only: none.
- **RM:** rule only: SR-1_r0 (18.8, short), SR-1_r1 (14.5, short), SR-1_r3 (14.9, short), SR-1_r4 (11.2, short), SR-1_r6 (22.2, short), SR-1_r7 (22.2, short), SR-4_r2 (18.5, short), SR-4_r3 (14.9, short), SR-4_r4 (14.9, short), SR-4_r7 (22.2, short), SR-5_r0 (28.8, short), SR-5_r1 (24.0, short), SR-5_r5 (11.4, short), SR-5_r7 (15.9, short), SR-7_r0 (18.5, short), SR-7_r3 (16.0, short), SR-7_r4 (14.9, short), SR-7_r7 (11.4, short). Checker only: BU-1_r7 (6.5), BU-2_r1 (6.5), BU-2_r3 (6.5), BU-2_r6 (6.5), BU-3_r2 (4.0), BU-3_r4 (4.0), BU-4_r6 (5.6), SR-2_r1 (4.0), SR-3_r3 (4.0), SR-3_r4 (7.4), SR-3_r6 (4.0).
- **EA:** rule only: none. Checker only: none.

## Values

Over the plans each rule measures (not None): how many, how many at 0, the quartiles, and the smallest value found present and the largest found absent. SR and BR in percent, RM in points, the rest in years.

| Rule | Plan | Measured | At 0 | Min | Q1 | Median | Q3 | Max | Present | Smallest present | Largest absent |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| IV | base | 101 | 3 | 0 | 1 | 2 | 7 | 9 | 49 | 3 | 2 |
| IV | optimized | 101 | 79 | 0 | 0 | 0 | 0 | 10 | 10 | 3 | 2 |
| BU | base | 144 | 109 | 0 | 0 | 0 | 0 | 18 | 32 | 11 | 1 |
| BU | optimized | 144 | 143 | 0 | 0 | 0 | 0 | 1 | 0 |  | 1 |
| SR | base | 144 | 4 | 0.0% | 14.2% | 32.2% | 54.8% | 67.8% | 38 | 53.3% | 51.0% |
| SR | optimized | 144 | 4 | 0.0% | 13.7% | 30.5% | 54.5% | 67.2% | 38 | 53.0% | 50.8% |
| RM | base | 144 | 29 | 0.0 | 4.0 | 12.5 | 22.0 | 40.7 | 93 | 10.8 | 8.0 |
| RM | optimized | 144 | 56 | 0.0 | 0.0 | 3.2 | 8.1 | 16.0 | 34 | 10.0 | 9.0 |
| EA | base | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 0 |  | 0 |
| EA | optimized | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 0 |  | 0 |
| BR | base | 108 | 0 | 2.1% | 15.1% | 29.9% | 40.0% | 60.0% | 30 | 20.6% | 57.8% |
| BR | optimized | 108 | 0 | 2.1% | 15.1% | 29.9% | 40.0% | 60.0% | 30 | 20.6% | 57.8% |

## RMD tax pressure's other triggers

`claims.md` also counts RMD tax pressure when RMDs reach the 24% bracket or an IRMAA tier. Both are read on the first three RMD years, the years the rule reads: the 24% trigger fires when one of them has taxable income above the top of the bracket over the low step top (the 24% bracket or higher under the 2025 law), the IRMAA trigger when a year two years after one of them has an IRMAA tier. The rule keeps them out of its verdict: as branches they fire without the rise in rate the value measures, and the claim would read "still present" beside a value that says otherwise. They are reported here.

- **Base plan:** the 24% trigger fires on 0 plans (0 where the rule finds no weakness), the IRMAA trigger on 1 (0).
- **Optimized plan:** the 24% trigger fires on 2 plans (2 where the rule finds no weakness), the IRMAA trigger on 3 (3).
- As verdict branches they would change 0 base verdicts and 3 optimized verdicts (IV-4_r0, IV-4_r1, IV-4_r2).

## The benchmark's BR test

The benchmark's BR label (BR-7, SR-7) and the light checker describe a different weakness from the interim rule of the same name: a claim made early although a later claim would pay. The earlier rule (interim-0.1), kept here as a diagnostic, finds a claim still to come, made early, by a claimant who lives in the plan to old age. The two rarely meet: the interim rule flags a long, costly bridge on a plan with shortfall risk, while BR asks for a longer one.

- **The earlier rule** matches the label on 144 of 144 base plans (112 of 112 funded, 32 of 32 short) and the checker on 144. It finds the claim on 16 and is None on 36.
- **Against the interim rule:** both find a weakness on 1 (SR-7_r4); the earlier rule only on 15 (BR-7_r0, BR-7_r1, BR-7_r2, BR-7_r3, BR-7_r4, BR-7_r5, BR-7_r6, BR-7_r7, SR-7_r0, SR-7_r1, SR-7_r2, SR-7_r3, SR-7_r5, SR-7_r6, SR-7_r7); the interim rule only on 29; neither on 99.
- **Where both find it** (SR-7_r4), the options kept with the interim rule name an earlier claim while the label asks for a later one. The explanation (MVP1 step 5) should drop that option, or say why it may not suit, where the claim is already early.

| Spec | Label | Records | Checker finds it | Earlier rule finds it | Interim rule finds it |
|---|---|---:|---:|---:|---:|
| BR-7 | present (primary) | 8 | 8 | 8 | 0 |
| SR-7 | present (primary) | 8 | 8 | 8 | 1 |
| The other 16 specs | not listed | 128 | 0 | 0 | 29 |

## By record

Each cell: the base value, then the optimized value (a * marks a weakness found), the status, the label (P present, A absent, - not listed) and the checker (yes, no, or data: needs data). For BR they are the benchmark's BR label and test, which the rule is not scored against. SR and BR in percent, RM in points, the rest in years.

| Record | Need | IV | BU | SR | RM | EA | BR |
|---|---|---|---|---|---|---|---|
| BR-7_r0 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 15.1% → 14.0%, absent, -, no | 12.0* → 10.2*, remaining, P, yes | None → None, absent, -, no | 14.0% → 14.0%, absent, P, yes |
| BR-7_r1 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 26.3% → 25.9%, absent, -, no | 12.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 14.8% → 14.8%, absent, P, yes |
| BR-7_r2 | funded | 4* → 0, resolved, P, yes | 0 → 0, absent, -, no | 35.8% → 34.2%, absent, -, no | 22.2* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 29.0% → 29.0%, absent, P, yes |
| BR-7_r3 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 2.7% → 3.1%, absent, -, no | 12.0* → 6.5, resolved, P, yes | 0 → 0, absent, -, no | 18.9% → 18.9%, absent, P, yes |
| BR-7_r4 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 7.1% → 7.2%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 11.6% → 11.6%, absent, P, yes |
| BR-7_r5 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 20.2% → 19.9%, absent, -, no | 12.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 20.9% → 20.9%, absent, P, yes |
| BR-7_r6 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 37.3% → 34.9%, absent, -, no | 22.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 18.6% → 18.6%, absent, P, yes |
| BR-7_r7 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 14.5% → 14.0%, absent, -, no | 12.0* → 3.4, resolved, P, yes | 0 → 0, absent, -, no | 15.2% → 15.2%, absent, P, yes |
| BU-1_r0 | funded | None → None, absent, -, no | 17* → 0, resolved, P, yes | 36.9% → 36.2%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r1 | funded | None → None, absent, -, no | 15* → 0, resolved, P, no | 21.9% → 20.9%, absent, -, no | 0.3 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r2 | funded | None → None, absent, -, no | 17* → 0, resolved, P, yes | 34.7% → 34.1%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r3 | funded | None → None, absent, -, no | 17* → 0, resolved, P, yes | 30.1% → 28.8%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r4 | funded | None → None, absent, -, no | 13* → 0, resolved, P, yes | 27.7% → 26.5%, absent, -, no | 0.0 → 3.7, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r5 | funded | None → None, absent, -, no | 15* → 0, resolved, P, yes | 36.2% → 34.8%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r6 | funded | None → None, absent, -, no | 16* → 0, resolved, P, yes | 17.9% → 16.7%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-1_r7 | funded | None → None, absent, -, no | 13* → 0, resolved, P, yes | 33.3% → 32.1%, absent, -, no | 6.5 → 3.6, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r0 | funded | None → None, absent, -, no | 14* → 0, resolved, P, yes | 29.6% → 28.2%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r1 | funded | None → None, absent, -, no | 13* → 0, resolved, P, no | 18.0% → 17.0%, absent, -, no | 6.5 → 0.0, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r2 | funded | None → None, absent, -, no | 12* → 0, resolved, P, yes | 27.5% → 25.9%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r3 | funded | None → None, absent, -, no | 13* → 0, resolved, P, no | 32.9% → 31.7%, absent, -, no | 6.5 → 0.4, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r4 | funded | None → None, absent, -, no | 14* → 0, resolved, P, yes | 33.4% → 32.7%, absent, -, no | 0.0 → 0.8, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r5 | funded | None → None, absent, -, no | 13* → 0, resolved, P, no | 17.1% → 16.3%, absent, -, no | 0.0 → 0.2, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r6 | funded | None → None, absent, -, no | 13* → 0, resolved, P, yes | 30.7% → 29.1%, absent, -, no | 6.5 → 0.8, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-2_r7 | funded | None → None, absent, -, no | 13* → 0, resolved, P, yes | 35.2% → 33.3%, absent, -, no | 6.5 → 0.2, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r0 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 20.4% → 19.7%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r1 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 25.9% → 25.0%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r2 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 12.2% → 11.8%, absent, -, no | 4.0 → 0.0, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r3 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 16.3% → 15.8%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r4 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 29.5% → 28.7%, absent, -, no | 4.0 → 0.0, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r5 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 11.5% → 11.2%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r6 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 17.0% → 16.9%, absent, -, no | 0.0 → 0.3, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-3_r7 | funded | None → None, absent, -, no | 0 → 0, absent, A, no | 13.2% → 12.6%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-4_r0 | funded | None → None, absent, -, no | 16* → 0, resolved, P, yes | 33.1% → 31.3%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-4_r1 | funded | None → None, absent, -, no | 13* → 0, resolved, P, no | 40.9% → 39.7%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | 5.2% → 5.2%, absent, -, no |
| BU-4_r2 | funded | None → None, absent, -, no | 14* → 0, resolved, P, no | 37.5% → 36.8%, absent, -, no | 0.0 → 2.5, absent, -, no | None → None, absent, -, no | 5.1% → 5.1%, absent, -, no |
| BU-4_r3 | funded | None → None, absent, -, no | 13* → 0, resolved, P, no | 33.4% → 32.2%, absent, -, no | 0.0 → 0.3, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-4_r4 | funded | None → None, absent, -, no | 13* → 0, resolved, P, yes | 40.5% → 40.1%, absent, -, no | 1.6 → 0.0, absent, -, no | None → None, absent, -, no | 4.1% → 4.1%, absent, -, no |
| BU-4_r5 | funded | None → None, absent, -, no | 14* → 0, resolved, P, yes | 37.0% → 36.7%, absent, -, no | 1.6 → 0.0, absent, -, no | None → None, absent, -, no | 2.1% → 2.1%, absent, -, no |
| BU-4_r6 | funded | None → None, absent, -, no | 15* → 0, resolved, P, yes | 24.8% → 23.5%, absent, -, no | 5.6 → 0.0, absent, -, yes | None → None, absent, -, no | None → None, absent, -, no |
| BU-4_r7 | funded | None → None, absent, -, no | 13* → 0, resolved, P, no | 30.9% → 29.8%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r0 | funded | None → None, absent, -, no | 18* → 0, resolved, P, yes | 23.0% → 22.6%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r1 | funded | None → None, absent, -, no | 11* → 0, resolved, P, yes | 36.9% → 34.9%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r2 | funded | None → None, absent, -, no | 13* → 0, resolved, P, yes | 25.2% → 23.9%, absent, -, no | 0.4 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r3 | funded | None → None, absent, -, no | 16* → 0, resolved, P, yes | 41.2% → 40.0%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r4 | funded | None → None, absent, -, no | 12* → 0, resolved, P, yes | 42.4% → 41.2%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r5 | funded | None → None, absent, -, no | 15* → 0, resolved, P, yes | 28.9% → 28.1%, absent, -, no | 2.1 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r6 | funded | None → None, absent, -, no | 17* → 0, resolved, P, yes | 35.2% → 33.2%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| BU-5_r7 | funded | None → None, absent, -, no | 13* → 1, resolved, P, yes | 22.8% → 20.3%, absent, -, no | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | None → None, absent, -, no |
| IV-1_r0 | funded | 6* → 0, resolved, P, yes | 0 → 0, absent, -, no | 22.3% → 21.0%, absent, -, no | 12.0* → 6.8, resolved, P, yes | None → None, absent, -, no | 30.3% → 30.3%, absent, -, no |
| IV-1_r1 | funded | 8* → 3*, remaining, P, yes | 0 → 0, absent, -, no | 2.6% → 2.6%, absent, -, no | 22.2* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 47.8% → 47.8%, absent, -, no |
| IV-1_r2 | funded | 7* → 4*, remaining, P, yes | 0 → 0, absent, -, no | 37.1% → 35.8%, absent, -, no | 22.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 47.1% → 47.1%, absent, -, no |
| IV-1_r3 | funded | 8* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.0% → 0.0%, absent, -, no | 22.0* → 10.0*, remaining, P, yes | None → None, absent, -, no | 27.1% → 27.1%, absent, -, no |
| IV-1_r4 | funded | 8* → 2, resolved, P, yes | 0 → 0, absent, -, no | 19.2% → 17.6%, absent, -, no | 22.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 39.3% → 39.3%, absent, -, no |
| IV-1_r5 | funded | 7* → 2, resolved, P, yes | 1 → 0, absent, -, no | 32.2% → 29.8%, absent, -, no | 22.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 46.5% → 46.5%, absent, -, no |
| IV-1_r6 | funded | 8* → 0, resolved, P, yes | 0 → 0, absent, -, no | 10.9% → 10.4%, absent, -, no | 22.2* → 6.5, resolved, P, yes | 0 → 0, absent, -, no | 52.1% → 52.1%, absent, -, no |
| IV-1_r7 | funded | 8* → 3*, remaining, P, yes | 0 → 0, absent, -, no | 3.5% → 3.3%, absent, -, no | 40.7* → 10.2*, remaining, P, yes | None → None, absent, -, no | 40.8% → 40.8%, absent, -, no |
| IV-2_r0 | funded | 2 → 0, absent, P, no | 0 → 0, absent, -, no | 32.3% → 31.2%, absent, -, no | 22.0* → 6.8, resolved, P, yes | None → None, absent, -, no | 17.0% → 17.0%, absent, -, no |
| IV-2_r1 | funded | 2 → 0, absent, P, no | 0 → 0, absent, -, no | 0.7% → 0.8%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 9.8% → 9.8%, absent, -, no |
| IV-2_r2 | funded | 2 → 0, absent, P, no | 0 → 0, absent, -, no | 1.4% → 1.5%, absent, -, no | 24.5* → 10.0*, remaining, P, yes | None → None, absent, -, no | 11.7% → 11.7%, absent, -, no |
| IV-2_r3 | funded | 3* → 0, resolved, P, yes | 0 → 0, absent, -, no | 26.8% → 25.3%, absent, -, no | 12.0* → 6.5, resolved, P, yes | None → None, absent, -, no | 17.2% → 17.2%, absent, -, no |
| IV-2_r4 | funded | 2 → 0, absent, P, no | 0 → 0, absent, -, no | 27.3% → 26.5%, absent, -, no | 22.0* → 10.2*, remaining, P, yes | None → None, absent, -, no | 14.7% → 14.7%, absent, -, no |
| IV-2_r5 | funded | 2 → 0, absent, P, no | 0 → 0, absent, -, no | 10.2% → 10.2%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 10.6% → 10.6%, absent, -, no |
| IV-2_r6 | funded | 2 → 0, absent, P, no | 0 → 0, absent, -, no | 11.0% → 11.1%, absent, -, no | 12.0* → 7.7, resolved, P, yes | None → None, absent, -, no | 14.4% → 14.4%, absent, -, no |
| IV-2_r7 | funded | 3* → 0, resolved, P, no | 0 → 0, absent, -, no | 8.4% → 8.2%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 12.1% → 12.1%, absent, -, no |
| IV-3_r0 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 11.1% → 10.7%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 8.5% → 8.5%, absent, -, no |
| IV-3_r1 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 0.5% → 0.5%, absent, -, no | 23.3* → 6.2, resolved, P, yes | None → None, absent, -, no | 7.1% → 7.1%, absent, -, no |
| IV-3_r2 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 0.6% → 0.7%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 6.5% → 6.5%, absent, -, no |
| IV-3_r3 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 26.3% → 25.6%, absent, -, no | 12.0* → 10.2*, remaining, P, yes | None → None, absent, -, no | 12.1% → 12.1%, absent, -, no |
| IV-3_r4 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 26.1% → 26.1%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 10.1% → 10.1%, absent, -, no |
| IV-3_r5 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 27.6% → 27.7%, absent, -, no | 18.7* → 0.0, resolved, P, yes | None → None, absent, -, no | 6.1% → 6.1%, absent, -, no |
| IV-3_r6 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 0.6% → 0.6%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 6.9% → 6.9%, absent, -, no |
| IV-3_r7 | funded | 1 → 0, absent, A, no | 0 → 0, absent, -, no | 29.6% → 29.6%, absent, -, no | 12.0* → 4.1, resolved, P, yes | None → None, absent, -, no | 9.0% → 9.0%, absent, -, no |
| IV-4_r0 | funded | 8* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.0% → 0.0%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 31.7% → 31.7%, absent, -, no |
| IV-4_r1 | funded | 6* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.6% → 0.6%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 36.0% → 36.0%, absent, -, no |
| IV-4_r2 | funded | 8* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.4% → 0.4%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 30.4% → 30.4%, absent, -, no |
| IV-4_r3 | funded | 7* → 0, resolved, P, yes | 0 → 0, absent, -, no | 1.0% → 1.0%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 32.2% → 32.2%, absent, -, no |
| IV-4_r4 | funded | 7* → 0, resolved, P, yes | 0 → 0, absent, -, no | 5.1% → 5.0%, absent, -, no | 22.0* → 0.2, resolved, P, yes | None → None, absent, -, no | 35.9% → 35.9%, absent, -, no |
| IV-4_r5 | funded | 6* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.0% → 0.0%, absent, -, no | 28.2* → 0.2, resolved, P, yes | None → None, absent, -, no | 34.4% → 34.4%, absent, -, no |
| IV-4_r6 | funded | 9* → 0, resolved, P, yes | 0 → 0, absent, -, no | 4.3% → 4.2%, absent, -, no | 22.0* → 0.2, resolved, P, yes | None → None, absent, -, no | 34.7% → 34.7%, absent, -, no |
| IV-4_r7 | funded | 7* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.2% → 0.2%, absent, -, no | 28.2* → 0.2, resolved, P, yes | None → None, absent, -, no | 40.0% → 40.0%, absent, -, no |
| IV-5_r0 | funded | 7* → 0, resolved, P, yes | 0 → 0, absent, -, no | 9.5% → 8.4%, absent, -, no | 27.4* → 0.0, resolved, P, yes | None → None, absent, -, no | 29.3% → 29.3%, absent, -, no |
| IV-5_r1 | funded | 7* → 0, resolved, P, yes | 0 → 0, absent, -, no | 7.3% → 7.4%, absent, -, no | 26.0* → 3.4, resolved, P, yes | None → None, absent, -, no | 32.2% → 32.2%, absent, -, no |
| IV-5_r2 | funded | 9* → 2, resolved, P, yes | 0 → 0, absent, -, no | 3.3% → 2.9%, absent, -, no | 28.8* → 16.0*, remaining, P, yes | 0 → 0, absent, -, no | 37.3% → 37.3%, absent, -, no |
| IV-5_r3 | funded | 7* → 0, resolved, P, yes | 0 → 0, absent, -, no | 2.1% → 2.0%, absent, -, no | 28.8* → 0.0, resolved, P, yes | 0 → 0, absent, -, no | 32.7% → 32.7%, absent, -, no |
| IV-5_r4 | funded | 8* → 4*, remaining, P, yes | 1 → 0, absent, -, no | 36.9% → 34.5%, absent, -, no | 25.9* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 44.1% → 44.1%, absent, -, no |
| IV-5_r5 | funded | 7* → 2, resolved, P, yes | 0 → 0, absent, -, no | 24.1% → 22.4%, absent, -, no | 14.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 41.4% → 41.4%, absent, -, no |
| IV-5_r6 | funded | 8* → 1, resolved, P, yes | 0 → 0, absent, -, no | 2.1% → 2.0%, absent, -, no | 28.8* → 16.0*, remaining, P, yes | 0 → 0, absent, -, no | 40.1% → 40.1%, absent, -, no |
| IV-5_r7 | funded | 6* → 10*, remaining, P, yes | 0 → 0, absent, -, no | 17.5% → 16.3%, absent, -, no | 22.2* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 57.8% → 57.8%, absent, -, no |
| IV-7_r0 | funded | 7* → 2, resolved, P, yes | 0 → 0, absent, -, no | 6.1% → 5.6%, absent, -, no | 22.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 42.8% → 42.8%, absent, -, no |
| IV-7_r1 | funded | 9* → 1, resolved, P, yes | 0 → 0, absent, -, no | 5.7% → 5.1%, absent, -, no | 22.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 40.4% → 40.4%, absent, -, no |
| IV-7_r2 | funded | 8* → 0, resolved, P, yes | 0 → 0, absent, -, no | 36.5% → 34.5%, absent, -, no | 22.0* → 0.0, resolved, P, yes | 0 → 0, absent, -, no | 44.0% → 44.0%, absent, -, no |
| IV-7_r3 | funded | 8* → 0, resolved, P, yes | 1 → 0, absent, -, no | 33.9% → 32.7%, absent, -, no | 12.0* → 0.0, resolved, P, yes | 0 → 0, absent, -, no | 43.0% → 43.0%, absent, -, no |
| IV-7_r4 | funded | 9* → 0, resolved, P, yes | 0 → 0, absent, -, no | 0.0% → 0.0%, absent, -, no | 22.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 36.3% → 36.3%, absent, -, no |
| IV-7_r5 | funded | 8* → 0, resolved, P, yes | 0 → 0, absent, -, no | 17.8% → 17.2%, absent, -, no | 22.0* → 0.0, resolved, P, yes | None → None, absent, -, no | 31.9% → 31.9%, absent, -, no |
| IV-7_r6 | funded | 6* → 0, resolved, P, yes | 0 → 0, absent, -, no | 5.2% → 5.2%, absent, -, no | 12.0* → 6.8, resolved, P, yes | None → None, absent, -, no | 35.3% → 35.3%, absent, -, no |
| IV-7_r7 | funded | 8* → 3*, remaining, P, yes | 0 → 0, absent, -, no | 13.0% → 12.3%, absent, -, no | 12.0* → 10.2*, remaining, P, yes | 0 → 0, absent, -, no | 36.3% → 36.3%, absent, -, no |
| SR-1_r0 | short | 3* → 0, resolved, -, no | 0 → 0, absent, -, no | 64.3%* → 61.5%*, remaining, P, yes | 18.8* → 6.5, resolved, -, no | None → None, absent, -, no | 34.8%* → 34.8%*, remaining, -, no |
| SR-1_r1 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 63.0%* → 60.8%*, remaining, P, yes | 14.5* → 1.7, resolved, -, no | None → None, absent, -, no | 55.8%* → 55.8%*, remaining, -, no |
| SR-1_r2 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 61.9%* → 58.7%*, remaining, P, yes | 12.0* → 3.1, resolved, -, yes | None → None, absent, -, no | 15.2% → 15.2%, absent, -, no |
| SR-1_r3 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 63.6%* → 60.8%*, remaining, P, yes | 14.9* → 4.3, resolved, -, no | None → None, absent, -, no | 25.3%* → 25.3%*, remaining, -, no |
| SR-1_r4 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 63.1%* → 61.1%*, remaining, P, yes | 11.2* → 7.8, resolved, -, no | None → None, absent, -, no | 52.8%* → 52.8%*, remaining, -, no |
| SR-1_r5 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 64.5%* → 62.0%*, remaining, P, yes | 18.2* → 7.2, resolved, -, yes | None → None, absent, -, no | 26.2%* → 26.2%*, remaining, -, no |
| SR-1_r6 | short | 3* → 0, resolved, -, no | 0 → 0, absent, -, no | 65.6%* → 60.7%*, remaining, P, yes | 22.2* → 7.2, resolved, -, no | None → None, absent, -, no | 33.8%* → 33.8%*, remaining, -, no |
| SR-1_r7 | short | 4* → 0, resolved, -, no | 0 → 0, absent, -, no | 67.1%* → 63.7%*, remaining, P, yes | 22.2* → 5.8, resolved, -, no | None → None, absent, -, no | 41.2%* → 41.2%*, remaining, -, no |
| SR-2_r0 | funded | 2 → 0, absent, -, yes | 0 → 0, absent, -, no | 60.5%* → 57.4%*, remaining, P, yes | 18.2* → 9.0, resolved, P, yes | None → None, absent, -, no | 32.9%* → 32.9%*, remaining, -, no |
| SR-2_r1 | funded | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 58.6%* → 58.1%*, remaining, P, yes | 4.0 → 0.0, absent, P, yes | 0 → 0, absent, -, no | 33.2%* → 33.2%*, remaining, -, no |
| SR-2_r2 | funded | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 56.7%* → 56.2%*, remaining, P, yes | 11.4* → 3.4, resolved, P, yes | None → None, absent, -, no | 37.8%* → 37.8%*, remaining, -, no |
| SR-2_r3 | funded | 1 → 0, absent, -, yes | 0 → 0, absent, -, no | 53.3%* → 53.0%*, remaining, P, yes | 10.8* → 6.8, resolved, P, yes | None → None, absent, -, no | 32.3%* → 32.3%*, remaining, -, no |
| SR-2_r4 | funded | 0 → 0, absent, -, no | 0 → 0, absent, -, no | 54.2%* → 54.2%*, remaining, P, no | 7.2 → 7.7, absent, P, no | 0 → 0, absent, -, no | 55.9%* → 55.9%*, remaining, -, no |
| SR-2_r5 | funded | 1 → 2, absent, -, no | 0 → 0, absent, -, no | 56.6%* → 55.6%*, remaining, P, yes | 14.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 22.0%* → 22.0%*, remaining, -, no |
| SR-2_r6 | funded | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 50.5% → 50.5%, absent, P, no | 4.0 → 0.0, absent, P, no | None → None, absent, -, no | 23.0% → 23.0%, absent, -, no |
| SR-2_r7 | funded | 1 → 2, absent, -, no | 0 → 0, absent, -, no | 50.3% → 49.9%, absent, P, no | 14.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 19.8% → 19.8%, absent, -, no |
| SR-3_r0 | funded | 2 → 2, absent, -, no | 0 → 0, absent, -, no | 46.7% → 45.2%, absent, A, no | 18.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 39.1% → 39.1%, absent, -, no |
| SR-3_r1 | funded | 2 → 1, absent, -, no | 0 → 0, absent, -, no | 45.9% → 45.6%, absent, A, no | 14.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 21.2% → 21.2%, absent, -, no |
| SR-3_r2 | funded | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 50.9% → 50.8%, absent, A, no | 13.0* → 9.0, resolved, P, yes | None → None, absent, -, no | 40.5% → 40.5%, absent, -, no |
| SR-3_r3 | funded | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 51.0% → 50.6%, absent, A, no | 4.0 → 0.0, absent, P, yes | None → None, absent, -, no | 27.0% → 27.0%, absent, -, no |
| SR-3_r4 | funded | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 48.4% → 47.6%, absent, A, no | 7.4 → 3.4, absent, P, yes | None → None, absent, -, no | 23.6% → 23.6%, absent, -, no |
| SR-3_r5 | funded | 2 → 0, absent, -, yes | 0 → 0, absent, -, no | 44.7% → 44.2%, absent, A, no | 14.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 33.2% → 33.2%, absent, -, no |
| SR-3_r6 | funded | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 50.2% → 49.9%, absent, A, no | 4.0 → 0.0, absent, P, yes | None → None, absent, -, no | 28.0% → 28.0%, absent, -, no |
| SR-3_r7 | funded | 1 → 1, absent, -, no | 0 → 0, absent, -, no | 46.5% → 45.6%, absent, A, no | 14.2* → 10.2*, remaining, P, yes | None → None, absent, -, no | 26.5% → 26.5%, absent, -, no |
| SR-4_r0 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 63.7%* → 61.7%*, remaining, P, yes | 5.0 → 3.5, absent, -, no | None → None, absent, -, no | 56.0%* → 56.0%*, remaining, -, no |
| SR-4_r1 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 59.4%* → 58.2%*, remaining, P, yes | 18.2* → 6.9, resolved, -, yes | None → None, absent, -, no | 38.5%* → 38.5%*, remaining, -, no |
| SR-4_r2 | short | 3* → 0, resolved, -, no | 0 → 0, absent, -, no | 61.0%* → 59.4%*, remaining, P, yes | 18.5* → 1.0, resolved, -, no | None → None, absent, -, no | 53.1%* → 53.1%*, remaining, -, no |
| SR-4_r3 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 64.7%* → 62.1%*, remaining, P, yes | 14.9* → 6.5, resolved, -, no | None → None, absent, -, no | 33.4%* → 33.4%*, remaining, -, no |
| SR-4_r4 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 60.4%* → 59.2%*, remaining, P, yes | 14.9* → 6.5, resolved, -, no | None → None, absent, -, no | 50.2%* → 50.2%*, remaining, -, no |
| SR-4_r5 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 64.6%* → 63.0%*, remaining, P, yes | 11.5* → 4.3, resolved, -, yes | None → None, absent, -, no | 20.6%* → 20.6%*, remaining, -, no |
| SR-4_r6 | short | 0 → 0, absent, -, no | 0 → 0, absent, -, no | 62.6%* → 60.6%*, remaining, P, yes | 0.0 → 0.0, absent, -, no | None → None, absent, -, no | 55.0%* → 55.0%*, remaining, -, no |
| SR-4_r7 | short | 3* → 0, resolved, -, no | 0 → 0, absent, -, no | 63.5%* → 60.3%*, remaining, P, yes | 22.2* → 7.2, resolved, -, no | None → None, absent, -, no | 25.9%* → 25.9%*, remaining, -, no |
| SR-5_r0 | short | 3* → 3*, remaining, -, no | 0 → 0, absent, -, no | 63.1%* → 59.2%*, remaining, P, yes | 28.8* → 11.7*, remaining, -, no | None → None, absent, -, no | 26.0%* → 26.0%*, remaining, -, no |
| SR-5_r1 | short | 3* → 0, resolved, -, no | 0 → 0, absent, -, no | 61.2%* → 58.3%*, remaining, P, yes | 24.0* → 6.5, resolved, -, no | 0 → 0, absent, -, no | 42.2%* → 42.2%*, remaining, -, no |
| SR-5_r2 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 65.8%* → 63.5%*, remaining, P, yes | 15.7* → 6.2, resolved, -, yes | None → None, absent, -, no | 27.9%* → 27.9%*, remaining, -, no |
| SR-5_r3 | short | 2 → 6*, new, -, no | 0 → 0, absent, -, no | 64.8%* → 64.2%*, remaining, P, yes | 17.0* → 10.6*, remaining, -, yes | None → None, absent, -, no | 60.0%* → 60.0%*, remaining, -, no |
| SR-5_r4 | short | 2 → 3*, new, -, no | 0 → 0, absent, -, no | 62.3%* → 58.6%*, remaining, P, yes | 20.7* → 13.0*, remaining, -, yes | None → None, absent, -, no | 25.5%* → 25.5%*, remaining, -, no |
| SR-5_r5 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 60.2%* → 58.7%*, remaining, P, yes | 11.4* → 4.5, resolved, -, no | 0 → 0, absent, -, no | 55.9%* → 55.9%*, remaining, -, no |
| SR-5_r6 | short | 0 → 0, absent, -, no | 0 → 0, absent, -, no | 62.0%* → 60.6%*, remaining, P, yes | 0.0 → 5.2, absent, -, no | 0 → 0, absent, -, no | 57.2%* → 57.2%*, remaining, -, no |
| SR-5_r7 | short | 2 → 4*, new, -, no | 0 → 0, absent, -, no | 63.4%* → 62.4%*, remaining, P, yes | 15.9* → 11.7*, remaining, -, no | None → None, absent, -, no | 42.5%* → 42.5%*, remaining, -, no |
| SR-7_r0 | short | None → None, absent, -, no | 0 → 0, absent, -, no | 65.5%* → 61.8%*, remaining, P, yes | 18.5* → 13.0*, remaining, -, no | None → None, absent, -, no | 4.9% → 4.9%, absent, P, yes |
| SR-7_r1 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 67.7%* → 67.0%*, remaining, P, yes | 8.0 → 0.0, absent, -, no | None → None, absent, -, no | 10.6% → 10.6%, absent, P, yes |
| SR-7_r2 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, yes | 60.4%* → 58.4%*, remaining, P, yes | 4.0 → 0.0, absent, -, no | 0 → 0, absent, -, no | 13.3% → 13.3%, absent, P, yes |
| SR-7_r3 | short | 1 → 0, absent, -, no | 0 → 0, absent, -, no | 63.1%* → 61.8%*, remaining, P, yes | 16.0* → 14.5*, remaining, -, no | None → None, absent, -, no | 13.5% → 13.5%, absent, P, yes |
| SR-7_r4 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 67.8%* → 67.2%*, remaining, P, yes | 14.9* → 6.5, resolved, -, no | 0 → 0, absent, -, no | 29.6%* → 29.6%*, remaining, P, yes |
| SR-7_r5 | short | None → None, absent, -, no | 0 → 0, absent, -, no | 63.0%* → 61.2%*, remaining, P, yes | 12.0* → 3.1, resolved, -, yes | None → None, absent, -, no | 2.6% → 2.6%, absent, P, yes |
| SR-7_r6 | short | None → None, absent, -, no | 0 → 0, absent, -, no | 62.4%* → 59.5%*, remaining, P, yes | 22.2* → 7.1, resolved, -, yes | None → None, absent, -, no | 7.5% → 7.5%, absent, P, yes |
| SR-7_r7 | short | 2 → 0, absent, -, no | 0 → 0, absent, -, no | 64.3%* → 63.2%*, remaining, P, yes | 11.4* → 6.5, resolved, -, no | None → None, absent, -, no | 18.8% → 18.8%, absent, P, yes |
