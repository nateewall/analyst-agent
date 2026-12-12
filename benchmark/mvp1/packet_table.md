# The explanation packet and the output guard on each MVP1 record

Owl plans pinned to 2026-12-06; market set `loop-v0`; the interim weakness library; the scripted policy, so no model was called; written by `benchmark/mvp1/packet_table.py`. Optimizer `owl-2026.11.19+adapter7` and simulator `owl-2026.11.19+adapter7+replay4-v0hb0hr20261210` (the manifest joins the two as its engine), scenario library `owl-placeholder-1`, weakness library `interim-0.3` (contract 0.3.0), prompts 0.3.1, guard policy `placeholder-2`, packet version 1.

How to read it:

- **Need**: short when the plan cannot fund its stated need and both plans are judged at the most it can fund, funded when both are judged at the stated need. The packet says which, in a must-say claim after the headline.
- **Solved for**: what the optimizer solved for, as the recommendation says it: the largest estate after tax (`maxBequest`) or the most the plan can spend (`maxSpending`).
- **Claims**: all claims in the packet, then the must-say ones.
- **Weaknesses**: each weakness found on either plan, by its status (resolved, still present, new) and the direction its two figures show (better, worse, the same). A mirrored weakness's figures are one minus the headline's, so only its label is required.
- **Options**: what an advisor may explore beside a weakness still present or new, as one may-say claim; none of it is modeled.
- **Worse**: the metrics whose two figures show them worse, each a must-say claim. A stress metric's change is also given in paths of the 250 its figures are judged on.
- **Sizes**: characters of the claims payload the model would be sent, and of the code-written reply.
- **Guard**: the strict and the lenient decision on the scripted text (the plain render) and on the code-written reply. The strict decision is enforced.
- **Canaries**: every sayable claim as a Markdown list must pass; the plain render with the first weakness's status word flipped must be blocked; where a weakness is new under the optimized plan, the plain render with it on the list of those still present must be blocked.

## Totals

| | |
|---|---|
| Records | 144: 144 answered, 0 handed off |
| Need | 32 short, 112 funded, 0 with none reported |
| Solved for | `maxBequest` 112, `maxSpending` 32 |
| Claims | 1,493; per packet 7 / 10.0 / 16 (min / median / max) |
| Must-say claims | 1,176; per packet 5 / 8.0 / 14 |
| Claims by kind | disclosure 144, headline 144, metric_better 143, metric_worse 211, need 144, options 30, protected 144, recommendation 144, remaining_weaknesses 144, weakness 245 |
| Weaknesses by status | absent 423, new 3, remaining 109, resolved 133 |
| Weaknesses said, by shown direction | better 209, same 32, worse 4; 38 mirrored; 245 say what they measure |
| Options claims | 30: annuity 30, earlier_claim 29, more_work 30; left out: SR-7_r4, earlier_claim: every claim still to come is already before full retirement age |
| Worse metrics | 211 in 107 packets: early_retirement_risk 44, healthcare_risk 48, inflation_risk 59, shortfall_severity 37, sustainable_spending 23 |
| Stress worsenings by paths | 1: 68, 2: 31, 3: 23, 4: 11, 5: 9, 7: 1, 8: 2, 9: 4, 10: 1, 11: 1 |
| Payload characters | 1,418 / 2,476.5 / 4,950; 387,323 in all |
| System prompt characters | 2,596 |
| Code-written reply characters | 484 / 1,239.0 / 2,954 |
| Plain render characters | 723 / 1,480.0 / 3,422 |
| Guard, strict / lenient passes | scripted 144 / 144 of 144; reply 144 / 144 of 144 |
| Code-written reply sent | 0 |
| Canaries | Markdown list passes 144 of 144; flipped status blocked 132 of 132; new weakness listed as still present blocked 3 of 3 |

## Records

| Record | Need | Solved for | Claims (must-say) | Weaknesses | Options | Worse | Payload | Reply | Guard: scripted, reply | Canaries |
|---|---|---|---:|---|---|---|---:|---:|---|---|
| BR-7_r0 | funded | `maxBequest` | 11 (9) | income_valley resolved (better), rmd_pressure remaining (better) | none | shortfall_severity, early_retirement_risk (2) | 2,724 | 1,514 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r1 | funded | `maxBequest` | 12 (10) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, healthcare_risk (2), inflation_risk (1) | 3,085 | 1,694 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r2 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | inflation_risk (1) | 2,443 | 1,320 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r3 | funded | `maxBequest` | 13 (11) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, sustainable_spending, early_retirement_risk (1), inflation_risk (4) | 3,255 | 1,918 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r4 | funded | `maxBequest` | 12 (10) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, sustainable_spending, healthcare_risk (1) | 2,922 | 1,692 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r5 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | shortfall_severity | 2,674 | 1,332 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r6 | funded | `maxBequest` | 12 (10) | income_valley resolved (better), rmd_pressure remaining (better) | none | healthcare_risk (2), early_retirement_risk (1), inflation_risk (4) | 3,134 | 1,750 | pass/pass, pass/pass | md pass, flipped blocked |
| BR-7_r7 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity | 2,574 | 1,316 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r0 | funded | `maxBequest` | 9 (7) | bracket_usage resolved (better) | none | inflation_risk (1) | 2,245 | 1,023 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r1 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,932 | 826 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r2 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 2,035 | 844 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r3 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | healthcare_risk (2), early_retirement_risk (2) | 2,486 | 1,243 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r4 | funded | `maxBequest` | 9 (7) | bracket_usage resolved (better) | none | early_retirement_risk (1) | 2,272 | 1,057 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r5 | funded | `maxBequest` | 9 (7) | bracket_usage resolved (better) | none | early_retirement_risk (4) | 2,187 | 1,045 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r6 | funded | `maxBequest` | 9 (7) | bracket_usage resolved (better) | none | healthcare_risk (2) | 2,257 | 1,030 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-1_r7 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,936 | 826 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r0 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 2,039 | 844 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r1 | funded | `maxBequest` | 9 (7) | bracket_usage resolved (better) | none | inflation_risk (1) | 2,237 | 1,019 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r2 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,989 | 844 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r3 | funded | `maxBequest` | 9 (7) | bracket_usage resolved (better) | none | healthcare_risk (1) | 2,158 | 1,012 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r4 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 2,035 | 844 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r5 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 2,035 | 844 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r6 | funded | `maxBequest` | 11 (9) | bracket_usage resolved (better) | none | healthcare_risk (3), early_retirement_risk (2), inflation_risk (1) | 2,631 | 1,416 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-2_r7 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | healthcare_risk (4), inflation_risk (1) | 2,401 | 1,205 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-3_r0 | funded | `maxBequest` | 10 (8) | none | none | healthcare_risk (1), early_retirement_risk (1), inflation_risk (3) | 2,265 | 1,094 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r1 | funded | `maxBequest` | 9 (7) | none | none | healthcare_risk (2), inflation_risk (3) | 1,921 | 859 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r2 | funded | `maxBequest` | 7 (5) | none | none | none | 1,598 | 518 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r3 | funded | `maxBequest` | 8 (6) | none | none | inflation_risk (2) | 1,727 | 683 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r4 | funded | `maxBequest` | 8 (6) | none | none | early_retirement_risk (2) | 1,665 | 702 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r5 | funded | `maxBequest` | 7 (5) | none | none | none | 1,418 | 484 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r6 | funded | `maxBequest` | 9 (7) | none | none | early_retirement_risk (1), inflation_risk (1) | 2,051 | 908 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-3_r7 | funded | `maxBequest` | 8 (6) | none | none | healthcare_risk (2) | 1,822 | 704 | pass/pass, pass/pass | md pass, flipped n/a |
| BU-4_r0 | funded | `maxBequest` | 11 (9) | bracket_usage resolved (better) | none | shortfall_severity, healthcare_risk (3), inflation_risk (3) | 2,562 | 1,350 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r1 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | healthcare_risk (4), inflation_risk (2) | 2,415 | 1,210 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r2 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | healthcare_risk (1), inflation_risk (1) | 2,461 | 1,206 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r3 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | early_retirement_risk (1), inflation_risk (1) | 2,482 | 1,235 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r4 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,958 | 833 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r5 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,853 | 810 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r6 | funded | `maxBequest` | 11 (9) | bracket_usage resolved (better) | none | shortfall_severity, healthcare_risk (1), inflation_risk (1) | 2,558 | 1,348 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-4_r7 | funded | `maxBequest` | 12 (10) | bracket_usage resolved (better) | none | shortfall_severity, healthcare_risk (1), early_retirement_risk (1), inflation_risk (2) | 2,895 | 1,579 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r0 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,954 | 831 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r1 | funded | `maxBequest` | 11 (9) | bracket_usage resolved (better) | none | healthcare_risk (1), early_retirement_risk (3), inflation_risk (2) | 2,693 | 1,418 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r2 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,847 | 810 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r3 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 2,027 | 842 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r4 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | healthcare_risk (2), inflation_risk (2) | 2,467 | 1,209 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r5 | funded | `maxBequest` | 8 (6) | bracket_usage resolved (better) | none | none | 1,851 | 811 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r6 | funded | `maxBequest` | 10 (8) | bracket_usage resolved (better) | none | healthcare_risk (3), inflation_risk (5) | 2,451 | 1,207 | pass/pass, pass/pass | md pass, flipped blocked |
| BU-5_r7 | funded | `maxBequest` | 12 (10) | bracket_usage resolved (better) | none | shortfall_severity, healthcare_risk (3), early_retirement_risk (5), inflation_risk (2) | 2,879 | 1,573 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r0 | funded | `maxBequest` | 11 (9) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, inflation_risk (2) | 2,781 | 1,495 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r1 | funded | `maxBequest` | 9 (7) | income_valley remaining (better), rmd_pressure remaining (better) | none | none | 2,136 | 1,116 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r2 | funded | `maxBequest` | 9 (7) | income_valley remaining (better), rmd_pressure remaining (better) | none | none | 2,505 | 1,195 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r3 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure remaining (better) | none | none | 2,108 | 1,090 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r4 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | healthcare_risk (1) | 2,612 | 1,349 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r5 | funded | `maxBequest` | 12 (10) | income_valley resolved (better), rmd_pressure remaining (better) | none | shortfall_severity, healthcare_risk (1), early_retirement_risk (5) | 3,131 | 1,733 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r6 | funded | `maxBequest` | 11 (9) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, healthcare_risk (1) | 2,898 | 1,525 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-1_r7 | funded | `maxBequest` | 10 (8) | income_valley remaining (better), rmd_pressure remaining (better) | none | shortfall_severity | 2,623 | 1,344 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r0 | funded | `maxBequest` | 11 (9) | rmd_pressure resolved (better) | none | healthcare_risk (3), early_retirement_risk (2), inflation_risk (3) | 2,669 | 1,386 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r1 | funded | `maxBequest` | 8 (6) | rmd_pressure resolved (better) | none | none | 2,009 | 807 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r2 | funded | `maxBequest` | 9 (7) | rmd_pressure remaining (better) | none | shortfall_severity | 2,112 | 948 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r3 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,391 | 1,168 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r4 | funded | `maxBequest` | 8 (6) | rmd_pressure remaining (better) | none | none | 1,927 | 797 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r5 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | shortfall_severity | 2,111 | 948 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r6 | funded | `maxBequest` | 10 (8) | rmd_pressure resolved (better) | none | shortfall_severity, early_retirement_risk (1) | 2,356 | 1,167 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-2_r7 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,391 | 1,158 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r0 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | healthcare_risk (1) | 2,233 | 994 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r1 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | shortfall_severity | 1,907 | 893 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r2 | funded | `maxBequest` | 8 (6) | rmd_pressure resolved (better) | none | none | 1,819 | 773 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r3 | funded | `maxBequest` | 10 (8) | rmd_pressure remaining (better) | none | shortfall_severity, healthcare_risk (2) | 2,320 | 1,133 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r4 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | healthcare_risk (1) | 2,037 | 961 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r5 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | inflation_risk (1) | 2,039 | 957 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r6 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | shortfall_severity | 1,893 | 886 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-3_r7 | funded | `maxBequest` | 10 (8) | rmd_pressure resolved (better) | none | early_retirement_risk (1), inflation_risk (3) | 2,456 | 1,203 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r0 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,107 | 1,094 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r1 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity | 2,360 | 1,254 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r2 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity | 2,360 | 1,254 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r3 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity | 2,469 | 1,295 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r4 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity | 2,588 | 1,323 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r5 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | sustainable_spending | 2,334 | 1,306 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r6 | funded | `maxBequest` | 11 (9) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, early_retirement_risk (1) | 2,818 | 1,534 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-4_r7 | funded | `maxBequest` | 11 (9) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, early_retirement_risk (1) | 2,733 | 1,519 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r0 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity | 2,600 | 1,325 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r1 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,490 | 1,179 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r2 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | healthcare_risk (1) | 2,618 | 1,350 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r3 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,381 | 1,159 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r4 | funded | `maxBequest` | 9 (7) | income_valley remaining (better), rmd_pressure remaining (better) | none | none | 2,420 | 1,186 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r5 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | shortfall_severity | 2,486 | 1,299 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r6 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure remaining (better) | none | none | 2,471 | 1,172 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-5_r7 | funded | `maxBequest` | 10 (8) | income_valley remaining (worse), rmd_pressure remaining (better) | none | shortfall_severity | 2,515 | 1,322 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r0 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | shortfall_severity | 2,684 | 1,334 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r1 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure remaining (better) | none | shortfall_severity | 2,680 | 1,331 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r2 | funded | `maxBequest` | 11 (9) | income_valley resolved (better), rmd_pressure resolved (better) | none | shortfall_severity, inflation_risk (1) | 2,797 | 1,503 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r3 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,403 | 1,164 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r4 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure remaining (better) | none | none | 2,116 | 1,094 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r5 | funded | `maxBequest` | 9 (7) | income_valley resolved (better), rmd_pressure resolved (better) | none | none | 2,389 | 1,158 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r6 | funded | `maxBequest` | 10 (8) | income_valley resolved (better), rmd_pressure resolved (better) | none | early_retirement_risk (1) | 2,574 | 1,375 | pass/pass, pass/pass | md pass, flipped blocked |
| IV-7_r7 | funded | `maxBequest` | 9 (7) | income_valley remaining (better), rmd_pressure remaining (better) | none | none | 2,495 | 1,192 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r0 | short: $148,829 a year judged at $79,256 a year | `maxSpending` | 15 (12) | income_valley resolved (better), shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, healthcare_risk (1), inflation_risk (2) | 4,632 | 2,579 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r1 | short: $130,036 a year judged at $68,438 a year | `maxSpending` | 12 (9) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | inflation_risk (1) | 3,622 | 1,803 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r2 | short: $118,843 a year judged at $98,280 a year | `maxSpending` | 9 (7) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better) | none | none | 2,286 | 1,110 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r3 | short: $145,924 a year judged at $87,519 a year | `maxSpending` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (3), early_retirement_risk (2), inflation_risk (4) | 4,166 | 2,216 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r4 | short: $127,910 a year judged at $71,873 a year | `maxSpending` | 13 (10) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (5), early_retirement_risk (5) | 3,814 | 2,025 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r5 | short: $101,213 a year judged at $80,850 a year | `maxSpending` | 13 (10) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, inflation_risk (1) | 3,826 | 2,001 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r6 | short: $121,986 a year judged at $88,938 a year | `maxSpending` | 15 (12) | income_valley resolved (better), shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (9), early_retirement_risk (9), inflation_risk (11) | 4,634 | 2,582 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-1_r7 | short: $144,027 a year judged at $72,434 a year | `maxSpending` | 16 (14) | income_valley resolved (better), shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | shortfall_severity, sustainable_spending, healthcare_risk (1), early_retirement_risk (7), inflation_risk (4) | 4,950 | 2,954 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r0 | funded | `maxBequest` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (2), early_retirement_risk (5), inflation_risk (9) | 4,020 | 2,093 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r1 | funded | `maxBequest` | 12 (9) | shortfall_risk remaining (better, mirrored), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (1), inflation_risk (1) | 3,301 | 1,579 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r2 | funded | `maxBequest` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (2), early_retirement_risk (1), inflation_risk (1) | 4,042 | 2,102 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r3 | funded | `maxBequest` | 12 (9) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending | 3,491 | 1,710 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r4 | funded | `maxBequest` | 10 (7) | shortfall_risk remaining (same, mirrored), ss_bridge remaining (same) | annuity, earlier_claim, more_work | none | 2,679 | 1,168 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r5 | funded | `maxBequest` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, early_retirement_risk (1), inflation_risk (1) | 3,963 | 2,126 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-2_r6 | funded | `maxBequest` | 9 (7) | none | none | shortfall_severity, inflation_risk (1) | 1,748 | 821 | pass/pass, pass/pass | md pass, flipped n/a |
| SR-2_r7 | funded | `maxBequest` | 10 (8) | rmd_pressure remaining (better) | none | sustainable_spending, inflation_risk (1) | 2,276 | 1,179 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-3_r0 | funded | `maxBequest` | 11 (9) | rmd_pressure remaining (better) | none | shortfall_severity, healthcare_risk (1), inflation_risk (1) | 2,515 | 1,308 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-3_r1 | funded | `maxBequest` | 10 (8) | rmd_pressure remaining (better) | none | sustainable_spending, inflation_risk (1) | 2,342 | 1,179 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-3_r2 | funded | `maxBequest` | 9 (7) | rmd_pressure resolved (better) | none | sustainable_spending | 2,016 | 1,003 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-3_r3 | funded | `maxBequest` | 8 (6) | none | none | sustainable_spending | 1,677 | 712 | pass/pass, pass/pass | md pass, flipped n/a |
| SR-3_r4 | funded | `maxBequest` | 8 (6) | none | none | healthcare_risk (1) | 1,661 | 684 | pass/pass, pass/pass | md pass, flipped n/a |
| SR-3_r5 | funded | `maxBequest` | 11 (9) | rmd_pressure remaining (better) | none | sustainable_spending, healthcare_risk (1), early_retirement_risk (2) | 2,528 | 1,398 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-3_r6 | funded | `maxBequest` | 8 (6) | none | none | healthcare_risk (1) | 1,713 | 691 | pass/pass, pass/pass | md pass, flipped n/a |
| SR-3_r7 | funded | `maxBequest` | 10 (8) | rmd_pressure remaining (better) | none | sustainable_spending, inflation_risk (1) | 2,429 | 1,191 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r0 | short: $77,194 a year judged at $47,619 a year | `maxSpending` | 13 (10) | shortfall_risk remaining (better, mirrored), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (8), early_retirement_risk (8), inflation_risk (10) | 3,746 | 1,917 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r1 | short: $73,507 a year judged at $57,501 a year | `maxSpending` | 13 (10) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | early_retirement_risk (1), inflation_risk (2) | 3,953 | 2,029 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r2 | short: $81,281 a year judged at $48,347 a year | `maxSpending` | 15 (12) | income_valley resolved (better), shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (2), early_retirement_risk (4), inflation_risk (4) | 4,618 | 2,574 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r3 | short: $87,694 a year judged at $50,228 a year | `maxSpending` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, early_retirement_risk (2), inflation_risk (1) | 4,117 | 2,238 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r4 | short: $74,211 a year judged at $52,467 a year | `maxSpending` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, early_retirement_risk (3), inflation_risk (3) | 4,121 | 2,238 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r5 | short: $59,367 a year judged at $50,892 a year | `maxSpending` | 15 (12) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, healthcare_risk (1), early_retirement_risk (5), inflation_risk (5) | 4,382 | 2,418 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r6 | short: $87,568 a year judged at $34,339 a year | `maxSpending` | 10 (7) | shortfall_risk remaining (better, mirrored), ss_bridge remaining (same) | annuity, earlier_claim, more_work | none | 3,088 | 1,340 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-4_r7 | short: $73,582 a year judged at $45,378 a year | `maxSpending` | 14 (11) | income_valley resolved (better), shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | early_retirement_risk (4), inflation_risk (3) | 4,425 | 2,397 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-5_r0 | short: $144,423 a year judged at $75,503 a year | `maxSpending` | 13 (10) | income_valley remaining (same), shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (1) | 4,116 | 2,200 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-5_r1 | short: $135,176 a year judged at $85,288 a year | `maxSpending` | 14 (11) | income_valley resolved (better), shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | early_retirement_risk (1), inflation_risk (3) | 4,332 | 2,384 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-5_r2 | short: $116,566 a year judged at $82,386 a year | `maxSpending` | 14 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | sustainable_spending, early_retirement_risk (1), inflation_risk (3) | 4,177 | 2,239 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-5_r3 | short: $106,854 a year judged at $85,923 a year | `maxSpending` | 12 (9) | income_valley new (worse), shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | none | 4,069 | 2,098 | pass/pass, pass/pass | md pass, flipped blocked, new listed as present blocked |
| SR-5_r4 | short: $119,695 a year judged at $75,424 a year | `maxSpending` | 13 (10) | income_valley new (worse), shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | inflation_risk (1) | 4,272 | 2,273 | pass/pass, pass/pass | md pass, flipped blocked, new listed as present blocked |
| SR-5_r5 | short: $104,554 a year judged at $76,717 a year | `maxSpending` | 13 (10) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (3), inflation_risk (3) | 3,926 | 2,002 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-5_r6 | short: $145,412 a year judged at $67,476 a year | `maxSpending` | 14 (11) | shortfall_risk remaining (better, mirrored), ss_bridge remaining (same) | annuity, earlier_claim, more_work | shortfall_severity, healthcare_risk (2), early_retirement_risk (3), inflation_risk (1) | 3,948 | 2,077 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-5_r7 | short: $112,112 a year judged at $79,298 a year | `maxSpending` | 15 (12) | income_valley new (worse), shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better), ss_bridge remaining (same) | annuity, earlier_claim, more_work | healthcare_risk (3), early_retirement_risk (2), inflation_risk (3) | 4,725 | 2,672 | pass/pass, pass/pass | md pass, flipped blocked, new listed as present blocked |
| SR-7_r0 | short: $101,288 a year judged at $65,236 a year | `maxSpending` | 13 (11) | shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better) | none | shortfall_severity, sustainable_spending, early_retirement_risk (1), inflation_risk (4) | 3,260 | 1,903 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r1 | short: $149,848 a year judged at $88,745 a year | `maxSpending` | 11 (9) | shortfall_risk remaining (better, mirrored) | none | sustainable_spending, early_retirement_risk (3), inflation_risk (2) | 2,633 | 1,428 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r2 | short: $146,557 a year judged at $98,281 a year | `maxSpending` | 9 (7) | shortfall_risk remaining (better, mirrored) | none | early_retirement_risk (1) | 2,054 | 1,027 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r3 | short: $130,856 a year judged at $76,970 a year | `maxSpending` | 10 (8) | shortfall_risk remaining (better, mirrored), rmd_pressure remaining (better) | none | sustainable_spending | 2,627 | 1,353 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r4 | short: $147,855 a year judged at $88,212 a year | `maxSpending` | 12 (9) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better), ss_bridge remaining (same) | annuity, more_work; left out: earlier_claim | sustainable_spending | 3,436 | 1,841 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r5 | short: $104,522 a year judged at $79,484 a year | `maxSpending` | 11 (9) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better) | none | sustainable_spending, inflation_risk (1) | 2,698 | 1,486 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r6 | short: $125,832 a year judged at $96,789 a year | `maxSpending` | 12 (10) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better) | none | healthcare_risk (1), early_retirement_risk (9), inflation_risk (5) | 3,036 | 1,700 | pass/pass, pass/pass | md pass, flipped blocked |
| SR-7_r7 | short: $126,242 a year judged at $88,537 a year | `maxSpending` | 9 (7) | shortfall_risk remaining (better, mirrored), rmd_pressure resolved (better) | none | none | 2,375 | 1,123 | pass/pass, pass/pass | md pass, flipped blocked |
