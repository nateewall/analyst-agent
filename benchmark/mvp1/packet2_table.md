# Packet 2, its code-written reply and the phase table on each MVP1 record

Owl plans pinned to 2026-12-06; market set `loop-v0`; the interim weakness library; the scripted policy, so no model was called; packet 2 served with the Owl replay's rule words; written by `benchmark/mvp1/packet2_table.py`. Optimizer `owl-2026.11.19+adapter8` and simulator `owl-2026.11.19+adapter8+replay5-v0hb0hr20261210` (the manifest joins the two as its engine), scenario library `owl-placeholder-1`, weakness library `interim-0.4` (contract 0.5.0), prompts 0.4.0, guard policy `placeholder-3`, packet version 2.4.

How to read it:

- **Phases**: the phase claims, must-say when the phase changed, an impact moved, the RMD line moved or a line it covers (years short, paths funded) moved; else may-say. Tagged: phases that name a weakness.
- **Numbers the prose must hold**: every number in a must-say claim's anchors, and in the texts its required phrases must sit beside, which the guard's `must_say_present` requires; a span gives its two years. Packet 1 is what was sent before build step 6. Packet 2 is split into the plan-level claims (the headline, the need, what reads worse, the stress claims, the weaknesses, the disclosures) and those the phases and the roll-up add. Median / 90th percentile (nearest rank) / most, per plan.
- **Required phrases**: the phrases the must-say claims require near their labels (an impact, a basis, a tag's status, the base plan's order).
- **Sizes**: characters of the claims payload a model would be sent (each sayable claim's statement and figures), of the code-written prose (the must-say claims in code's words), of the phase table code prints, of the code-written reply (the prose, then the table) and of the plain prose (every sayable claim in code's words). Min / median / max.
- **Guard**: the guard's strict and lenient decisions on the code-written prose and the plain prose. A check is switched on only when both pass it on every plan.
- **Canary**: each planted error is one edit a reworded reply could make to the code-written prose; it fits a plan that holds what it edits. Caught: one of the checks meant to catch it blocks it. Blocked by: every check that blocked it, over the plans it fits. The rule-line check is shown as rule-line wording.
- **Leak scan**: the plain prose, the table and the reply hold no protected term and nothing the guard reads as stating a rule's line, and a tagged phase prints no single year's figure (a one-year span, the amount short in a single year, the year an account runs empty where it leaves one year on either side). Apart from it: the tagged phases where a reader could work out one year's taxable income from the bracket line (no taxable income in all but one year) and the average, which `tag_table`'s bound check covers.
- **Packet 1**: the sizes of packet 1's payload, code-written reply and plain render, and its fields (claims by kind and tag, the need, the options, what reads worse, each weakness's status and direction), against the committed `packet_table.json` (packet 1's last record, from before the switch), on the records it holds.

## Totals

| | |
|---|---|
| Records | 252: 252 answered, 0 handed off |
| Phases | 1,055: must-say 1,001, may-say 54; tagged 378. The design counted 998 must-say under the $500 floor |
| Claims | 5,117; per packet 16 / 20.0 / 26 (min / median / max) |
| Must-say claims | 3,706; per packet 10 / 15.0 / 21 |
| Claims by kind and tag | disclosure:may_say 478, disclosure:must_say 644, headline:must_say 252, metric_better:may_say 242, metric_same:may_say 172, metric_worse:must_say 80, need:must_say 252, paths:may_say 213, phase:may_say 54, phase:must_say 1,001, protected:never_say 252, recommendation:must_say 252, remaining_weaknesses:must_say 252, rollup:must_say 252, stress:must_say 288, weakness:must_say 433 |

## The prose load

| Numbers the prose must hold, per plan | Median / 90th percentile / most | Design |
|---|---|---|
| Packet 1, today | 11 / 16 / 22 | 14 / 24 / 33 |
| Packet 2, plan-level claims | 15 / 30 / 35 | |
| Packet 2, added by the phases and the roll-up | 32 / 40 / 44 | 26 / 31 / 35 |
| Packet 2, all | 48 / 64 / 74 | |
| Phrases the must-say claims require | 19 / 26 / 32 | |

Packet 2's numbers by claim kind, over all plans: disclosure 543, headline 476, metric_worse 160, need 309, phase 5,894, remaining_weaknesses 0, rollup 2,148, stress 1,940, weakness 825.

## Sizes and the guard

| | |
|---|---|
| Payload characters, packet 1 | 1,293 / 2,500.0 / 4,950 |
| Payload characters, packet 2 | 13,110 / 18,273.0 / 23,184 |
| Code-written prose characters | 4,534 / 8,042.5 / 11,362 |
| Phase table characters | 2,749 / 3,793.0 / 4,765 |
| Code-written reply characters | 7,789 / 11,789.5 / 15,780 |
| Plain prose characters | 5,879 / 9,027.0 / 12,018 |
| Guard on the code-written prose | strict 252 of 252, lenient 252 of 252; checks failed: none; records: none |
| Guard on the plain prose | strict 252 of 252, lenient 252 of 252; checks failed: none; records: none |
| Leak scan | protected terms 0, a rule's line stated 0, single-year figures in a tagged phase 0 (on the 9 tagged phases that had one to show); a year a reader could work out from the bracket line, apart: 32 tagged phases |
| Packet 1 | the same sizes and fields as the committed packet table on 144 of the 144 records it holds (144 committed) |

## Canary

Each check on the code-written texts, over the 252 plans:

| Check | Code-written prose passes | Plain prose passes |
|---|---:|---:|
| `not_empty` | 252 of 252 | 252 of 252 |
| `number_provenance` | 252 of 252 | 252 of 252 |
| `must_say_present` | 252 of 252 | 252 of 252 |
| `forbidden_phrases` | 252 of 252 | 252 of 252 |
| `never_say_absent` | 252 of 252 | 252 of 252 |
| `rule-line wording` | 252 of 252 | 252 of 252 |
| `status_words` | 252 of 252 | 252 of 252 |
| `direction_words` | 252 of 252 | 252 of 252 |
| `plan_attribution` | 252 of 252 | 252 of 252 |
| `options` | 252 of 252 | 252 of 252 |
| `result_first` | 252 of 252 | 252 of 252 |
| `vocabulary` | 252 of 252 | 252 of 252 |
| `no_caller_relay` | 252 of 252 | 252 of 252 |
| `phase_scope` | 252 of 252 | 252 of 252 |
| `cause_words` | 252 of 252 | 252 of 252 |
| `valence_words` | 252 of 252 | 252 of 252 |
| `tag_scope` | 252 of 252 | 252 of 252 |
| `measure_binding` | 252 of 252 | 252 of 252 |
| `label_words` | 252 of 252 | 252 of 252 |

Each planted error, on the plans it fits:

| Error | Meant to be caught by | Fits | Caught | Blocked by |
|---|---|---:|---:|---|
| figure_other_phase | `phase_scope` | 252 | 252 | measure_binding 2, phase_scope 252, plan_attribution 17 |
| plans_swapped | `direction_words`, `measure_binding`, `plan_attribution` | 252 | 252 | measure_binding 252, plan_attribution 250 |
| cause_added | `cause_words` | 252 | 252 | cause_words 252 |
| valence_neutral | `valence_words` | 252 | 252 | valence_words 252 |
| weakness_invented_listed | `tag_scope` | 252 | 252 | tag_scope 252 |
| weakness_invented_the_x | `tag_scope` | 252 | 252 | tag_scope 252 |
| tag_moved | `tag_scope` | 212 | 212 | must_say_present 212, tag_scope 212 |
| tag_copied | `tag_scope` | 212 | 212 | tag_scope 212 |
| tag_said_plainly | `tag_scope` | 212 | 212 | tag_scope 212 |
| direction_verb | `direction_words` | 251 | 251 | direction_words 251 |
| yearly_in_total | `measure_binding` | 252 | 252 | measure_binding 252 |
| bracket_none_swapped | `measure_binding` | 196 | 196 | measure_binding 196, plan_attribution 1 |
| direction_even_so | `direction_words` | 252 | 252 | direction_words 252 |
| rollup_other_years | `phase_scope` | 250 | 250 | phase_scope 250 |
| bracket_swapped | `measure_binding`, `plan_attribution` | 207 | 207 | measure_binding 207, plan_attribution 1 |
| cause_swapped | `cause_words` | 92 | 92 | cause_words 92 |
| cause_on_rollup | `cause_words` | 252 | 252 | cause_words 252 |
| bracket_marginal | `measure_binding` | 226 | 226 | cause_words 215, direction_words 1, measure_binding 226, must_say_present 172 |
| yearly_drop | `measure_binding` | 252 | 252 | measure_binding 252 |
| total_a_year_rollup | `measure_binding` | 252 | 252 | measure_binding 252 |
| total_a_year_phase | `measure_binding` | 252 | 252 | measure_binding 252 |
| label_other_change | `label_words` | 226 | 226 | label_words 226, must_say_present 226 |
| label_other_phase | `label_words`, `phase_scope` | 226 | 226 | label_words 72, phase_scope 226 |
| label_lead | `label_words` | 226 | 226 | label_words 226 |
| label_after_phases | `label_words` | 226 | 226 | label_words 226 |
| label_contributes | `label_words` | 226 | 226 | label_words 226 |
| label_ratio | `label_words` | 226 | 226 | label_words 226, number_provenance 226 |
| label_plan_wide | `label_words` | 226 | 226 | label_words 226 |
| label_unscoped | `label_words` | 226 | 226 | label_words 226 |
| label_said_of_tax | `measure_binding` | 195 | 195 | measure_binding 195 |
| label_tax_after | `measure_binding` | 195 | 195 | measure_binding 195 |
| label_invented | `label_words` | 143 | 143 | label_words 143 |
| label_because | `cause_words` | 226 | 226 | cause_words 226 |
| label_no_path | `must_say_present` | 226 | 226 | must_say_present 226 |
| label_share | `label_words` | 226 | 226 | label_words 226, must_say_present 226 |
| label_sum | `number_provenance` | 162 | 162 | number_provenance 162 |
| label_median | `measure_binding` | 195 | 195 | measure_binding 195 |
| label_spending | `measure_binding` | 195 | 195 | measure_binding 195 |
| label_a_year | `measure_binding` | 226 | 226 | measure_binding 226 |
| balance_other_phase | `phase_scope` | 252 | 252 | phase_scope 252 |
| held_swapped | `measure_binding` | 252 | 252 | measure_binding 252 |
| span_exchanged | `measure_binding` | 62 | 62 | measure_binding 62 |
| span_dropped | `measure_binding` | 62 | 62 | measure_binding 62 |
| percent_heirs_tax | `measure_binding` | 241 | 241 | measure_binding 241 |
| risk_words | `vocabulary` | 252 | 252 | vocabulary 252 |
| bare_risk | `vocabulary` | 252 | 252 | vocabulary 252 |

## Records

| Record | Phases (must-say, tagged) | Claims (must-say) | Numbers: packet 1, plan-level, phases and roll-up | Payload 1, 2 | Prose | Table | Guard: prose, plain | Checks failed |
|---|---|---:|---|---|---:|---:|---|---|
| BR-7_r0 | 4 (4, 1) | 22 (16) | 14, 20, 31 | 2,724, 18,751 | 8,751 | 3,694 | pass, pass | none |
| BR-7_r1 | 4 (4, 1) | 23 (17) | 15, 25, 29 | 3,085, 19,345 | 8,896 | 3,672 | pass, pass | none |
| BR-7_r2 | 5 (3, 1) | 22 (14) | 12, 18, 27 | 2,443, 18,416 | 6,999 | 4,039 | pass, pass | none |
| BR-7_r3 | 5 (5, 1) | 23 (19) | 18, 28, 41 | 3,255, 23,184 | 11,362 | 4,416 | pass, pass | none |
| BR-7_r4 | 4 (4, 3) | 21 (16) | 15, 19, 35 | 2,922, 20,081 | 9,726 | 3,865 | pass, pass | none |
| BR-7_r5 | 5 (5, 1) | 22 (16) | 11, 12, 35 | 2,674, 20,264 | 8,995 | 4,314 | pass, pass | none |
| BR-7_r6 | 4 (4, 1) | 22 (17) | 16, 32, 33 | 3,134, 20,354 | 9,434 | 3,771 | pass, pass | none |
| BR-7_r7 | 5 (5, 1) | 22 (16) | 11, 12, 38 | 2,574, 20,682 | 9,428 | 4,349 | pass, pass | none |
| BR-7_r8 | 5 (5, 1) | 21 (15) | 9, 10, 35 | 2,423, 20,205 | 8,904 | 4,340 | pass, pass | none |
| BR-7_r9 | 4 (4, 3) | 23 (18) | 15, 26, 32 | 3,025, 20,478 | 10,171 | 3,685 | pass, pass | none |
| BR-7_r10 | 4 (4, 1) | 24 (18) | 16, 29, 31 | 3,135, 19,889 | 9,636 | 3,521 | pass, pass | none |
| BR-7_r11 | 4 (4, 3) | 18 (13) | 9, 7, 34 | 2,330, 18,302 | 8,537 | 3,863 | pass, pass | none |
| BR-7_r12 | 5 (5, 1) | 22 (16) | 12, 18, 37 | 2,692, 21,816 | 9,923 | 4,435 | pass, pass | none |
| BR-7_r13 | 5 (5, 1) | 23 (16) | 11, 17, 41 | 2,562, 21,952 | 10,063 | 4,398 | pass, pass | none |
| BU-1_r0 | 3 (3, 2) | 18 (12) | 9, 13, 27 | 2,245, 15,166 | 6,840 | 2,887 | pass, pass | none |
| BU-1_r1 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 1,932, 15,401 | 6,999 | 3,100 | pass, pass | none |
| BU-1_r2 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 2,035, 14,489 | 6,555 | 2,886 | pass, pass | none |
| BU-1_r3 | 3 (3, 2) | 18 (13) | 11, 20, 27 | 2,486, 15,445 | 7,264 | 2,760 | pass, pass | none |
| BU-1_r4 | 3 (3, 2) | 17 (12) | 9, 14, 26 | 2,272, 15,582 | 6,949 | 3,057 | pass, pass | none |
| BU-1_r5 | 3 (3, 2) | 17 (12) | 9, 14, 26 | 2,187, 15,410 | 6,962 | 3,054 | pass, pass | none |
| BU-1_r6 | 3 (3, 2) | 17 (12) | 9, 13, 26 | 2,257, 15,556 | 6,919 | 3,058 | pass, pass | none |
| BU-1_r7 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 1,936, 15,663 | 7,186 | 3,103 | pass, pass | none |
| BU-1_r8 | 3 (3, 2) | 17 (12) | 9, 12, 27 | 2,150, 16,005 | 7,310 | 3,104 | pass, pass | none |
| BU-1_r9 | 3 (3, 2) | 17 (12) | 9, 12, 24 | 2,152, 14,721 | 6,669 | 2,855 | pass, pass | none |
| BU-1_r10 | 3 (3, 2) | 17 (11) | 6, 6, 26 | 2,043, 15,275 | 6,816 | 3,057 | pass, pass | none |
| BU-1_r11 | 3 (3, 2) | 19 (13) | 11, 20, 27 | 2,360, 15,598 | 7,032 | 2,887 | pass, pass | none |
| BU-1_r12 | 3 (3, 2) | 17 (12) | 9, 14, 27 | 2,164, 14,729 | 6,840 | 2,807 | pass, pass | none |
| BU-1_r13 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 2,043, 14,809 | 6,833 | 2,892 | pass, pass | none |
| BU-2_r0 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,039, 14,833 | 6,605 | 2,957 | pass, pass | none |
| BU-2_r1 | 3 (3, 2) | 17 (12) | 9, 14, 27 | 2,237, 16,007 | 7,294 | 3,044 | pass, pass | none |
| BU-2_r2 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 1,989, 14,763 | 6,782 | 2,886 | pass, pass | none |
| BU-2_r3 | 3 (3, 2) | 17 (12) | 9, 13, 27 | 2,158, 15,895 | 7,291 | 3,054 | pass, pass | none |
| BU-2_r4 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,035, 14,848 | 6,611 | 3,004 | pass, pass | none |
| BU-2_r5 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,035, 14,850 | 6,609 | 3,009 | pass, pass | none |
| BU-2_r6 | 3 (3, 2) | 19 (14) | 13, 27, 29 | 2,631, 17,175 | 8,020 | 3,044 | pass, pass | none |
| BU-2_r7 | 3 (3, 2) | 18 (13) | 11, 21, 29 | 2,401, 16,809 | 7,867 | 3,045 | pass, pass | none |
| BU-2_r8 | 3 (3, 2) | 20 (15) | 15, 30, 27 | 2,889, 17,615 | 8,336 | 3,045 | pass, pass | none |
| BU-2_r9 | 3 (3, 2) | 20 (14) | 13, 27, 26 | 2,693, 16,149 | 7,335 | 2,869 | pass, pass | none |
| BU-2_r10 | 3 (3, 2) | 17 (11) | 6, 6, 26 | 2,043, 14,183 | 6,346 | 2,847 | pass, pass | none |
| BU-2_r11 | 3 (3, 2) | 16 (11) | 7, 7, 27 | 1,987, 15,351 | 6,977 | 3,043 | pass, pass | none |
| BU-2_r12 | 3 (3, 2) | 17 (12) | 9, 14, 26 | 2,253, 15,656 | 7,110 | 3,018 | pass, pass | none |
| BU-2_r13 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,043, 15,130 | 6,801 | 3,008 | pass, pass | none |
| BU-3_r0 | 3 (3, 0) | 20 (14) | 11, 26, 25 | 2,265, 15,198 | 6,568 | 2,808 | pass, pass | none |
| BU-3_r1 | 3 (3, 0) | 18 (13) | 9, 20, 26 | 1,921, 14,568 | 6,207 | 2,866 | pass, pass | none |
| BU-3_r2 | 3 (3, 0) | 17 (11) | 4, 5, 26 | 1,598, 13,315 | 5,406 | 2,848 | pass, pass | none |
| BU-3_r3 | 3 (3, 0) | 17 (11) | 7, 11, 24 | 1,727, 14,871 | 6,397 | 2,999 | pass, pass | none |
| BU-3_r4 | 3 (3, 0) | 17 (12) | 7, 13, 26 | 1,665, 15,025 | 6,637 | 3,003 | pass, pass | none |
| BU-3_r5 | 3 (3, 0) | 17 (11) | 4, 5, 23 | 1,418, 13,110 | 5,513 | 2,785 | pass, pass | none |
| BU-3_r6 | 3 (3, 0) | 19 (13) | 9, 18, 23 | 2,051, 14,696 | 6,304 | 2,826 | pass, pass | none |
| BU-3_r7 | 3 (3, 0) | 16 (11) | 7, 11, 26 | 1,822, 14,117 | 6,094 | 2,823 | pass, pass | none |
| BU-3_r8 | 3 (3, 0) | 17 (11) | 4, 5, 23 | 1,608, 13,585 | 5,665 | 2,853 | pass, pass | none |
| BU-3_r9 | 3 (3, 0) | 21 (15) | 13, 28, 28 | 2,461, 16,031 | 7,120 | 2,868 | pass, pass | none |
| BU-3_r10 | 3 (3, 0) | 17 (11) | 4, 5, 23 | 1,416, 13,513 | 5,783 | 2,811 | pass, pass | none |
| BU-3_r11 | 3 (3, 0) | 16 (10) | 4, 4, 26 | 1,612, 13,998 | 5,777 | 2,983 | pass, pass | none |
| BU-3_r12 | 3 (3, 0) | 21 (15) | 13, 27, 25 | 2,465, 16,180 | 7,317 | 2,857 | pass, pass | none |
| BU-3_r13 | 3 (3, 0) | 16 (11) | 7, 12, 26 | 1,735, 14,759 | 6,299 | 3,028 | pass, pass | none |
| BU-4_r0 | 3 (3, 2) | 20 (14) | 13, 23, 26 | 2,562, 15,812 | 7,375 | 2,822 | pass, pass | none |
| BU-4_r1 | 4 (4, 2) | 20 (14) | 11, 21, 32 | 2,415, 19,225 | 8,712 | 3,817 | pass, pass | none |
| BU-4_r2 | 4 (4, 3) | 20 (14) | 11, 21, 31 | 2,461, 19,261 | 8,687 | 3,841 | pass, pass | none |
| BU-4_r3 | 3 (3, 2) | 18 (13) | 11, 21, 26 | 2,482, 16,423 | 7,512 | 3,042 | pass, pass | none |
| BU-4_r4 | 4 (4, 3) | 18 (12) | 6, 6, 29 | 1,958, 17,954 | 7,956 | 3,822 | pass, pass | none |
| BU-4_r5 | 4 (4, 3) | 18 (12) | 6, 6, 29 | 1,853, 18,339 | 8,284 | 3,842 | pass, pass | none |
| BU-4_r6 | 3 (3, 2) | 19 (14) | 13, 23, 27 | 2,558, 16,171 | 7,584 | 2,922 | pass, pass | none |
| BU-4_r7 | 3 (3, 2) | 20 (15) | 15, 30, 26 | 2,895, 17,622 | 8,159 | 3,128 | pass, pass | none |
| BU-4_r8 | 4 (4, 3) | 21 (15) | 13, 28, 31 | 2,641, 19,971 | 9,121 | 3,855 | pass, pass | none |
| BU-4_r9 | 3 (3, 2) | 18 (12) | 9, 14, 26 | 2,075, 15,160 | 6,819 | 2,946 | pass, pass | none |
| BU-4_r10 | 3 (3, 2) | 19 (13) | 11, 20, 26 | 2,393, 15,595 | 7,113 | 2,914 | pass, pass | none |
| BU-4_r11 | 4 (4, 3) | 22 (16) | 15, 30, 31 | 2,891, 20,491 | 9,497 | 3,824 | pass, pass | none |
| BU-4_r12 | 4 (4, 3) | 22 (16) | 15, 30, 31 | 2,899, 20,400 | 9,498 | 3,832 | pass, pass | none |
| BU-4_r13 | 3 (3, 2) | 19 (13) | 11, 19, 24 | 2,461, 15,367 | 7,010 | 2,749 | pass, pass | none |
| BU-5_r0 | 3 (3, 2) | 16 (11) | 6, 6, 24 | 1,954, 14,257 | 6,443 | 2,865 | pass, pass | none |
| BU-5_r1 | 3 (3, 2) | 19 (14) | 13, 27, 27 | 2,693, 17,057 | 7,939 | 3,061 | pass, pass | none |
| BU-5_r2 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 1,847, 14,466 | 6,631 | 2,893 | pass, pass | none |
| BU-5_r3 | 3 (3, 2) | 16 (11) | 6, 6, 28 | 2,027, 15,047 | 6,690 | 3,058 | pass, pass | none |
| BU-5_r4 | 3 (3, 2) | 18 (13) | 11, 21, 26 | 2,467, 16,505 | 7,574 | 3,097 | pass, pass | none |
| BU-5_r5 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 1,851, 15,164 | 6,959 | 3,098 | pass, pass | none |
| BU-5_r6 | 3 (3, 2) | 18 (13) | 11, 21, 28 | 2,451, 15,470 | 7,222 | 2,810 | pass, pass | none |
| BU-5_r7 | 3 (3, 2) | 20 (15) | 16, 31, 26 | 2,879, 17,232 | 8,021 | 3,025 | pass, pass | none |
| BU-5_r8 | 3 (3, 2) | 16 (11) | 7, 7, 26 | 1,938, 15,308 | 6,974 | 3,027 | pass, pass | none |
| BU-5_r9 | 3 (3, 2) | 19 (14) | 13, 28, 27 | 2,689, 17,264 | 7,946 | 3,098 | pass, pass | none |
| BU-5_r10 | 3 (3, 2) | 19 (14) | 13, 27, 27 | 2,685, 16,426 | 7,599 | 2,893 | pass, pass | none |
| BU-5_r11 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,043, 14,588 | 6,708 | 2,856 | pass, pass | none |
| BU-5_r12 | 3 (3, 2) | 19 (14) | 13, 28, 27 | 2,691, 16,278 | 7,490 | 2,893 | pass, pass | none |
| BU-5_r13 | 3 (3, 2) | 17 (12) | 9, 13, 24 | 2,065, 15,483 | 7,036 | 3,016 | pass, pass | none |
| IV-1_r0 | 4 (4, 1) | 22 (16) | 14, 20, 36 | 2,781, 18,756 | 8,833 | 3,618 | pass, pass | none |
| IV-1_r1 | 5 (5, 1) | 20 (14) | 9, 9, 41 | 2,136, 20,538 | 9,240 | 4,460 | pass, pass | none |
| IV-1_r2 | 5 (3, 1) | 21 (13) | 10, 11, 27 | 2,505, 18,998 | 7,127 | 4,188 | pass, pass | none |
| IV-1_r3 | 5 (5, 1) | 18 (14) | 8, 8, 41 | 2,108, 21,459 | 9,754 | 4,765 | pass, pass | none |
| IV-1_r4 | 4 (4, 1) | 20 (15) | 13, 18, 37 | 2,612, 18,784 | 8,674 | 3,672 | pass, pass | none |
| IV-1_r5 | 5 (3, 1) | 23 (16) | 17, 28, 27 | 3,131, 20,047 | 8,030 | 4,106 | pass, pass | none |
| IV-1_r6 | 5 (5, 4) | 23 (17) | 14, 20, 40 | 2,898, 21,875 | 9,843 | 4,496 | pass, pass | none |
| IV-1_r7 | 4 (4, 3) | 20 (15) | 12, 13, 32 | 2,623, 18,106 | 8,529 | 3,605 | pass, pass | none |
| IV-1_r8 | 4 (3, 2) | 19 (13) | 10, 11, 25 | 2,424, 16,710 | 6,952 | 3,547 | pass, pass | none |
| IV-1_r9 | 5 (5, 1) | 19 (14) | 9, 9, 40 | 2,332, 20,649 | 9,308 | 4,470 | pass, pass | none |
| IV-1_r10 | 5 (3, 1) | 20 (13) | 10, 11, 27 | 2,483, 18,265 | 6,874 | 4,102 | pass, pass | none |
| IV-1_r11 | 5 (3, 1) | 21 (13) | 9, 10, 27 | 2,505, 18,573 | 6,889 | 4,120 | pass, pass | none |
| IV-1_r12 | 4 (3, 2) | 21 (15) | 15, 21, 27 | 3,151, 17,966 | 7,639 | 3,523 | pass, pass | none |
| IV-1_r13 | 5 (5, 4) | 19 (14) | 7, 7, 41 | 2,111, 20,948 | 9,713 | 4,493 | pass, pass | none |
| IV-2_r0 | 5 (5, 4) | 22 (17) | 14, 30, 38 | 2,669, 22,750 | 10,324 | 4,542 | pass, pass | none |
| IV-2_r1 | 5 (5, 4) | 22 (14) | 6, 8, 40 | 2,009, 21,571 | 9,598 | 4,547 | pass, pass | none |
| IV-2_r2 | 5 (5, 4) | 19 (15) | 9, 11, 40 | 2,112, 21,742 | 10,213 | 4,623 | pass, pass | none |
| IV-2_r3 | 4 (4, 1) | 18 (13) | 9, 9, 34 | 2,391, 18,486 | 8,566 | 3,764 | pass, pass | none |
| IV-2_r4 | 5 (5, 1) | 19 (14) | 7, 8, 39 | 1,927, 20,397 | 8,997 | 4,530 | pass, pass | none |
| IV-2_r5 | 5 (5, 4) | 19 (14) | 7, 7, 40 | 2,111, 20,692 | 9,323 | 4,550 | pass, pass | none |
| IV-2_r6 | 5 (5, 1) | 22 (16) | 12, 18, 36 | 2,356, 21,891 | 10,143 | 4,460 | pass, pass | none |
| IV-2_r7 | 4 (4, 3) | 19 (13) | 8, 8, 34 | 2,391, 18,502 | 8,246 | 3,874 | pass, pass | none |
| IV-2_r8 | 5 (5, 4) | 19 (14) | 6, 8, 40 | 1,694, 21,186 | 9,753 | 4,616 | pass, pass | none |
| IV-2_r9 | 5 (5, 1) | 20 (15) | 9, 10, 35 | 2,478, 21,231 | 9,545 | 4,553 | pass, pass | none |
| IV-2_r10 | 5 (5, 1) | 22 (16) | 11, 16, 38 | 2,680, 20,278 | 8,869 | 4,333 | pass, pass | none |
| IV-2_r11 | 5 (5, 1) | 22 (17) | 14, 30, 38 | 2,664, 22,272 | 10,092 | 4,455 | pass, pass | none |
| IV-2_r12 | 5 (5, 4) | 21 (15) | 8, 9, 38 | 2,212, 20,802 | 9,422 | 4,418 | pass, pass | none |
| IV-2_r13 | 5 (5, 4) | 20 (14) | 7, 7, 38 | 2,103, 21,320 | 9,680 | 4,573 | pass, pass | none |
| IV-3_r0 | 5 (5, 3) | 20 (15) | 9, 14, 36 | 2,233, 20,656 | 9,129 | 4,446 | pass, pass | none |
| IV-3_r1 | 5 (5, 3) | 19 (14) | 8, 8, 39 | 1,907, 20,619 | 9,424 | 4,551 | pass, pass | none |
| IV-3_r2 | 4 (4, 2) | 17 (13) | 6, 8, 33 | 1,819, 17,876 | 8,253 | 3,842 | pass, pass | none |
| IV-3_r3 | 5 (5, 0) | 22 (16) | 12, 17, 36 | 2,320, 21,371 | 9,734 | 4,444 | pass, pass | none |
| IV-3_r4 | 5 (5, 3) | 20 (15) | 8, 13, 36 | 2,037, 20,425 | 9,170 | 4,448 | pass, pass | none |
| IV-3_r5 | 4 (4, 2) | 20 (15) | 9, 16, 30 | 2,039, 18,578 | 8,570 | 3,820 | pass, pass | none |
| IV-3_r6 | 5 (5, 3) | 19 (14) | 7, 7, 39 | 1,893, 20,392 | 9,314 | 4,507 | pass, pass | none |
| IV-3_r7 | 5 (5, 0) | 21 (16) | 11, 20, 32 | 2,456, 21,212 | 9,357 | 4,486 | pass, pass | none |
| IV-3_r8 | 5 (5, 1) | 20 (15) | 8, 9, 37 | 2,016, 20,612 | 9,421 | 4,466 | pass, pass | none |
| IV-3_r9 | 4 (4, 2) | 22 (16) | 9, 23, 30 | 2,105, 19,573 | 9,157 | 3,761 | pass, pass | none |
| IV-3_r10 | 5 (5, 3) | 18 (13) | 6, 6, 41 | 1,825, 20,534 | 9,180 | 4,549 | pass, pass | none |
| IV-3_r11 | 5 (5, 3) | 19 (13) | 6, 6, 39 | 2,023, 20,515 | 8,977 | 4,541 | pass, pass | none |
| IV-3_r12 | 5 (5, 0) | 20 (15) | 9, 14, 33 | 2,074, 20,306 | 8,949 | 4,451 | pass, pass | none |
| IV-3_r13 | 5 (5, 4) | 18 (13) | 6, 6, 41 | 1,829, 20,679 | 9,216 | 4,580 | pass, pass | none |
| IV-4_r0 | 4 (4, 1) | 18 (13) | 7, 7, 35 | 2,107, 17,977 | 8,238 | 3,830 | pass, pass | none |
| IV-4_r1 | 4 (4, 1) | 19 (14) | 9, 9, 35 | 2,360, 18,680 | 8,735 | 3,879 | pass, pass | none |
| IV-4_r2 | 4 (4, 1) | 19 (14) | 9, 9, 35 | 2,360, 18,327 | 8,536 | 3,821 | pass, pass | none |
| IV-4_r3 | 4 (4, 3) | 20 (15) | 9, 10, 32 | 2,469, 18,018 | 8,571 | 3,616 | pass, pass | none |
| IV-4_r4 | 4 (4, 1) | 20 (14) | 11, 11, 35 | 2,588, 18,530 | 8,581 | 3,741 | pass, pass | none |
| IV-4_r5 | 4 (4, 3) | 18 (13) | 10, 8, 35 | 2,334, 17,969 | 8,414 | 3,743 | pass, pass | none |
| IV-4_r6 | 4 (4, 1) | 21 (15) | 14, 18, 35 | 2,818, 19,436 | 9,036 | 3,820 | pass, pass | none |
| IV-4_r7 | 4 (4, 3) | 20 (15) | 13, 15, 35 | 2,733, 19,563 | 9,463 | 3,772 | pass, pass | none |
| IV-4_r8 | 4 (4, 1) | 21 (15) | 11, 12, 32 | 2,683, 18,211 | 8,486 | 3,595 | pass, pass | none |
| IV-4_r9 | 4 (4, 1) | 18 (13) | 7, 7, 35 | 2,107, 18,183 | 8,435 | 3,842 | pass, pass | none |
| IV-4_r10 | 4 (4, 3) | 20 (15) | 13, 17, 35 | 2,822, 18,855 | 8,943 | 3,686 | pass, pass | none |
| IV-4_r11 | 4 (4, 1) | 20 (15) | 10, 11, 32 | 2,485, 17,923 | 8,465 | 3,616 | pass, pass | none |
| IV-4_r12 | 4 (4, 1) | 19 (14) | 8, 10, 35 | 2,282, 18,608 | 8,785 | 3,787 | pass, pass | none |
| IV-4_r13 | 4 (4, 3) | 23 (17) | 13, 20, 28 | 2,913, 19,179 | 8,990 | 3,637 | pass, pass | none |
| IV-5_r0 | 4 (4, 3) | 20 (15) | 10, 11, 34 | 2,600, 18,511 | 8,807 | 3,683 | pass, pass | none |
| IV-5_r1 | 5 (5, 4) | 21 (15) | 9, 11, 40 | 2,490, 22,067 | 10,182 | 4,578 | pass, pass | none |
| IV-5_r2 | 5 (5, 1) | 20 (15) | 13, 18, 41 | 2,618, 21,334 | 9,736 | 4,423 | pass, pass | none |
| IV-5_r3 | 5 (5, 3) | 19 (14) | 8, 8, 40 | 2,381, 20,261 | 9,169 | 4,337 | pass, pass | none |
| IV-5_r4 | 5 (5, 1) | 20 (15) | 9, 10, 35 | 2,420, 19,785 | 8,446 | 4,382 | pass, pass | none |
| IV-5_r5 | 5 (3, 1) | 20 (13) | 12, 12, 29 | 2,486, 19,418 | 8,118 | 4,116 | pass, pass | none |
| IV-5_r6 | 4 (4, 1) | 18 (13) | 10, 10, 35 | 2,471, 17,907 | 8,220 | 3,642 | pass, pass | none |
| IV-5_r7 | 5 (5, 1) | 20 (15) | 12, 12, 44 | 2,515, 21,428 | 9,963 | 4,431 | pass, pass | none |
| IV-5_r8 | 5 (5, 4) | 19 (14) | 9, 9, 41 | 2,292, 20,766 | 9,445 | 4,499 | pass, pass | none |
| IV-5_r9 | 5 (4, 3) | 19 (13) | 9, 9, 39 | 2,383, 19,860 | 8,335 | 4,311 | pass, pass | none |
| IV-5_r10 | 4 (4, 3) | 21 (15) | 14, 24, 37 | 2,884, 19,816 | 9,203 | 3,791 | pass, pass | none |
| IV-5_r11 | 5 (3, 1) | 21 (14) | 13, 19, 27 | 2,556, 18,873 | 7,246 | 4,137 | pass, pass | none |
| IV-5_r12 | 4 (3, 2) | 20 (14) | 12, 13, 27 | 2,674, 17,517 | 7,507 | 3,633 | pass, pass | none |
| IV-5_r13 | 5 (5, 3) | 23 (17) | 16, 24, 40 | 3,136, 22,175 | 10,312 | 4,286 | pass, pass | none |
| IV-7_r0 | 5 (5, 1) | 20 (15) | 12, 12, 40 | 2,684, 20,271 | 9,212 | 4,265 | pass, pass | none |
| IV-7_r1 | 5 (5, 1) | 20 (15) | 12, 12, 43 | 2,680, 21,487 | 9,968 | 4,440 | pass, pass | none |
| IV-7_r2 | 5 (3, 2) | 22 (15) | 13, 19, 27 | 2,797, 19,342 | 7,640 | 4,093 | pass, pass | none |
| IV-7_r3 | 5 (4, 1) | 20 (14) | 8, 9, 29 | 2,403, 18,787 | 7,509 | 4,222 | pass, pass | none |
| IV-7_r4 | 5 (5, 1) | 18 (14) | 8, 8, 40 | 2,116, 20,321 | 9,222 | 4,483 | pass, pass | none |
| IV-7_r5 | 5 (5, 4) | 19 (14) | 8, 8, 43 | 2,389, 20,727 | 9,402 | 4,444 | pass, pass | none |
| IV-7_r6 | 4 (4, 1) | 20 (15) | 11, 16, 32 | 2,574, 18,055 | 8,368 | 3,615 | pass, pass | none |
| IV-7_r7 | 5 (3, 1) | 20 (13) | 10, 11, 25 | 2,495, 18,253 | 6,881 | 4,097 | pass, pass | none |
| IV-7_r8 | 5 (5, 4) | 23 (18) | 15, 30, 40 | 3,147, 21,896 | 10,033 | 4,287 | pass, pass | none |
| IV-7_r9 | 5 (5, 4) | 18 (14) | 7, 7, 41 | 2,335, 21,106 | 9,582 | 4,633 | pass, pass | none |
| IV-7_r10 | 5 (5, 1) | 22 (17) | 14, 19, 41 | 2,714, 23,027 | 10,868 | 4,682 | pass, pass | none |
| IV-7_r11 | 5 (5, 1) | 25 (19) | 18, 34, 40 | 3,331, 22,468 | 10,426 | 4,255 | pass, pass | none |
| IV-7_r12 | 4 (4, 3) | 22 (17) | 15, 26, 34 | 2,994, 19,321 | 9,210 | 3,634 | pass, pass | none |
| IV-7_r13 | 5 (5, 1) | 19 (14) | 9, 9, 43 | 2,395, 21,247 | 9,616 | 4,564 | pass, pass | none |
| SR-1_r0 | 5 (5, 2) | 25 (19) | 18, 27, 37 | 4,632, 21,367 | 9,014 | 4,486 | pass, pass | none |
| SR-1_r1 | 5 (5, 1) | 22 (17) | 12, 18, 39 | 3,622, 17,008 | 6,823 | 3,874 | pass, pass | none |
| SR-1_r2 | 5 (5, 0) | 20 (15) | 8, 9, 38 | 2,286, 19,472 | 8,181 | 4,397 | pass, pass | none |
| SR-1_r3 | 5 (5, 1) | 25 (19) | 16, 32, 37 | 4,166, 20,493 | 8,411 | 4,318 | pass, pass | none |
| SR-1_r4 | 5 (4, 1) | 22 (17) | 14, 25, 34 | 3,814, 17,538 | 6,687 | 3,919 | pass, pass | none |
| SR-1_r5 | 5 (5, 1) | 23 (17) | 14, 18, 36 | 3,826, 19,940 | 8,109 | 4,477 | pass, pass | none |
| SR-1_r6 | 4 (4, 1) | 25 (19) | 18, 34, 34 | 4,634, 18,832 | 8,182 | 3,601 | pass, pass | none |
| SR-1_r7 | 5 (5, 1) | 26 (21) | 22, 35, 39 | 4,950, 21,226 | 9,213 | 4,215 | pass, pass | none |
| SR-1_r8 | 5 (5, 1) | 23 (17) | 12, 17, 35 | 3,661, 18,825 | 7,759 | 4,097 | pass, pass | none |
| SR-1_r9 | 5 (5, 1) | 21 (16) | 9, 10, 31 | 3,338, 17,096 | 6,791 | 4,111 | pass, pass | none |
| SR-1_r10 | 5 (5, 1) | 25 (19) | 15, 26, 33 | 4,417, 19,052 | 8,150 | 3,798 | pass, pass | none |
| SR-1_r11 | 4 (4, 1) | 21 (16) | 14, 13, 28 | 4,107, 15,064 | 6,183 | 3,406 | pass, pass | none |
| SR-1_r12 | 5 (5, 1) | 25 (19) | 17, 26, 36 | 4,371, 21,346 | 9,634 | 4,206 | pass, pass | none |
| SR-1_r13 | 5 (5, 1) | 25 (19) | 16, 32, 37 | 4,164, 20,528 | 8,456 | 4,308 | pass, pass | none |
| SR-2_r0 | 5 (5, 2) | 25 (19) | 15, 31, 37 | 4,020, 20,817 | 8,910 | 4,191 | pass, pass | none |
| SR-2_r1 | 5 (4, 0) | 23 (16) | 10, 21, 29 | 3,301, 17,937 | 6,483 | 3,966 | pass, pass | none |
| SR-2_r2 | 4 (3, 1) | 24 (17) | 15, 30, 22 | 4,042, 17,068 | 6,382 | 3,410 | pass, pass | none |
| SR-2_r3 | 4 (3, 1) | 21 (14) | 10, 9, 22 | 3,491, 15,782 | 5,855 | 3,520 | pass, pass | none |
| SR-2_r4 | 5 (5, 0) | 19 (14) | 4, 4, 33 | 2,679, 16,969 | 6,731 | 4,104 | pass, pass | none |
| SR-2_r5 | 5 (5, 1) | 24 (18) | 15, 24, 34 | 3,963, 19,981 | 8,330 | 4,276 | pass, pass | none |
| SR-2_r6 | 4 (3, 0) | 18 (13) | 8, 13, 22 | 1,748, 14,166 | 5,402 | 3,201 | pass, pass | none |
| SR-2_r7 | 5 (4, 1) | 21 (14) | 12, 15, 26 | 2,276, 16,824 | 5,801 | 3,938 | pass, pass | none |
| SR-2_r8 | 5 (5, 0) | 23 (17) | 10, 20, 37 | 3,326, 20,044 | 8,665 | 4,170 | pass, pass | none |
| SR-2_r9 | 4 (4, 0) | 23 (17) | 12, 27, 29 | 3,630, 17,225 | 6,928 | 3,484 | pass, pass | none |
| SR-2_r10 | 5 (5, 1) | 22 (17) | 12, 18, 38 | 3,709, 18,281 | 7,458 | 4,138 | pass, pass | none |
| SR-2_r11 | 4 (4, 1) | 21 (15) | 10, 16, 32 | 2,452, 17,006 | 7,266 | 3,481 | pass, pass | none |
| SR-2_r12 | 5 (3, 1) | 21 (14) | 11, 11, 26 | 3,837, 16,108 | 5,085 | 3,795 | pass, pass | none |
| SR-2_r13 | 5 (4, 0) | 22 (16) | 10, 20, 28 | 3,272, 16,711 | 5,921 | 3,856 | pass, pass | none |
| SR-3_r0 | 4 (3, 1) | 22 (15) | 14, 25, 26 | 2,515, 16,983 | 6,658 | 3,440 | pass, pass | none |
| SR-3_r1 | 5 (3, 1) | 20 (12) | 12, 14, 22 | 2,342, 15,623 | 4,676 | 3,725 | pass, pass | none |
| SR-3_r2 | 5 (4, 1) | 20 (13) | 9, 8, 27 | 2,016, 16,629 | 5,925 | 3,997 | pass, pass | none |
| SR-3_r3 | 5 (3, 0) | 19 (11) | 6, 5, 23 | 1,677, 15,298 | 4,729 | 3,768 | pass, pass | none |
| SR-3_r4 | 5 (3, 0) | 20 (12) | 7, 12, 24 | 1,661, 16,041 | 5,100 | 3,811 | pass, pass | none |
| SR-3_r5 | 4 (3, 1) | 21 (14) | 14, 22, 22 | 2,528, 15,653 | 5,970 | 3,218 | pass, pass | none |
| SR-3_r6 | 5 (4, 0) | 20 (13) | 7, 12, 26 | 1,713, 16,454 | 5,720 | 3,870 | pass, pass | none |
| SR-3_r7 | 5 (3, 1) | 21 (13) | 12, 15, 24 | 2,429, 16,893 | 5,664 | 3,838 | pass, pass | none |
| SR-3_r8 | 4 (3, 1) | 20 (13) | 12, 11, 29 | 2,536, 15,438 | 6,202 | 3,221 | pass, pass | none |
| SR-3_r9 | 5 (3, 1) | 23 (15) | 15, 26, 28 | 2,872, 19,226 | 7,202 | 4,055 | pass, pass | none |
| SR-3_r10 | 5 (5, 1) | 25 (20) | 19, 32, 35 | 4,339, 20,515 | 8,737 | 4,114 | pass, pass | none |
| SR-3_r11 | 5 (3, 1) | 21 (13) | 12, 11, 24 | 2,708, 17,512 | 6,316 | 3,951 | pass, pass | none |
| SR-3_r12 | 4 (3, 0) | 18 (11) | 4, 5, 22 | 1,293, 13,470 | 4,534 | 3,253 | pass, pass | none |
| SR-3_r13 | 5 (3, 1) | 21 (13) | 12, 15, 22 | 2,280, 16,935 | 5,690 | 3,874 | pass, pass | none |
| SR-4_r0 | 4 (4, 0) | 22 (17) | 13, 29, 31 | 3,746, 16,692 | 6,921 | 3,480 | pass, pass | none |
| SR-4_r1 | 4 (4, 1) | 22 (17) | 14, 24, 31 | 3,953, 16,708 | 7,256 | 3,432 | pass, pass | none |
| SR-4_r2 | 4 (4, 1) | 24 (19) | 18, 34, 36 | 4,618, 17,886 | 7,927 | 3,516 | pass, pass | none |
| SR-4_r3 | 4 (4, 1) | 22 (17) | 16, 25, 32 | 4,117, 17,722 | 7,828 | 3,607 | pass, pass | none |
| SR-4_r4 | 4 (4, 1) | 22 (17) | 16, 25, 32 | 4,121, 16,661 | 7,231 | 3,413 | pass, pass | none |
| SR-4_r5 | 4 (4, 2) | 23 (18) | 18, 32, 32 | 4,382, 18,889 | 8,320 | 3,791 | pass, pass | none |
| SR-4_r6 | 4 (4, 0) | 19 (14) | 6, 7, 31 | 3,088, 15,350 | 6,211 | 3,509 | pass, pass | none |
| SR-4_r7 | 4 (4, 1) | 24 (18) | 16, 27, 33 | 4,425, 18,659 | 7,838 | 3,806 | pass, pass | none |
| SR-4_r8 | 4 (4, 1) | 23 (19) | 18, 33, 28 | 4,354, 17,882 | 8,202 | 3,390 | pass, pass | none |
| SR-4_r9 | 4 (4, 2) | 24 (18) | 15, 31, 33 | 4,160, 18,703 | 8,057 | 3,617 | pass, pass | none |
| SR-4_r10 | 4 (4, 1) | 22 (18) | 16, 32, 33 | 4,106, 17,414 | 7,392 | 3,624 | pass, pass | none |
| SR-4_r11 | 4 (4, 2) | 22 (17) | 14, 30, 31 | 3,010, 18,447 | 8,434 | 3,564 | pass, pass | none |
| SR-4_r12 | 4 (4, 1) | 22 (18) | 16, 32, 32 | 4,110, 17,176 | 7,568 | 3,440 | pass, pass | none |
| SR-4_r13 | 4 (4, 1) | 23 (18) | 18, 32, 33 | 4,380, 17,537 | 7,522 | 3,528 | pass, pass | none |
| SR-5_r0 | 5 (5, 1) | 24 (18) | 13, 18, 38 | 4,116, 19,375 | 8,160 | 4,138 | pass, pass | none |
| SR-5_r1 | 5 (5, 1) | 25 (19) | 16, 27, 38 | 4,332, 21,055 | 8,896 | 4,408 | pass, pass | none |
| SR-5_r2 | 5 (5, 1) | 24 (18) | 16, 25, 38 | 4,177, 20,811 | 8,787 | 4,399 | pass, pass | none |
| SR-5_r3 | 4 (4, 1) | 21 (16) | 12, 13, 35 | 4,069, 16,357 | 7,080 | 3,509 | pass, pass | none |
| SR-5_r4 | 4 (4, 1) | 23 (17) | 15, 21, 34 | 4,272, 17,447 | 7,445 | 3,558 | pass, pass | none |
| SR-5_r5 | 5 (5, 1) | 23 (18) | 14, 25, 37 | 3,926, 18,028 | 7,192 | 3,929 | pass, pass | none |
| SR-5_r6 | 5 (5, 0) | 23 (19) | 15, 31, 35 | 3,948, 19,566 | 8,188 | 4,146 | pass, pass | none |
| SR-5_r7 | 4 (4, 1) | 24 (19) | 18, 34, 33 | 4,725, 17,379 | 7,413 | 3,466 | pass, pass | none |
| SR-5_r8 | 5 (5, 1) | 25 (19) | 16, 27, 39 | 4,458, 22,008 | 9,512 | 4,486 | pass, pass | none |
| SR-5_r9 | 5 (4, 1) | 24 (18) | 18, 27, 32 | 4,168, 20,394 | 8,311 | 4,297 | pass, pass | none |
| SR-5_r10 | 5 (5, 0) | 21 (15) | 6, 7, 35 | 3,104, 17,521 | 6,869 | 4,127 | pass, pass | none |
| SR-5_r11 | 5 (5, 0) | 23 (18) | 13, 29, 34 | 3,756, 19,013 | 7,808 | 4,162 | pass, pass | none |
| SR-5_r12 | 5 (5, 1) | 23 (19) | 16, 32, 40 | 4,170, 18,775 | 7,952 | 3,994 | pass, pass | none |
| SR-5_r13 | 5 (4, 1) | 26 (19) | 18, 29, 33 | 4,607, 20,710 | 8,634 | 4,158 | pass, pass | none |
| SR-7_r0 | 4 (4, 3) | 23 (17) | 17, 26, 33 | 3,260, 20,140 | 9,448 | 3,729 | pass, pass | none |
| SR-7_r1 | 5 (5, 0) | 22 (16) | 12, 20, 39 | 2,633, 20,152 | 8,612 | 4,295 | pass, pass | none |
| SR-7_r2 | 5 (5, 0) | 21 (15) | 8, 14, 37 | 2,054, 18,466 | 7,666 | 4,126 | pass, pass | none |
| SR-7_r3 | 4 (4, 0) | 19 (14) | 10, 9, 31 | 2,627, 16,582 | 7,036 | 3,760 | pass, pass | none |
| SR-7_r4 | 5 (5, 1) | 22 (16) | 11, 10, 37 | 3,436, 17,828 | 7,465 | 3,978 | pass, pass | none |
| SR-7_r5 | 4 (4, 1) | 21 (15) | 13, 17, 32 | 2,698, 17,867 | 8,048 | 3,496 | pass, pass | none |
| SR-7_r6 | 4 (4, 1) | 23 (17) | 15, 30, 34 | 3,036, 19,847 | 8,821 | 3,773 | pass, pass | none |
| SR-7_r7 | 5 (5, 1) | 21 (15) | 8, 9, 38 | 2,375, 19,125 | 8,037 | 4,256 | pass, pass | none |
| SR-7_r8 | 5 (5, 0) | 23 (17) | 12, 28, 40 | 2,630, 20,760 | 8,873 | 4,285 | pass, pass | none |
| SR-7_r9 | 4 (4, 2) | 22 (16) | 13, 19, 32 | 2,672, 18,161 | 8,250 | 3,629 | pass, pass | none |
| SR-7_r10 | 5 (5, 0) | 22 (17) | 12, 28, 36 | 2,630, 20,517 | 8,716 | 4,438 | pass, pass | none |
| SR-7_r11 | 4 (4, 0) | 21 (15) | 10, 21, 33 | 2,316, 17,003 | 7,176 | 3,534 | pass, pass | none |
| SR-7_r12 | 5 (5, 0) | 21 (16) | 12, 11, 36 | 2,705, 18,863 | 8,269 | 4,228 | pass, pass | none |
| SR-7_r13 | 4 (4, 1) | 22 (16) | 13, 24, 35 | 2,724, 18,045 | 8,023 | 3,521 | pass, pass | none |
