# Weakness tags by cashflow phase (build step 3)

Owl plans pinned to 2026-12-06; market set `loop-v0`; the interim weakness library; the scripted policy, so no model was called; written by `benchmark/mvp1/tag_table.py` (see its docstring).

Engine `owl-2026.11.19+adapter8+replay5-v0hb0hr20261210`, scenario library `owl-placeholder-1`. Weakness library `interim-0.4`, weakness contract `0.5.0`, comparison rules `phases-0.3`.

252 records; answered 252. A weakness is named in a phase only when it moved, the library places it there, and the decision it responds to moved the matching way there above its floor; never in a one-year phase. The design's counts were measured with the outline's floors, a looser pretax_balance link and a first-years tag any higher decision earned, so each may differ.

## Tagged phases

| | pre-SS | partial | full | early RMD | last ten |
| --- | ---: | ---: | ---: | ---: | ---: |
| Changed | 178 | 104 | 213 | 224 | 246 |
| Tagged | 141 | 34 | 97 | 106 | 0 |
| Design: changed | 178 | 103 | 204 | 213 | 238 |
| Design: tagged | 141 | 33 | 96 | 121 | 0 |

Tagged phases: 378 of 965 changed (design: 391 of 936). Plans with a tag: 212, without: 40 (design: 214 and 38).

## By weakness

| Weakness | Moved | Tagged | Design: moved | Design: tagged |
| --- | ---: | ---: | ---: | ---: |
| Income valley | 91 | 91 | 91 | 90 |
| Tax bracket usage | 57 | 56 | 57 | 56 |
| RMD tax pressure | 162 | 156 | 162 | 157 |
| Shortfall risk | 68 | 0 |  |  |
| Early retirement income gap | 0 | 0 |  |  |
| Bridge to Social Security | 0 | 0 |  |  |

469 tags: addresses 459, adds_to 10 (design: 480: addresses 471, adds_to 9). Would-be tags on a one-year phase: 18 (design: 19).

| Tag | Count |
| --- | ---: |
| `bracket_usage@early_rmd:addresses` | 55 |
| `bracket_usage@full_benefit:addresses` | 56 |
| `bracket_usage@partial_benefit:addresses` | 7 |
| `income_valley@pre_ss:addresses` | 81 |
| `income_valley@pre_ss:adds_to` | 10 |
| `rmd_pressure@early_rmd:addresses` | 51 |
| `rmd_pressure@full_benefit:addresses` | 41 |
| `rmd_pressure@partial_benefit:addresses` | 27 |
| `rmd_pressure@pre_ss:addresses` | 141 |

Decision lines named: `bracket_usage:pretax_withdrawal` 118, `income_valley:pretax_withdrawal` 10, `income_valley:roth_conversion` 81, `rmd_pressure:pretax_withdrawal` 51, `rmd_pressure:roth_conversion` 209.

## Moved and not tagged

| Weakness | Reason | Plans |
| --- | --- | ---: |
| Tax bracket usage | no decision line moved the matching way | 1 |
| RMD tax pressure | only in a one-year phase | 5 |
| RMD tax pressure | the pretax_balance link was not tested or did not pass | 1 |
| Shortfall risk | the tag table has no row for it that way | 68 |

## RMD tax pressure

Which side of the measure moved, where it moved: RMD years lower only 1, first years higher, RMD years lower 74, first years higher, RMD years not lower 87 (design: first years higher, RMD years lower 74, first years higher, RMD years not lower 87, RMD years lower only 1). The first-years side and the RMD-years side, each against the base plan: higher / higher 46, higher / lower 74, higher / same 41, lower / lower 1. The `pretax_balance` link on the phase holding the first RMD year, where the weakness moved: not tested, RMDs not lower 40, passed 122. Over every phase with lower RMDs it was tested 251 times and passed 251.

## No weakness

19 plans have no weakness on either plan, and 12 of them convert above the floor in some phase (design: 19 and 11).

## What a reader could work out

Passed: the closest one-sided bound a reader could form on a counting rule's dollar line, from the phase table's figures, the weakness counts and the tags, stays outside the protected margin from that line on every plan. Plans with a bound to check: 229.

| Route | Plans with a bound or estimate | Stays outside the margin |
| --- | --- | --- |
| The phase table's averages, brackets and counts | 229 | pass |
| Tax bracket usage from what the taxable and Roth accounts open a phase with | 7 | pass |
| One year's pre-tax outflow in a two-year tagged phase | 3 | pass |

## Tags by plan

| Record | Tags | Moved, no tag |
| --- | --- | --- |
| BR-7_r0 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r1 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r2 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r3 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r4 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| BR-7_r5 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r6 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r8 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r9 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| BR-7_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r11 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| BR-7_r12 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BR-7_r13 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| BU-1_r0 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r1 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r2 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r3 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r4 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r5 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r6 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r7 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r8 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r9 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r10 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r11 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r12 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-1_r13 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r0 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r1 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r2 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r3 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r4 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r5 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r6 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r7 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r8 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r9 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r10 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r11 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r12 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-2_r13 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-3_r0 |  |  |
| BU-3_r1 |  |  |
| BU-3_r2 |  |  |
| BU-3_r3 |  |  |
| BU-3_r4 |  |  |
| BU-3_r5 |  |  |
| BU-3_r6 |  |  |
| BU-3_r7 |  |  |
| BU-3_r8 |  |  |
| BU-3_r9 |  |  |
| BU-3_r10 |  |  |
| BU-3_r11 |  |  |
| BU-3_r12 |  |  |
| BU-3_r13 |  |  |
| BU-4_r0 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r1 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal |  |
| BU-4_r2 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r3 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r4 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r5 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r6 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r7 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r8 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r9 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r10 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r11 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r12 | bracket_usage@partial:addresses:pretax_withdrawal, bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-4_r13 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r0 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r1 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r2 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r3 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r4 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r5 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r6 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r7 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r8 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r9 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r10 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r11 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r12 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| BU-5_r13 | bracket_usage@full:addresses:pretax_withdrawal, bracket_usage@early RMD:addresses:pretax_withdrawal |  |
| IV-1_r0 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r1 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r2 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r3 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r4 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r5 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r6 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-1_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-1_r8 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-1_r9 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r11 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-1_r12 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | bracket_usage (decision) |
| IV-1_r13 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r0 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r1 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r2 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r3 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-2_r4 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-2_r5 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r6 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-2_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r8 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r9 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-2_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-2_r11 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-2_r12 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-2_r13 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r0 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r1 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r2 | rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r3 |  | rmd_pressure (one_year) |
| IV-3_r4 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r5 | rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r6 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r7 |  | rmd_pressure (one_year) |
| IV-3_r8 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-3_r9 | rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r10 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r11 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-3_r12 |  | rmd_pressure (one_year) |
| IV-3_r13 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-4_r0 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r1 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r2 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r3 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-4_r4 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r5 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-4_r6 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-4_r8 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r9 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-4_r11 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r12 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-4_r13 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r0 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r1 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r2 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-5_r3 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r4 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-5_r5 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-5_r6 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-5_r7 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-5_r8 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r9 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r11 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-5_r12 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-5_r13 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-7_r0 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r1 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r2 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-7_r3 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r4 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r5 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-7_r6 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r8 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-7_r9 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-7_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r11 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| IV-7_r12 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal |  |
| IV-7_r13 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-1_r0 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-1_r1 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r2 |  | rmd_pressure (one_year), shortfall_risk (no_tag_row) |
| SR-1_r3 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r4 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r5 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r6 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r8 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r9 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r10 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r11 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r12 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-1_r13 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r0 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-2_r1 |  | shortfall_risk (no_tag_row) |
| SR-2_r2 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r3 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r4 |  |  |
| SR-2_r5 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r6 |  |  |
| SR-2_r7 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-2_r8 |  | shortfall_risk (no_tag_row) |
| SR-2_r9 |  | shortfall_risk (no_tag_row) |
| SR-2_r10 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r11 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r12 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-2_r13 |  | shortfall_risk (no_tag_row) |
| SR-3_r0 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r1 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r2 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r3 |  |  |
| SR-3_r4 |  |  |
| SR-3_r5 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r6 |  |  |
| SR-3_r7 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r8 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r9 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r10 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-3_r11 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-3_r12 |  |  |
| SR-3_r13 | rmd_pressure@pre-SS:addresses:roth_conversion |  |
| SR-4_r0 |  | shortfall_risk (no_tag_row) |
| SR-4_r1 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r2 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r3 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r4 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r5 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-4_r6 |  | shortfall_risk (no_tag_row) |
| SR-4_r7 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r8 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r9 | rmd_pressure@pre-SS:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-4_r10 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r11 | rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-4_r12 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-4_r13 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r0 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r1 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r2 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r3 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r4 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r5 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r6 |  | shortfall_risk (no_tag_row) |
| SR-5_r7 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r8 | income_valley@pre-SS:adds_to:pretax_withdrawal, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r9 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r10 |  | shortfall_risk (no_tag_row) |
| SR-5_r11 |  | shortfall_risk (no_tag_row) |
| SR-5_r12 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-5_r13 | income_valley@pre-SS:addresses:roth_conversion, rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-7_r0 | rmd_pressure@partial:addresses:roth_conversion, rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-7_r1 |  | shortfall_risk (no_tag_row) |
| SR-7_r2 |  | shortfall_risk (no_tag_row) |
| SR-7_r3 |  | rmd_pressure (link), shortfall_risk (no_tag_row) |
| SR-7_r4 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-7_r5 | rmd_pressure@partial:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-7_r6 | rmd_pressure@partial:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-7_r7 | rmd_pressure@pre-SS:addresses:roth_conversion | shortfall_risk (no_tag_row) |
| SR-7_r8 |  | shortfall_risk (no_tag_row) |
| SR-7_r9 | rmd_pressure@full:addresses:roth_conversion, rmd_pressure@early RMD:addresses:pretax_withdrawal | shortfall_risk (no_tag_row) |
| SR-7_r10 |  | shortfall_risk (no_tag_row) |
| SR-7_r11 |  | shortfall_risk (no_tag_row) |
| SR-7_r12 |  | rmd_pressure (one_year), shortfall_risk (no_tag_row) |
| SR-7_r13 | rmd_pressure@partial:addresses:roth_conversion | shortfall_risk (no_tag_row) |
