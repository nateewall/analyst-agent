# The most impactful label and savings by account on each MVP1 record

Owl plans pinned to 2026-12-06; market set `loop-v0`; the interim weakness library; the scripted policy, so no model was called; packet 2 built beside packet 1 with the Owl replay's rule words and not served; written by `benchmark/mvp1/label_table.py`. Optimizer `owl-2026.11.19+adapter8` and simulator `owl-2026.11.19+adapter8+replay5-v0hb0hr20261210` (the manifest joins the two as its engine), scenario library `owl-placeholder-1`, weakness library `interim-0.4` (contract 0.5.0), prompts 0.3.1, guard policy `placeholder-2`, packet version 1. Undo replays `undo-1`.

How to read it:

- **Tested**: a changed phase whose conversions or withdrawal mix moved; each moved change is taken out of the phase's years and the optimized plan replayed on the average-return path with every other year left to its rules. **Label**: the change with the largest effect above $500 (a year, on a spending plan); **tie**: two above it within $500 of each other; **none**: no change above it; **short**: taking a change out leaves the path short of the need, so nothing is said.
- **The same as the lead**: the label is the change of the phase's lead line.
- **Nothing out**: a withdrawal mix whose replay draws the same as the plan; it is never an effect.
- **The withdrawal phrase**: what taking the mix out removes, account by account, against how the lines moved against the base plan; it agrees where every moved line moves the phrase's way, and is opposite where one moves the other way.
- **Later years held**: each tested change's effect again, with every later year's conversions and withdrawals (the HSA's included) held at the optimized plan's own dollars and the income cap lifted there. Never said.
- **All paths**: on plans judged at their need, the labelled change's effect on heirs over the 1,000 paths, as the median path by path on the paths both versions fund. Never said.
- **Prose load**: the numbers the must-say claims make the prose hold, and the phrases they require, without the labels (before) and with them (after). Median / 90th percentile (nearest rank) / most, per plan.
- **Account lines**: each phase end's four lines under Savings held. A row prints unless both plans round to $0; it moved when the plans differ by more than $500.
- **The heirs' tax rate's readers**: plans on which a reader working from printed figures only gets the rate within 0.5%, never computing it here.

## The label

| What | Count | Design |
| --- | --- | --- |
| Records | 252: 252 answered; undo undo-1 252 | |
| Changed phases tested | 965 | 965 |
| Labelled (conversions / withdrawal mix), a near tie under its larger effect | 643 (404 / 239) | 644 (404 / 240) |
| Labelled, by phase (Pre-Social Security, Partial benefit, Full benefit, Early RMD, Last ten) | 151, 67, 165, 151, 109 | 151, 68, 165, 151, 109 |
| The same as the lead / differs (of which conversions) | 528 / 115 (115) | 529 / 115 (115) |
| None (need plans / spending plans) | 322 (120 / 202) | 321 (120 / 201) |
| Near ties | 1: IV-1_r6:partial_benefit | 1 |
| Short (taking a change out leaves the path short) | 0 | |
| Negative effects beyond -$500, logged | withdrawals 31 | 31, all withdrawal mixes |
| Self-check failures | 0 | 0 |
| Plans without labels, by reason | none | |
| Withdrawal mixes that take nothing out | 92 of 950 tested; the only test of 24 phases with no label; the lead's own change in 25 phases the conversions label | 92 of 950; 24; 25 |
| The withdrawal phrase against the lines against the base plan | agrees on 229 of 238; opposite on an account on 6 | 231 of 240; 6 |
| Withdrawal mixes that move the span's HSA draws, net over its years | 101 (64 by more than $500); 21 labels by more than $500 a year | 102 (97), each year's change summed unsigned; 21 |
| Plans with the disclosure | 140 | 140 |
| Plans with a label | 226 (31 of the 57 spending plans) | 226 (31) |

## Sizes and robustness

| What | Count | Design |
| --- | --- | --- |
| The label's effect on need plans, 10th / 50th / 90th percentile | $6,629 / $33,843 / $185,835 | |
| The label's effect on spending plans, a year | $522 / $625 / $976; at $600 or less 18, at $1,000 or less 38 | |
| Need-plan labels at $600 or less, at $1,000 or less | 0, 1 | |
| The outcome with later years held at the optimized plan's dollars | the same in 947 (633 labels, 314 with none in both); moved to the other change 4, lost 6, gained 8 | 951 |
| The label's figure held over as built, 10th / 50th / 90th percentile | 0.72 / 1 / 1.12; within 10% on 373 | |
| Need-plan labels whose all-path effect is above $500 / below -$500 / within | 393 / 51 / 157 | 393 / 51 of 601 |
| All-path above $500, by phase | Pre-Social Security 125 of 125, Partial benefit 47 of 60, Full benefit 113 of 159, Early RMD 99 of 148, Last ten 9 of 109 | |
| Later conversions a conversions label's change removes, 10th / 50th / 90th percentile | 0.05 / 0.59 / 1; all on 56 of 259 (over 99.9% on 57) | |
| Later withdrawals a withdrawal-mix label's change moves, by account totals | 0.13 / 0.38 / 1.39 | |
| Conversion labels whose later conversions fall by more than $500: cut by the income cap / by the smaller share | 256 / 0 | |
| The replay's seconds per plan, need plans (median / 90th / most) | 0.3 / 0.4 / 0.5 | |
| The replay's seconds per plan, spending plans | 1.9 / 2.7 / 3.7 | |

## The packet

| What | Before the labels | With them | Design |
| --- | --- | --- | --- |
| Numbers the prose must hold | 43 / 62 / 72 | 48 / 64 / 74 | 43 / 62 / 72 to 49 / 65 / 77 |
| Required phrases | 17 / 22 / 27 | 19 / 26 / 32 | 17 / 22 / 27 to 21 / 26 / 32 |
| Payload characters | 11,756.5 / 13,460 / 15,291 | 13,059 / 15,141 / 16,749 | |
| Guard `placeholder-2` on the code-written prose | | strict 251 of 252, lenient 251; failed: direction_words 1; records: IV-5_r4 | at least 251 |
| Guard `placeholder-2` on the plain prose | | strict 251 of 252, lenient 251; failed: direction_words 1; records: IV-5_r4 | at least 251 |
| Guard `placeholder-2` on the code-written reply, with the table | | strict 147 of 252, lenient 147; failed: direction_words 1, forbidden_phrases 1, number_provenance 3, plan_attribution 102; records: BR-7_r0, BR-7_r2, BR-7_r3, BR-7_r5, BR-7_r10, BU-3_r1, BU-3_r2, BU-3_r5, BU-3_r9, BU-4_r3, BU-4_r6, BU-4_r13, BU-5_r4, BU-5_r6, IV-1_r6, IV-1_r7, IV-1_r8, IV-1_r13, IV-2_r1, IV-2_r6, IV-2_r8, IV-2_r10, IV-3_r2, IV-3_r5, IV-3_r9, IV-4_r4, IV-4_r8, IV-4_r11, IV-4_r12, IV-5_r0, IV-5_r1, IV-5_r4, IV-5_r9, IV-5_r11, IV-5_r13, IV-7_r0, IV-7_r1, IV-7_r2, IV-7_r3, IV-7_r7, IV-7_r11, IV-7_r12, SR-1_r0, SR-1_r1, SR-1_r3, SR-1_r4, SR-1_r5, SR-1_r6, SR-1_r7, SR-1_r8, SR-1_r9, SR-1_r10, SR-1_r11, SR-1_r12, SR-1_r13, SR-2_r1, SR-2_r2, SR-2_r3, SR-2_r6, SR-2_r7, SR-2_r8, SR-2_r9, SR-2_r13, SR-3_r0, SR-3_r1, SR-3_r2, SR-3_r3, SR-3_r4, SR-3_r5, SR-3_r6, SR-3_r7, SR-3_r10, SR-3_r11, SR-3_r12, SR-3_r13, SR-4_r5, SR-4_r6, SR-4_r7, SR-4_r8, SR-4_r11, SR-4_r13, SR-5_r0, SR-5_r2, SR-5_r3, SR-5_r4, SR-5_r5, SR-5_r6, SR-5_r7, SR-5_r9, SR-5_r11, SR-5_r12, SR-5_r13, SR-7_r0, SR-7_r1, SR-7_r2, SR-7_r3, SR-7_r4, SR-7_r5, SR-7_r6, SR-7_r7, SR-7_r8, SR-7_r9, SR-7_r10, SR-7_r11, SR-7_r12 | 155 of 252 at step 5's commit |
| Leak scan | | protected terms 0, a rule's line stated 0, single-year figures in a tagged phase 0 | 0 |

## Savings by account

| Phase end | Ends | Taxable prints / moved | Pre-tax prints / moved | Roth prints / moved | HSA prints / moved | Largest difference |
| --- | --- | --- | --- | --- | --- | --- |
| Pre-Social Security | 178 | 62 / 61 | 178 / 178 | 178 / 178 | 178 / 48 | Pre-tax 139, Roth 38, HSA 1 |
| Partial benefit | 124 | 70 / 30 | 124 / 124 | 124 / 124 | 124 / 39 | Pre-tax 97, Roth 27 |
| Full benefit | 249 | 150 / 24 | 249 / 248 | 249 / 249 | 249 / 75 | Pre-tax 205, Roth 44 |
| Early RMD | 252 | 215 / 109 | 252 / 251 | 252 / 252 | 252 / 98 | Pre-tax 139, Roth 113 |
| Last ten | 252 | 192 / 99 | 195 / 122 | 195 / 195 | 195 / 191 | Taxable 29, Pre-tax 32, Roth 191 |

| What | Count | Design |
| --- | --- | --- |
| Account rows per plan (median / 90th / most; least) | 15 / 19 / 20; least 8 | 15 / 19 / 20; least 8 |
| Plan sides whose rounded parts add to Savings held only within $1 or $2, halves rounded up as printed | 655 of 2,110 | 652 of 2,110, halves rounded to even |
| Small rows (under $1,000) | Taxable 373, Pre-tax 73, Roth 0, HSA 29 | Taxable 373, Pre-tax 73, HSA 29 |
| Phase ends whose parts miss Savings held by more than a cent | 0 | 0 |

## The heirs' tax rate's readers

| Readers | Plan side | By the HSA | By the pre-tax account | From the end's Savings held | Plans | Design |
| --- | --- | --- | --- | --- | --- | --- |
| Without the account split | Base plan | 21 | 17 | 0 | 38 | at most 38 (21 / 17 / 0) |
| Without the account split | Optimized plan | 0 | 1 | 0 | 1: BU-5_r3 | not measured |
| With it | Base plan | 70 | 119 | 180 | 193 | about 182 |
| With it | Optimized plan | 0 | 1 | 1 | 1: BU-5_r3 | not measured |

## Records

| Record | Goal | Labels (none, tie, short) | Seconds | Numbers before, after | Guard: prose, plain, reply | Account rows |
| --- | --- | --- | ---: | --- | --- | ---: |
| BR-7_r0 | estate | pre_ss conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 48, 51 | pass, pass, BLOCK | 16 |
| BR-7_r1 | estate | pre_ss conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 51, 54 | pass, pass, pass | 16 |
| BR-7_r2 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 43, 45 | pass, pass, BLOCK | 19 |
| BR-7_r3 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 60, 69 | pass, pass, BLOCK | 19 |
| BR-7_r4 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 46, 54 | pass, pass, pass | 15 |
| BR-7_r5 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 43, 47 | pass, pass, BLOCK | 19 |
| BR-7_r6 | estate | pre_ss conversions, full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.3 | 61, 65 | pass, pass, pass | 15 |
| BR-7_r7 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 43, 50 | pass, pass, pass | 18 |
| BR-7_r8 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 41, 45 | pass, pass, pass | 19 |
| BR-7_r9 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 52, 58 | pass, pass, pass | 15 |
| BR-7_r10 | estate | pre_ss conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 57, 60 | pass, pass, BLOCK | 14 |
| BR-7_r11 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 33, 41 | pass, pass, pass | 15 |
| BR-7_r12 | estate | pre_ss conversions, partial_benefit conversions, full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.4 | 50, 55 | pass, pass, pass | 20 |
| BR-7_r13 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 49, 58 | pass, pass, pass | 19 |
| BU-1_r0 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 37, 40 | pass, pass, pass | 12 |
| BU-1_r1 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 30, 33 | pass, pass, pass | 12 |
| BU-1_r2 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 30, 33 | pass, pass, pass | 12 |
| BU-1_r3 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 44, 47 | pass, pass, pass | 9 |
| BU-1_r4 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 37, 40 | pass, pass, pass | 12 |
| BU-1_r5 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 37, 40 | pass, pass, pass | 12 |
| BU-1_r6 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 36, 39 | pass, pass, pass | 12 |
| BU-1_r7 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 30, 33 | pass, pass, pass | 12 |
| BU-1_r8 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 36, 39 | pass, pass, pass | 12 |
| BU-1_r9 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 33, 36 | pass, pass, pass | 12 |
| BU-1_r10 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 12 |
| BU-1_r11 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 44, 47 | pass, pass, pass | 12 |
| BU-1_r12 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 38, 41 | pass, pass, pass | 10 |
| BU-1_r13 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 30, 33 | pass, pass, pass | 12 |
| BU-2_r0 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 8 |
| BU-2_r1 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 38, 41 | pass, pass, pass | 9 |
| BU-2_r2 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 8 |
| BU-2_r3 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 37, 40 | pass, pass, pass | 11 |
| BU-2_r4 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 11 |
| BU-2_r5 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 11 |
| BU-2_r6 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 53, 56 | pass, pass, pass | 11 |
| BU-2_r7 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 47, 50 | pass, pass, pass | 11 |
| BU-2_r8 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 54, 57 | pass, pass, pass | 11 |
| BU-2_r9 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 50, 53 | pass, pass, pass | 12 |
| BU-2_r10 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 12 |
| BU-2_r11 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 31, 34 | pass, pass, pass | 9 |
| BU-2_r12 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 37, 40 | pass, pass, pass | 11 |
| BU-2_r13 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 9 |
| BU-3_r0 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 48, 51 | pass, pass, pass | 11 |
| BU-3_r1 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 43, 46 | pass, pass, BLOCK | 10 |
| BU-3_r2 | estate | full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 26, 31 | pass, pass, BLOCK | 11 |
| BU-3_r3 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 32, 35 | pass, pass, pass | 9 |
| BU-3_r4 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 36, 39 | pass, pass, pass | 9 |
| BU-3_r5 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 25, 28 | pass, pass, BLOCK | 10 |
| BU-3_r6 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 38, 41 | pass, pass, pass | 11 |
| BU-3_r7 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 34, 37 | pass, pass, pass | 9 |
| BU-3_r8 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 25, 28 | pass, pass, pass | 11 |
| BU-3_r9 | estate | full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 51, 56 | pass, pass, BLOCK | 11 |
| BU-3_r10 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 25, 28 | pass, pass, pass | 9 |
| BU-3_r11 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 27, 30 | pass, pass, pass | 10 |
| BU-3_r12 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.2 | 49, 52 | pass, pass, pass | 11 |
| BU-3_r13 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 35, 38 | pass, pass, pass | 9 |
| BU-4_r0 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 46, 49 | pass, pass, pass | 11 |
| BU-4_r1 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 49, 53 | pass, pass, pass | 15 |
| BU-4_r2 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.3 | 48, 52 | pass, pass, pass | 16 |
| BU-4_r3 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 44, 47 | pass, pass, BLOCK | 11 |
| BU-4_r4 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 31, 35 | pass, pass, pass | 16 |
| BU-4_r5 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 31, 35 | pass, pass, pass | 16 |
| BU-4_r6 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 47, 50 | pass, pass, BLOCK | 12 |
| BU-4_r7 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 53, 56 | pass, pass, pass | 12 |
| BU-4_r8 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 55, 59 | pass, pass, pass | 16 |
| BU-4_r9 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 37, 40 | pass, pass, pass | 12 |
| BU-4_r10 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 43, 46 | pass, pass, pass | 12 |
| BU-4_r11 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 57, 61 | pass, pass, pass | 16 |
| BU-4_r12 | estate | partial_benefit withdrawals, full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.3 | 57, 61 | pass, pass, pass | 16 |
| BU-4_r13 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 40, 43 | pass, pass, BLOCK | 8 |
| BU-5_r0 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 27, 30 | pass, pass, pass | 12 |
| BU-5_r1 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 51, 54 | pass, pass, pass | 11 |
| BU-5_r2 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 12 |
| BU-5_r3 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 31, 34 | pass, pass, pass | 12 |
| BU-5_r4 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 44, 47 | pass, pass, BLOCK | 12 |
| BU-5_r5 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 30, 33 | pass, pass, pass | 12 |
| BU-5_r6 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 46, 49 | pass, pass, BLOCK | 10 |
| BU-5_r7 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 54, 57 | pass, pass, pass | 10 |
| BU-5_r8 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 30, 33 | pass, pass, pass | 9 |
| BU-5_r9 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 52, 55 | pass, pass, pass | 12 |
| BU-5_r10 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 51, 54 | pass, pass, pass | 12 |
| BU-5_r11 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 29, 32 | pass, pass, pass | 12 |
| BU-5_r12 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 52, 55 | pass, pass, pass | 12 |
| BU-5_r13 | estate | full_benefit withdrawals, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.2 | 34, 37 | pass, pass, pass | 9 |
| IV-1_r0 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 50, 56 | pass, pass, pass | 14 |
| IV-1_r1 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 39, 50 | pass, pass, pass | 19 |
| IV-1_r2 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 36, 38 | pass, pass, pass | 19 |
| IV-1_r3 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 40, 49 | pass, pass, pass | 20 |
| IV-1_r4 | estate | pre_ss conversions, partial_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 48, 55 | pass, pass, pass | 15 |
| IV-1_r5 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 53, 55 | pass, pass, pass | 19 |
| IV-1_r6 | estate | pre_ss conversions, partial_benefit conversions+withdrawals, full_benefit conversions, early_rmd conversions, last_ten none (1, 1, 0) | 0.4 | 52, 60 | pass, pass, BLOCK | 19 |
| IV-1_r7 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 39, 45 | pass, pass, BLOCK | 14 |
| IV-1_r8 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 34, 36 | pass, pass, BLOCK | 15 |
| IV-1_r9 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 40, 49 | pass, pass, pass | 18 |
| IV-1_r10 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 36, 38 | pass, pass, pass | 19 |
| IV-1_r11 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 35, 37 | pass, pass, pass | 19 |
| IV-1_r12 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 46, 48 | pass, pass, pass | 15 |
| IV-1_r13 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 39, 48 | pass, pass, BLOCK | 17 |
| IV-2_r0 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.4 | 63, 68 | pass, pass, pass | 19 |
| IV-2_r1 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 39, 48 | pass, pass, BLOCK | 20 |
| IV-2_r2 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 42, 51 | pass, pass, pass | 20 |
| IV-2_r3 | estate | pre_ss conversions, full_benefit conversions, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.3 | 39, 43 | pass, pass, pass | 15 |
| IV-2_r4 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.4 | 42, 47 | pass, pass, pass | 20 |
| IV-2_r5 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 38, 47 | pass, pass, pass | 20 |
| IV-2_r6 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.4 | 49, 54 | pass, pass, BLOCK | 20 |
| IV-2_r7 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.3 | 34, 42 | pass, pass, pass | 16 |
| IV-2_r8 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 39, 48 | pass, pass, BLOCK | 20 |
| IV-2_r9 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.4 | 40, 45 | pass, pass, pass | 20 |
| IV-2_r10 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 50, 54 | pass, pass, BLOCK | 18 |
| IV-2_r11 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.4 | 63, 68 | pass, pass, pass | 19 |
| IV-2_r12 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 40, 47 | pass, pass, pass | 19 |
| IV-2_r13 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten withdrawals (0, 0, 0) | 0.4 | 38, 45 | pass, pass, pass | 20 |
| IV-3_r0 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 43, 50 | pass, pass, pass | 20 |
| IV-3_r1 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 38, 47 | pass, pass, pass | 20 |
| IV-3_r2 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 33, 41 | pass, pass, BLOCK | 16 |
| IV-3_r3 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd withdrawals, last_ten none (1, 0, 0) | 0.4 | 48, 53 | pass, pass, pass | 20 |
| IV-3_r4 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 42, 49 | pass, pass, pass | 20 |
| IV-3_r5 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 40, 46 | pass, pass, BLOCK | 16 |
| IV-3_r6 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 37, 46 | pass, pass, pass | 20 |
| IV-3_r7 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 48, 52 | pass, pass, pass | 20 |
| IV-3_r8 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 39, 46 | pass, pass, pass | 20 |
| IV-3_r9 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 47, 53 | pass, pass, BLOCK | 16 |
| IV-3_r10 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 38, 47 | pass, pass, pass | 20 |
| IV-3_r11 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 36, 45 | pass, pass, pass | 20 |
| IV-3_r12 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.4 | 43, 47 | pass, pass, pass | 20 |
| IV-3_r13 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 38, 47 | pass, pass, pass | 19 |
| IV-4_r0 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 34, 42 | pass, pass, pass | 15 |
| IV-4_r1 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 36, 44 | pass, pass, pass | 15 |
| IV-4_r2 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 36, 44 | pass, pass, pass | 15 |
| IV-4_r3 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 36, 42 | pass, pass, pass | 14 |
| IV-4_r4 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 38, 46 | pass, pass, BLOCK | 14 |
| IV-4_r5 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 35, 43 | pass, pass, pass | 14 |
| IV-4_r6 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 45, 53 | pass, pass, pass | 15 |
| IV-4_r7 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 42, 50 | pass, pass, pass | 14 |
| IV-4_r8 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 38, 44 | pass, pass, BLOCK | 14 |
| IV-4_r9 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 34, 42 | pass, pass, pass | 15 |
| IV-4_r10 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 44, 52 | pass, pass, pass | 15 |
| IV-4_r11 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 37, 43 | pass, pass, BLOCK | 14 |
| IV-4_r12 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 37, 45 | pass, pass, BLOCK | 15 |
| IV-4_r13 | estate | pre_ss conversions, full_benefit conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 45, 48 | pass, pass, pass | 15 |
| IV-5_r0 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 39, 45 | pass, pass, BLOCK | 14 |
| IV-5_r1 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 42, 51 | pass, pass, BLOCK | 20 |
| IV-5_r2 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 50, 59 | pass, pass, pass | 19 |
| IV-5_r3 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 39, 48 | pass, pass, pass | 17 |
| IV-5_r4 | estate | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 0.4 | 43, 45 | BLOCK, BLOCK, BLOCK | 19 |
| IV-5_r5 | estate | pre_ss conversions, early_rmd withdrawals, last_ten withdrawals (0, 0, 0) | 0.3 | 38, 41 | pass, pass, pass | 18 |
| IV-5_r6 | estate | pre_ss conversions, partial_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 37, 45 | pass, pass, pass | 14 |
| IV-5_r7 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 49, 56 | pass, pass, pass | 19 |
| IV-5_r8 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 41, 50 | pass, pass, pass | 19 |
| IV-5_r9 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 40, 48 | pass, pass, BLOCK | 19 |
| IV-5_r10 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 53, 61 | pass, pass, pass | 15 |
| IV-5_r11 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 44, 46 | pass, pass, BLOCK | 19 |
| IV-5_r12 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 38, 40 | pass, pass, pass | 15 |
| IV-5_r13 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 55, 64 | pass, pass, BLOCK | 17 |
| IV-7_r0 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 43, 52 | pass, pass, BLOCK | 17 |
| IV-7_r1 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 46, 55 | pass, pass, BLOCK | 17 |
| IV-7_r2 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.2 | 44, 46 | pass, pass, BLOCK | 17 |
| IV-7_r3 | estate | pre_ss conversions, partial_benefit none, early_rmd none, last_ten none (3, 0, 0) | 0.3 | 36, 38 | pass, pass, BLOCK | 19 |
| IV-7_r4 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 39, 48 | pass, pass, pass | 18 |
| IV-7_r5 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 42, 51 | pass, pass, pass | 18 |
| IV-7_r6 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 42, 48 | pass, pass, pass | 14 |
| IV-7_r7 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 34, 36 | pass, pass, BLOCK | 19 |
| IV-7_r8 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 63, 70 | pass, pass, pass | 17 |
| IV-7_r9 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 39, 48 | pass, pass, pass | 19 |
| IV-7_r10 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.4 | 51, 60 | pass, pass, pass | 20 |
| IV-7_r11 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.4 | 67, 74 | pass, pass, BLOCK | 17 |
| IV-7_r12 | estate | pre_ss conversions, full_benefit conversions, early_rmd conversions, last_ten none (1, 0, 0) | 0.3 | 54, 60 | pass, pass, BLOCK | 14 |
| IV-7_r13 | estate | pre_ss conversions, partial_benefit conversions, full_benefit conversions, early_rmd conversions, last_ten conversions (0, 0, 0) | 0.5 | 43, 52 | pass, pass, pass | 19 |
| SR-1_r0 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.2 | 62, 64 | pass, pass, BLOCK | 17 |
| SR-1_r1 | spending | pre_ss none, partial_benefit none, full_benefit none, last_ten none (4, 0, 0) | 2.0 | 56, 57 | pass, pass, BLOCK | 14 |
| SR-1_r2 | spending | pre_ss conversions, partial_benefit conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 2.6 | 44, 47 | pass, pass, pass | 14 |
| SR-1_r3 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.0 | 67, 69 | pass, pass, BLOCK | 17 |
| SR-1_r4 | spending | pre_ss none, partial_benefit none, last_ten none (3, 0, 0) | 1.3 | 58, 59 | pass, pass, BLOCK | 14 |
| SR-1_r5 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.0 | 52, 54 | pass, pass, BLOCK | 17 |
| SR-1_r6 | spending | pre_ss conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 1.9 | 66, 68 | pass, pass, BLOCK | 12 |
| SR-1_r7 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.1 | 72, 74 | pass, pass, BLOCK | 13 |
| SR-1_r8 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.1 | 50, 52 | pass, pass, BLOCK | 12 |
| SR-1_r9 | spending | pre_ss none, partial_benefit none, full_benefit none, last_ten none (4, 0, 0) | 1.3 | 40, 41 | pass, pass, BLOCK | 15 |
| SR-1_r10 | spending | pre_ss conversions, partial_benefit none, early_rmd none, last_ten none (3, 0, 0) | 2.0 | 57, 59 | pass, pass, BLOCK | 12 |
| SR-1_r11 | spending | pre_ss none, full_benefit none, last_ten none (3, 0, 0) | 1.3 | 40, 41 | pass, pass, BLOCK | 11 |
| SR-1_r12 | spending | pre_ss conversions, partial_benefit withdrawals, full_benefit none, early_rmd withdrawals, last_ten none (2, 0, 0) | 3.4 | 58, 62 | pass, pass, BLOCK | 13 |
| SR-1_r13 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.8 | 67, 69 | pass, pass, BLOCK | 17 |
| SR-2_r0 | estate | pre_ss conversions, partial_benefit none, full_benefit withdrawals, early_rmd withdrawals, last_ten none (2, 0, 0) | 0.3 | 64, 68 | pass, pass, pass | 15 |
| SR-2_r1 | estate | pre_ss conversions, partial_benefit none, last_ten none (2, 0, 0) | 0.3 | 48, 50 | pass, pass, BLOCK | 16 |
| SR-2_r2 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 50, 52 | pass, pass, BLOCK | 14 |
| SR-2_r3 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 29, 31 | pass, pass, BLOCK | 14 |
| SR-2_r4 | estate | pre_ss conversions, partial_benefit withdrawals, full_benefit conversions, early_rmd conversions (0, 0, 0) | 0.3 | 33, 37 | pass, pass, pass | 19 |
| SR-2_r5 | estate | pre_ss conversions, partial_benefit none, full_benefit withdrawals, early_rmd none, last_ten none (3, 0, 0) | 0.3 | 55, 58 | pass, pass, pass | 15 |
| SR-2_r6 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 33, 35 | pass, pass, BLOCK | 12 |
| SR-2_r7 | estate | pre_ss conversions, partial_benefit none (1, 0, 0) | 0.2 | 39, 41 | pass, pass, BLOCK | 18 |
| SR-2_r8 | estate | pre_ss conversions, partial_benefit withdrawals, full_benefit withdrawals, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 53, 57 | pass, pass, BLOCK | 17 |
| SR-2_r9 | estate | pre_ss conversions, full_benefit withdrawals, last_ten none (1, 0, 0) | 0.3 | 53, 56 | pass, pass, BLOCK | 12 |
| SR-2_r10 | spending | pre_ss none, partial_benefit none, full_benefit none, last_ten none (4, 0, 0) | 1.4 | 55, 56 | pass, pass, pass | 16 |
| SR-2_r11 | estate | pre_ss conversions, full_benefit withdrawals, early_rmd none (1, 0, 0) | 0.2 | 45, 48 | pass, pass, pass | 15 |
| SR-2_r12 | estate | pre_ss conversions (0, 0, 0) | 0.2 | 36, 37 | pass, pass, pass | 18 |
| SR-2_r13 | estate | pre_ss conversions, partial_benefit none, last_ten none (2, 0, 0) | 0.3 | 44, 48 | pass, pass, BLOCK | 14 |
| SR-3_r0 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 49, 51 | pass, pass, BLOCK | 15 |
| SR-3_r1 | estate | pre_ss conversions (0, 0, 0) | 0.2 | 35, 36 | pass, pass, BLOCK | 18 |
| SR-3_r2 | estate | pre_ss conversions, full_benefit conversions, last_ten none (1, 0, 0) | 0.2 | 32, 35 | pass, pass, BLOCK | 19 |
| SR-3_r3 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 26, 28 | pass, pass, BLOCK | 15 |
| SR-3_r4 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 34, 36 | pass, pass, BLOCK | 16 |
| SR-3_r5 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 42, 44 | pass, pass, BLOCK | 13 |
| SR-3_r6 | estate | pre_ss conversions, partial_benefit none, last_ten none (2, 0, 0) | 0.2 | 36, 38 | pass, pass, BLOCK | 15 |
| SR-3_r7 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 37, 39 | pass, pass, BLOCK | 18 |
| SR-3_r8 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 38, 40 | pass, pass, pass | 13 |
| SR-3_r9 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.3 | 52, 54 | pass, pass, pass | 17 |
| SR-3_r10 | estate | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none (3, 0, 0) | 0.3 | 65, 67 | pass, pass, BLOCK | 17 |
| SR-3_r11 | estate | pre_ss conversions, early_rmd none, last_ten none (2, 0, 0) | 0.2 | 33, 35 | pass, pass, BLOCK | 18 |
| SR-3_r12 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 25, 27 | pass, pass, BLOCK | 12 |
| SR-3_r13 | estate | pre_ss conversions, last_ten none (1, 0, 0) | 0.2 | 35, 37 | pass, pass, BLOCK | 17 |
| SR-4_r0 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 59, 60 | pass, pass, pass | 11 |
| SR-4_r1 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.5 | 54, 55 | pass, pass, pass | 9 |
| SR-4_r2 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 69, 70 | pass, pass, pass | 12 |
| SR-4_r3 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 56, 57 | pass, pass, pass | 9 |
| SR-4_r4 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 56, 57 | pass, pass, pass | 9 |
| SR-4_r5 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.2 | 63, 64 | pass, pass, BLOCK | 13 |
| SR-4_r6 | spending | pre_ss none, full_benefit none, last_ten none (3, 0, 0) | 1.2 | 37, 38 | pass, pass, BLOCK | 11 |
| SR-4_r7 | spending | pre_ss conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 1.9 | 58, 60 | pass, pass, BLOCK | 14 |
| SR-4_r8 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 60, 61 | pass, pass, BLOCK | 9 |
| SR-4_r9 | spending | pre_ss conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 1.8 | 62, 64 | pass, pass, pass | 10 |
| SR-4_r10 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 64, 65 | pass, pass, pass | 12 |
| SR-4_r11 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.2 | 60, 61 | pass, pass, BLOCK | 11 |
| SR-4_r12 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 63, 64 | pass, pass, pass | 11 |
| SR-4_r13 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.3 | 64, 65 | pass, pass, BLOCK | 11 |
| SR-5_r0 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.1 | 54, 56 | pass, pass, BLOCK | 12 |
| SR-5_r1 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.1 | 63, 65 | pass, pass, pass | 16 |
| SR-5_r2 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd withdrawals, last_ten none (3, 0, 0) | 2.8 | 60, 63 | pass, pass, BLOCK | 16 |
| SR-5_r3 | spending | pre_ss none, full_benefit none, last_ten none (3, 0, 0) | 1.2 | 47, 48 | pass, pass, BLOCK | 13 |
| SR-5_r4 | spending | pre_ss conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 1.8 | 53, 55 | pass, pass, BLOCK | 9 |
| SR-5_r5 | spending | pre_ss none, partial_benefit none, last_ten none (3, 0, 0) | 1.2 | 61, 62 | pass, pass, BLOCK | 16 |
| SR-5_r6 | spending | pre_ss none, partial_benefit none, full_benefit none, last_ten none (4, 0, 0) | 1.5 | 65, 66 | pass, pass, BLOCK | 16 |
| SR-5_r7 | spending | pre_ss none, full_benefit none, last_ten none (3, 0, 0) | 1.1 | 66, 67 | pass, pass, BLOCK | 13 |
| SR-5_r8 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.4 | 64, 66 | pass, pass, pass | 16 |
| SR-5_r9 | spending | pre_ss conversions, partial_benefit none, early_rmd none, last_ten none (3, 0, 0) | 1.9 | 57, 59 | pass, pass, BLOCK | 17 |
| SR-5_r10 | spending | pre_ss withdrawals, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.0 | 40, 42 | pass, pass, pass | 17 |
| SR-5_r11 | spending | pre_ss none, partial_benefit none, full_benefit none, early_rmd none, last_ten none (5, 0, 0) | 1.3 | 62, 63 | pass, pass, BLOCK | 17 |
| SR-5_r12 | spending | pre_ss none, partial_benefit none, full_benefit none, early_rmd none, last_ten none (5, 0, 0) | 2.0 | 71, 72 | pass, pass, BLOCK | 14 |
| SR-5_r13 | spending | pre_ss conversions, partial_benefit withdrawals, early_rmd none, last_ten none (2, 0, 0) | 2.3 | 59, 62 | pass, pass, BLOCK | 15 |
| SR-7_r0 | spending | partial_benefit none, full_benefit conversions, early_rmd withdrawals, last_ten none (2, 0, 0) | 2.7 | 56, 59 | pass, pass, BLOCK | 14 |
| SR-7_r1 | spending | pre_ss conversions, partial_benefit none, full_benefit withdrawals, early_rmd none, last_ten none (3, 0, 0) | 3.4 | 56, 59 | pass, pass, BLOCK | 16 |
| SR-7_r2 | spending | pre_ss conversions, partial_benefit none, full_benefit withdrawals, early_rmd none, last_ten none (3, 0, 0) | 3.1 | 48, 51 | pass, pass, BLOCK | 13 |
| SR-7_r3 | spending | pre_ss none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 1.4 | 39, 40 | pass, pass, BLOCK | 14 |
| SR-7_r4 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.3 | 45, 47 | pass, pass, BLOCK | 12 |
| SR-7_r5 | spending | partial_benefit conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 2.5 | 47, 49 | pass, pass, BLOCK | 10 |
| SR-7_r6 | spending | partial_benefit conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 2.3 | 62, 64 | pass, pass, BLOCK | 12 |
| SR-7_r7 | spending | pre_ss conversions, partial_benefit none, full_benefit none, early_rmd none, last_ten none (4, 0, 0) | 2.3 | 45, 47 | pass, pass, BLOCK | 15 |
| SR-7_r8 | spending | pre_ss conversions, partial_benefit conversions, full_benefit withdrawals, early_rmd none, last_ten none (2, 0, 0) | 3.7 | 64, 68 | pass, pass, BLOCK | 15 |
| SR-7_r9 | spending | pre_ss none, full_benefit conversions, early_rmd none, last_ten none (3, 0, 0) | 2.2 | 49, 51 | pass, pass, BLOCK | 12 |
| SR-7_r10 | spending | pre_ss none, partial_benefit none, full_benefit none, early_rmd none, last_ten none (5, 0, 0) | 1.9 | 63, 64 | pass, pass, BLOCK | 18 |
| SR-7_r11 | spending | pre_ss conversions, full_benefit none, early_rmd none, last_ten none (3, 0, 0) | 2.3 | 52, 54 | pass, pass, BLOCK | 11 |
| SR-7_r12 | spending | pre_ss none, partial_benefit none, full_benefit none, early_rmd none, last_ten none (5, 0, 0) | 1.7 | 46, 47 | pass, pass, BLOCK | 14 |
| SR-7_r13 | spending | partial_benefit conversions, full_benefit withdrawals, early_rmd none, last_ten none (2, 0, 0) | 2.7 | 56, 59 | pass, pass, pass | 11 |
