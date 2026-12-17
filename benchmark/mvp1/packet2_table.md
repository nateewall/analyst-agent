# Packet 2, its code-written reply and the phase table on each MVP1 record

Owl plans pinned to 2026-12-06; market set `loop-v0`; the interim weakness library; the scripted policy, so no model was called; packet 2 built beside packet 1 with the Owl replay's rule words and not served; written by `benchmark/mvp1/packet2_table.py`. Optimizer `owl-2026.11.19+adapter8` and simulator `owl-2026.11.19+adapter8+replay5-v0hb0hr20261210` (the manifest joins the two as its engine), scenario library `owl-placeholder-1`, weakness library `interim-0.4` (contract 0.5.0), prompts 0.3.1, guard policy `placeholder-2`, packet version 1.

How to read it:

- **Phases**: the phase claims, must-say when the phase changed, an impact moved, the RMD line moved or a line it covers (years short, paths funded) moved; else may-say. Tagged: phases that name a weakness.
- **Numbers the prose must hold**: every number in a must-say claim's anchors, and in the texts its required phrases must sit beside, which the guard's `must_say_present` requires; a span gives its two years. Packet 1 is what is sent today. Packet 2 is split into the plan-level claims (the headline, the need, what reads worse, the stress claims, the weaknesses, the disclosures) and those the phases and the roll-up add. Median / 90th percentile (nearest rank) / most, per plan.
- **Required phrases**: the phrases the must-say claims require near their labels (an impact, a basis, a tag's status, the base plan's order).
- **Sizes**: characters of the claims payload a model would be sent (each sayable claim's statement and figures), of the code-written prose (the must-say claims in code's words), of the phase table code prints, of the code-written reply (the prose, then the table) and of the plain prose (every sayable claim in code's words). Min / median / max.
- **Guard**: guard `placeholder-2`'s strict and lenient decisions on the code-written prose and the plain prose. Packet 2 is not served until step 6's guard `placeholder-3`; what fails here is its work list.
- **Leak scan**: the plain prose, the table and the reply hold no protected term and nothing the guard reads as stating a rule's line, and a tagged phase prints no single year's figure (a one-year span, the amount short in a single year, the year an account runs empty where it leaves one year on either side). Apart from it: the tagged phases where a reader could work out one year's taxable income from the bracket line (no taxable income in all but one year) and the average, which `tag_table`'s bound check covers.
- **Packet 1**: the sizes of packet 1's payload, code-written reply and plain render, and its fields (claims by kind and tag, the need, the options, what reads worse, each weakness's status and direction), against the committed `packet_table.json`, on the records it holds.

## Totals

| | |
|---|---|
| Records | 252: 252 answered, 0 handed off |
| Phases | 1,055: must-say 1,001, may-say 54; tagged 378. The design counted 998 must-say under the $500 floor |
| Claims | 5,170; per packet 16 / 20.0 / 27 (min / median / max) |
| Must-say claims | 3,706; per packet 10 / 15.0 / 21 |
| Claims by kind and tag | disclosure:may_say 478, disclosure:must_say 644, headline:must_say 252, metric_better:may_say 242, metric_same:may_say 172, metric_worse:must_say 80, need:must_say 252, options:may_say 53, paths:may_say 213, phase:may_say 54, phase:must_say 1,001, protected:never_say 252, recommendation:must_say 252, remaining_weaknesses:must_say 252, rollup:must_say 252, stress:must_say 288, weakness:must_say 433 |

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
| Payload characters, packet 2 | 8,995 / 13,059.0 / 16,749 |
| Code-written prose characters | 4,534 / 8,276.5 / 11,362 |
| Phase table characters | 2,749 / 3,793.0 / 4,765 |
| Code-written reply characters | 7,789 / 12,090.0 / 15,780 |
| Plain prose characters | 5,879 / 9,295.5 / 12,099 |
| Guard `placeholder-2` on the code-written prose | strict 251 of 252, lenient 251 of 252; checks failed: direction_words 1; records: IV-5_r4 |
| Guard `placeholder-2` on the plain prose | strict 251 of 252, lenient 251 of 252; checks failed: direction_words 1; records: IV-5_r4 |
| Leak scan | protected terms 0, a rule's line stated 0, single-year figures in a tagged phase 0 (on the 9 tagged phases that had one to show); a year a reader could work out from the bracket line, apart: 32 tagged phases |
| Packet 1 | the same sizes and fields as the committed packet table on 144 of the 144 records it holds (144 committed) |

## Records

| Record | Phases (must-say, tagged) | Claims (must-say) | Numbers: packet 1, plan-level, phases and roll-up | Payload 1, 2 | Prose | Table | Guard: prose, plain | Checks failed |
|---|---|---:|---|---|---:|---:|---|---|
| BR-7_r0 | 4 (4, 1) | 22 (16) | 14, 20, 31 | 2,724, 13,490 | 8,751 | 3,694 | pass, pass | none |
| BR-7_r1 | 4 (4, 1) | 23 (17) | 15, 25, 29 | 3,085, 13,896 | 8,896 | 3,672 | pass, pass | none |
| BR-7_r2 | 5 (3, 1) | 22 (14) | 12, 18, 27 | 2,443, 12,416 | 6,999 | 4,039 | pass, pass | none |
| BR-7_r3 | 5 (5, 1) | 23 (19) | 18, 28, 41 | 3,255, 16,570 | 11,362 | 4,416 | pass, pass | none |
| BR-7_r4 | 4 (4, 3) | 21 (16) | 15, 19, 35 | 2,922, 14,496 | 9,726 | 3,865 | pass, pass | none |
| BR-7_r5 | 5 (5, 1) | 22 (16) | 11, 12, 35 | 2,674, 14,276 | 8,995 | 4,314 | pass, pass | none |
| BR-7_r6 | 4 (4, 1) | 22 (17) | 16, 32, 33 | 3,134, 14,441 | 9,434 | 3,771 | pass, pass | none |
| BR-7_r7 | 5 (5, 1) | 22 (16) | 11, 12, 38 | 2,574, 14,676 | 9,428 | 4,349 | pass, pass | none |
| BR-7_r8 | 5 (5, 1) | 21 (15) | 9, 10, 35 | 2,423, 14,192 | 8,904 | 4,340 | pass, pass | none |
| BR-7_r9 | 4 (4, 3) | 23 (18) | 15, 26, 32 | 3,025, 14,995 | 10,171 | 3,685 | pass, pass | none |
| BR-7_r10 | 4 (4, 1) | 24 (18) | 16, 29, 31 | 3,135, 14,590 | 9,636 | 3,521 | pass, pass | none |
| BR-7_r11 | 4 (4, 3) | 18 (13) | 9, 7, 34 | 2,330, 12,989 | 8,537 | 3,863 | pass, pass | none |
| BR-7_r12 | 5 (5, 1) | 22 (16) | 12, 18, 37 | 2,692, 15,386 | 9,923 | 4,435 | pass, pass | none |
| BR-7_r13 | 5 (5, 1) | 23 (16) | 11, 17, 41 | 2,562, 15,586 | 10,063 | 4,398 | pass, pass | none |
| BU-1_r0 | 3 (3, 2) | 18 (12) | 9, 13, 27 | 2,245, 10,986 | 6,840 | 2,887 | pass, pass | none |
| BU-1_r1 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 1,932, 11,077 | 6,999 | 3,100 | pass, pass | none |
| BU-1_r2 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 2,035, 10,539 | 6,555 | 2,886 | pass, pass | none |
| BU-1_r3 | 3 (3, 2) | 18 (13) | 11, 20, 27 | 2,486, 11,234 | 7,264 | 2,760 | pass, pass | none |
| BU-1_r4 | 3 (3, 2) | 17 (12) | 9, 14, 26 | 2,272, 11,107 | 6,949 | 3,057 | pass, pass | none |
| BU-1_r5 | 3 (3, 2) | 17 (12) | 9, 14, 26 | 2,187, 10,936 | 6,962 | 3,054 | pass, pass | none |
| BU-1_r6 | 3 (3, 2) | 17 (12) | 9, 13, 26 | 2,257, 11,089 | 6,919 | 3,058 | pass, pass | none |
| BU-1_r7 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 1,936, 11,336 | 7,186 | 3,103 | pass, pass | none |
| BU-1_r8 | 3 (3, 2) | 17 (12) | 9, 12, 27 | 2,150, 11,451 | 7,310 | 3,104 | pass, pass | none |
| BU-1_r9 | 3 (3, 2) | 17 (12) | 9, 12, 24 | 2,152, 10,616 | 6,669 | 2,855 | pass, pass | none |
| BU-1_r10 | 3 (3, 2) | 17 (11) | 6, 6, 26 | 2,043, 11,033 | 6,816 | 3,057 | pass, pass | none |
| BU-1_r11 | 3 (3, 2) | 19 (13) | 11, 20, 27 | 2,360, 11,194 | 7,032 | 2,887 | pass, pass | none |
| BU-1_r12 | 3 (3, 2) | 17 (12) | 9, 14, 27 | 2,164, 10,681 | 6,840 | 2,807 | pass, pass | none |
| BU-1_r13 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 2,043, 10,853 | 6,833 | 2,892 | pass, pass | none |
| BU-2_r0 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,039, 10,719 | 6,605 | 2,957 | pass, pass | none |
| BU-2_r1 | 3 (3, 2) | 17 (12) | 9, 14, 27 | 2,237, 11,511 | 7,294 | 3,044 | pass, pass | none |
| BU-2_r2 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 1,989, 10,797 | 6,782 | 2,886 | pass, pass | none |
| BU-2_r3 | 3 (3, 2) | 17 (12) | 9, 13, 27 | 2,158, 11,417 | 7,291 | 3,054 | pass, pass | none |
| BU-2_r4 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,035, 10,687 | 6,611 | 3,004 | pass, pass | none |
| BU-2_r5 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,035, 10,687 | 6,609 | 3,009 | pass, pass | none |
| BU-2_r6 | 3 (3, 2) | 19 (14) | 13, 27, 29 | 2,631, 12,250 | 8,020 | 3,044 | pass, pass | none |
| BU-2_r7 | 3 (3, 2) | 18 (13) | 11, 21, 29 | 2,401, 12,117 | 7,867 | 3,045 | pass, pass | none |
| BU-2_r8 | 3 (3, 2) | 20 (15) | 15, 30, 27 | 2,889, 12,684 | 8,336 | 3,045 | pass, pass | none |
| BU-2_r9 | 3 (3, 2) | 20 (14) | 13, 27, 26 | 2,693, 11,566 | 7,335 | 2,869 | pass, pass | none |
| BU-2_r10 | 3 (3, 2) | 17 (11) | 6, 6, 26 | 2,043, 10,312 | 6,346 | 2,847 | pass, pass | none |
| BU-2_r11 | 3 (3, 2) | 16 (11) | 7, 7, 27 | 1,987, 11,085 | 6,977 | 3,043 | pass, pass | none |
| BU-2_r12 | 3 (3, 2) | 17 (12) | 9, 14, 26 | 2,253, 11,253 | 7,110 | 3,018 | pass, pass | none |
| BU-2_r13 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,043, 10,937 | 6,801 | 3,008 | pass, pass | none |
| BU-3_r0 | 3 (3, 0) | 20 (14) | 11, 26, 25 | 2,265, 10,702 | 6,568 | 2,808 | pass, pass | none |
| BU-3_r1 | 3 (3, 0) | 18 (13) | 9, 20, 26 | 1,921, 10,160 | 6,207 | 2,866 | pass, pass | none |
| BU-3_r2 | 3 (3, 0) | 17 (11) | 4, 5, 26 | 1,598, 9,434 | 5,406 | 2,848 | pass, pass | none |
| BU-3_r3 | 3 (3, 0) | 17 (11) | 7, 11, 24 | 1,727, 10,462 | 6,397 | 2,999 | pass, pass | none |
| BU-3_r4 | 3 (3, 0) | 17 (12) | 7, 13, 26 | 1,665, 10,602 | 6,637 | 3,003 | pass, pass | none |
| BU-3_r5 | 3 (3, 0) | 17 (11) | 4, 5, 23 | 1,418, 9,345 | 5,513 | 2,785 | pass, pass | none |
| BU-3_r6 | 3 (3, 0) | 19 (13) | 9, 18, 23 | 2,051, 10,400 | 6,304 | 2,826 | pass, pass | none |
| BU-3_r7 | 3 (3, 0) | 16 (11) | 7, 11, 26 | 1,822, 10,003 | 6,094 | 2,823 | pass, pass | none |
| BU-3_r8 | 3 (3, 0) | 17 (11) | 4, 5, 23 | 1,608, 9,695 | 5,665 | 2,853 | pass, pass | none |
| BU-3_r9 | 3 (3, 0) | 21 (15) | 13, 28, 28 | 2,461, 11,426 | 7,120 | 2,868 | pass, pass | none |
| BU-3_r10 | 3 (3, 0) | 17 (11) | 4, 5, 23 | 1,416, 9,668 | 5,783 | 2,811 | pass, pass | none |
| BU-3_r11 | 3 (3, 0) | 16 (10) | 4, 4, 26 | 1,612, 9,850 | 5,777 | 2,983 | pass, pass | none |
| BU-3_r12 | 3 (3, 0) | 21 (15) | 13, 27, 25 | 2,465, 11,588 | 7,317 | 2,857 | pass, pass | none |
| BU-3_r13 | 3 (3, 0) | 16 (11) | 7, 12, 26 | 1,735, 10,281 | 6,299 | 3,028 | pass, pass | none |
| BU-4_r0 | 3 (3, 2) | 20 (14) | 13, 23, 26 | 2,562, 11,538 | 7,375 | 2,822 | pass, pass | none |
| BU-4_r1 | 4 (4, 2) | 20 (14) | 11, 21, 32 | 2,415, 13,419 | 8,712 | 3,817 | pass, pass | none |
| BU-4_r2 | 4 (4, 3) | 20 (14) | 11, 21, 31 | 2,461, 13,444 | 8,687 | 3,841 | pass, pass | none |
| BU-4_r3 | 3 (3, 2) | 18 (13) | 11, 21, 26 | 2,482, 11,758 | 7,512 | 3,042 | pass, pass | none |
| BU-4_r4 | 4 (4, 3) | 18 (12) | 6, 6, 29 | 1,958, 12,610 | 7,956 | 3,822 | pass, pass | none |
| BU-4_r5 | 4 (4, 3) | 18 (12) | 6, 6, 29 | 1,853, 12,971 | 8,284 | 3,842 | pass, pass | none |
| BU-4_r6 | 3 (3, 2) | 19 (14) | 13, 23, 27 | 2,558, 11,723 | 7,584 | 2,922 | pass, pass | none |
| BU-4_r7 | 3 (3, 2) | 20 (15) | 15, 30, 26 | 2,895, 12,574 | 8,159 | 3,128 | pass, pass | none |
| BU-4_r8 | 4 (4, 3) | 21 (15) | 13, 28, 31 | 2,641, 13,901 | 9,121 | 3,855 | pass, pass | none |
| BU-4_r9 | 3 (3, 2) | 18 (12) | 9, 14, 26 | 2,075, 10,916 | 6,819 | 2,946 | pass, pass | none |
| BU-4_r10 | 3 (3, 2) | 19 (13) | 11, 20, 26 | 2,393, 11,232 | 7,113 | 2,914 | pass, pass | none |
| BU-4_r11 | 4 (4, 3) | 22 (16) | 15, 30, 31 | 2,891, 14,461 | 9,497 | 3,824 | pass, pass | none |
| BU-4_r12 | 4 (4, 3) | 22 (16) | 15, 30, 31 | 2,899, 14,358 | 9,498 | 3,832 | pass, pass | none |
| BU-4_r13 | 3 (3, 2) | 19 (13) | 11, 19, 24 | 2,461, 11,196 | 7,010 | 2,749 | pass, pass | none |
| BU-5_r0 | 3 (3, 2) | 16 (11) | 6, 6, 24 | 1,954, 10,363 | 6,443 | 2,865 | pass, pass | none |
| BU-5_r1 | 3 (3, 2) | 19 (14) | 13, 27, 27 | 2,693, 12,111 | 7,939 | 3,061 | pass, pass | none |
| BU-5_r2 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 1,847, 10,508 | 6,631 | 2,893 | pass, pass | none |
| BU-5_r3 | 3 (3, 2) | 16 (11) | 6, 6, 28 | 2,027, 10,801 | 6,690 | 3,058 | pass, pass | none |
| BU-5_r4 | 3 (3, 2) | 18 (13) | 11, 21, 26 | 2,467, 11,726 | 7,574 | 3,097 | pass, pass | none |
| BU-5_r5 | 3 (3, 2) | 16 (11) | 6, 6, 27 | 1,851, 10,843 | 6,959 | 3,098 | pass, pass | none |
| BU-5_r6 | 3 (3, 2) | 18 (13) | 11, 21, 28 | 2,451, 11,193 | 7,222 | 2,810 | pass, pass | none |
| BU-5_r7 | 3 (3, 2) | 20 (15) | 16, 31, 26 | 2,879, 12,348 | 8,021 | 3,025 | pass, pass | none |
| BU-5_r8 | 3 (3, 2) | 16 (11) | 7, 7, 26 | 1,938, 11,093 | 6,974 | 3,027 | pass, pass | none |
| BU-5_r9 | 3 (3, 2) | 19 (14) | 13, 28, 27 | 2,689, 12,250 | 7,946 | 3,098 | pass, pass | none |
| BU-5_r10 | 3 (3, 2) | 19 (14) | 13, 27, 27 | 2,685, 11,781 | 7,599 | 2,893 | pass, pass | none |
| BU-5_r11 | 3 (3, 2) | 16 (11) | 6, 6, 26 | 2,043, 10,708 | 6,708 | 2,856 | pass, pass | none |
| BU-5_r12 | 3 (3, 2) | 19 (14) | 13, 28, 27 | 2,691, 11,630 | 7,490 | 2,893 | pass, pass | none |
| BU-5_r13 | 3 (3, 2) | 17 (12) | 9, 13, 24 | 2,065, 11,050 | 7,036 | 3,016 | pass, pass | none |
| IV-1_r0 | 4 (4, 1) | 22 (16) | 14, 20, 36 | 2,781, 13,615 | 8,833 | 3,618 | pass, pass | none |
| IV-1_r1 | 5 (5, 1) | 20 (14) | 9, 9, 41 | 2,136, 14,280 | 9,240 | 4,460 | pass, pass | none |
| IV-1_r2 | 5 (3, 1) | 21 (13) | 10, 11, 27 | 2,505, 12,951 | 7,127 | 4,188 | pass, pass | none |
| IV-1_r3 | 5 (5, 1) | 18 (14) | 8, 8, 41 | 2,108, 14,731 | 9,754 | 4,765 | pass, pass | none |
| IV-1_r4 | 4 (4, 1) | 20 (15) | 13, 18, 37 | 2,612, 13,474 | 8,674 | 3,672 | pass, pass | none |
| IV-1_r5 | 5 (3, 1) | 23 (16) | 17, 28, 27 | 3,131, 13,716 | 8,030 | 4,106 | pass, pass | none |
| IV-1_r6 | 5 (5, 4) | 23 (17) | 14, 20, 40 | 2,898, 15,315 | 9,843 | 4,496 | pass, pass | none |
| IV-1_r7 | 4 (4, 3) | 20 (15) | 12, 13, 32 | 2,623, 13,185 | 8,529 | 3,605 | pass, pass | none |
| IV-1_r8 | 4 (3, 2) | 19 (13) | 10, 11, 25 | 2,424, 11,781 | 6,952 | 3,547 | pass, pass | none |
| IV-1_r9 | 5 (5, 1) | 19 (14) | 9, 9, 40 | 2,332, 14,366 | 9,308 | 4,470 | pass, pass | none |
| IV-1_r10 | 5 (3, 1) | 20 (13) | 10, 11, 27 | 2,483, 12,420 | 6,874 | 4,102 | pass, pass | none |
| IV-1_r11 | 5 (3, 1) | 21 (13) | 9, 10, 27 | 2,505, 12,671 | 6,889 | 4,120 | pass, pass | none |
| IV-1_r12 | 4 (3, 2) | 21 (15) | 15, 21, 27 | 3,151, 12,804 | 7,639 | 3,523 | pass, pass | none |
| IV-1_r13 | 5 (5, 4) | 19 (14) | 7, 7, 41 | 2,111, 14,644 | 9,713 | 4,493 | pass, pass | none |
| IV-2_r0 | 5 (5, 4) | 22 (17) | 14, 30, 38 | 2,669, 15,691 | 10,324 | 4,542 | pass, pass | none |
| IV-2_r1 | 5 (5, 4) | 22 (14) | 6, 8, 40 | 2,009, 15,263 | 9,598 | 4,547 | pass, pass | none |
| IV-2_r2 | 5 (5, 4) | 19 (15) | 9, 11, 40 | 2,112, 15,280 | 10,213 | 4,623 | pass, pass | none |
| IV-2_r3 | 4 (4, 1) | 18 (13) | 9, 9, 34 | 2,391, 13,277 | 8,566 | 3,764 | pass, pass | none |
| IV-2_r4 | 5 (5, 1) | 19 (14) | 7, 8, 39 | 1,927, 14,078 | 8,997 | 4,530 | pass, pass | none |
| IV-2_r5 | 5 (5, 4) | 19 (14) | 7, 7, 40 | 2,111, 14,341 | 9,323 | 4,550 | pass, pass | none |
| IV-2_r6 | 5 (5, 1) | 22 (16) | 12, 18, 36 | 2,356, 15,429 | 10,143 | 4,460 | pass, pass | none |
| IV-2_r7 | 4 (4, 3) | 19 (13) | 8, 8, 34 | 2,391, 13,151 | 8,246 | 3,874 | pass, pass | none |
| IV-2_r8 | 5 (5, 4) | 19 (14) | 6, 8, 40 | 1,694, 14,729 | 9,753 | 4,616 | pass, pass | none |
| IV-2_r9 | 5 (5, 1) | 20 (15) | 9, 10, 35 | 2,478, 14,829 | 9,545 | 4,553 | pass, pass | none |
| IV-2_r10 | 5 (5, 1) | 22 (16) | 11, 16, 38 | 2,680, 14,115 | 8,869 | 4,333 | pass, pass | none |
| IV-2_r11 | 5 (5, 1) | 22 (17) | 14, 30, 38 | 2,664, 15,380 | 10,092 | 4,455 | pass, pass | none |
| IV-2_r12 | 5 (5, 4) | 21 (15) | 8, 9, 38 | 2,212, 14,701 | 9,422 | 4,418 | pass, pass | none |
| IV-2_r13 | 5 (5, 4) | 20 (14) | 7, 7, 38 | 2,103, 14,903 | 9,680 | 4,573 | pass, pass | none |
| IV-3_r0 | 5 (5, 3) | 20 (15) | 9, 14, 36 | 2,233, 14,277 | 9,129 | 4,446 | pass, pass | none |
| IV-3_r1 | 5 (5, 3) | 19 (14) | 8, 8, 39 | 1,907, 14,289 | 9,424 | 4,551 | pass, pass | none |
| IV-3_r2 | 4 (4, 2) | 17 (13) | 6, 8, 33 | 1,819, 12,620 | 8,253 | 3,842 | pass, pass | none |
| IV-3_r3 | 5 (5, 0) | 22 (16) | 12, 17, 36 | 2,320, 14,955 | 9,734 | 4,444 | pass, pass | none |
| IV-3_r4 | 5 (5, 3) | 20 (15) | 8, 13, 36 | 2,037, 14,067 | 9,170 | 4,448 | pass, pass | none |
| IV-3_r5 | 4 (4, 2) | 20 (15) | 9, 16, 30 | 2,039, 13,132 | 8,570 | 3,820 | pass, pass | none |
| IV-3_r6 | 5 (5, 3) | 19 (14) | 7, 7, 39 | 1,893, 14,147 | 9,314 | 4,507 | pass, pass | none |
| IV-3_r7 | 5 (5, 0) | 21 (16) | 11, 20, 32 | 2,456, 14,477 | 9,357 | 4,486 | pass, pass | none |
| IV-3_r8 | 5 (5, 1) | 20 (15) | 8, 9, 37 | 2,016, 14,379 | 9,421 | 4,466 | pass, pass | none |
| IV-3_r9 | 4 (4, 2) | 22 (16) | 9, 23, 30 | 2,105, 13,989 | 9,157 | 3,761 | pass, pass | none |
| IV-3_r10 | 5 (5, 3) | 18 (13) | 6, 6, 41 | 1,825, 14,167 | 9,180 | 4,549 | pass, pass | none |
| IV-3_r11 | 5 (5, 3) | 19 (13) | 6, 6, 39 | 2,023, 14,196 | 8,977 | 4,541 | pass, pass | none |
| IV-3_r12 | 5 (5, 0) | 20 (15) | 9, 14, 33 | 2,074, 13,865 | 8,949 | 4,451 | pass, pass | none |
| IV-3_r13 | 5 (5, 4) | 18 (13) | 6, 6, 41 | 1,829, 14,280 | 9,216 | 4,580 | pass, pass | none |
| IV-4_r0 | 4 (4, 1) | 18 (13) | 7, 7, 35 | 2,107, 12,654 | 8,238 | 3,830 | pass, pass | none |
| IV-4_r1 | 4 (4, 1) | 19 (14) | 9, 9, 35 | 2,360, 13,269 | 8,735 | 3,879 | pass, pass | none |
| IV-4_r2 | 4 (4, 1) | 19 (14) | 9, 9, 35 | 2,360, 13,016 | 8,536 | 3,821 | pass, pass | none |
| IV-4_r3 | 4 (4, 3) | 20 (15) | 9, 10, 32 | 2,469, 13,049 | 8,571 | 3,616 | pass, pass | none |
| IV-4_r4 | 4 (4, 1) | 20 (14) | 11, 11, 35 | 2,588, 13,361 | 8,581 | 3,741 | pass, pass | none |
| IV-4_r5 | 4 (4, 3) | 18 (13) | 10, 8, 35 | 2,334, 12,795 | 8,414 | 3,743 | pass, pass | none |
| IV-4_r6 | 4 (4, 1) | 21 (15) | 14, 18, 35 | 2,818, 13,890 | 9,036 | 3,820 | pass, pass | none |
| IV-4_r7 | 4 (4, 3) | 20 (15) | 13, 15, 35 | 2,733, 14,092 | 9,463 | 3,772 | pass, pass | none |
| IV-4_r8 | 4 (4, 1) | 21 (15) | 11, 12, 32 | 2,683, 13,301 | 8,486 | 3,595 | pass, pass | none |
| IV-4_r9 | 4 (4, 1) | 18 (13) | 7, 7, 35 | 2,107, 12,849 | 8,435 | 3,842 | pass, pass | none |
| IV-4_r10 | 4 (4, 3) | 20 (15) | 13, 17, 35 | 2,822, 13,528 | 8,943 | 3,686 | pass, pass | none |
| IV-4_r11 | 4 (4, 1) | 20 (15) | 10, 11, 32 | 2,485, 12,953 | 8,465 | 3,616 | pass, pass | none |
| IV-4_r12 | 4 (4, 1) | 19 (14) | 8, 10, 35 | 2,282, 13,367 | 8,785 | 3,787 | pass, pass | none |
| IV-4_r13 | 4 (4, 3) | 23 (17) | 13, 20, 28 | 2,913, 13,924 | 8,990 | 3,637 | pass, pass | none |
| IV-5_r0 | 4 (4, 3) | 20 (15) | 10, 11, 34 | 2,600, 13,494 | 8,807 | 3,683 | pass, pass | none |
| IV-5_r1 | 5 (5, 4) | 21 (15) | 9, 11, 40 | 2,490, 15,647 | 10,182 | 4,578 | pass, pass | none |
| IV-5_r2 | 5 (5, 1) | 20 (15) | 13, 18, 41 | 2,618, 14,896 | 9,736 | 4,423 | pass, pass | none |
| IV-5_r3 | 5 (5, 3) | 19 (14) | 8, 8, 40 | 2,381, 14,214 | 9,169 | 4,337 | pass, pass | none |
| IV-5_r4 | 5 (5, 1) | 20 (15) | 9, 10, 35 | 2,420, 13,638 | 8,446 | 4,382 | BLOCK, BLOCK | direction_words |
| IV-5_r5 | 5 (3, 1) | 20 (13) | 12, 12, 29 | 2,486, 13,535 | 8,118 | 4,116 | pass, pass | none |
| IV-5_r6 | 4 (4, 1) | 18 (13) | 10, 10, 35 | 2,471, 12,884 | 8,220 | 3,642 | pass, pass | none |
| IV-5_r7 | 5 (5, 1) | 20 (15) | 12, 12, 44 | 2,515, 15,167 | 9,963 | 4,431 | pass, pass | none |
| IV-5_r8 | 5 (5, 4) | 19 (14) | 9, 9, 41 | 2,292, 14,447 | 9,445 | 4,499 | pass, pass | none |
| IV-5_r9 | 5 (4, 3) | 19 (13) | 9, 9, 39 | 2,383, 13,730 | 8,335 | 4,311 | pass, pass | none |
| IV-5_r10 | 4 (4, 3) | 21 (15) | 14, 24, 37 | 2,884, 14,105 | 9,203 | 3,791 | pass, pass | none |
| IV-5_r11 | 5 (3, 1) | 21 (14) | 13, 19, 27 | 2,556, 12,716 | 7,246 | 4,137 | pass, pass | none |
| IV-5_r12 | 4 (3, 2) | 20 (14) | 12, 13, 27 | 2,674, 12,508 | 7,507 | 3,633 | pass, pass | none |
| IV-5_r13 | 5 (5, 3) | 23 (17) | 16, 24, 40 | 3,136, 15,763 | 10,312 | 4,286 | pass, pass | none |
| IV-7_r0 | 5 (5, 1) | 20 (15) | 12, 12, 40 | 2,684, 14,338 | 9,212 | 4,265 | pass, pass | none |
| IV-7_r1 | 5 (5, 1) | 20 (15) | 12, 12, 43 | 2,680, 15,240 | 9,968 | 4,440 | pass, pass | none |
| IV-7_r2 | 5 (3, 2) | 22 (15) | 13, 19, 27 | 2,797, 13,336 | 7,640 | 4,093 | pass, pass | none |
| IV-7_r3 | 5 (4, 1) | 20 (14) | 8, 9, 29 | 2,403, 12,838 | 7,509 | 4,222 | pass, pass | none |
| IV-7_r4 | 5 (5, 1) | 18 (14) | 8, 8, 40 | 2,116, 14,024 | 9,222 | 4,483 | pass, pass | none |
| IV-7_r5 | 5 (5, 4) | 19 (14) | 8, 8, 43 | 2,389, 14,527 | 9,402 | 4,444 | pass, pass | none |
| IV-7_r6 | 4 (4, 1) | 20 (15) | 11, 16, 32 | 2,574, 12,891 | 8,368 | 3,615 | pass, pass | none |
| IV-7_r7 | 5 (3, 1) | 20 (13) | 10, 11, 25 | 2,495, 12,413 | 6,881 | 4,097 | pass, pass | none |
| IV-7_r8 | 5 (5, 4) | 23 (18) | 15, 30, 40 | 3,147, 15,286 | 10,033 | 4,287 | pass, pass | none |
| IV-7_r9 | 5 (5, 4) | 18 (14) | 7, 7, 41 | 2,335, 14,571 | 9,582 | 4,633 | pass, pass | none |
| IV-7_r10 | 5 (5, 1) | 22 (17) | 14, 19, 41 | 2,714, 16,233 | 10,868 | 4,682 | pass, pass | none |
| IV-7_r11 | 5 (5, 1) | 25 (19) | 18, 34, 40 | 3,331, 15,869 | 10,426 | 4,255 | pass, pass | none |
| IV-7_r12 | 4 (4, 3) | 22 (17) | 15, 26, 34 | 2,994, 13,941 | 9,210 | 3,634 | pass, pass | none |
| IV-7_r13 | 5 (5, 1) | 19 (14) | 9, 9, 43 | 2,395, 14,824 | 9,616 | 4,564 | pass, pass | none |
| SR-1_r0 | 5 (5, 2) | 26 (19) | 18, 27, 37 | 4,632, 16,213 | 10,089 | 4,486 | pass, pass | none |
| SR-1_r1 | 5 (5, 1) | 23 (17) | 12, 18, 39 | 3,622, 12,711 | 7,608 | 3,874 | pass, pass | none |
| SR-1_r2 | 5 (5, 0) | 20 (15) | 8, 9, 38 | 2,286, 13,269 | 8,181 | 4,397 | pass, pass | none |
| SR-1_r3 | 5 (5, 1) | 26 (19) | 16, 32, 37 | 4,166, 15,102 | 9,196 | 4,318 | pass, pass | none |
| SR-1_r4 | 5 (4, 1) | 23 (17) | 14, 25, 34 | 3,814, 12,756 | 7,472 | 3,919 | pass, pass | none |
| SR-1_r5 | 5 (5, 1) | 24 (17) | 14, 18, 36 | 3,826, 14,725 | 8,894 | 4,477 | pass, pass | none |
| SR-1_r6 | 4 (4, 1) | 26 (19) | 18, 34, 34 | 4,634, 14,835 | 9,257 | 3,601 | pass, pass | none |
| SR-1_r7 | 5 (5, 1) | 27 (21) | 22, 35, 39 | 4,950, 16,290 | 10,288 | 4,215 | pass, pass | none |
| SR-1_r8 | 5 (5, 1) | 24 (17) | 12, 17, 35 | 3,661, 14,189 | 8,544 | 4,097 | pass, pass | none |
| SR-1_r9 | 5 (5, 1) | 22 (16) | 9, 10, 31 | 3,338, 12,561 | 7,576 | 4,111 | pass, pass | none |
| SR-1_r10 | 5 (5, 1) | 26 (19) | 15, 26, 33 | 4,417, 14,938 | 9,225 | 3,798 | pass, pass | none |
| SR-1_r11 | 4 (4, 1) | 22 (16) | 14, 13, 28 | 4,107, 11,916 | 7,258 | 3,406 | pass, pass | none |
| SR-1_r12 | 5 (5, 1) | 26 (19) | 17, 26, 36 | 4,371, 16,393 | 10,419 | 4,206 | pass, pass | none |
| SR-1_r13 | 5 (5, 1) | 26 (19) | 16, 32, 37 | 4,164, 15,141 | 9,241 | 4,308 | pass, pass | none |
| SR-2_r0 | 5 (5, 2) | 26 (19) | 15, 31, 37 | 4,020, 15,578 | 9,695 | 4,191 | pass, pass | none |
| SR-2_r1 | 5 (4, 0) | 24 (16) | 10, 21, 29 | 3,301, 12,851 | 7,026 | 3,966 | pass, pass | none |
| SR-2_r2 | 4 (3, 1) | 25 (17) | 15, 30, 22 | 4,042, 12,865 | 7,167 | 3,410 | pass, pass | none |
| SR-2_r3 | 4 (3, 1) | 22 (14) | 10, 9, 22 | 3,491, 12,147 | 6,640 | 3,520 | pass, pass | none |
| SR-2_r4 | 5 (5, 0) | 20 (14) | 4, 4, 33 | 2,679, 12,211 | 7,274 | 4,104 | pass, pass | none |
| SR-2_r5 | 5 (5, 1) | 25 (18) | 15, 24, 34 | 3,963, 14,787 | 9,115 | 4,276 | pass, pass | none |
| SR-2_r6 | 4 (3, 0) | 18 (13) | 8, 13, 22 | 1,748, 9,518 | 5,402 | 3,201 | pass, pass | none |
| SR-2_r7 | 5 (4, 1) | 21 (14) | 12, 15, 26 | 2,276, 10,887 | 5,801 | 3,938 | pass, pass | none |
| SR-2_r8 | 5 (5, 0) | 24 (17) | 10, 20, 37 | 3,326, 14,865 | 9,208 | 4,170 | pass, pass | none |
| SR-2_r9 | 4 (4, 0) | 24 (17) | 12, 27, 29 | 3,630, 12,749 | 7,471 | 3,484 | pass, pass | none |
| SR-2_r10 | 5 (5, 1) | 23 (17) | 12, 18, 38 | 3,709, 13,468 | 8,243 | 4,138 | pass, pass | none |
| SR-2_r11 | 4 (4, 1) | 21 (15) | 10, 16, 32 | 2,452, 11,967 | 7,266 | 3,481 | pass, pass | none |
| SR-2_r12 | 5 (3, 1) | 22 (14) | 11, 11, 26 | 3,837, 12,110 | 6,160 | 3,795 | pass, pass | none |
| SR-2_r13 | 5 (4, 0) | 23 (16) | 10, 20, 28 | 3,272, 11,853 | 6,464 | 3,856 | pass, pass | none |
| SR-3_r0 | 4 (3, 1) | 22 (15) | 14, 25, 26 | 2,515, 11,649 | 6,658 | 3,440 | pass, pass | none |
| SR-3_r1 | 5 (3, 1) | 20 (12) | 12, 14, 22 | 2,342, 9,946 | 4,676 | 3,725 | pass, pass | none |
| SR-3_r2 | 5 (4, 1) | 20 (13) | 9, 8, 27 | 2,016, 10,905 | 5,925 | 3,997 | pass, pass | none |
| SR-3_r3 | 5 (3, 0) | 19 (11) | 6, 5, 23 | 1,677, 9,894 | 4,729 | 3,768 | pass, pass | none |
| SR-3_r4 | 5 (3, 0) | 20 (12) | 7, 12, 24 | 1,661, 10,342 | 5,100 | 3,811 | pass, pass | none |
| SR-3_r5 | 4 (3, 1) | 21 (14) | 14, 22, 22 | 2,528, 10,706 | 5,970 | 3,218 | pass, pass | none |
| SR-3_r6 | 5 (4, 0) | 20 (13) | 7, 12, 26 | 1,713, 10,751 | 5,720 | 3,870 | pass, pass | none |
| SR-3_r7 | 5 (3, 1) | 21 (13) | 12, 15, 24 | 2,429, 11,133 | 5,664 | 3,838 | pass, pass | none |
| SR-3_r8 | 4 (3, 1) | 20 (13) | 12, 11, 29 | 2,536, 10,873 | 6,202 | 3,221 | pass, pass | none |
| SR-3_r9 | 5 (3, 1) | 23 (15) | 15, 26, 28 | 2,872, 12,935 | 7,202 | 4,055 | pass, pass | none |
| SR-3_r10 | 5 (5, 1) | 26 (20) | 19, 32, 35 | 4,339, 15,334 | 9,522 | 4,114 | pass, pass | none |
| SR-3_r11 | 5 (3, 1) | 21 (13) | 12, 11, 24 | 2,708, 11,855 | 6,316 | 3,951 | pass, pass | none |
| SR-3_r12 | 4 (3, 0) | 18 (11) | 4, 5, 22 | 1,293, 8,995 | 4,534 | 3,253 | pass, pass | none |
| SR-3_r13 | 5 (3, 1) | 21 (13) | 12, 15, 22 | 2,280, 11,083 | 5,690 | 3,874 | pass, pass | none |
| SR-4_r0 | 4 (4, 0) | 23 (17) | 13, 29, 31 | 3,746, 12,310 | 7,464 | 3,480 | pass, pass | none |
| SR-4_r1 | 4 (4, 1) | 23 (17) | 14, 24, 31 | 3,953, 12,877 | 8,041 | 3,432 | pass, pass | none |
| SR-4_r2 | 4 (4, 1) | 25 (19) | 18, 34, 36 | 4,618, 14,013 | 9,002 | 3,516 | pass, pass | none |
| SR-4_r3 | 4 (4, 1) | 23 (17) | 16, 25, 32 | 4,117, 13,608 | 8,613 | 3,607 | pass, pass | none |
| SR-4_r4 | 4 (4, 1) | 23 (17) | 16, 25, 32 | 4,121, 12,901 | 8,016 | 3,413 | pass, pass | none |
| SR-4_r5 | 4 (4, 2) | 24 (18) | 18, 32, 32 | 4,382, 14,307 | 9,105 | 3,791 | pass, pass | none |
| SR-4_r6 | 4 (4, 0) | 20 (14) | 6, 7, 31 | 3,088, 11,539 | 6,754 | 3,509 | pass, pass | none |
| SR-4_r7 | 4 (4, 1) | 25 (18) | 16, 27, 33 | 4,425, 14,510 | 8,913 | 3,806 | pass, pass | none |
| SR-4_r8 | 4 (4, 1) | 24 (19) | 18, 33, 28 | 4,354, 13,887 | 8,987 | 3,390 | pass, pass | none |
| SR-4_r9 | 4 (4, 2) | 25 (18) | 15, 31, 33 | 4,160, 14,375 | 8,842 | 3,617 | pass, pass | none |
| SR-4_r10 | 4 (4, 1) | 23 (18) | 16, 32, 33 | 4,106, 13,069 | 8,177 | 3,624 | pass, pass | none |
| SR-4_r11 | 4 (4, 2) | 22 (17) | 14, 30, 31 | 3,010, 12,889 | 8,434 | 3,564 | pass, pass | none |
| SR-4_r12 | 4 (4, 1) | 23 (18) | 16, 32, 32 | 4,110, 13,143 | 8,353 | 3,440 | pass, pass | none |
| SR-4_r13 | 4 (4, 1) | 24 (18) | 18, 32, 33 | 4,380, 13,309 | 8,307 | 3,528 | pass, pass | none |
| SR-5_r0 | 5 (5, 1) | 25 (18) | 13, 18, 38 | 4,116, 15,037 | 9,235 | 4,138 | pass, pass | none |
| SR-5_r1 | 5 (5, 1) | 26 (19) | 16, 27, 38 | 4,332, 15,989 | 9,971 | 4,408 | pass, pass | none |
| SR-5_r2 | 5 (5, 1) | 25 (18) | 16, 25, 38 | 4,177, 15,510 | 9,572 | 4,399 | pass, pass | none |
| SR-5_r3 | 4 (4, 1) | 22 (16) | 12, 13, 35 | 4,069, 13,026 | 8,155 | 3,509 | pass, pass | none |
| SR-5_r4 | 4 (4, 1) | 24 (17) | 15, 21, 34 | 4,272, 14,026 | 8,520 | 3,558 | pass, pass | none |
| SR-5_r5 | 5 (5, 1) | 24 (18) | 14, 25, 37 | 3,926, 13,203 | 7,977 | 3,929 | pass, pass | none |
| SR-5_r6 | 5 (5, 0) | 24 (19) | 15, 31, 35 | 3,948, 14,011 | 8,731 | 4,146 | pass, pass | none |
| SR-5_r7 | 4 (4, 1) | 25 (19) | 18, 34, 33 | 4,725, 13,447 | 8,488 | 3,466 | pass, pass | none |
| SR-5_r8 | 5 (5, 1) | 26 (19) | 16, 27, 39 | 4,458, 16,749 | 10,587 | 4,486 | pass, pass | none |
| SR-5_r9 | 5 (4, 1) | 25 (18) | 18, 27, 32 | 4,168, 15,131 | 9,096 | 4,297 | pass, pass | none |
| SR-5_r10 | 5 (5, 0) | 22 (15) | 6, 7, 35 | 3,104, 12,917 | 7,412 | 4,127 | pass, pass | none |
| SR-5_r11 | 5 (5, 0) | 24 (18) | 13, 29, 34 | 3,756, 13,612 | 8,351 | 4,162 | pass, pass | none |
| SR-5_r12 | 5 (5, 1) | 24 (19) | 16, 32, 40 | 4,170, 13,918 | 8,737 | 3,994 | pass, pass | none |
| SR-5_r13 | 5 (4, 1) | 27 (19) | 18, 29, 33 | 4,607, 15,971 | 9,709 | 4,158 | pass, pass | none |
| SR-7_r0 | 4 (4, 3) | 23 (17) | 17, 26, 33 | 3,260, 14,522 | 9,448 | 3,729 | pass, pass | none |
| SR-7_r1 | 5 (5, 0) | 22 (16) | 12, 20, 39 | 2,633, 13,743 | 8,612 | 4,295 | pass, pass | none |
| SR-7_r2 | 5 (5, 0) | 21 (15) | 8, 14, 37 | 2,054, 12,554 | 7,666 | 4,126 | pass, pass | none |
| SR-7_r3 | 4 (4, 0) | 19 (14) | 10, 9, 31 | 2,627, 11,392 | 7,036 | 3,760 | pass, pass | none |
| SR-7_r4 | 5 (5, 1) | 23 (16) | 11, 10, 37 | 3,436, 13,470 | 8,250 | 3,978 | pass, pass | none |
| SR-7_r5 | 4 (4, 1) | 21 (15) | 13, 17, 32 | 2,698, 12,833 | 8,048 | 3,496 | pass, pass | none |
| SR-7_r6 | 4 (4, 1) | 23 (17) | 15, 30, 34 | 3,036, 13,877 | 8,821 | 3,773 | pass, pass | none |
| SR-7_r7 | 5 (5, 1) | 21 (15) | 8, 9, 38 | 2,375, 13,170 | 8,037 | 4,256 | pass, pass | none |
| SR-7_r8 | 5 (5, 0) | 23 (17) | 12, 28, 40 | 2,630, 14,121 | 8,873 | 4,285 | pass, pass | none |
| SR-7_r9 | 4 (4, 2) | 22 (16) | 13, 19, 32 | 2,672, 13,017 | 8,250 | 3,629 | pass, pass | none |
| SR-7_r10 | 5 (5, 0) | 22 (17) | 12, 28, 36 | 2,630, 13,641 | 8,716 | 4,438 | pass, pass | none |
| SR-7_r11 | 4 (4, 0) | 21 (15) | 10, 21, 33 | 2,316, 11,744 | 7,176 | 3,534 | pass, pass | none |
| SR-7_r12 | 5 (5, 0) | 21 (16) | 12, 11, 36 | 2,705, 13,027 | 8,269 | 4,228 | pass, pass | none |
| SR-7_r13 | 4 (4, 1) | 22 (16) | 13, 24, 35 | 2,724, 12,740 | 8,023 | 3,521 | pass, pass | none |
