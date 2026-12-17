# What reads worse or larger, and why (build step 4)

Owl plans pinned to 2026-12-06; market set `loop-v0`; the interim weakness library; the scripted policy, so no model was called; written by `benchmark/mvp1/worse_table.py` (see its docstring).

Engine `owl-2026.11.19+adapter8+replay5-v0hb0hr20261210`, scenario library `owl-placeholder-1`. Comparison rules `phases-0.3`.

A reading shows better, worse or the same by its two figures as the packet shows them. What the reply says it as differs by metric: probability of success and median net to heirs read as they show; shortfall severity reads larger or smaller, never worse; sustainable spending reads lower or higher only by more than $500 a year, else about the same; a stress reads larger or smaller as it shows, and is worse only when the optimized plan funds fewer of the stress paths under the stress, whatever it shows. The stress paths are the first 250 of the 1,000.

A reading that must be said carries one treatment: exact (a passed exact link gives its cause), pattern (path facts on enough paths, over half of them holding) or none (the no-cause sentence follows its figures; the counts may still be stated). A path test says the failing plan paid more than $500 more tax before the year it first fell short, against the plan that funds the path; on the paths both plans fail, the optimized plan against the base plan, before the earlier of their first short years. Higher and lower are not better and worse.

The expected counts are the design's, measured on the same 252 records, except where a floor decides a count (marked *) or it reads each path's tax (marked +). Those were recounted at the $500 floor before the build, by scripts separate from this table, on the engine's total tax, which leaves out Medicare premiums; the design's measurement summed taxes with them. The design's own figure follows in brackets where it differs. Every count must match the expected.

252 records; answered 252.

## Totals

| What | This run | Expected |
| --- | --- | --- |
| Readings that show worse or larger | 399 on 189 plans | 399 on 189 plans |
| Shown worse: success / severity / spending / heirs / healthcare / early / inflation | 16 / 63 / 35 / 0 / 90 / 90 / 105 | 16 / 63 / 35 / 0 / 90 / 90 / 105 |
| Readings the reply must say | 368 on 179 plans; said as worse on 23 | 368 on 179 plans; said as worse on 23 * (design: 369 readings at the outline's floor: two spending readings lower) |
| Of those, success, severity and the stresses (no floor decides them) | 367 | 367 |
| Sustainable spending lower / about the same / higher | 1 / 165 / 86 | 1 / 165 / 86 * (design: 2 / 158 / 92 at the outline's floor) |
| Shown worse but within the floor | 34 | |
| Larger stress readings: more / as many / fewer funded under the stress | 225 / 42 / 18 | 225 / 42 / 18 |
| Stress readings funding fewer under the stress | 21 on 16 plans; 18 by one or two paths; 3 not larger | 21 on 16 plans; 18 by one or two paths; 3 not larger |
| Plans where the stress paths and all paths move success differently | 38 | 38 |
| Severity larger: deeper like for like / not deeper | 22 / 41 of 63 | 22 / 41 of 63 |
| Deeper on ten or more shared paths / fewer | 15 / 7 | 15 / 7 |
| Success lower | 16 | 16 |
| Paths only the base plan funds | 37 on 21 plans | 37 on 21 plans |
| Paths only the optimized plan funds | 2,865 on 213 plans | 2,865 on 213 plans |
| Lifetime tax higher; the estate gain exceeds the extra tax | 35; 32 | 35; 32 * (design: 24; 22 at the outline's floor) |

## Readings that show worse or larger, by treatment

| Metric | Shown worse | Reads | Exact | Pattern | None | Not said |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Probability of success | 16 | worse 16 | 16 | 0 | 0 | 0 |
| Shortfall severity | 63 | larger 63 | 41 | 15 | 7 | 0 |
| Sustainable spending | 35 | about the same 34, lower 1 | 0 | 0 | 1 | 34 |
| Median net to heirs | 0 |  | 0 | 0 | 0 | 0 |
| Healthcare stress | 90 | larger 90 | 90 | 0 | 0 | 0 |
| Early-retirement stress | 90 | larger 90 | 90 | 0 | 0 | 0 |
| Inflation stress | 105 | larger 105, same 2, smaller 1 | 108 | 0 | 0 | 0 |

A reading counts here when it shows worse or larger, or funds fewer paths under a stress. "Not said" is a reading the reply does not say as worse: sustainable spending within its floor.

## Stress readings that fund fewer paths under the stress

| Plan | Stress | Stressed funded, base to optimized | Shows |
| --- | --- | --- | --- |
| BR-7_r3 | early | 240 to 239 | worse |
| BR-7_r3 | inflation | 236 to 232 | worse |
| BR-7_r4 | healthcare | 236 to 235 | worse |
| BR-7_r9 | early | 244 to 243 | worse |
| BR-7_r9 | inflation | 228 to 227 | worse |
| BR-7_r10 | early | 196 to 193 | worse |
| BR-7_r10 | inflation | 173 to 172 | better |
| BR-7_r13 | inflation | 241 to 240 | same |
| IV-3_r4 | healthcare | 188 to 187 | worse |
| IV-3_r5 | inflation | 125 to 124 | worse |
| IV-3_r7 | early | 133 to 132 | worse |
| IV-3_r7 | inflation | 91 to 88 | worse |
| IV-3_r9 | early | 192 to 190 | worse |
| IV-3_r9 | inflation | 152 to 151 | same |
| IV-3_r12 | early | 136 to 135 | worse |
| IV-4_r7 | early | 250 to 249 | worse |
| IV-4_r10 | early | 247 to 246 | worse |
| IV-4_r13 | early | 208 to 207 | worse |
| IV-7_r6 | early | 223 to 222 | worse |
| IV-7_r10 | healthcare | 248 to 247 | worse |
| SR-2_r6 | inflation | 53 to 52 | worse |

## Shortfall severity, like for like

Severity reads larger on 63 plans. On 46 of them some paths are funded only by the optimized plan; on 46 every such path was cut under the base plan's median. Deeper on the paths both plans fail: 22; of those, 15 on ten or more shared paths, and under ten on IV-3_r1 (5), IV-3_r6 (6), IV-4_r1 (6), IV-4_r2 (4), IV-4_r7 (2), IV-4_r11 (9), IV-7_r10 (2).

## Path tests

| Group | Paths | Plans | Paid more | Pattern plans | Median extra tax | Median held | Expected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| only the base plan funds | 37 | 21 | 36 | 0 | $43,652 | $30,994 | holds 36, $43,652, $30,994 + |
| only the optimized plan funds | 2,865 | 213 | 2,728 | 124 |  |  | holds 2,728; 124 pattern plans + (design: holds 2,733) |
| both plans fail (severity deeper) | 1,248 | 22 | 1,007 | 15 |  |  | 15 of 15 plans a pattern + |

Of the paths only the base plan funds, 35 fall short in the plan's last year; the statement fails on IV-2_r6 path 314 (-$13,455). Of the 125 plans with ten or more paths only the optimized plan funds, it holds on over half on 124.

## Lifetime tax where higher

Higher on 35, lower on 216, the same on 1; higher by $608 to $32,581. The estate gain after heirs' tax exceeds the extra tax on 32; it does not on SR-1_r11, SR-5_r3, SR-5_r7.

| Plan | Extra lifetime tax | Estate gain after heirs' tax | Exceeds |
| --- | ---: | ---: | --- |
| BU-3_r6 | $1,233 | $31,342 | yes |
| BU-3_r10 | $999 | $25,024 | yes |
| BU-3_r12 | $608 | $26,495 | yes |
| BU-4_r1 | $23,271 | $50,193 | yes |
| BU-4_r2 | $24,150 | $47,367 | yes |
| BU-4_r3 | $5,030 | $73,213 | yes |
| BU-4_r4 | $15,914 | $59,632 | yes |
| BU-4_r5 | $10,943 | $62,503 | yes |
| BU-4_r7 | $4,921 | $58,996 | yes |
| BU-4_r8 | $6,643 | $78,849 | yes |
| BU-4_r9 | $24,320 | $42,959 | yes |
| BU-4_r10 | $2,556 | $53,863 | yes |
| BU-4_r11 | $5,626 | $58,266 | yes |
| BU-4_r12 | $2,912 | $60,460 | yes |
| BU-4_r13 | $2,272 | $59,215 | yes |
| BU-5_r4 | $10,508 | $55,164 | yes |
| BU-5_r13 | $25,983 | $56,371 | yes |
| IV-3_r3 | $11,155 | $149,610 | yes |
| IV-3_r7 | $32,581 | $146,578 | yes |
| IV-3_r12 | $29,910 | $146,434 | yes |
| SR-1_r11 | $7,743 | $0 | no |
| SR-2_r4 | $1,474 | $8,031 | yes |
| SR-2_r6 | $6,541 | $25,259 | yes |
| SR-2_r13 | $671 | $6,345 | yes |
| SR-3_r0 | $3,797 | $68,971 | yes |
| SR-3_r1 | $10,609 | $52,541 | yes |
| SR-3_r4 | $1,192 | $38,374 | yes |
| SR-3_r5 | $5,560 | $50,880 | yes |
| SR-3_r6 | $665 | $35,292 | yes |
| SR-3_r7 | $661 | $30,124 | yes |
| SR-3_r11 | $2,391 | $46,904 | yes |
| SR-3_r12 | $9,162 | $67,698 | yes |
| SR-3_r13 | $5,352 | $87,318 | yes |
| SR-5_r3 | $1,090 | $302 | no |
| SR-5_r7 | $2,119 | $350 | no |

## Links

| Link | Tested | Passed | Because | Plans |
| --- | ---: | ---: | ---: | ---: |
| `account_empty:base` | 130 | 130 | 130 | 130 |
| `bracket_from_income:higher:bracket` | 303 | 303 | 302 | 208 |
| `bracket_from_income:higher:effective_rate` | 358 | 358 | 358 | 219 |
| `bracket_from_income:higher:total_tax` | 379 | 379 | 378 | 231 |
| `bracket_from_income:lower:bracket` | 423 | 390 | 381 | 215 |
| `bracket_from_income:lower:effective_rate` | 516 | 469 | 457 | 241 |
| `bracket_from_income:lower:total_tax` | 500 | 475 | 463 | 239 |
| `estate_parts` | 252 | 252 | 252 | 252 |
| `income_parts:higher` | 415 | 415 | 409 | 246 |
| `income_parts:lower` | 545 | 545 | 500 | 251 |
| `lifetime_parts` | 252 | 252 | 252 | 252 |
| `path_tax:both_fail` | 22 | 15 | 0 | 22 |
| `path_tax:only_base` | 21 | 0 | 0 | 21 |
| `path_tax:only_optimized` | 213 | 124 | 0 | 213 |
| `pretax_balance` | 251 | 251 | 234 | 130 |
| `severity_mix` | 245 | 245 | 59 | 245 |
| `stress_arithmetic:early_retirement_risk` | 252 | 252 | 252 | 252 |
| `stress_arithmetic:healthcare_risk` | 252 | 252 | 252 | 252 |
| `stress_arithmetic:inflation_risk` | 252 | 252 | 252 | 252 |
| `success_paths` | 252 | 252 | 252 | 252 |
| `undo_effect` | 965 | 643 | 0 | 252 |

Phase links are counted once per phase, plan links once per plan; a key's second part is the way the link reads (taxable income or the impact) or what it is about.

Conversions and pre-tax withdrawals together moved the way taxable income did, by more than the floor a year, in 411 of the 415 phases where `income_parts` reads higher and 511 of the 545 phases where `income_parts` reads lower. Where `bracket_from_income` reads lower and fails, by the way the phase's taxable income moved and the way the deduction used moved (by more than the floor a year):

| About | Taxable income, deduction | Phases |
| --- | --- | ---: |
| bracket | taxable higher, deduction higher | 10 |
| bracket | taxable lower, deduction higher | 22 |
| bracket | taxable same, deduction higher | 1 |
| effective_rate | taxable higher, deduction higher | 13 |
| effective_rate | taxable lower, deduction higher | 33 |
| effective_rate | taxable same, deduction higher | 1 |
| total_tax | taxable higher, deduction higher | 4 |
| total_tax | taxable lower, deduction higher | 21 |

Those 105 links fall on 54 phases: taxable higher, deduction higher on 18; taxable lower, deduction higher on 35; taxable same, deduction higher on 1.

## The worked examples

**IV-1_r0.** Pre-Social Security, optimized against base: ordinary income +636,827, roth conversion +589,048, pretax withdrawal +49,700, interest -1,921, deduction +183,148, taxable income +453,679 (`income_parts` passed True, because True). Severity: 13 paths only the optimized plan funds, 13 of them cut under the base plan's median; on the 210 paths both fail 11.6% against 11.8%. Inflation stress: the optimized plan funds 199 without the stress and 146 under it; the base plan 196 and 145.

**BU-1_r0.** `account_empty`: the base plan's pre-tax account from 2044 (phase last ten, passed True).

**BR-7_r3.** 4 paths only the base plan funds, 4 of them in the plan's last year (plan year 34); the optimized plan paid $49,125 to $81,158 more tax before it, and the base plan still held $18,681 to $52,340. Sustainable spending moved -$555.03 a year.

## Records

| Record | Readings shown worse or larger, or said worse (metric: reads, treatment) |
| --- | --- |
| BR-7_r0 | Shortfall severity: larger, exact; Early-retirement stress: larger, exact |
| BR-7_r1 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BR-7_r2 | Inflation stress: larger, exact |
| BR-7_r3 | Probability of success: worse, exact; Shortfall severity: larger, pattern; Sustainable spending: lower, none; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BR-7_r4 | Probability of success: worse, exact; Shortfall severity: larger, pattern; Sustainable spending: about the same, not said; Healthcare stress: larger, exact |
| BR-7_r5 | Shortfall severity: larger, exact |
| BR-7_r6 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BR-7_r7 | Shortfall severity: larger, exact |
| BR-7_r8 |  |
| BR-7_r9 | Probability of success: worse, exact; Shortfall severity: larger, pattern; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BR-7_r10 | Probability of success: worse, exact; Shortfall severity: larger, pattern; Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: smaller, exact |
| BR-7_r11 | Sustainable spending: about the same, not said |
| BR-7_r12 | Inflation stress: larger, exact |
| BR-7_r13 | Probability of success: worse, exact; Sustainable spending: about the same, not said; Inflation stress: same, exact |
| BU-1_r0 | Inflation stress: larger, exact |
| BU-1_r1 |  |
| BU-1_r2 |  |
| BU-1_r3 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| BU-1_r4 | Early-retirement stress: larger, exact |
| BU-1_r5 | Early-retirement stress: larger, exact |
| BU-1_r6 | Healthcare stress: larger, exact |
| BU-1_r7 |  |
| BU-1_r8 | Healthcare stress: larger, exact |
| BU-1_r9 | Healthcare stress: larger, exact |
| BU-1_r10 |  |
| BU-1_r11 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-1_r12 | Healthcare stress: larger, exact |
| BU-1_r13 |  |
| BU-2_r0 |  |
| BU-2_r1 | Inflation stress: larger, exact |
| BU-2_r2 |  |
| BU-2_r3 | Healthcare stress: larger, exact |
| BU-2_r4 |  |
| BU-2_r5 |  |
| BU-2_r6 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-2_r7 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-2_r8 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-2_r9 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-2_r10 |  |
| BU-2_r11 |  |
| BU-2_r12 | Healthcare stress: larger, exact |
| BU-2_r13 |  |
| BU-3_r0 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-3_r1 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-3_r2 |  |
| BU-3_r3 | Inflation stress: larger, exact |
| BU-3_r4 | Early-retirement stress: larger, exact |
| BU-3_r5 |  |
| BU-3_r6 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-3_r7 | Healthcare stress: larger, exact |
| BU-3_r8 |  |
| BU-3_r9 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-3_r10 |  |
| BU-3_r11 |  |
| BU-3_r12 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-3_r13 | Inflation stress: larger, exact |
| BU-4_r0 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r1 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r2 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r3 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r4 |  |
| BU-4_r5 |  |
| BU-4_r6 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r7 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r8 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r9 | Healthcare stress: larger, exact |
| BU-4_r10 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r11 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r12 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-4_r13 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r0 |  |
| BU-5_r1 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r2 |  |
| BU-5_r3 |  |
| BU-5_r4 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r5 |  |
| BU-5_r6 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r7 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r8 |  |
| BU-5_r9 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r10 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r11 |  |
| BU-5_r12 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| BU-5_r13 | Healthcare stress: larger, exact |
| IV-1_r0 | Shortfall severity: larger, exact; Inflation stress: larger, exact |
| IV-1_r1 |  |
| IV-1_r2 |  |
| IV-1_r3 |  |
| IV-1_r4 | Healthcare stress: larger, exact |
| IV-1_r5 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| IV-1_r6 | Shortfall severity: larger, exact; Healthcare stress: larger, exact |
| IV-1_r7 | Shortfall severity: larger, exact |
| IV-1_r8 |  |
| IV-1_r9 |  |
| IV-1_r10 |  |
| IV-1_r11 |  |
| IV-1_r12 | Healthcare stress: larger, exact |
| IV-1_r13 |  |
| IV-2_r0 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| IV-2_r1 | Probability of success: worse, exact |
| IV-2_r2 | Probability of success: worse, exact; Shortfall severity: larger, pattern |
| IV-2_r3 |  |
| IV-2_r4 |  |
| IV-2_r5 | Shortfall severity: larger, pattern |
| IV-2_r6 | Probability of success: worse, exact; Shortfall severity: larger, pattern; Early-retirement stress: larger, exact |
| IV-2_r7 |  |
| IV-2_r8 | Probability of success: worse, exact |
| IV-2_r9 |  |
| IV-2_r10 | Inflation stress: larger, exact |
| IV-2_r11 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| IV-2_r12 | Shortfall severity: larger, exact |
| IV-2_r13 | Shortfall severity: larger, pattern |
| IV-3_r0 | Healthcare stress: larger, exact |
| IV-3_r1 | Shortfall severity: larger, none |
| IV-3_r2 | Probability of success: worse, exact |
| IV-3_r3 | Shortfall severity: larger, exact; Healthcare stress: larger, exact |
| IV-3_r4 | Healthcare stress: larger, exact |
| IV-3_r5 | Probability of success: worse, exact; Inflation stress: larger, exact |
| IV-3_r6 | Shortfall severity: larger, none |
| IV-3_r7 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| IV-3_r8 | Shortfall severity: larger, pattern |
| IV-3_r9 | Probability of success: worse, exact; Early-retirement stress: larger, exact; Inflation stress: same, exact |
| IV-3_r10 |  |
| IV-3_r11 |  |
| IV-3_r12 | Early-retirement stress: larger, exact |
| IV-3_r13 |  |
| IV-4_r0 |  |
| IV-4_r1 | Shortfall severity: larger, none |
| IV-4_r2 | Shortfall severity: larger, none |
| IV-4_r3 | Shortfall severity: larger, pattern |
| IV-4_r4 | Shortfall severity: larger, pattern |
| IV-4_r5 | Sustainable spending: about the same, not said |
| IV-4_r6 | Shortfall severity: larger, pattern; Early-retirement stress: larger, exact |
| IV-4_r7 | Shortfall severity: larger, none; Early-retirement stress: larger, exact |
| IV-4_r8 | Shortfall severity: larger, exact |
| IV-4_r9 |  |
| IV-4_r10 | Shortfall severity: larger, pattern; Early-retirement stress: larger, exact |
| IV-4_r11 | Shortfall severity: larger, none |
| IV-4_r12 | Probability of success: worse, exact |
| IV-4_r13 | Probability of success: worse, exact; Shortfall severity: larger, pattern; Early-retirement stress: larger, exact |
| IV-5_r0 | Shortfall severity: larger, exact |
| IV-5_r1 | Probability of success: worse, exact |
| IV-5_r2 | Healthcare stress: larger, exact |
| IV-5_r3 |  |
| IV-5_r4 |  |
| IV-5_r5 | Shortfall severity: larger, exact |
| IV-5_r6 |  |
| IV-5_r7 | Shortfall severity: larger, exact |
| IV-5_r8 |  |
| IV-5_r9 |  |
| IV-5_r10 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| IV-5_r11 | Early-retirement stress: larger, exact |
| IV-5_r12 | Shortfall severity: larger, exact |
| IV-5_r13 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| IV-7_r0 | Shortfall severity: larger, exact |
| IV-7_r1 | Shortfall severity: larger, exact |
| IV-7_r2 | Shortfall severity: larger, exact; Inflation stress: larger, exact |
| IV-7_r3 |  |
| IV-7_r4 |  |
| IV-7_r5 |  |
| IV-7_r6 | Early-retirement stress: larger, exact |
| IV-7_r7 |  |
| IV-7_r8 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| IV-7_r9 |  |
| IV-7_r10 | Probability of success: worse, exact; Shortfall severity: larger, none; Healthcare stress: larger, exact |
| IV-7_r11 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| IV-7_r12 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Inflation stress: larger, exact |
| IV-7_r13 |  |
| SR-1_r0 | Sustainable spending: about the same, not said; Healthcare stress: larger, exact; Inflation stress: larger, exact |
| SR-1_r1 | Inflation stress: larger, exact |
| SR-1_r2 |  |
| SR-1_r3 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-1_r4 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| SR-1_r5 | Sustainable spending: about the same, not said; Inflation stress: larger, exact |
| SR-1_r6 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-1_r7 | Shortfall severity: larger, exact; Sustainable spending: about the same, not said; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-1_r8 | Early-retirement stress: larger, exact |
| SR-1_r9 |  |
| SR-1_r10 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-1_r11 | Sustainable spending: about the same, not said |
| SR-1_r12 | Shortfall severity: larger, exact; Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-1_r13 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-2_r0 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-2_r1 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| SR-2_r2 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-2_r3 | Sustainable spending: about the same, not said |
| SR-2_r4 |  |
| SR-2_r5 | Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-2_r6 | Shortfall severity: larger, pattern; Inflation stress: larger, exact |
| SR-2_r7 | Sustainable spending: about the same, not said; Inflation stress: larger, exact |
| SR-2_r8 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| SR-2_r9 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-2_r10 | Inflation stress: larger, exact |
| SR-2_r11 | Inflation stress: larger, exact |
| SR-2_r12 |  |
| SR-2_r13 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| SR-3_r0 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Inflation stress: larger, exact |
| SR-3_r1 | Sustainable spending: about the same, not said; Inflation stress: larger, exact |
| SR-3_r2 | Sustainable spending: about the same, not said |
| SR-3_r3 | Sustainable spending: about the same, not said |
| SR-3_r4 | Healthcare stress: larger, exact |
| SR-3_r5 | Sustainable spending: about the same, not said; Healthcare stress: larger, exact; Early-retirement stress: larger, exact |
| SR-3_r6 | Healthcare stress: larger, exact |
| SR-3_r7 | Sustainable spending: about the same, not said; Inflation stress: larger, exact |
| SR-3_r8 | Sustainable spending: about the same, not said |
| SR-3_r9 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-3_r10 | Shortfall severity: larger, exact; Sustainable spending: about the same, not said; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-3_r11 | Sustainable spending: about the same, not said |
| SR-3_r12 |  |
| SR-3_r13 | Sustainable spending: about the same, not said; Inflation stress: larger, exact |
| SR-4_r0 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r1 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r2 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r3 | Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r4 | Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r5 | Sustainable spending: about the same, not said; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r6 |  |
| SR-4_r7 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r8 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r9 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r10 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r11 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r12 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-4_r13 | Sustainable spending: about the same, not said; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r0 | Healthcare stress: larger, exact |
| SR-5_r1 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r2 | Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r3 |  |
| SR-5_r4 | Inflation stress: larger, exact |
| SR-5_r5 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r6 | Shortfall severity: larger, exact; Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r7 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r8 | Healthcare stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r9 | Shortfall severity: larger, exact; Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r10 |  |
| SR-5_r11 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r12 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-5_r13 | Shortfall severity: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r0 | Shortfall severity: larger, exact; Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r1 | Sustainable spending: about the same, not said; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r2 | Early-retirement stress: larger, exact |
| SR-7_r3 | Sustainable spending: about the same, not said |
| SR-7_r4 | Sustainable spending: about the same, not said |
| SR-7_r5 | Sustainable spending: about the same, not said; Inflation stress: larger, exact |
| SR-7_r6 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r7 |  |
| SR-7_r8 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r9 | Shortfall severity: larger, exact; Inflation stress: larger, exact |
| SR-7_r10 | Healthcare stress: larger, exact; Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r11 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
| SR-7_r12 | Shortfall severity: larger, exact; Sustainable spending: about the same, not said |
| SR-7_r13 | Early-retirement stress: larger, exact; Inflation stress: larger, exact |
