# What each decision of 2026-12-09 and 2026-12-10 changed

Owl plans pinned to 2026-12-06; market set `loop-v0` (1,000 paths, seed 1001); written by `benchmark/mvp1/decision_effects.py`. Engine `owl-2026.11.19+adapter7+replay4-v0hb0hr20261210`, scenario library `owl-placeholder-1`.

MVP1 step 3 ran Owl with the 2025 tax law ending in 2032, held the optimized plan's ordinary income to what Owl charged, spent its HSA down evenly from 65, let its top-up draw all of the HSA before Roth, and replayed the base plan with HSA draws capped at each year's medical costs. The four decisions of 2026-12-09 changed the first, second, third and last of these, and the decision of 2026-12-10 the top-up. Their effects are measured in steps, each on the previous step's settings, so the steps add up to the change from step 3 to the engine now. Decisions 1 to 4 are measured with the top-up of their day:

1. **Decision 2, the 2025 tax law never expires:** Owl solves each plan again under current law. Before, the brackets and the smaller standard deduction from before 2018 returned in 2032. The senior bonus deduction still ends after 2028.
2. **Decision 1, the exact income-cap target:** the optimized plan's yearly ordinary income is held to the exact ordinary income of Owl's own planned flows (taxable Social Security by IRS Publication 915 on them), not to what Owl charged, which carried the taxable Social Security Owl fixed from its loop's previous iteration. Same Owl solve.
3. **Decision 3, the HSA floor beyond medical costs:** from 65 the optimized plan spends down only the HSA balance beyond what the later years' medical costs will use, not the whole balance over the years left. Same Owl solve.
4. **Decision 4, the base plan's HSA for any use from 65:** the base plan may draw all of its HSA from 65, still last, the part above the year's medical costs taxed as ordinary income, with no spend-down. Same paths.
5. **Decision 5 (2026-12-10), the HSA beyond medical costs after Roth:** from 65 the optimized plan's top-up draws taxable, pre-tax, the HSA within the year's medical costs, Roth, and only then the HSA beyond them. Before, it drew all of the HSA before Roth, so a short year could spend the reserve the floor keeps back for later medical costs. Same Owl solve.

Success is the share of the 1,000 paths on which the plan funds the target in every year (a path short by less than the solve's precision counts as funded). Money is in today's dollars. The mean path is the single path of the average rates the plan was solved at.

The engine and scenario library named above are the last step's, the engine as it stands. Every step runs this engine's code; the 2032 law is scenario library `owl-placeholder-0` (`benchmark/mvp1/study.py`). The first step is checked against MVP1 step 3's `benchmark/mvp1/replay_table.json` at commit 8e1db67, made by engine `owl-2026.11.19+adapter6+replay2-v0hr20261208` under rules revision 2026-12-08.

| Step | Scenario library | Income target | V0h's HSA floor | V0h's HSA top-up | Base plan's rule |
|---|---|---|---|---|---|
| MVP1 step 3 | `owl-placeholder-0` | owl | even | before_roth | B0 |
| Decision 2: the law never expires | `owl-placeholder-1` | owl | even | before_roth | B0 |
| Decision 1: the exact target | `owl-placeholder-1` | exact | even | before_roth | B0 |
| Decision 3: the floor beyond medical | `owl-placeholder-1` | exact | beyond_medical | before_roth | B0 |
| Decision 4: the base plan's HSA | `owl-placeholder-1` | exact | beyond_medical | before_roth | B0h |
| Decision 5: the HSA after Roth (now) | `owl-placeholder-1` | exact | beyond_medical | after_roth | B0h |
| Decision 3 before decision 1 (the other order) | `owl-placeholder-1` | owl | beyond_medical | before_roth | (not replayed: optimized plan only) |

## Headline

Records: 144; answered 144; handed off 0.

### Now against step 3

- Optimized plan (V0h), success: step 3 mean 0.6657, median 0.670, range 0.324 to 1.000; now mean 0.6803, median 0.695, range 0.328 to 1.000.
- Base plan, success: step 3 mean 0.6401, median 0.652, range 0.278 to 1.000; now mean 0.6696, median 0.677, range 0.322 to 1.000.
- Optimized minus base, step 3: mean +0.0256, median +0.018, max +0.094; below the base on 1 of 144 records (BU-4_r2), equal on 7.
- Optimized minus base, now: mean +0.0107, median +0.009, max +0.049; below the base on 8 of 144 records (BR-7_r3, BR-7_r4, IV-2_r1, IV-2_r2, IV-2_r6, IV-3_r2, IV-3_r5, IV-5_r1), equal on 17.
- Median heirs, optimized plan (the median over records): step 3 $368,233, now $433,261; up on 103 records (most +$186,501), mean change over all records +$59,682.
- Median heirs, base plan (the median over records): step 3 $332,588, now $388,661; up on 101 records (most +$190,608), mean change over all records +$67,089.
- The first step reproduces step 3's committed replay table on 144 of 144 records, every figure of both plans.
- The last step reproduces the current replay table on 144 of 144 records, every figure of both plans.

### Each decision

- **Decision 2, the law never expires.** Owl's need status changed on 0 records, what it solves for on 2, its loop exit on 46; its planned Roth conversions over the plan changed by a median of -$20,367 (fewer on 92 records, more on 42); the optimized plan's federal income tax over the plan on its mean path by a median of -$41,159. Optimized success: up on 127 records (most +0.052), down on 4 records (most -0.006), mean change over all records +0.01460. Base success: up on 135 records (most +0.075), down on 5 records (most -0.012), mean change over all records +0.02724.
- **Decision 1, the exact target.** On the mean path of V0h with the floor beyond medical costs, the cap at Owl's charged target cut conversions on 26 records ($19,355 in all), at the exact target on 19 ($870). With the even floor: 54 ($54,041) and 53 ($36,715). Optimized success, even floor: down on 2 records (most -0.001), mean change over all records -0.00001; floor beyond medical costs: up on 1 record (most +0.001), down on 2 records (most -0.001), mean change over all records -0.00001.
- **Decision 3, the floor beyond medical costs.** Of the 32 plans solved for the most they can spend, short in their last year on the mean path: 27 with the even floor, 11 with the new one. Optimized success: up on 10 records (most +0.002), down on 13 records (most -0.001), mean change over all records +0.00000. The HSA ends at zero on every funded path under both floors (checked) on the 144 records whose HSA holder turns 65 within the plan.
- **Decision 4, the base plan's HSA from 65.** Base success: up on 52 records (most +0.029), mean change over all records +0.00231. Years the base plan's mean path does not fund while the HSA still holds money: 29 under B0, 0 under B0h.
- **Decision 5, the HSA beyond medical costs after Roth.** Optimized success: unchanged on every record; median heirs up on 15 records (most +$3,694), down on 1 record (most -$0.00), mean change over all records +$99. Records with more than 5% of paths on which a planned HSA draw from 65 finds the HSA empty: 110 with the HSA before Roth, 110 with the part beyond medical costs after Roth.

### Step by step

| Step | Optimized success, mean (median) | Change on the records | Base success, mean (median) | Change on the records | Optimized minus base, mean | Optimized below base |
|---|---:|---|---:|---|---:|---:|
| MVP1 step 3 | 0.6657 (0.670) |  | 0.6401 (0.652) |  | +0.0256 | 1 |
| Decision 2: the law never expires | 0.6803 (0.695) | up on 127 records (most +0.052), down on 4 records (most -0.006), mean change over all records +0.01460 | 0.6673 (0.675) | up on 135 records (most +0.075), down on 5 records (most -0.012), mean change over all records +0.02724 | +0.0130 | 6 |
| Decision 1: the exact target | 0.6803 (0.695) | down on 2 records (most -0.001), mean change over all records -0.00001 | 0.6673 (0.675) | unchanged on every record | +0.0130 | 6 |
| Decision 3: the floor beyond medical | 0.6803 (0.695) | up on 10 records (most +0.002), down on 13 records (most -0.001), mean change over all records +0.00000 | 0.6673 (0.675) | unchanged on every record | +0.0130 | 7 |
| Decision 4: the base plan's HSA | 0.6803 (0.695) | unchanged on every record | 0.6696 (0.677) | up on 52 records (most +0.029), mean change over all records +0.00231 | +0.0107 | 8 |
| Decision 5: the HSA after Roth (now) | 0.6803 (0.695) | unchanged on every record | 0.6696 (0.677) | unchanged on every record | +0.0107 | 8 |

In the other order, the floor first at Owl's charged target, the floor moves the optimized plan's mean success by -0.00001 and the target then by -0.00001 (in the order above: target -0.00001, floor +0.00000).

## Decision 2: the 2025 tax law never expires

Owl's solves under each law, as the engine makes them (the need, then the optimum), and the federal income tax (ordinary, capital gains and NIIT) over the plan: in Owl's own plan, and on the mean path, the optimized plan by step 3's rule (Owl's charged target, even floor) and the base plan by B0.

- Need status changed on 0 records: funded to short on 0 (none), short to funded on 0 (none).
- What Owl solves for changed on 2 records: SR-2_r0 maxSpending to maxBequest, SR-2_r4 maxSpending to maxBequest.
- The largest estate (maxBequest, 110 records solved for it under both laws): median +8.98%, range +2.77% to +54.22%; higher on 110, lower on 0.
- The most the plan can spend (maxSpending, 32 records solved for it under both laws): median +1.02%, range +0.32% to +1.76%; higher on 32, lower on 0.
- The target every path is judged at: median +0.00%, range +0.00% to +1.76%; changed on 32 records.
- Owl's planned Roth conversions over the plan: median -$20,367, range -$280,276 to +$165,655; more on 42, fewer on 92 records.
- Owl's loop exit, 2032 law to current law: converged to converged 81, converged to cycle 15, converged to max iterations 3, cycle to converged 16, cycle to cycle 16, cycle to max iterations 2, max iterations to converged 3, max iterations to cycle 7, max iterations to max iterations 1.
- Federal income tax over the plan, Owl's own plan: median -$41,199, range -$139,117 to +$20,273; lower on 140 records.
- The same on the mean path, optimized plan: median -$41,159, range -$138,713 to +$18,972; lower on 140 records. Base plan: median -$72,883, range -$177,291 to -$13,152; lower on 144.
- On the 1,000 paths, optimized success up on 127 records (most +0.052), down on 4 records (most -0.006), mean change over all records +0.01460; base success up on 135 records (most +0.075), down on 5 records (most -0.012), mean change over all records +0.02724.

## Decision 1: the exact income-cap target

Current law, the same Owl solve: the optimized plan by V0h at Owl's charged target and at the exact one, with the HSA floor beyond medical costs and with the even floor of the step-by-step table. On the mean path, each against the same rule without its cap; on the 1,000 paths, the step that changes only the target.

- Owl's charged ordinary income differs from the exact by more than $50 in a year on 137 records; largest SR-7_r6 +$24,913 in 2027, IV-2_r3 -$16,464 in 2050, SR-3_r0 +$13,270 in 2057.
- With the floor beyond medical costs (decision 3):
  - At Owl's charged target: the cap cuts conversions on 26 records, $19,355 in all; more than $100 on 15, more than $1,000 on 2, more than $5,000 on 1.
  - At the exact target: the cap cuts conversions on 19 records, $870 in all; more than $100 on 3, more than $1,000 on 0, more than $5,000 on 0.
  - Largest cuts at Owl's charged target: IV-2_r0 $10,937 (most in a year $10,937 in 2033; exact target $0.00), IV-2_r4 $4,974 (most in a year $5,199 in 2034; exact target $0.00), SR-7_r5 $591 (most in a year $618 in 2027; exact target $0.00), IV-7_r1 $438 (most in a year $251 in 2054; exact target -$0.01).
  - Estate on the mean path, exact target less Owl's: changed on 58 records, median $0.00, range -$7.68 to +$1,291.
  - On the 1,000 paths, optimized success up on 1 record (most +0.001), down on 2 records (most -0.001), mean change over all records -0.00001; median heirs up on 62 records (most +$123), down on 39 records (most -$177), mean change over all records +$1.84. Records whose success changed: SR-2_r0 -0.001, SR-7_r6 -0.001, BU-1_r7 +0.001.
- With the even floor (the order of the step-by-step table):
  - At Owl's charged target: the cap cuts conversions on 54 records, $54,041 in all; more than $100 on 30, more than $1,000 on 10, more than $5,000 on 5.
  - At the exact target: the cap cuts conversions on 53 records, $36,715 in all; more than $100 on 24, more than $1,000 on 8, more than $5,000 on 3.
  - Largest cuts at Owl's charged target: IV-2_r0 $11,050 (most in a year $10,954 in 2033; exact target $113), IV-2_r2 $8,362 (most in a year $1,037 in 2055; exact target $8,362), IV-3_r2 $6,231 (most in a year $870 in 2054; exact target $6,231), IV-3_r6 $5,540 (most in a year $726 in 2054; exact target $5,540).
  - Estate on the mean path, exact target less Owl's: changed on 96 records, median $0.00, range -$474 to +$1,875.
  - On the 1,000 paths, optimized success down on 2 records (most -0.001), mean change over all records -0.00001; median heirs up on 56 records (most +$105), down on 44 records (most -$658), mean change over all records -$5.59. Records whose success changed: SR-2_r0 -0.001, SR-7_r6 -0.001.
- Why the even floor still cuts at the exact target: it draws HSA money Owl planned to keep, so less is drawn from the taxable account (or a surplus goes into it); the interest and dividends on the money left there raise ordinary income above Owl's plan, and the cap trims the next conversions. The floor beyond medical costs keeps back what later medical costs will use and spends only the rest, so it draws less early, and the effect nearly vanishes.

## Decision 3: the HSA floor beyond medical costs

Current law, the same Owl solve, the exact target: the optimized plan by V0h with the even floor (the whole balance over the years left) and with the floor beyond medical costs, both with the top-up drawing all of the HSA before Roth. The last year is the plan's last; Owl's planned HSA draw is in its own plan. The HSA left at the end under the floor beyond medical costs is the engine's V0h's.

- Even floor, mean path: of the 32 plans solved for the most they can spend, 27 are short in their last year (SR-7_r6 91.2%, SR-4_r4 92.9%, SR-5_r4 94.9%, SR-5_r0 95.2%, SR-1_r1 96.4%, SR-1_r7 97.5%, SR-1_r5 97.6%, SR-7_r5 97.7%, SR-7_r0 97.8%, SR-4_r3 98.2%, SR-1_r4 98.3%, SR-4_r5 98.4%, SR-1_r0 98.5%, SR-5_r2 98.7%, SR-1_r3 98.8%, SR-1_r6 98.9%, SR-7_r1 99.1%, SR-1_r2 99.2%, SR-4_r1 99.2%, SR-5_r1 99.2%, SR-7_r2 99.3%, SR-7_r3 99.6%, SR-4_r7 99.7%, SR-7_r7 99.8%, SR-4_r2 99.9%, SR-4_r6 99.9%, SR-7_r4 99.9%); the mean path is not funded on 27 records; a year from 65 draws less from the HSA than Owl planned on 139 records.
- Beyond medical, mean path: of the 32 plans solved for the most they can spend, 11 are short in their last year (SR-7_r6 91.6%, SR-4_r4 94.8%, SR-5_r4 97.5%, SR-1_r1 98.1%, SR-1_r4 98.5%, SR-5_r0 98.9%, SR-4_r3 99.0%, SR-1_r7 99.2%, SR-4_r6 99.9%, SR-7_r5 99.9%, SR-7_r2 99.9%); the mean path is not funded on 11 records; a year from 65 draws less from the HSA than Owl planned on 0 records.
- Even floor, 1,000 paths: on the 144 records whose HSA holder turns 65 within the plan, the HSA left at the end on any funded path is at most $0.00.
- Beyond medical, 1,000 paths: on the 144 records whose HSA holder turns 65 within the plan, the HSA left at the end on any funded path is at most $0.00.
- On the 1,000 paths, optimized success up on 10 records (most +0.002), down on 13 records (most -0.001), mean change over all records +0.00000; median heirs up on 54 records (most +$2,184), down on 47 records (most -$4,404), mean change over all records -$152.
- Records whose success changed: BR-7_r6 -0.001, BU-1_r1 -0.001, BU-2_r2 -0.001, BU-5_r0 -0.001, IV-1_r2 -0.001, IV-2_r2 -0.001, IV-3_r0 -0.001, IV-5_r2 -0.001, IV-7_r7 -0.001, SR-3_r7 -0.001, SR-7_r1 -0.001, SR-7_r5 -0.001, BU-4_r0 -0.001, BU-5_r6 +0.001, IV-7_r3 +0.001, SR-1_r7 +0.001, SR-2_r0 +0.001, SR-4_r1 +0.001, SR-4_r5 +0.001, SR-7_r0 +0.001, SR-1_r1 +0.002, SR-1_r6 +0.002, SR-5_r4 +0.002.

## Decision 4: the base plan's HSA for any use from 65

Current law, the same paths: the base plan by B0 (HSA draws within each year's medical costs) and by B0h.

- B0, mean path: not funded on 32 records, 68 years in all; in 29 of those years, on 20 records, the HSA still holds money at the year's end (up to $25,849). HSA money taxed as ordinary income on 0 records. 1,000 paths: HSA left at the end on funded paths, median over records $18,587; more than $1,000 left on 96.9% of funded paths.
- B0h, mean path: not funded on 32 records, 59 years in all; in 0 of those years, on 0 records, the HSA still holds money at the year's end. HSA money taxed as ordinary income on 20 records, $164,504 in all. 1,000 paths: HSA left at the end on funded paths, median over records $18,587; more than $1,000 left on 96.8% of funded paths.
- On the 1,000 paths, base success up on 52 records (most +0.029), mean change over all records +0.00231; median heirs unchanged on every record.
- Records whose success changed: BR-7_r1 +0.001, BR-7_r7 +0.001, BU-1_r0 +0.001, BU-1_r7 +0.001, BU-3_r0 +0.001, BU-4_r1 +0.001, BU-4_r2 +0.001, IV-1_r5 +0.001, IV-3_r7 +0.001, IV-7_r6 +0.001, SR-3_r3 +0.001, SR-3_r5 +0.001, SR-7_r2 +0.001, BU-3_r4 +0.002, BU-5_r2 +0.002, IV-3_r5 +0.002, IV-5_r4 +0.002, IV-7_r7 +0.002, SR-2_r2 +0.002, SR-5_r2 +0.002, SR-5_r5 +0.002, SR-7_r7 +0.002, BU-2_r7 +0.003, IV-5_r0 +0.003, SR-1_r0 +0.003, SR-1_r2 +0.003, SR-4_r1 +0.003, BU-1_r1 +0.004, IV-1_r2 +0.004, SR-2_r3 +0.004, IV-2_r0 +0.005, IV-7_r3 +0.005, BU-2_r2 +0.006, SR-5_r4 +0.006, SR-7_r1 +0.006, SR-1_r6 +0.009, SR-1_r4 +0.009, SR-1_r7 +0.009, SR-4_r3 +0.011, SR-2_r5 +0.011, SR-7_r6 +0.011, SR-1_r5 +0.012, SR-4_r5 +0.012, SR-4_r4 +0.012, BR-7_r6 +0.013, SR-1_r3 +0.013, SR-5_r0 +0.013, SR-7_r0 +0.017, SR-7_r5 +0.018, SR-1_r1 +0.022, SR-5_r3 +0.025, SR-4_r6 +0.029.
- B0h draws the HSA beyond a year's medical costs on 8,872 of the 144,000 paths, on 80 records. Every other path is B0's bit for bit on 144 of 144 records. All seven figures equal B0's on 69 records.

## Decision 5: the HSA beyond medical costs after Roth

Decided on 2026-12-10. Current law, the same Owl solve, the exact target, the floor beyond medical costs: the optimized plan by V0h with the top-up drawing all of the HSA before Roth (taxable, pre-tax, HSA, Roth) and with the engine's order from 65 (taxable, pre-tax, the HSA within the year's medical costs, Roth, then the HSA beyond them). Before 65 the two are the same. The base plan is not changed.

- HSA before Roth, mean path: not funded on 11 records; unfunded years with HSA money left at the year's end 0; HSA money taxed as ordinary income on 0 records.
- After Roth, mean path: not funded on 11 records; unfunded years with HSA money left at the year's end 0; HSA money taxed as ordinary income on 0 records.
- The mean path's measures are the same under both orders on 144 of 144 records.
- On the 1,000 paths the two orders draw differently in some year on 8,135 of the 144,000 paths, on 68 records (at most 538 on one).
- A planned HSA draw from 65 that finds the HSA empty: the replay does not count it against the plan, because the floor spends the HSA down on purpose. Records with more than 5% of paths on which it happens: 110 with the even floor, 110 with the floor beyond medical costs and the HSA before Roth, 110 with the part beyond medical costs after Roth.
- Optimized success unchanged on every record; median heirs up on 15 records (most +$3,694), down on 1 record (most -$0.00), mean change over all records +$99. All seven figures are the same on 126 records.
- Records whose success changed: none.
- Records whose median heirs changed: IV-2_r4 +$3,694, IV-3_r5 +$2,919, BR-7_r6 +$2,361, BU-5_r2 +$974, IV-7_r7 +$755, BU-3_r5 +$691, BU-3_r4 +$671, BU-1_r1 +$629, BU-3_r0 +$479, BU-2_r7 +$354, BU-1_r0 +$170, BU-2_r2 +$169, IV-3_r0 +$151, BU-3_r3 +$121, BU-2_r1 +$93, BU-2_r3 -$0.00.

## By record

Success on the 1,000 paths. The optimized plan (V0h): at step 3, then after decisions 2 (law), 1 (target), 3 (floor) and 5 (top-up, now). The base plan: at step 3, after decision 2, and after decision 4 (now). Then the optimized plan's lead over the base plan, Owl's solve under each law (what it solved for, its loop exit), the cap's cut on the mean path at Owl's charged / the exact target (current law, V0h with the floor beyond medical costs), and, for a plan solved for the most it can spend, its last year on the mean path (the share of the need funded, even floor / beyond medical).

| Record | V0h step 3 | Law | Target | Floor | Top-up | Base step 3 | Law | B0h | Lead step 3 / now | Owl solved for, 2032 / never | Owl's loop, 2032 / never | Cap cut, Owl's / exact | Last year, even / beyond |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| BR-7_r0 | 0.834 | 0.860 | 0.860 | 0.860 | 0.860 | 0.806 | 0.849 | 0.849 | +0.028 / +0.011 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BR-7_r1 | 0.725 | 0.741 | 0.741 | 0.741 | 0.741 | 0.693 | 0.736 | 0.737 | +0.032 / +0.004 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| BR-7_r2 | 0.624 | 0.658 | 0.658 | 0.658 | 0.658 | 0.575 | 0.642 | 0.642 | +0.049 / +0.016 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| BR-7_r3 | 0.965 | 0.969 | 0.969 | 0.969 | 0.969 | 0.963 | 0.973 | 0.973 | +0.002 / -0.004 | maxBequest / maxBequest | converged / converged | 161 / 195 |  |
| BR-7_r4 | 0.909 | 0.928 | 0.928 | 0.928 | 0.928 | 0.902 | 0.929 | 0.929 | +0.007 / -0.001 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BR-7_r5 | 0.787 | 0.801 | 0.801 | 0.801 | 0.801 | 0.754 | 0.798 | 0.798 | +0.033 / +0.003 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BR-7_r6 | 0.625 | 0.652 | 0.652 | 0.651 | 0.651 | 0.552 | 0.614 | 0.627 | +0.073 / +0.024 | maxBequest / maxBequest | cycle / max iterations | 0 / 0 |  |
| BR-7_r7 | 0.835 | 0.860 | 0.860 | 0.860 | 0.860 | 0.814 | 0.854 | 0.855 | +0.021 / +0.005 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r0 | 0.621 | 0.638 | 0.638 | 0.638 | 0.638 | 0.614 | 0.630 | 0.631 | +0.007 / +0.007 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r1 | 0.764 | 0.792 | 0.792 | 0.791 | 0.791 | 0.757 | 0.777 | 0.781 | +0.007 / +0.010 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r2 | 0.637 | 0.659 | 0.659 | 0.659 | 0.659 | 0.634 | 0.653 | 0.653 | +0.003 / +0.006 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r3 | 0.678 | 0.712 | 0.712 | 0.712 | 0.712 | 0.672 | 0.699 | 0.699 | +0.006 / +0.013 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r4 | 0.712 | 0.735 | 0.735 | 0.735 | 0.735 | 0.703 | 0.723 | 0.723 | +0.009 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r5 | 0.624 | 0.652 | 0.652 | 0.652 | 0.652 | 0.616 | 0.638 | 0.638 | +0.008 / +0.014 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r6 | 0.811 | 0.833 | 0.833 | 0.833 | 0.833 | 0.808 | 0.821 | 0.821 | +0.003 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-1_r7 | 0.657 | 0.679 | 0.679 | 0.679 | 0.679 | 0.652 | 0.666 | 0.667 | +0.005 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-2_r0 | 0.693 | 0.718 | 0.718 | 0.718 | 0.718 | 0.674 | 0.704 | 0.704 | +0.019 / +0.014 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| BU-2_r1 | 0.819 | 0.830 | 0.830 | 0.830 | 0.830 | 0.807 | 0.820 | 0.820 | +0.012 / +0.010 | maxBequest / maxBequest | max iterations / cycle | 0 / 0 |  |
| BU-2_r2 | 0.714 | 0.742 | 0.742 | 0.741 | 0.741 | 0.705 | 0.719 | 0.725 | +0.009 / +0.016 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| BU-2_r3 | 0.667 | 0.683 | 0.683 | 0.683 | 0.683 | 0.654 | 0.671 | 0.671 | +0.013 / +0.012 | maxBequest / maxBequest | max iterations / converged | 0 / 0 |  |
| BU-2_r4 | 0.663 | 0.673 | 0.673 | 0.673 | 0.673 | 0.652 | 0.666 | 0.666 | +0.011 / +0.007 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-2_r5 | 0.825 | 0.837 | 0.837 | 0.837 | 0.837 | 0.818 | 0.829 | 0.829 | +0.007 / +0.008 | maxBequest / maxBequest | max iterations / converged | 0 / 0 |  |
| BU-2_r6 | 0.692 | 0.709 | 0.709 | 0.709 | 0.709 | 0.681 | 0.693 | 0.693 | +0.011 / +0.016 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-2_r7 | 0.640 | 0.667 | 0.667 | 0.667 | 0.667 | 0.616 | 0.645 | 0.648 | +0.024 / +0.019 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| BU-3_r0 | 0.790 | 0.803 | 0.803 | 0.803 | 0.803 | 0.785 | 0.795 | 0.796 | +0.005 / +0.007 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| BU-3_r1 | 0.730 | 0.750 | 0.750 | 0.750 | 0.750 | 0.719 | 0.741 | 0.741 | +0.011 / +0.009 | maxBequest / maxBequest | max iterations / cycle | 0 / 0 |  |
| BU-3_r2 | 0.875 | 0.882 | 0.882 | 0.882 | 0.882 | 0.868 | 0.878 | 0.878 | +0.007 / +0.004 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| BU-3_r3 | 0.833 | 0.842 | 0.842 | 0.842 | 0.842 | 0.830 | 0.837 | 0.837 | +0.003 / +0.005 | maxBequest / maxBequest | converged / max iterations | 0 / 0 |  |
| BU-3_r4 | 0.699 | 0.713 | 0.713 | 0.713 | 0.713 | 0.690 | 0.703 | 0.705 | +0.009 / +0.008 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| BU-3_r5 | 0.880 | 0.888 | 0.888 | 0.888 | 0.888 | 0.877 | 0.885 | 0.885 | +0.003 / +0.003 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| BU-3_r6 | 0.825 | 0.831 | 0.831 | 0.831 | 0.831 | 0.823 | 0.830 | 0.830 | +0.002 / +0.001 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| BU-3_r7 | 0.863 | 0.874 | 0.874 | 0.874 | 0.874 | 0.857 | 0.868 | 0.868 | +0.006 / +0.006 | maxBequest / maxBequest | max iterations / cycle | 0 / 0 |  |
| BU-4_r0 | 0.643 | 0.688 | 0.688 | 0.687 | 0.687 | 0.642 | 0.669 | 0.669 | +0.001 / +0.018 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-4_r1 | 0.563 | 0.603 | 0.603 | 0.603 | 0.603 | 0.560 | 0.590 | 0.591 | +0.003 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-4_r2 | 0.596 | 0.632 | 0.632 | 0.632 | 0.632 | 0.600 | 0.624 | 0.625 | -0.004 / +0.007 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-4_r3 | 0.652 | 0.678 | 0.678 | 0.678 | 0.678 | 0.645 | 0.666 | 0.666 | +0.007 / +0.012 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| BU-4_r4 | 0.586 | 0.599 | 0.599 | 0.599 | 0.599 | 0.586 | 0.595 | 0.595 | +0.000 / +0.004 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-4_r5 | 0.623 | 0.633 | 0.633 | 0.633 | 0.633 | 0.623 | 0.630 | 0.630 | +0.000 / +0.003 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-4_r6 | 0.734 | 0.765 | 0.765 | 0.765 | 0.765 | 0.733 | 0.752 | 0.752 | +0.001 / +0.013 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-4_r7 | 0.677 | 0.702 | 0.702 | 0.702 | 0.702 | 0.676 | 0.691 | 0.691 | +0.001 / +0.011 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r0 | 0.751 | 0.775 | 0.775 | 0.774 | 0.774 | 0.750 | 0.770 | 0.770 | +0.001 / +0.004 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r1 | 0.621 | 0.651 | 0.651 | 0.651 | 0.651 | 0.611 | 0.631 | 0.631 | +0.010 / +0.020 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r2 | 0.742 | 0.761 | 0.761 | 0.761 | 0.761 | 0.732 | 0.746 | 0.748 | +0.010 / +0.013 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r3 | 0.572 | 0.600 | 0.600 | 0.600 | 0.600 | 0.560 | 0.588 | 0.588 | +0.012 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r4 | 0.559 | 0.588 | 0.588 | 0.588 | 0.588 | 0.557 | 0.576 | 0.576 | +0.002 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r5 | 0.698 | 0.719 | 0.719 | 0.719 | 0.719 | 0.692 | 0.711 | 0.711 | +0.006 / +0.008 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| BU-5_r6 | 0.615 | 0.667 | 0.667 | 0.668 | 0.668 | 0.604 | 0.648 | 0.648 | +0.011 / +0.020 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| BU-5_r7 | 0.759 | 0.797 | 0.797 | 0.797 | 0.797 | 0.753 | 0.772 | 0.772 | +0.006 / +0.025 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| IV-1_r0 | 0.765 | 0.790 | 0.790 | 0.790 | 0.790 | 0.732 | 0.777 | 0.777 | +0.033 / +0.013 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| IV-1_r1 | 0.970 | 0.974 | 0.974 | 0.974 | 0.974 | 0.964 | 0.974 | 0.974 | +0.006 / +0.000 | maxBequest / maxBequest | converged / converged | 79 / 40 |  |
| IV-1_r2 | 0.629 | 0.643 | 0.643 | 0.642 | 0.642 | 0.579 | 0.625 | 0.629 | +0.050 / +0.013 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| IV-1_r3 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | +0.000 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / 6 |  |
| IV-1_r4 | 0.804 | 0.824 | 0.824 | 0.824 | 0.824 | 0.766 | 0.808 | 0.808 | +0.038 / +0.016 | maxBequest / maxBequest | converged / converged | 162 / 0 |  |
| IV-1_r5 | 0.673 | 0.702 | 0.702 | 0.702 | 0.702 | 0.634 | 0.677 | 0.678 | +0.039 / +0.024 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-1_r6 | 0.882 | 0.896 | 0.896 | 0.896 | 0.896 | 0.862 | 0.891 | 0.891 | +0.020 / +0.005 | maxBequest / maxBequest | cycle / converged | 0 / 10 |  |
| IV-1_r7 | 0.965 | 0.967 | 0.967 | 0.967 | 0.967 | 0.947 | 0.965 | 0.965 | +0.018 / +0.002 | maxBequest / maxBequest | converged / converged | 226 / 0 |  |
| IV-2_r0 | 0.653 | 0.688 | 0.688 | 0.688 | 0.688 | 0.619 | 0.672 | 0.677 | +0.034 / +0.011 | maxBequest / maxBequest | max iterations / max iterations | 10,937 / 0 |  |
| IV-2_r1 | 0.992 | 0.992 | 0.992 | 0.992 | 0.992 | 0.990 | 0.993 | 0.993 | +0.002 / -0.001 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-2_r2 | 0.983 | 0.986 | 0.986 | 0.985 | 0.985 | 0.980 | 0.986 | 0.986 | +0.003 / -0.001 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-2_r3 | 0.726 | 0.747 | 0.747 | 0.747 | 0.747 | 0.682 | 0.732 | 0.732 | +0.044 / +0.015 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| IV-2_r4 | 0.715 | 0.735 | 0.735 | 0.735 | 0.735 | 0.696 | 0.727 | 0.727 | +0.019 / +0.008 | maxBequest / maxBequest | cycle / max iterations | 4,974 / 0 |  |
| IV-2_r5 | 0.889 | 0.898 | 0.898 | 0.898 | 0.898 | 0.877 | 0.898 | 0.898 | +0.012 / +0.000 | maxBequest / maxBequest | converged / converged | 225 / 0 |  |
| IV-2_r6 | 0.878 | 0.889 | 0.889 | 0.889 | 0.889 | 0.859 | 0.890 | 0.890 | +0.019 / -0.001 | maxBequest / maxBequest | cycle / converged | 1 / 1 |  |
| IV-2_r7 | 0.894 | 0.918 | 0.918 | 0.918 | 0.918 | 0.890 | 0.916 | 0.916 | +0.004 / +0.002 | maxBequest / maxBequest | converged / converged | 1 / 1 |  |
| IV-3_r0 | 0.878 | 0.894 | 0.894 | 0.893 | 0.893 | 0.869 | 0.889 | 0.889 | +0.009 / +0.004 | maxBequest / maxBequest | converged / converged | 11 / 0 |  |
| IV-3_r1 | 0.994 | 0.995 | 0.995 | 0.995 | 0.995 | 0.993 | 0.995 | 0.995 | +0.001 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-3_r2 | 0.992 | 0.993 | 0.993 | 0.993 | 0.993 | 0.991 | 0.994 | 0.994 | +0.001 / -0.001 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-3_r3 | 0.714 | 0.744 | 0.744 | 0.744 | 0.744 | 0.697 | 0.737 | 0.737 | +0.017 / +0.007 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-3_r4 | 0.713 | 0.739 | 0.739 | 0.739 | 0.739 | 0.700 | 0.739 | 0.739 | +0.013 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-3_r5 | 0.704 | 0.723 | 0.723 | 0.723 | 0.723 | 0.688 | 0.722 | 0.724 | +0.016 / -0.001 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| IV-3_r6 | 0.994 | 0.994 | 0.994 | 0.994 | 0.994 | 0.992 | 0.994 | 0.994 | +0.002 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / -0 |  |
| IV-3_r7 | 0.673 | 0.704 | 0.704 | 0.704 | 0.704 | 0.642 | 0.703 | 0.704 | +0.031 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-4_r0 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | +0.000 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-4_r1 | 0.989 | 0.994 | 0.994 | 0.994 | 0.994 | 0.989 | 0.994 | 0.994 | +0.000 / +0.000 | maxBequest / maxBequest | converged / converged | 3 / 3 |  |
| IV-4_r2 | 0.996 | 0.996 | 0.996 | 0.996 | 0.996 | 0.994 | 0.996 | 0.996 | +0.002 / +0.000 | maxBequest / maxBequest | converged / converged | 0 / 10 |  |
| IV-4_r3 | 0.987 | 0.990 | 0.990 | 0.990 | 0.990 | 0.981 | 0.990 | 0.990 | +0.006 / +0.000 | maxBequest / maxBequest | converged / converged | 8 / 75 |  |
| IV-4_r4 | 0.942 | 0.950 | 0.950 | 0.950 | 0.950 | 0.935 | 0.949 | 0.949 | +0.007 / +0.001 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-4_r5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | +0.000 / +0.000 | maxBequest / maxBequest | converged / converged | 23 / 28 |  |
| IV-4_r6 | 0.953 | 0.958 | 0.958 | 0.958 | 0.958 | 0.946 | 0.957 | 0.957 | +0.007 / +0.001 | maxBequest / maxBequest | converged / converged | 0 / 1 |  |
| IV-4_r7 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | +0.000 / +0.000 | maxBequest / maxBequest | converged / converged | 28 / 19 |  |
| IV-5_r0 | 0.889 | 0.916 | 0.916 | 0.916 | 0.916 | 0.868 | 0.902 | 0.905 | +0.021 / +0.011 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-5_r1 | 0.912 | 0.926 | 0.926 | 0.926 | 0.926 | 0.897 | 0.927 | 0.927 | +0.015 / -0.001 | maxBequest / maxBequest | cycle / converged | 262 / 15 |  |
| IV-5_r2 | 0.968 | 0.972 | 0.972 | 0.971 | 0.971 | 0.952 | 0.967 | 0.967 | +0.016 / +0.004 | maxBequest / maxBequest | converged / converged | 216 / 239 |  |
| IV-5_r3 | 0.974 | 0.980 | 0.980 | 0.980 | 0.980 | 0.970 | 0.979 | 0.979 | +0.004 / +0.001 | maxBequest / maxBequest | converged / converged | 35 / 56 |  |
| IV-5_r4 | 0.620 | 0.655 | 0.655 | 0.655 | 0.655 | 0.569 | 0.629 | 0.631 | +0.051 / +0.024 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-5_r5 | 0.747 | 0.776 | 0.776 | 0.776 | 0.776 | 0.704 | 0.759 | 0.759 | +0.043 / +0.017 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| IV-5_r6 | 0.976 | 0.980 | 0.980 | 0.980 | 0.980 | 0.966 | 0.979 | 0.979 | +0.010 / +0.001 | maxBequest / maxBequest | converged / converged | 102 / 119 |  |
| IV-5_r7 | 0.798 | 0.837 | 0.837 | 0.837 | 0.837 | 0.771 | 0.825 | 0.825 | +0.027 / +0.012 | maxBequest / maxBequest | converged / converged | 178 / 13 |  |
| IV-7_r0 | 0.934 | 0.944 | 0.944 | 0.944 | 0.944 | 0.921 | 0.939 | 0.939 | +0.013 / +0.005 | maxBequest / maxBequest | converged / converged | 254 / 1 |  |
| IV-7_r1 | 0.937 | 0.949 | 0.949 | 0.949 | 0.949 | 0.918 | 0.943 | 0.943 | +0.019 / +0.006 | maxBequest / maxBequest | converged / converged | 438 / -0 |  |
| IV-7_r2 | 0.626 | 0.655 | 0.655 | 0.655 | 0.655 | 0.602 | 0.635 | 0.635 | +0.024 / +0.020 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| IV-7_r3 | 0.637 | 0.672 | 0.672 | 0.673 | 0.673 | 0.590 | 0.656 | 0.661 | +0.047 / +0.012 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-7_r4 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.999 | 1.000 | 1.000 | +0.001 / +0.000 | maxBequest / maxBequest | converged / converged | 15 / 7 |  |
| IV-7_r5 | 0.813 | 0.828 | 0.828 | 0.828 | 0.828 | 0.788 | 0.822 | 0.822 | +0.025 / +0.006 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| IV-7_r6 | 0.938 | 0.948 | 0.948 | 0.948 | 0.948 | 0.927 | 0.947 | 0.948 | +0.011 / +0.000 | maxBequest / maxBequest | converged / cycle | 33 / 0 |  |
| IV-7_r7 | 0.870 | 0.878 | 0.878 | 0.877 | 0.877 | 0.838 | 0.868 | 0.870 | +0.032 / +0.007 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| SR-1_r0 | 0.380 | 0.385 | 0.385 | 0.385 | 0.385 | 0.326 | 0.354 | 0.357 | +0.054 / +0.028 | maxSpending / maxSpending | converged / converged | 0 / 0 | 98.5% / 100.0% |
| SR-1_r1 | 0.396 | 0.390 | 0.390 | 0.392 | 0.392 | 0.356 | 0.348 | 0.370 | +0.040 / +0.022 | maxSpending / maxSpending | cycle / cycle | 0 / 0 | 96.4% / 98.1% |
| SR-1_r2 | 0.409 | 0.413 | 0.413 | 0.413 | 0.413 | 0.330 | 0.378 | 0.381 | +0.079 / +0.032 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 99.2% / 100.0% |
| SR-1_r3 | 0.390 | 0.392 | 0.392 | 0.392 | 0.392 | 0.318 | 0.351 | 0.364 | +0.072 / +0.028 | maxSpending / maxSpending | converged / converged | 0 / 0 | 98.8% / 100.0% |
| SR-1_r4 | 0.389 | 0.389 | 0.389 | 0.389 | 0.389 | 0.364 | 0.360 | 0.369 | +0.025 / +0.020 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 98.3% / 98.5% |
| SR-1_r5 | 0.379 | 0.380 | 0.380 | 0.380 | 0.380 | 0.317 | 0.343 | 0.355 | +0.062 / +0.025 | maxSpending / maxSpending | converged / converged | 0 / 0 | 97.6% / 100.0% |
| SR-1_r6 | 0.387 | 0.391 | 0.391 | 0.393 | 0.393 | 0.310 | 0.335 | 0.344 | +0.077 / +0.049 | maxSpending / maxSpending | converged / converged | 0 / 0 | 98.9% / 100.0% |
| SR-1_r7 | 0.362 | 0.362 | 0.362 | 0.363 | 0.363 | 0.306 | 0.320 | 0.329 | +0.056 / +0.034 | maxSpending / maxSpending | cycle / cycle | 0 / 0 | 97.5% / 99.2% |
| SR-2_r0 | 0.394 | 0.426 | 0.425 | 0.426 | 0.426 | 0.320 | 0.395 | 0.395 | +0.074 / +0.031 | maxSpending / maxBequest | cycle / cycle | 0 / 0 |  |
| SR-2_r1 | 0.405 | 0.419 | 0.419 | 0.419 | 0.419 | 0.377 | 0.414 | 0.414 | +0.028 / +0.005 | maxBequest / maxBequest | max iterations / cycle | 0 / 0 |  |
| SR-2_r2 | 0.430 | 0.438 | 0.438 | 0.438 | 0.438 | 0.391 | 0.431 | 0.433 | +0.039 / +0.005 | maxBequest / maxBequest | max iterations / cycle | 0 / 0 |  |
| SR-2_r3 | 0.464 | 0.470 | 0.470 | 0.470 | 0.470 | 0.404 | 0.463 | 0.467 | +0.060 / +0.003 | maxBequest / maxBequest | max iterations / cycle | 0 / 0 |  |
| SR-2_r4 | 0.409 | 0.458 | 0.458 | 0.458 | 0.458 | 0.386 | 0.458 | 0.458 | +0.023 / +0.000 | maxSpending / maxBequest | converged / converged | 195 / 0 |  |
| SR-2_r5 | 0.434 | 0.444 | 0.444 | 0.444 | 0.444 | 0.370 | 0.423 | 0.434 | +0.064 / +0.010 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| SR-2_r6 | 0.475 | 0.495 | 0.495 | 0.495 | 0.495 | 0.459 | 0.495 | 0.495 | +0.016 / +0.000 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| SR-2_r7 | 0.488 | 0.501 | 0.501 | 0.501 | 0.501 | 0.446 | 0.497 | 0.497 | +0.042 / +0.004 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| SR-3_r0 | 0.515 | 0.548 | 0.548 | 0.548 | 0.548 | 0.469 | 0.533 | 0.533 | +0.046 / +0.015 | maxBequest / maxBequest | converged / cycle | 0 / 0 |  |
| SR-3_r1 | 0.521 | 0.544 | 0.544 | 0.544 | 0.544 | 0.476 | 0.541 | 0.541 | +0.045 / +0.003 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| SR-3_r2 | 0.475 | 0.492 | 0.492 | 0.492 | 0.492 | 0.430 | 0.491 | 0.491 | +0.045 / +0.001 | maxBequest / maxBequest | converged / converged | 0 / 0 |  |
| SR-3_r3 | 0.476 | 0.494 | 0.494 | 0.494 | 0.494 | 0.429 | 0.489 | 0.490 | +0.047 / +0.004 | maxBequest / maxBequest | cycle / converged | 0 / 0 |  |
| SR-3_r4 | 0.501 | 0.524 | 0.524 | 0.524 | 0.524 | 0.468 | 0.516 | 0.516 | +0.033 / +0.008 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| SR-3_r5 | 0.544 | 0.558 | 0.558 | 0.558 | 0.558 | 0.495 | 0.552 | 0.553 | +0.049 / +0.005 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| SR-3_r6 | 0.481 | 0.501 | 0.501 | 0.501 | 0.501 | 0.453 | 0.498 | 0.498 | +0.028 / +0.003 | maxBequest / maxBequest | max iterations / converged | 0 / 0 |  |
| SR-3_r7 | 0.525 | 0.545 | 0.545 | 0.544 | 0.544 | 0.485 | 0.535 | 0.535 | +0.040 / +0.009 | maxBequest / maxBequest | cycle / cycle | 0 / 0 |  |
| SR-4_r0 | 0.383 | 0.383 | 0.383 | 0.383 | 0.383 | 0.375 | 0.363 | 0.363 | +0.008 / +0.020 | maxSpending / maxSpending | converged / converged | 0 / 0 | 100.0% / 100.0% |
| SR-4_r1 | 0.413 | 0.417 | 0.417 | 0.418 | 0.418 | 0.362 | 0.403 | 0.406 | +0.051 / +0.012 | maxSpending / maxSpending | cycle / cycle | 0 / 0 | 99.2% / 100.0% |
| SR-4_r2 | 0.406 | 0.406 | 0.406 | 0.406 | 0.406 | 0.382 | 0.390 | 0.390 | +0.024 / +0.016 | maxSpending / maxSpending | converged / converged | 0 / 0 | 99.9% / 100.0% |
| SR-4_r3 | 0.377 | 0.379 | 0.379 | 0.379 | 0.379 | 0.317 | 0.342 | 0.353 | +0.060 / +0.026 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 98.2% / 99.0% |
| SR-4_r4 | 0.405 | 0.408 | 0.408 | 0.408 | 0.408 | 0.340 | 0.384 | 0.396 | +0.065 / +0.012 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 92.9% / 94.8% |
| SR-4_r5 | 0.368 | 0.369 | 0.369 | 0.370 | 0.370 | 0.301 | 0.342 | 0.354 | +0.067 / +0.016 | maxSpending / maxSpending | cycle / converged | 0 / 0 | 98.4% / 100.0% |
| SR-4_r6 | 0.398 | 0.394 | 0.394 | 0.394 | 0.394 | 0.357 | 0.345 | 0.374 | +0.041 / +0.020 | maxSpending / maxSpending | cycle / cycle | 0 / 0 | 99.9% / 99.9% |
| SR-4_r7 | 0.392 | 0.397 | 0.397 | 0.397 | 0.397 | 0.338 | 0.365 | 0.365 | +0.054 / +0.032 | maxSpending / maxSpending | converged / converged | 0 / 0 | 99.7% / 100.0% |
| SR-5_r0 | 0.406 | 0.408 | 0.408 | 0.408 | 0.408 | 0.312 | 0.356 | 0.369 | +0.094 / +0.039 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 95.2% / 98.9% |
| SR-5_r1 | 0.414 | 0.417 | 0.417 | 0.417 | 0.417 | 0.343 | 0.388 | 0.388 | +0.071 / +0.029 | maxSpending / maxSpending | converged / converged | 0 / 0 | 99.2% / 100.0% |
| SR-5_r2 | 0.365 | 0.365 | 0.365 | 0.365 | 0.365 | 0.312 | 0.340 | 0.342 | +0.053 / +0.023 | maxSpending / maxSpending | converged / converged | 0 / 0 | 98.7% / 100.0% |
| SR-5_r3 | 0.353 | 0.358 | 0.358 | 0.358 | 0.358 | 0.304 | 0.327 | 0.352 | +0.049 / +0.006 | maxSpending / maxSpending | converged / converged | 0 / 0 | 100.0% / 100.0% |
| SR-5_r4 | 0.408 | 0.412 | 0.412 | 0.414 | 0.414 | 0.322 | 0.371 | 0.377 | +0.086 / +0.037 | maxSpending / maxSpending | converged / max iterations | 0 / 0 | 94.9% / 97.5% |
| SR-5_r5 | 0.414 | 0.413 | 0.413 | 0.413 | 0.413 | 0.390 | 0.396 | 0.398 | +0.024 / +0.015 | maxSpending / maxSpending | converged / converged | 0 / 0 | 100.0% / 100.0% |
| SR-5_r6 | 0.393 | 0.394 | 0.394 | 0.394 | 0.394 | 0.382 | 0.380 | 0.380 | +0.011 / +0.014 | maxSpending / maxSpending | converged / converged | 6 / 3 | 100.0% / 100.0% |
| SR-5_r7 | 0.374 | 0.376 | 0.376 | 0.376 | 0.376 | 0.343 | 0.366 | 0.366 | +0.031 / +0.010 | maxSpending / maxSpending | converged / converged | 0 / 0 | 100.0% / 100.0% |
| SR-7_r0 | 0.383 | 0.381 | 0.381 | 0.382 | 0.382 | 0.313 | 0.328 | 0.345 | +0.070 / +0.037 | maxSpending / maxSpending | cycle / converged | 0 / 0 | 97.8% / 100.0% |
| SR-7_r1 | 0.327 | 0.331 | 0.331 | 0.330 | 0.330 | 0.287 | 0.317 | 0.323 | +0.040 / +0.007 | maxSpending / maxSpending | cycle / converged | 0 / 0 | 99.1% / 100.0% |
| SR-7_r2 | 0.407 | 0.416 | 0.416 | 0.416 | 0.416 | 0.361 | 0.395 | 0.396 | +0.046 / +0.020 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 99.3% / 99.9% |
| SR-7_r3 | 0.381 | 0.382 | 0.382 | 0.382 | 0.382 | 0.337 | 0.369 | 0.369 | +0.044 / +0.013 | maxSpending / maxSpending | converged / converged | 0 / 0 | 99.6% / 100.0% |
| SR-7_r4 | 0.324 | 0.328 | 0.328 | 0.328 | 0.328 | 0.278 | 0.322 | 0.322 | +0.046 / +0.006 | maxSpending / maxSpending | converged / cycle | 0 / 0 | 99.9% / 100.0% |
| SR-7_r5 | 0.383 | 0.389 | 0.389 | 0.388 | 0.388 | 0.327 | 0.352 | 0.370 | +0.056 / +0.018 | maxSpending / maxSpending | converged / converged | 591 / 0 | 97.7% / 99.9% |
| SR-7_r6 | 0.399 | 0.406 | 0.405 | 0.405 | 0.405 | 0.329 | 0.365 | 0.376 | +0.070 / +0.029 | maxSpending / maxSpending | converged / max iterations | 192 / 29 | 91.2% / 91.6% |
| SR-7_r7 | 0.366 | 0.368 | 0.368 | 0.368 | 0.368 | 0.304 | 0.355 | 0.357 | +0.062 / +0.011 | maxSpending / maxSpending | max iterations / cycle | 0 / 0 | 99.8% / 100.0% |
