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
| Claims | 4,552; per packet 14 / 18.0 / 24 (min / median / max) |
| Must-say claims | 3,566; per packet 10 / 14.0 / 20 |
| Claims by kind and tag | disclosure:must_say 504, headline:must_say 252, metric_better:may_say 242, metric_same:may_say 172, metric_worse:must_say 80, need:must_say 252, options:may_say 53, paths:may_say 213, phase:may_say 54, phase:must_say 1,001, protected:never_say 252, recommendation:must_say 252, remaining_weaknesses:must_say 252, rollup:must_say 252, stress:must_say 288, weakness:must_say 433 |

## The prose load

| Numbers the prose must hold, per plan | Median / 90th percentile / most | Design |
|---|---|---|
| Packet 1, today | 11 / 16 / 22 | 14 / 24 / 33 |
| Packet 2, plan-level claims | 14 / 29 / 34 | |
| Packet 2, added by the phases and the roll-up | 28 / 35 / 40 | 26 / 31 / 35 |
| Packet 2, all | 43 / 62 / 72 | |
| Phrases the must-say claims require | 17 / 22 / 27 | |

Packet 2's numbers by claim kind, over all plans: disclosure 403, headline 476, metric_worse 160, need 309, phase 5,021, remaining_weaknesses 0, rollup 2,148, stress 1,940, weakness 825.

## Sizes and the guard

| | |
|---|---|
| Payload characters, packet 1 | 1,293 / 2,500.0 / 4,950 |
| Payload characters, packet 2 | 7,119 / 11,137.5 / 14,685 |
| Code-written prose characters | 4,027 / 7,271.5 / 10,011 |
| Phase table characters | 1,560 / 2,298.0 / 2,908 |
| Code-written reply characters | 5,839 / 9,589.0 / 12,659 |
| Plain prose characters | 4,757 / 7,774.0 / 10,514 |
| Guard `placeholder-2` on the code-written prose | strict 251 of 252, lenient 251 of 252; checks failed: direction_words 1; records: IV-5_r4 |
| Guard `placeholder-2` on the plain prose | strict 251 of 252, lenient 251 of 252; checks failed: direction_words 1; records: IV-5_r4 |
| Leak scan | protected terms 0, a rule's line stated 0, single-year figures in a tagged phase 0 (on the 9 tagged phases that had one to show); a year a reader could work out from the bracket line, apart: 32 tagged phases |
| Packet 1 | the same sizes and fields as the committed packet table on 144 of the 144 records it holds (144 committed) |

## Records

| Record | Phases (must-say, tagged) | Claims (must-say) | Numbers: packet 1, plan-level, phases and roll-up | Payload 1, 2 | Prose | Table | Guard: prose, plain | Checks failed |
|---|---|---:|---|---|---:|---:|---|---|
| BR-7_r0 | 4 (4, 1) | 19 (15) | 14, 19, 29 | 2,724, 11,444 | 7,810 | 2,132 | pass, pass | none |
| BR-7_r1 | 4 (4, 1) | 20 (16) | 15, 24, 27 | 3,085, 11,848 | 7,956 | 2,107 | pass, pass | none |
| BR-7_r2 | 5 (3, 1) | 19 (13) | 12, 17, 26 | 2,443, 10,607 | 6,312 | 2,469 | pass, pass | none |
| BR-7_r3 | 5 (5, 1) | 21 (19) | 18, 28, 32 | 3,255, 14,082 | 10,011 | 2,646 | pass, pass | none |
| BR-7_r4 | 4 (4, 3) | 19 (16) | 15, 19, 27 | 2,922, 12,254 | 8,542 | 2,331 | pass, pass | none |
| BR-7_r5 | 5 (5, 1) | 19 (15) | 11, 11, 32 | 2,674, 11,908 | 7,802 | 2,561 | pass, pass | none |
| BR-7_r6 | 4 (4, 1) | 19 (16) | 16, 31, 30 | 3,134, 12,058 | 8,153 | 2,254 | pass, pass | none |
| BR-7_r7 | 5 (5, 1) | 19 (15) | 11, 11, 32 | 2,574, 12,155 | 8,083 | 2,612 | pass, pass | none |
| BR-7_r8 | 5 (5, 1) | 18 (14) | 9, 9, 32 | 2,423, 11,825 | 7,711 | 2,588 | pass, pass | none |
| BR-7_r9 | 4 (4, 3) | 20 (17) | 15, 25, 27 | 3,025, 12,735 | 9,020 | 2,159 | pass, pass | none |
| BR-7_r10 | 4 (4, 1) | 21 (17) | 16, 28, 29 | 3,135, 12,591 | 8,696 | 2,077 | pass, pass | none |
| BR-7_r11 | 4 (4, 3) | 16 (13) | 9, 7, 26 | 2,330, 10,832 | 7,446 | 2,321 | pass, pass | none |
| BR-7_r12 | 5 (5, 1) | 19 (15) | 12, 17, 33 | 2,692, 12,427 | 8,172 | 2,621 | pass, pass | none |
| BR-7_r13 | 5 (5, 1) | 21 (16) | 11, 17, 32 | 2,562, 13,102 | 8,713 | 2,631 | pass, pass | none |
| BU-1_r0 | 3 (3, 2) | 16 (12) | 9, 13, 24 | 2,245, 8,638 | 5,431 | 1,599 | pass, pass | none |
| BU-1_r1 | 3 (3, 2) | 14 (11) | 6, 6, 24 | 1,932, 8,725 | 5,589 | 1,809 | pass, pass | none |
| BU-1_r2 | 3 (3, 2) | 14 (11) | 6, 6, 24 | 2,035, 8,191 | 5,146 | 1,598 | pass, pass | none |
| BU-1_r3 | 3 (3, 2) | 16 (13) | 11, 20, 24 | 2,486, 8,922 | 5,855 | 1,601 | pass, pass | none |
| BU-1_r4 | 3 (3, 2) | 15 (12) | 9, 14, 23 | 2,272, 8,762 | 5,540 | 1,772 | pass, pass | none |
| BU-1_r5 | 3 (3, 2) | 15 (12) | 9, 14, 23 | 2,187, 8,591 | 5,554 | 1,768 | pass, pass | none |
| BU-1_r6 | 3 (3, 2) | 15 (12) | 9, 13, 23 | 2,257, 8,743 | 5,509 | 1,773 | pass, pass | none |
| BU-1_r7 | 3 (3, 2) | 14 (11) | 6, 6, 24 | 1,936, 8,983 | 5,776 | 1,811 | pass, pass | none |
| BU-1_r8 | 3 (3, 2) | 15 (12) | 9, 12, 24 | 2,150, 9,095 | 5,900 | 1,809 | pass, pass | none |
| BU-1_r9 | 3 (3, 2) | 15 (12) | 9, 12, 21 | 2,152, 8,267 | 5,260 | 1,566 | pass, pass | none |
| BU-1_r10 | 3 (3, 2) | 15 (11) | 6, 6, 23 | 2,043, 8,685 | 5,407 | 1,769 | pass, pass | none |
| BU-1_r11 | 3 (3, 2) | 17 (13) | 11, 20, 24 | 2,360, 8,848 | 5,623 | 1,601 | pass, pass | none |
| BU-1_r12 | 3 (3, 2) | 15 (12) | 9, 14, 24 | 2,164, 8,354 | 5,431 | 1,597 | pass, pass | none |
| BU-1_r13 | 3 (3, 2) | 14 (11) | 6, 6, 24 | 2,043, 8,500 | 5,424 | 1,599 | pass, pass | none |
| BU-2_r0 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 2,039, 8,418 | 5,196 | 1,845 | pass, pass | none |
| BU-2_r1 | 3 (3, 2) | 15 (12) | 9, 14, 24 | 2,237, 9,197 | 5,885 | 1,883 | pass, pass | none |
| BU-2_r2 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 1,989, 8,493 | 5,374 | 1,770 | pass, pass | none |
| BU-2_r3 | 3 (3, 2) | 15 (12) | 9, 13, 24 | 2,158, 9,074 | 5,882 | 1,807 | pass, pass | none |
| BU-2_r4 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 2,035, 8,351 | 5,202 | 1,764 | pass, pass | none |
| BU-2_r5 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 2,035, 8,351 | 5,200 | 1,769 | pass, pass | none |
| BU-2_r6 | 3 (3, 2) | 17 (14) | 13, 27, 26 | 2,631, 9,914 | 6,611 | 1,804 | pass, pass | none |
| BU-2_r7 | 3 (3, 2) | 16 (13) | 11, 21, 26 | 2,401, 9,780 | 6,458 | 1,804 | pass, pass | none |
| BU-2_r8 | 3 (3, 2) | 18 (15) | 15, 30, 24 | 2,889, 10,345 | 6,927 | 1,802 | pass, pass | none |
| BU-2_r9 | 3 (3, 2) | 18 (14) | 13, 27, 23 | 2,693, 9,218 | 5,926 | 1,581 | pass, pass | none |
| BU-2_r10 | 3 (3, 2) | 15 (11) | 6, 6, 23 | 2,043, 7,965 | 4,937 | 1,560 | pass, pass | none |
| BU-2_r11 | 3 (3, 2) | 14 (11) | 7, 7, 24 | 1,987, 8,772 | 5,568 | 1,883 | pass, pass | none |
| BU-2_r12 | 3 (3, 2) | 15 (12) | 9, 14, 23 | 2,253, 8,910 | 5,700 | 1,772 | pass, pass | none |
| BU-2_r13 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 2,043, 8,624 | 5,392 | 1,848 | pass, pass | none |
| BU-3_r0 | 3 (3, 0) | 17 (13) | 11, 25, 23 | 2,265, 8,472 | 5,324 | 1,566 | pass, pass | none |
| BU-3_r1 | 3 (3, 0) | 15 (12) | 9, 19, 24 | 1,921, 7,944 | 4,963 | 1,674 | pass, pass | none |
| BU-3_r2 | 3 (3, 0) | 14 (10) | 4, 4, 22 | 1,598, 7,424 | 4,379 | 1,607 | pass, pass | none |
| BU-3_r3 | 3 (3, 0) | 15 (11) | 7, 11, 21 | 1,727, 8,150 | 4,989 | 1,839 | pass, pass | none |
| BU-3_r4 | 3 (3, 0) | 14 (11) | 7, 12, 24 | 1,665, 8,396 | 5,393 | 1,842 | pass, pass | none |
| BU-3_r5 | 3 (3, 0) | 14 (10) | 4, 4, 21 | 1,418, 7,119 | 4,269 | 1,568 | pass, pass | none |
| BU-3_r6 | 3 (3, 0) | 16 (12) | 9, 17, 21 | 2,051, 8,160 | 5,060 | 1,574 | pass, pass | none |
| BU-3_r7 | 3 (3, 0) | 14 (11) | 7, 11, 23 | 1,822, 7,693 | 4,686 | 1,665 | pass, pass | none |
| BU-3_r8 | 3 (3, 0) | 14 (10) | 4, 4, 21 | 1,608, 7,460 | 4,421 | 1,606 | pass, pass | none |
| BU-3_r9 | 3 (3, 0) | 18 (14) | 13, 27, 24 | 2,461, 9,404 | 6,093 | 1,615 | pass, pass | none |
| BU-3_r10 | 3 (3, 0) | 14 (10) | 4, 4, 21 | 1,416, 7,453 | 4,539 | 1,641 | pass, pass | none |
| BU-3_r11 | 3 (3, 0) | 14 (10) | 4, 4, 23 | 1,612, 7,539 | 4,369 | 1,803 | pass, pass | none |
| BU-3_r12 | 3 (3, 0) | 18 (14) | 13, 26, 23 | 2,465, 9,355 | 6,074 | 1,611 | pass, pass | none |
| BU-3_r13 | 3 (3, 0) | 14 (11) | 7, 12, 23 | 1,735, 7,975 | 4,891 | 1,874 | pass, pass | none |
| BU-4_r0 | 3 (3, 2) | 18 (14) | 13, 23, 23 | 2,562, 9,193 | 5,965 | 1,574 | pass, pass | none |
| BU-4_r1 | 4 (4, 2) | 18 (14) | 11, 21, 28 | 2,415, 10,514 | 6,833 | 2,323 | pass, pass | none |
| BU-4_r2 | 4 (4, 3) | 18 (14) | 11, 21, 27 | 2,461, 10,526 | 6,809 | 2,297 | pass, pass | none |
| BU-4_r3 | 3 (3, 2) | 16 (13) | 11, 21, 23 | 2,482, 9,405 | 6,102 | 1,786 | pass, pass | none |
| BU-4_r4 | 4 (4, 3) | 16 (12) | 6, 6, 25 | 1,958, 9,687 | 6,076 | 2,275 | pass, pass | none |
| BU-4_r5 | 4 (4, 3) | 16 (12) | 6, 6, 25 | 1,853, 10,050 | 6,405 | 2,296 | pass, pass | none |
| BU-4_r6 | 3 (3, 2) | 17 (14) | 13, 23, 24 | 2,558, 9,361 | 6,174 | 1,621 | pass, pass | none |
| BU-4_r7 | 3 (3, 2) | 18 (15) | 15, 30, 23 | 2,895, 10,210 | 6,749 | 1,825 | pass, pass | none |
| BU-4_r8 | 4 (4, 3) | 19 (15) | 13, 28, 27 | 2,641, 10,970 | 7,242 | 2,299 | pass, pass | none |
| BU-4_r9 | 3 (3, 2) | 16 (12) | 9, 14, 23 | 2,075, 8,549 | 5,410 | 1,639 | pass, pass | none |
| BU-4_r10 | 3 (3, 2) | 17 (13) | 11, 20, 23 | 2,393, 8,872 | 5,703 | 1,615 | pass, pass | none |
| BU-4_r11 | 4 (4, 3) | 20 (16) | 15, 30, 27 | 2,891, 11,538 | 7,617 | 2,277 | pass, pass | none |
| BU-4_r12 | 4 (4, 3) | 20 (16) | 15, 30, 27 | 2,899, 11,429 | 7,618 | 2,279 | pass, pass | none |
| BU-4_r13 | 3 (3, 2) | 17 (13) | 11, 19, 21 | 2,461, 8,879 | 5,601 | 1,621 | pass, pass | none |
| BU-5_r0 | 3 (3, 2) | 14 (11) | 6, 6, 21 | 1,954, 8,008 | 5,033 | 1,571 | pass, pass | none |
| BU-5_r1 | 3 (3, 2) | 17 (14) | 13, 27, 24 | 2,693, 9,778 | 6,530 | 1,809 | pass, pass | none |
| BU-5_r2 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 1,847, 8,155 | 5,222 | 1,600 | pass, pass | none |
| BU-5_r3 | 3 (3, 2) | 14 (11) | 6, 6, 25 | 2,027, 8,459 | 5,280 | 1,777 | pass, pass | none |
| BU-5_r4 | 3 (3, 2) | 16 (13) | 11, 21, 23 | 2,467, 9,382 | 6,166 | 1,812 | pass, pass | none |
| BU-5_r5 | 3 (3, 2) | 14 (11) | 6, 6, 24 | 1,851, 8,495 | 5,549 | 1,811 | pass, pass | none |
| BU-5_r6 | 3 (3, 2) | 16 (13) | 11, 21, 25 | 2,451, 8,870 | 5,813 | 1,604 | pass, pass | none |
| BU-5_r7 | 3 (3, 2) | 18 (15) | 16, 31, 23 | 2,879, 10,023 | 6,611 | 1,818 | pass, pass | none |
| BU-5_r8 | 3 (3, 2) | 14 (11) | 7, 7, 23 | 1,938, 8,771 | 5,564 | 1,859 | pass, pass | none |
| BU-5_r9 | 3 (3, 2) | 17 (14) | 13, 28, 24 | 2,689, 9,901 | 6,537 | 1,809 | pass, pass | none |
| BU-5_r10 | 3 (3, 2) | 17 (14) | 13, 27, 24 | 2,685, 9,429 | 6,190 | 1,601 | pass, pass | none |
| BU-5_r11 | 3 (3, 2) | 14 (11) | 6, 6, 23 | 2,043, 8,355 | 5,298 | 1,564 | pass, pass | none |
| BU-5_r12 | 3 (3, 2) | 17 (14) | 13, 28, 24 | 2,691, 9,284 | 6,082 | 1,606 | pass, pass | none |
| BU-5_r13 | 3 (3, 2) | 15 (12) | 9, 13, 21 | 2,065, 8,739 | 5,627 | 1,858 | pass, pass | none |
| IV-1_r0 | 4 (4, 1) | 19 (15) | 14, 19, 31 | 2,781, 11,456 | 7,743 | 2,145 | pass, pass | none |
| IV-1_r1 | 5 (5, 1) | 18 (14) | 9, 9, 30 | 2,136, 11,714 | 7,815 | 2,686 | pass, pass | none |
| IV-1_r2 | 5 (3, 1) | 18 (12) | 10, 10, 26 | 2,505, 11,113 | 6,440 | 2,589 | pass, pass | none |
| IV-1_r3 | 5 (5, 1) | 16 (14) | 8, 8, 32 | 2,108, 12,200 | 8,411 | 2,908 | pass, pass | none |
| IV-1_r4 | 4 (4, 1) | 17 (14) | 13, 17, 31 | 2,612, 11,145 | 7,447 | 2,153 | pass, pass | none |
| IV-1_r5 | 5 (3, 1) | 20 (15) | 17, 27, 26 | 3,131, 11,867 | 7,343 | 2,496 | pass, pass | none |
| IV-1_r6 | 5 (5, 4) | 20 (16) | 14, 19, 33 | 2,898, 12,743 | 8,459 | 2,710 | pass, pass | none |
| IV-1_r7 | 4 (4, 3) | 17 (14) | 12, 12, 27 | 2,623, 10,962 | 7,380 | 2,150 | pass, pass | none |
| IV-1_r8 | 4 (3, 2) | 16 (12) | 10, 10, 24 | 2,424, 10,013 | 6,265 | 2,110 | pass, pass | none |
| IV-1_r9 | 5 (5, 1) | 17 (14) | 9, 9, 31 | 2,332, 11,890 | 7,957 | 2,748 | pass, pass | none |
| IV-1_r10 | 5 (3, 1) | 17 (12) | 10, 10, 26 | 2,483, 10,570 | 6,187 | 2,491 | pass, pass | none |
| IV-1_r11 | 5 (3, 1) | 18 (12) | 9, 9, 26 | 2,505, 10,826 | 6,202 | 2,514 | pass, pass | none |
| IV-1_r12 | 4 (3, 2) | 18 (14) | 15, 20, 26 | 3,151, 11,033 | 6,952 | 2,083 | pass, pass | none |
| IV-1_r13 | 5 (5, 4) | 17 (14) | 7, 7, 32 | 2,111, 12,180 | 8,363 | 2,818 | pass, pass | none |
| IV-2_r0 | 5 (5, 4) | 19 (16) | 14, 29, 34 | 2,669, 12,945 | 8,790 | 2,758 | pass, pass | none |
| IV-2_r1 | 5 (5, 4) | 20 (14) | 6, 8, 31 | 2,009, 12,724 | 8,253 | 2,684 | pass, pass | none |
| IV-2_r2 | 5 (5, 4) | 17 (15) | 9, 11, 31 | 2,112, 12,722 | 8,860 | 2,749 | pass, pass | none |
| IV-2_r3 | 4 (4, 1) | 16 (13) | 9, 9, 30 | 2,391, 10,790 | 7,119 | 2,252 | pass, pass | none |
| IV-2_r4 | 5 (5, 1) | 16 (13) | 7, 7, 35 | 1,927, 11,367 | 7,515 | 2,670 | pass, pass | none |
| IV-2_r5 | 5 (5, 4) | 17 (14) | 7, 7, 31 | 2,111, 11,730 | 7,894 | 2,699 | pass, pass | none |
| IV-2_r6 | 5 (5, 1) | 20 (16) | 12, 18, 31 | 2,356, 12,576 | 8,444 | 2,641 | pass, pass | none |
| IV-2_r7 | 4 (4, 3) | 17 (13) | 8, 8, 26 | 2,391, 11,058 | 7,232 | 2,283 | pass, pass | none |
| IV-2_r8 | 5 (5, 4) | 17 (14) | 6, 8, 31 | 1,694, 12,184 | 8,401 | 2,754 | pass, pass | none |
| IV-2_r9 | 5 (5, 1) | 17 (14) | 9, 9, 31 | 2,478, 12,061 | 8,010 | 2,712 | pass, pass | none |
| IV-2_r10 | 5 (5, 1) | 19 (15) | 11, 15, 35 | 2,680, 11,862 | 7,779 | 2,582 | pass, pass | none |
| IV-2_r11 | 5 (5, 1) | 19 (16) | 14, 29, 34 | 2,664, 12,634 | 8,558 | 2,671 | pass, pass | none |
| IV-2_r12 | 5 (5, 4) | 18 (14) | 8, 8, 32 | 2,212, 12,145 | 8,070 | 2,617 | pass, pass | none |
| IV-2_r13 | 5 (5, 4) | 18 (14) | 7, 7, 31 | 2,103, 12,244 | 8,197 | 2,730 | pass, pass | none |
| IV-3_r0 | 5 (5, 3) | 17 (14) | 9, 13, 30 | 2,233, 11,720 | 7,811 | 2,597 | pass, pass | none |
| IV-3_r1 | 5 (5, 3) | 17 (14) | 8, 8, 30 | 1,907, 11,747 | 8,072 | 2,692 | pass, pass | none |
| IV-3_r2 | 4 (4, 2) | 15 (13) | 6, 8, 25 | 1,819, 10,423 | 7,155 | 2,231 | pass, pass | none |
| IV-3_r3 | 5 (5, 0) | 19 (15) | 12, 16, 32 | 2,320, 12,208 | 8,200 | 2,623 | pass, pass | none |
| IV-3_r4 | 5 (5, 3) | 17 (14) | 8, 12, 30 | 2,037, 11,499 | 7,826 | 2,591 | pass, pass | none |
| IV-3_r5 | 4 (4, 2) | 17 (14) | 9, 15, 25 | 2,039, 10,982 | 7,556 | 2,208 | pass, pass | none |
| IV-3_r6 | 5 (5, 3) | 17 (14) | 7, 7, 30 | 1,893, 11,607 | 7,970 | 2,642 | pass, pass | none |
| IV-3_r7 | 5 (5, 0) | 18 (15) | 11, 19, 29 | 2,456, 12,070 | 8,165 | 2,657 | pass, pass | none |
| IV-3_r8 | 5 (5, 1) | 17 (14) | 8, 8, 31 | 2,016, 11,746 | 8,018 | 2,626 | pass, pass | none |
| IV-3_r9 | 4 (4, 2) | 19 (15) | 9, 22, 25 | 2,105, 11,775 | 8,067 | 2,161 | pass, pass | none |
| IV-3_r10 | 5 (5, 3) | 16 (13) | 6, 6, 32 | 1,825, 11,655 | 7,836 | 2,712 | pass, pass | none |
| IV-3_r11 | 5 (5, 3) | 17 (13) | 6, 6, 30 | 2,023, 11,653 | 7,625 | 2,681 | pass, pass | none |
| IV-3_r12 | 5 (5, 0) | 17 (14) | 9, 13, 30 | 2,074, 11,462 | 7,757 | 2,626 | pass, pass | none |
| IV-3_r13 | 5 (5, 4) | 16 (13) | 6, 6, 32 | 1,829, 11,777 | 7,872 | 2,788 | pass, pass | none |
| IV-4_r0 | 4 (4, 1) | 16 (13) | 7, 7, 27 | 2,107, 10,523 | 7,149 | 2,312 | pass, pass | none |
| IV-4_r1 | 4 (4, 1) | 17 (14) | 9, 9, 27 | 2,360, 11,130 | 7,638 | 2,361 | pass, pass | none |
| IV-4_r2 | 4 (4, 1) | 17 (14) | 9, 9, 27 | 2,360, 10,891 | 7,446 | 2,310 | pass, pass | none |
| IV-4_r3 | 4 (4, 3) | 17 (14) | 9, 9, 27 | 2,469, 10,833 | 7,422 | 2,168 | pass, pass | none |
| IV-4_r4 | 4 (4, 1) | 18 (14) | 11, 11, 27 | 2,588, 11,242 | 7,491 | 2,272 | pass, pass | none |
| IV-4_r5 | 4 (4, 3) | 16 (13) | 10, 8, 27 | 2,334, 10,674 | 7,317 | 2,279 | pass, pass | none |
| IV-4_r6 | 4 (4, 1) | 19 (15) | 14, 18, 27 | 2,818, 11,674 | 7,854 | 2,310 | pass, pass | none |
| IV-4_r7 | 4 (4, 3) | 18 (15) | 13, 15, 27 | 2,733, 11,971 | 8,366 | 2,308 | pass, pass | none |
| IV-4_r8 | 4 (4, 1) | 18 (14) | 11, 11, 27 | 2,683, 11,077 | 7,336 | 2,140 | pass, pass | none |
| IV-4_r9 | 4 (4, 1) | 16 (13) | 7, 7, 27 | 2,107, 10,719 | 7,346 | 2,325 | pass, pass | none |
| IV-4_r10 | 4 (4, 3) | 18 (15) | 13, 17, 27 | 2,822, 11,408 | 7,846 | 2,187 | pass, pass | none |
| IV-4_r11 | 4 (4, 1) | 17 (14) | 10, 10, 27 | 2,485, 10,730 | 7,315 | 2,162 | pass, pass | none |
| IV-4_r12 | 4 (4, 1) | 17 (14) | 8, 10, 27 | 2,282, 11,238 | 7,695 | 2,272 | pass, pass | none |
| IV-4_r13 | 4 (4, 3) | 20 (16) | 13, 19, 26 | 2,913, 11,904 | 8,051 | 2,135 | pass, pass | none |
| IV-5_r0 | 4 (4, 3) | 17 (14) | 10, 10, 29 | 2,600, 11,324 | 7,716 | 2,200 | pass, pass | none |
| IV-5_r1 | 5 (5, 4) | 19 (15) | 9, 11, 31 | 2,490, 13,121 | 8,831 | 2,734 | pass, pass | none |
| IV-5_r2 | 5 (5, 1) | 18 (15) | 13, 18, 32 | 2,618, 12,336 | 8,305 | 2,661 | pass, pass | none |
| IV-5_r3 | 5 (5, 3) | 17 (14) | 8, 8, 31 | 2,381, 11,766 | 7,820 | 2,677 | pass, pass | none |
| IV-5_r4 | 5 (5, 1) | 17 (14) | 9, 9, 34 | 2,420, 11,536 | 7,503 | 2,637 | BLOCK, BLOCK | direction_words |
| IV-5_r5 | 5 (3, 1) | 18 (13) | 12, 12, 26 | 2,486, 11,232 | 6,924 | 2,544 | pass, pass | none |
| IV-5_r6 | 4 (4, 1) | 16 (13) | 10, 10, 27 | 2,471, 10,674 | 7,038 | 2,174 | pass, pass | none |
| IV-5_r7 | 5 (5, 1) | 18 (15) | 12, 12, 37 | 2,515, 12,723 | 8,615 | 2,702 | pass, pass | none |
| IV-5_r8 | 5 (5, 4) | 17 (14) | 9, 9, 32 | 2,292, 11,981 | 8,102 | 2,743 | pass, pass | none |
| IV-5_r9 | 5 (4, 3) | 17 (13) | 9, 9, 31 | 2,383, 11,538 | 7,248 | 2,638 | pass, pass | none |
| IV-5_r10 | 4 (4, 3) | 19 (15) | 14, 24, 29 | 2,884, 11,957 | 8,106 | 2,264 | pass, pass | none |
| IV-5_r11 | 5 (3, 1) | 18 (13) | 13, 18, 26 | 2,556, 10,876 | 6,559 | 2,536 | pass, pass | none |
| IV-5_r12 | 4 (3, 2) | 17 (13) | 12, 12, 26 | 2,674, 10,850 | 6,922 | 2,158 | pass, pass | none |
| IV-5_r13 | 5 (5, 3) | 21 (17) | 16, 24, 31 | 3,136, 13,226 | 8,877 | 2,623 | pass, pass | none |
| IV-7_r0 | 5 (5, 1) | 18 (15) | 12, 12, 31 | 2,684, 11,824 | 7,777 | 2,625 | pass, pass | none |
| IV-7_r1 | 5 (5, 1) | 18 (15) | 12, 12, 34 | 2,680, 12,697 | 8,532 | 2,772 | pass, pass | none |
| IV-7_r2 | 5 (3, 2) | 19 (14) | 13, 18, 26 | 2,797, 11,609 | 7,055 | 2,529 | pass, pass | none |
| IV-7_r3 | 5 (4, 1) | 17 (13) | 8, 8, 28 | 2,403, 10,860 | 6,694 | 2,542 | pass, pass | none |
| IV-7_r4 | 5 (5, 1) | 16 (14) | 8, 8, 31 | 2,116, 11,549 | 7,872 | 2,761 | pass, pass | none |
| IV-7_r5 | 5 (5, 4) | 17 (14) | 8, 8, 34 | 2,389, 12,057 | 8,059 | 2,720 | pass, pass | none |
| IV-7_r6 | 4 (4, 1) | 17 (14) | 11, 15, 27 | 2,574, 10,661 | 7,219 | 2,153 | pass, pass | none |
| IV-7_r7 | 5 (3, 1) | 17 (12) | 10, 10, 24 | 2,495, 10,559 | 6,194 | 2,482 | pass, pass | none |
| IV-7_r8 | 5 (5, 4) | 20 (17) | 15, 29, 34 | 3,147, 12,789 | 8,689 | 2,609 | pass, pass | none |
| IV-7_r9 | 5 (5, 4) | 16 (14) | 7, 7, 32 | 2,335, 11,979 | 8,146 | 2,844 | pass, pass | none |
| IV-7_r10 | 5 (5, 1) | 20 (17) | 14, 19, 32 | 2,714, 13,703 | 9,524 | 2,827 | pass, pass | none |
| IV-7_r11 | 5 (5, 1) | 22 (18) | 18, 33, 34 | 3,331, 13,311 | 9,023 | 2,598 | pass, pass | none |
| IV-7_r12 | 4 (4, 3) | 19 (16) | 15, 25, 29 | 2,994, 11,772 | 8,119 | 2,152 | pass, pass | none |
| IV-7_r13 | 5 (5, 1) | 17 (14) | 9, 9, 34 | 2,395, 12,327 | 8,265 | 2,785 | pass, pass | none |
| SR-1_r0 | 5 (5, 2) | 23 (18) | 18, 26, 36 | 4,632, 14,115 | 9,084 | 2,814 | pass, pass | none |
| SR-1_r1 | 5 (5, 1) | 21 (16) | 12, 17, 39 | 3,622, 11,322 | 6,869 | 2,425 | pass, pass | none |
| SR-1_r2 | 5 (5, 0) | 17 (14) | 8, 8, 36 | 2,286, 11,054 | 7,052 | 2,836 | pass, pass | none |
| SR-1_r3 | 5 (5, 1) | 23 (18) | 16, 31, 36 | 4,166, 13,011 | 8,193 | 2,651 | pass, pass | none |
| SR-1_r4 | 5 (4, 1) | 21 (16) | 14, 24, 34 | 3,814, 11,510 | 6,871 | 2,551 | pass, pass | none |
| SR-1_r5 | 5 (5, 1) | 21 (16) | 14, 17, 35 | 3,826, 12,631 | 7,891 | 2,807 | pass, pass | none |
| SR-1_r6 | 4 (4, 1) | 23 (18) | 18, 33, 33 | 4,634, 12,960 | 8,392 | 2,216 | pass, pass | none |
| SR-1_r7 | 5 (5, 1) | 24 (20) | 22, 34, 38 | 4,950, 14,236 | 9,285 | 2,714 | pass, pass | none |
| SR-1_r8 | 5 (5, 1) | 21 (16) | 12, 16, 34 | 3,661, 12,156 | 7,541 | 2,653 | pass, pass | none |
| SR-1_r9 | 5 (5, 1) | 20 (15) | 9, 9, 31 | 3,338, 11,169 | 6,837 | 2,623 | pass, pass | none |
| SR-1_r10 | 5 (5, 1) | 23 (18) | 15, 25, 32 | 4,417, 13,063 | 8,360 | 2,450 | pass, pass | none |
| SR-1_r11 | 4 (4, 1) | 20 (15) | 14, 12, 28 | 4,107, 10,722 | 6,657 | 2,146 | pass, pass | none |
| SR-1_r12 | 5 (5, 1) | 23 (18) | 17, 25, 33 | 4,371, 13,627 | 8,730 | 2,705 | pass, pass | none |
| SR-1_r13 | 5 (5, 1) | 23 (18) | 16, 31, 36 | 4,164, 13,053 | 8,238 | 2,644 | pass, pass | none |
| SR-2_r0 | 5 (5, 2) | 23 (18) | 15, 30, 34 | 4,020, 12,869 | 8,071 | 2,661 | pass, pass | none |
| SR-2_r1 | 5 (4, 0) | 21 (15) | 10, 20, 28 | 3,301, 11,066 | 6,340 | 2,527 | pass, pass | none |
| SR-2_r2 | 4 (3, 1) | 22 (16) | 15, 29, 21 | 4,042, 11,254 | 6,609 | 2,106 | pass, pass | none |
| SR-2_r3 | 4 (3, 1) | 19 (13) | 10, 8, 21 | 3,491, 10,415 | 5,954 | 2,154 | pass, pass | none |
| SR-2_r4 | 5 (5, 0) | 18 (14) | 4, 4, 29 | 2,679, 9,931 | 6,049 | 2,483 | pass, pass | none |
| SR-2_r5 | 5 (5, 1) | 22 (17) | 15, 23, 32 | 3,963, 12,413 | 7,832 | 2,734 | pass, pass | none |
| SR-2_r6 | 4 (3, 0) | 15 (12) | 8, 12, 21 | 1,748, 7,988 | 4,895 | 1,976 | pass, pass | none |
| SR-2_r7 | 5 (4, 1) | 18 (13) | 12, 14, 25 | 2,276, 9,222 | 5,243 | 2,488 | pass, pass | none |
| SR-2_r8 | 5 (5, 0) | 21 (16) | 10, 19, 34 | 3,326, 12,107 | 7,584 | 2,534 | pass, pass | none |
| SR-2_r9 | 4 (4, 0) | 21 (16) | 12, 26, 27 | 3,630, 10,688 | 6,444 | 2,193 | pass, pass | none |
| SR-2_r10 | 5 (5, 1) | 21 (16) | 12, 17, 38 | 3,709, 12,064 | 7,504 | 2,617 | pass, pass | none |
| SR-2_r11 | 4 (4, 1) | 18 (14) | 10, 15, 30 | 2,452, 9,883 | 6,239 | 2,074 | pass, pass | none |
| SR-2_r12 | 5 (3, 1) | 20 (14) | 11, 11, 25 | 3,837, 10,807 | 5,907 | 2,408 | pass, pass | none |
| SR-2_r13 | 5 (4, 0) | 20 (15) | 10, 19, 25 | 3,272, 10,153 | 5,829 | 2,485 | pass, pass | none |
| SR-3_r0 | 4 (3, 1) | 19 (14) | 14, 24, 25 | 2,515, 10,030 | 6,100 | 2,092 | pass, pass | none |
| SR-3_r1 | 5 (3, 1) | 18 (12) | 12, 14, 21 | 2,342, 8,658 | 4,423 | 2,353 | pass, pass | none |
| SR-3_r2 | 5 (4, 1) | 17 (12) | 9, 7, 25 | 2,016, 8,971 | 5,116 | 2,428 | pass, pass | none |
| SR-3_r3 | 5 (3, 0) | 16 (10) | 6, 4, 22 | 1,677, 8,298 | 4,222 | 2,421 | pass, pass | none |
| SR-3_r4 | 5 (3, 0) | 17 (11) | 7, 11, 23 | 1,661, 8,738 | 4,593 | 2,420 | pass, pass | none |
| SR-3_r5 | 4 (3, 1) | 18 (13) | 14, 21, 21 | 2,528, 9,113 | 5,412 | 1,968 | pass, pass | none |
| SR-3_r6 | 5 (4, 0) | 17 (12) | 7, 11, 25 | 1,713, 9,028 | 5,085 | 2,455 | pass, pass | none |
| SR-3_r7 | 5 (3, 1) | 18 (12) | 12, 14, 23 | 2,429, 9,460 | 5,106 | 2,380 | pass, pass | none |
| SR-3_r8 | 4 (3, 1) | 17 (12) | 12, 10, 28 | 2,536, 9,280 | 5,644 | 1,971 | pass, pass | none |
| SR-3_r9 | 5 (3, 1) | 20 (14) | 15, 25, 27 | 2,872, 11,191 | 6,567 | 2,547 | pass, pass | none |
| SR-3_r10 | 5 (5, 1) | 23 (19) | 19, 31, 34 | 4,339, 13,413 | 8,708 | 2,562 | pass, pass | none |
| SR-3_r11 | 5 (3, 1) | 18 (12) | 12, 10, 23 | 2,708, 10,056 | 5,630 | 2,426 | pass, pass | none |
| SR-3_r12 | 4 (3, 0) | 15 (10) | 4, 4, 21 | 1,293, 7,455 | 4,027 | 2,018 | pass, pass | none |
| SR-3_r13 | 5 (3, 1) | 18 (12) | 12, 14, 21 | 2,280, 9,410 | 5,132 | 2,452 | pass, pass | none |
| SR-4_r0 | 4 (4, 0) | 21 (16) | 13, 28, 31 | 3,746, 10,988 | 6,725 | 2,169 | pass, pass | none |
| SR-4_r1 | 4 (4, 1) | 21 (16) | 14, 23, 31 | 3,953, 11,569 | 7,302 | 2,192 | pass, pass | none |
| SR-4_r2 | 4 (4, 1) | 23 (18) | 18, 33, 36 | 4,618, 12,667 | 8,263 | 2,145 | pass, pass | none |
| SR-4_r3 | 4 (4, 1) | 21 (16) | 16, 24, 32 | 4,117, 12,293 | 7,874 | 2,360 | pass, pass | none |
| SR-4_r4 | 4 (4, 1) | 21 (16) | 16, 24, 32 | 4,121, 11,584 | 7,277 | 2,164 | pass, pass | none |
| SR-4_r5 | 4 (4, 2) | 22 (17) | 18, 31, 32 | 4,382, 12,945 | 8,366 | 2,368 | pass, pass | none |
| SR-4_r6 | 4 (4, 0) | 18 (13) | 6, 6, 31 | 3,088, 10,355 | 6,153 | 2,259 | pass, pass | none |
| SR-4_r7 | 4 (4, 1) | 22 (17) | 16, 26, 32 | 4,425, 12,622 | 8,048 | 2,336 | pass, pass | none |
| SR-4_r8 | 4 (4, 1) | 22 (18) | 18, 32, 28 | 4,354, 12,587 | 8,248 | 2,158 | pass, pass | none |
| SR-4_r9 | 4 (4, 2) | 22 (17) | 15, 30, 32 | 4,160, 12,533 | 7,977 | 2,322 | pass, pass | none |
| SR-4_r10 | 4 (4, 1) | 21 (17) | 16, 31, 33 | 4,106, 11,727 | 7,438 | 2,242 | pass, pass | none |
| SR-4_r11 | 4 (4, 2) | 20 (16) | 14, 29, 31 | 3,010, 11,543 | 7,695 | 2,214 | pass, pass | none |
| SR-4_r12 | 4 (4, 1) | 21 (17) | 16, 31, 32 | 4,110, 11,814 | 7,614 | 2,107 | pass, pass | none |
| SR-4_r13 | 4 (4, 1) | 22 (17) | 18, 31, 33 | 4,380, 11,980 | 7,568 | 2,195 | pass, pass | none |
| SR-5_r0 | 5 (5, 1) | 22 (17) | 13, 17, 37 | 4,116, 12,991 | 8,230 | 2,683 | pass, pass | none |
| SR-5_r1 | 5 (5, 1) | 23 (18) | 16, 26, 37 | 4,332, 13,912 | 8,968 | 2,791 | pass, pass | none |
| SR-5_r2 | 5 (5, 1) | 22 (17) | 16, 24, 36 | 4,177, 13,061 | 8,224 | 2,768 | pass, pass | none |
| SR-5_r3 | 4 (4, 1) | 20 (15) | 12, 12, 35 | 4,069, 11,814 | 7,554 | 2,174 | pass, pass | none |
| SR-5_r4 | 4 (4, 1) | 21 (16) | 15, 20, 33 | 4,272, 12,189 | 7,655 | 2,304 | pass, pass | none |
| SR-5_r5 | 5 (5, 1) | 22 (17) | 14, 24, 37 | 3,926, 11,953 | 7,376 | 2,500 | pass, pass | none |
| SR-5_r6 | 5 (5, 0) | 22 (18) | 15, 30, 35 | 3,948, 12,613 | 7,992 | 2,631 | pass, pass | none |
| SR-5_r7 | 4 (4, 1) | 23 (18) | 18, 33, 33 | 4,725, 12,238 | 7,887 | 2,134 | pass, pass | none |
| SR-5_r8 | 5 (5, 1) | 23 (18) | 16, 26, 38 | 4,458, 14,685 | 9,584 | 2,882 | pass, pass | none |
| SR-5_r9 | 5 (4, 1) | 22 (17) | 18, 26, 31 | 4,168, 13,190 | 8,231 | 2,718 | pass, pass | none |
| SR-5_r10 | 5 (5, 0) | 19 (14) | 6, 6, 34 | 3,104, 10,631 | 6,192 | 2,484 | pass, pass | none |
| SR-5_r11 | 5 (5, 0) | 22 (17) | 13, 28, 34 | 3,756, 12,061 | 7,474 | 2,520 | pass, pass | none |
| SR-5_r12 | 5 (5, 1) | 22 (18) | 16, 31, 40 | 4,170, 12,461 | 7,921 | 2,462 | pass, pass | none |
| SR-5_r13 | 5 (4, 1) | 24 (18) | 18, 28, 31 | 4,607, 13,702 | 8,501 | 2,664 | pass, pass | none |
| SR-7_r0 | 4 (4, 3) | 20 (16) | 17, 25, 31 | 3,260, 12,261 | 8,240 | 2,242 | pass, pass | none |
| SR-7_r1 | 5 (5, 0) | 19 (15) | 12, 19, 37 | 2,633, 11,296 | 7,266 | 2,649 | pass, pass | none |
| SR-7_r2 | 5 (5, 0) | 18 (14) | 8, 13, 35 | 2,054, 10,133 | 6,320 | 2,614 | pass, pass | none |
| SR-7_r3 | 4 (4, 0) | 17 (13) | 10, 8, 31 | 2,627, 10,011 | 6,297 | 2,282 | pass, pass | none |
| SR-7_r4 | 5 (5, 1) | 20 (15) | 11, 9, 36 | 3,436, 11,443 | 7,247 | 2,540 | pass, pass | none |
| SR-7_r5 | 4 (4, 1) | 18 (14) | 13, 16, 31 | 2,698, 10,974 | 7,183 | 2,184 | pass, pass | none |
| SR-7_r6 | 4 (4, 1) | 20 (16) | 15, 29, 33 | 3,036, 11,993 | 7,956 | 2,364 | pass, pass | none |
| SR-7_r7 | 5 (5, 1) | 18 (14) | 8, 8, 37 | 2,375, 11,105 | 7,034 | 2,672 | pass, pass | none |
| SR-7_r8 | 5 (5, 0) | 20 (16) | 12, 27, 37 | 2,630, 11,544 | 7,401 | 2,682 | pass, pass | none |
| SR-7_r9 | 4 (4, 2) | 19 (15) | 13, 18, 31 | 2,672, 11,155 | 7,385 | 2,242 | pass, pass | none |
| SR-7_r10 | 5 (5, 0) | 20 (16) | 12, 27, 36 | 2,630, 12,041 | 7,839 | 2,711 | pass, pass | none |
| SR-7_r11 | 4 (4, 0) | 18 (14) | 10, 20, 32 | 2,316, 9,880 | 6,311 | 2,181 | pass, pass | none |
| SR-7_r12 | 5 (5, 0) | 19 (15) | 12, 10, 36 | 2,705, 11,484 | 7,392 | 2,687 | pass, pass | none |
| SR-7_r13 | 4 (4, 1) | 19 (15) | 13, 23, 33 | 2,724, 10,518 | 6,813 | 2,168 | pass, pass | none |
