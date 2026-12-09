# Yearly taxes on the mean path, checked against Owl

Owl plans pinned to 2026-12-06; base assumptions; written by `benchmark/mvp1/tax_check.py`. Each record's optimized plan, as Owl solved it, and its years as the engine reports them (`SimulateResult.yearly`). All amounts are in today's dollars; a difference is ours less Owl's.

- **Owl's reported taxes** are what its last linear program charged. Owl solves inside a self-consistent loop: taxable Social Security, the deduction's senior phase-out, NIIT, Medicare premiums and the capital-gains brackets are fixed in each solve from the previous one. **Owl's loop** says how it stopped: converged; a cycle between plans; or the iteration cap. When it stops before settling, the values it charged can differ from what its own plan implies.
- **Pinned formula check:** our tax formulas on Owl's own flows (its draws, conversions and deposits, at its rates), with the values Owl charged pinned: its taxable Social Security, its deduction and its MAGI two years back for Medicare. Taxable Social Security is pinned, so it is not shown. Not pinned: the room in the capital-gains brackets, which Owl carries from its previous solve, so a capital-gains difference here is Owl's loop (see the line on the tax Owl's own plan implies); any other difference is in the formulas.
- **Exact formulas on Owl's flows:** the same, with nothing pinned: taxable Social Security by IRS Publication 915, the senior deduction's phase-out and Medicare on these flows' own income. A difference is Owl's loop error.
- **V0 / V0h on the mean path:** the plan replayed on its mean path, the single market path on which every year earns the average rates the plan was solved at (6% stocks, 4% Baa bonds, 3.3% Treasury notes, 2.8% inflation), at the spending the engine judges every path at (the target). V0 is the study's rule; V0h is the engine's, and its rows are the engine's yearly rows. Here the replay makes its own draws, so differences add the rule's choices (its income cap, the HSA from 65) to the formulas and Owl's loop error.
- **Max in a year:** the largest difference in any one year, and the record and year; **over $50:** how many records have a year that differs by more than $50. **Lifetime:** the sum over the plan's years.
- **Conversions:** the replay's Roth conversions against Owl's plan. **Heirs:** the estate after the last year (the heirs pay their rate on tax-deferred and HSA money) against Owl's bequest.
- **Income cap:** the rule holds each year's ordinary income to the plan's, cutting a conversion first. Its effect is the replay against the same rule without the cap, on the mean path: conversions cut, and the estate's change. The cap targets Owl's planned ordinary income, which carries Owl's taxable Social Security; this report only measures it.
- **Funded:** whether the mean path funds the target in every year, within the replay's own precision (the 1,000-path figures also count a path short by less than the solve's precision as funded). For a plan solved for the most it can spend, the target is the most the plan as it stands can spend, from its own solve, and Owl's own first-year spending in the optimized plan can differ from it (the headline names where), so its draws and taxes differ for that reason too. **Without the floor:** V0h with its HSA spend-down floor turned off (the HSA still pays for anything from 65). **B0:** the base plan's own rows, the engine's yearly rows for the plan as it stands.

## Headline

- Records: 144; checked 144; handed off 0.
- Owl's loop: converged 99, cycle 34, max iterations 11.
- Pinned formula check (Owl's flows, Owl's charged values), max in a year: federal $0.00, 0 over $50; capital gains $373 (IV-2_r0 2034), 5 over $50; NIIT $0.12 (IV-1_r3 2057), 0 over $50; penalty $0.00, 0 over $50; state $0.00, 0 over $50; Medicare $0.00, 0 over $50; total $373 (IV-2_r0 2034), 5 over $50.
- Exact formulas on Owl's flows (Owl's loop error), max in a year: federal $5,171 (IV-2_r0 2034), 88 over $50; capital gains $373 (IV-2_r0 2034), 6 over $50; NIIT $0.12 (IV-1_r3 2057), 0 over $50; penalty $0.00, 0 over $50; state $46 (IV-5_r3 2053), 0 over $50; Medicare $0.00, 0 over $50; taxable SS $20,685 (IV-2_r0 2034), 139 over $50; total $5,544 (IV-2_r0 2034), 88 over $50.
- V0 on the mean path, max in a year: federal $3,005 (IV-2_r3 2050), 81 over $50; capital gains $374 (IV-2_r0 2034), 5 over $50; NIIT $1.86 (IV-2_r4 2053), 0 over $50; penalty $0.00, 0 over $50; state $45 (IV-5_r3 2053), 0 over $50; Medicare $0.00, 0 over $50; taxable SS $19,590 (IV-2_r6 2038), 139 over $50; total $3,005 (IV-2_r3 2050), 81 over $50.
- V0h on the mean path (the engine's rows), max in a year: federal $3,932 (IV-7_r7 2060), 119 over $50; capital gains $404 (IV-2_r0 2034), 10 over $50; NIIT $38 (IV-7_r3 2056), 0 over $50; penalty $0.00, 0 over $50; state $824 (SR-5_r0 2057), 14 over $50; Medicare $0.00, 0 over $50; taxable SS $19,589 (IV-2_r6 2038), 139 over $50; total $3,934 (IV-7_r7 2060), 120 over $50.
- Pinned formula check (Owl's flows, Owl's charged values), total over the plan: largest IV-2_r0 $373, IV-1_r0 $331, SR-4_r5 $258.
- Exact formulas on Owl's flows (Owl's loop error), total over the plan: largest IV-2_r6 $4,949, IV-2_r0 $2,892, IV-2_r4 $1,705.
- V0 on the mean path, total over the plan: largest IV-2_r6 $5,001, SR-2_r0 -$1,675, SR-7_r7 $1,665.
- V0h on the mean path (the engine's rows), total over the plan: largest IV-2_r6 $5,011, IV-7_r3 $4,093, BR-7_r6 $3,756.
- Pinned capital gains against the tax Owl's own plan implies (its exact stacking on the same charged values), max in a year: $0.00; so a difference from Owl's charge is its loop's.
- Owl's loop error on the 99 records whose loop converged: taxable Social Security up to $1,292 in a year, federal tax up to $220.
- Owl's loop error on the 45 records whose loop did not converge: taxable Social Security up to $20,685 in a year, federal tax up to $5,171.
- Owl's own first-year spending differs from the target by more than $1 on 2 records: SR-2_r0 $466 above, SR-2_r4 $61 below.
- V0 conversions differ from Owl's over the plan by more than $100 on 13 records; the largest in a year: IV-2_r0 -$17,915 in 2034, IV-2_r4 -$16,083 in 2036, IV-1_r0 -$7,882 in 2033.
- V0 income cap: cuts conversions on the mean path on 27 records, $46,395 in all; largest IV-2_r0 $17,915 (most in a year $17,915 in 2034; heirs -$414), IV-2_r4 $16,083 (most in a year $16,083 in 2036; heirs -$1,338), IV-1_r0 $7,836 (most in a year $7,882 in 2033; heirs -$1,570), IV-3_r5 $2,554 (most in a year $2,553 in 2039; heirs -$69).
- V0 heirs less Owl's bequest: median $98, range -$5,772 to $15,530.
- V0 mean path not funded on 6 records (6 short in the plan's last year only): SR-1_r1 (maxSpending, from 2058, 1 year, lowest 98.6% of the need), SR-1_r2 (maxSpending, from 2055, 1 year, lowest 99.9% of the need), SR-2_r4 (maxSpending, from 2059, 1 year, lowest 96.5% of the need), SR-4_r6 (maxSpending, from 2058, 1 year, lowest 98.1% of the need), SR-7_r0 (maxSpending, from 2059, 1 year, lowest 98.1% of the need), SR-7_r7 (maxSpending, from 2060, 1 year, lowest 98.0% of the need).
- V0 at Owl's own first-year spending: mean path not funded on 6 records: SR-1_r1 (from 2058, lowest 98.6%), SR-1_r2 (from 2055, lowest 99.9%), SR-2_r0 (from 2056, lowest 99.4%), SR-4_r6 (from 2058, lowest 98.1%), SR-7_r0 (from 2059, lowest 98.1%), SR-7_r7 (from 2060, lowest 98.0%).
- V0h conversions differ from Owl's over the plan by more than $100 on 29 records; the largest in a year: IV-2_r0 -$18,004 in 2034, IV-2_r4 -$16,202 in 2036, IV-1_r0 -$7,885 in 2033.
- V0h income cap: cuts conversions on the mean path on 87 records, $85,090 in all; largest IV-2_r0 $18,224 (most in a year $18,004 in 2034; heirs -$25), IV-2_r4 $16,413 (most in a year $16,202 in 2036; heirs -$2,282), IV-1_r0 $7,847 (most in a year $7,885 in 2033; heirs -$1,476), IV-3_r2 $7,071 (most in a year $772 in 2054; heirs -$610).
- V0h heirs less Owl's bequest: median -$351, range -$8,982 to $14,812.
- V0h mean path not funded on 29 records (29 short in the plan's last year only): SR-1_r0 (maxSpending, from 2057, 1 year, lowest 98.2% of the need), SR-1_r1 (maxSpending, from 2058, 1 year, lowest 97.6% of the need), SR-1_r2 (maxSpending, from 2055, 1 year, lowest 98.2% of the need), SR-1_r3 (maxSpending, from 2056, 1 year, lowest 98.2% of the need), SR-1_r4 (maxSpending, from 2057, 1 year, lowest 98.3% of the need), SR-1_r5 (maxSpending, from 2055, 1 year, lowest 97.2% of the need), SR-1_r6 (maxSpending, from 2056, 1 year, lowest 98.4% of the need), SR-1_r7 (maxSpending, from 2058, 1 year, lowest 97.3% of the need), SR-2_r4 (maxSpending, from 2059, 1 year, lowest 96.1% of the need), SR-4_r1 (maxSpending, from 2059, 1 year, lowest 98.7% of the need), SR-4_r2 (maxSpending, from 2059, 1 year, lowest 99.7% of the need), SR-4_r3 (maxSpending, from 2058, 1 year, lowest 97.5% of the need), SR-4_r4 (maxSpending, from 2059, 1 year, lowest 96.9% of the need), SR-4_r5 (maxSpending, from 2055, 1 year, lowest 98.5% of the need), SR-4_r6 (maxSpending, from 2058, 1 year, lowest 97.1% of the need), SR-4_r7 (maxSpending, from 2057, 1 year, lowest 99.6% of the need), SR-5_r0 (maxSpending, from 2057, 1 year, lowest 95.5% of the need), SR-5_r1 (maxSpending, from 2059, 1 year, lowest 98.9% of the need), SR-5_r2 (maxSpending, from 2055, 1 year, lowest 98.7% of the need), SR-5_r3 (maxSpending, from 2058, 1 year, lowest 97.1% of the need), SR-5_r4 (maxSpending, from 2055, 1 year, lowest 96.4% of the need), SR-7_r0 (maxSpending, from 2059, 1 year, lowest 95.8% of the need), SR-7_r1 (maxSpending, from 2060, 1 year, lowest 98.4% of the need), SR-7_r2 (maxSpending, from 2059, 1 year, lowest 98.8% of the need), SR-7_r3 (maxSpending, from 2060, 1 year, lowest 99.3% of the need), SR-7_r4 (maxSpending, from 2060, 1 year, lowest 99.9% of the need), SR-7_r5 (maxSpending, from 2059, 1 year, lowest 96.9% of the need), SR-7_r6 (maxSpending, from 2059, 1 year, lowest 97.6% of the need), SR-7_r7 (maxSpending, from 2060, 1 year, lowest 97.5% of the need).
- V0h at Owl's own first-year spending: mean path not funded on 30 records: SR-1_r0 (from 2057, lowest 98.2%), SR-1_r1 (from 2058, lowest 97.6%), SR-1_r2 (from 2055, lowest 98.2%), SR-1_r3 (from 2056, lowest 98.2%), SR-1_r4 (from 2057, lowest 98.3%), SR-1_r5 (from 2055, lowest 97.2%), SR-1_r6 (from 2056, lowest 98.4%), SR-1_r7 (from 2058, lowest 97.3%), SR-2_r0 (from 2056, lowest 98.5%), SR-2_r4 (from 2059, lowest 99.7%), SR-4_r1 (from 2059, lowest 98.7%), SR-4_r2 (from 2059, lowest 99.7%), SR-4_r3 (from 2058, lowest 97.5%), SR-4_r4 (from 2059, lowest 96.9%), SR-4_r5 (from 2055, lowest 98.5%), SR-4_r6 (from 2058, lowest 97.1%), SR-4_r7 (from 2057, lowest 99.6%), SR-5_r0 (from 2057, lowest 95.5%), SR-5_r1 (from 2059, lowest 98.9%), SR-5_r2 (from 2055, lowest 98.7%), SR-5_r3 (from 2058, lowest 97.1%), SR-5_r4 (from 2055, lowest 96.4%), SR-7_r0 (from 2059, lowest 95.8%), SR-7_r1 (from 2060, lowest 98.4%), SR-7_r2 (from 2059, lowest 98.8%), SR-7_r3 (from 2060, lowest 99.3%), SR-7_r4 (from 2060, lowest 99.9%), SR-7_r5 (from 2059, lowest 96.9%), SR-7_r6 (from 2059, lowest 97.6%), SR-7_r7 (from 2060, lowest 97.5%).
- B0 (the base plan) mean path not funded on 36 records, 107 years in all; in 28 of those years the HSA still holds money at the year's end, up to $27,653 (B0 keeps HSA draws within the year's medical costs).
- V0h without the floor: mean path not funded on 6 records: SR-1_r1, SR-1_r2, SR-2_r4, SR-4_r6, SR-7_r0, SR-7_r7. Short only with the floor: 23 records.

## By record

Largest difference in a year, ours less Owl's: federal tax and the total (taxes and Medicare) under each check, then V0h's conversions and heirs against Owl's, the income cap's cut on V0h's conversions, and whether the mean path is funded (V0 / V0h).

| Record | Filing | State | Solved for | Owl's loop | Federal, exact | Total, exact | Total, V0 | Total, V0h | Conversions V0h | Heirs V0h | Cap cut V0h | Funded V0 / V0h |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| BR-7_r0 | married | FL | maxBequest | converged | -68 (2057) | -68 (2057) | -63 (2057) | +3,086 (2060) | -24 (2032) | -3,248 | 57 | yes / yes |
| BR-7_r1 | married | NV | maxBequest | cycle | -897 (2051) | -897 (2051) | -896 (2051) | +2,374 (2057) | -9 (2031) | -2,646 | 9 | yes / yes |
| BR-7_r2 | married | FL | maxBequest | cycle | +252 (2047) | +252 (2047) | +345 (2047) | +150 (2047) | 0 | -47 | 0 | yes / yes |
| BR-7_r3 | married | FL | maxBequest | converged | +61 (2060) | +61 (2060) | -10 (2050) | -10 (2050) | -21 (2034) | -3 | 47 | yes / yes |
| BR-7_r4 | married | FL | maxBequest | converged | 0 | 0 | 0 | +4 (2033) | -1 (2031) | -14 | 0 | yes / yes |
| BR-7_r5 | married | WA | maxBequest | converged | +60 (2034) | +60 (2034) | -17 (2035) | -17 (2035) | -216 (2034) | +53 | 216 | yes / yes |
| BR-7_r6 | married | WA | maxBequest | cycle | -640 (2057) | -640 (2057) | -695 (2057) | +2,587 (2059) | -15 (2032) | -4,312 | 23 | yes / yes |
| BR-7_r7 | married | WA | maxBequest | converged | +38 (2039) | +38 (2039) | +45 (2039) | +45 (2039) | -49 (2038) | -276 | 64 | yes / yes |
| BU-1_r0 | widowed | WA | maxBequest | converged | -12 (2032) | -12 (2032) | -11 (2032) | +1,561 (2053) | 0 | -2,241 | 0 | yes / yes |
| BU-1_r1 | widowed | TX | maxBequest | converged | -137 (2029) | -137 (2029) | -136 (2029) | +2,754 (2054) | 0 | -2,953 | 0 | yes / yes |
| BU-1_r2 | widowed | FL | maxBequest | converged | -16 (2032) | -16 (2032) | -16 (2032) | +927 (2053) | -5 (2027) | -1,176 | 5 | yes / yes |
| BU-1_r3 | widowed | TN | maxBequest | converged | -11 (2032) | -11 (2032) | -11 (2032) | +890 (2053) | -10 (2028) | -1,096 | 14 | yes / yes |
| BU-1_r4 | widowed | TN | maxBequest | converged | -125 (2032) | -125 (2032) | -124 (2032) | +332 (2051) | 0 | -216 | 0 | yes / yes |
| BU-1_r5 | widowed | WA | maxBequest | converged | -88 (2026) | -88 (2026) | -87 (2026) | +243 (2051) | 0 | -95 | 0 | yes / yes |
| BU-1_r6 | widowed | TX | maxBequest | converged | -102 (2027) | -102 (2027) | -101 (2027) | +597 (2053) | 0 | -362 | 0 | yes / yes |
| BU-1_r7 | widowed | TX | maxBequest | converged | -130 (2032) | -130 (2032) | -129 (2032) | +1,371 (2053) | 0 | -1,551 | 0 | yes / yes |
| BU-2_r0 | widowed | NV | maxBequest | converged | -19 (2032) | -19 (2032) | -19 (2032) | +80 (2050) | 0 | +33 | 0 | yes / yes |
| BU-2_r1 | widowed | FL | maxBequest | max iterations | +2,407 (2043) | +2,407 (2043) | +2,926 (2043) | +1,829 (2050) | 0 | -2,143 | 0 | yes / yes |
| BU-2_r2 | widowed | WA | maxBequest | cycle | +1,095 (2040) | +1,095 (2040) | +1,460 (2040) | +2,316 (2051) | 0 | -1,833 | 0 | yes / yes |
| BU-2_r3 | widowed | TN | maxBequest | max iterations | +1,109 (2042) | +1,109 (2042) | +1,151 (2042) | +1,800 (2053) | 0 | -1,723 | 0 | yes / yes |
| BU-2_r4 | widowed | FL | maxBequest | converged | -27 (2036) | -27 (2036) | -26 (2036) | +244 (2051) | 0 | -174 | 0 | yes / yes |
| BU-2_r5 | widowed | FL | maxBequest | max iterations | +928 (2040) | +928 (2040) | +1,238 (2040) | +1,214 (2040) | 0 | -1,012 | 0 | yes / yes |
| BU-2_r6 | widowed | WA | maxBequest | converged | -13 (2032) | -13 (2032) | -13 (2032) | +283 (2053) | 0 | -305 | 0 | yes / yes |
| BU-2_r7 | widowed | TX | maxBequest | cycle | +1,524 (2046) | +1,524 (2046) | +1,674 (2046) | +1,379 (2054) | 0 | -1,290 | 0 | yes / yes |
| BU-3_r0 | widowed | WA | maxBequest | cycle | +898 (2048) | +898 (2048) | +929 (2048) | +892 (2053) | -26 (2031) | -1,471 | 72 | yes / yes |
| BU-3_r1 | widowed | WA | maxBequest | max iterations | +1,551 (2048) | +1,551 (2048) | +1,782 (2048) | +1,498 (2050) | -5 (2031) | -1,253 | 13 | yes / yes |
| BU-3_r2 | widowed | TN | maxBequest | cycle | +1,475 (2047) | +1,475 (2047) | +1,720 (2047) | +1,229 (2047) | -8 (2031) | -1,378 | 22 | yes / yes |
| BU-3_r3 | widowed | TX | maxBequest | converged | -68 (2051) | -68 (2051) | -67 (2051) | +817 (2050) | -37 (2031) | -656 | 101 | yes / yes |
| BU-3_r4 | widowed | FL | maxBequest | cycle | +1,440 (2050) | +1,440 (2050) | +1,702 (2050) | +1,270 (2053) | -27 (2031) | -1,567 | 72 | yes / yes |
| BU-3_r5 | widowed | TX | maxBequest | cycle | +1,236 (2047) | +1,236 (2047) | +1,263 (2047) | +1,288 (2051) | -32 (2031) | -2,235 | 88 | yes / yes |
| BU-3_r6 | widowed | FL | maxBequest | cycle | +1,482 (2046) | +1,482 (2046) | +1,672 (2046) | +1,400 (2050) | -28 (2031) | -1,891 | 77 | yes / yes |
| BU-3_r7 | widowed | TN | maxBequest | max iterations | +1,572 (2050) | +1,572 (2050) | +2,096 (2050) | +1,763 (2050) | -21 (2031) | -1,778 | 57 | yes / yes |
| BU-4_r0 | married | TN | maxBequest | converged | -25 (2032) | -25 (2032) | -24 (2032) | +497 (2043) | 0 | -549 | 0 | yes / yes |
| BU-4_r1 | married | TX | maxBequest | converged | -37 (2037) | -37 (2037) | -35 (2037) | +942 (2053) | 0 | -762 | 0 | yes / yes |
| BU-4_r2 | married | TN | maxBequest | converged | -86 (2032) | -86 (2032) | -86 (2032) | +997 (2053) | 0 | -839 | 0 | yes / yes |
| BU-4_r3 | married | NV | maxBequest | cycle | -32 (2032) | -32 (2032) | -31 (2032) | +1,024 (2053) | 0 | -1,063 | 0 | yes / yes |
| BU-4_r4 | married | FL | maxBequest | converged | -21 (2032) | -21 (2032) | -21 (2032) | +316 (2052) | 0 | -372 | 0 | yes / yes |
| BU-4_r5 | married | TN | maxBequest | converged | -18 (2032) | -18 (2032) | -18 (2032) | +216 (2053) | 0 | -341 | 0 | yes / yes |
| BU-4_r6 | married | TN | maxBequest | converged | -24 (2032) | -24 (2032) | -24 (2032) | +465 (2051) | 0 | -505 | 0 | yes / yes |
| BU-4_r7 | married | WA | maxBequest | converged | -56 (2033) | -56 (2033) | -55 (2033) | +131 (2051) | 0 | -15 | 0 | yes / yes |
| BU-5_r0 | widowed | CA | maxBequest | converged | -58 (2033) | -58 (2033) | -57 (2033) | +968 (2051) | -11 (2031) | -586 | 30 | yes / yes |
| BU-5_r1 | widowed | NY | maxBequest | converged | -84 (2027) | -84 (2027) | -83 (2027) | +537 (2051) | 0 | -566 | 0 | yes / yes |
| BU-5_r2 | widowed | CA | maxBequest | converged | -33 (2044) | -33 (2044) | -32 (2044) | +1,747 (2051) | 0 | -2,410 | 0 | yes / yes |
| BU-5_r3 | widowed | OR | maxBequest | converged | +153 (2031) | +153 (2031) | +193 (2031) | +335 (2053) | 0 | -375 | 0 | yes / yes |
| BU-5_r4 | widowed | MN | maxBequest | converged | -15 (2030) | -23 (2030) | -23 (2030) | +1,051 (2053) | 0 | -1,451 | 0 | yes / yes |
| BU-5_r5 | widowed | NY | maxBequest | converged | -17 (2030) | -17 (2030) | -17 (2030) | +917 (2054) | 0 | -1,207 | 0 | yes / yes |
| BU-5_r6 | widowed | NY | maxBequest | converged | -17 (2033) | -17 (2033) | -16 (2033) | +489 (2054) | -4 (2028) | -619 | 6 | yes / yes |
| BU-5_r7 | widowed | NJ | maxBequest | converged | -119 (2027) | -119 (2027) | -117 (2027) | +221 (2041) | 0 | -86 | 0 | yes / yes |
| IV-1_r0 | married | TX | maxBequest | cycle | +1,673 (2033) | +2,004 (2033) | -829 (2035) | -822 (2035) | -7,885 (2033) | -3,627 | 7,847 | yes / yes |
| IV-1_r1 | married | TN | maxBequest | converged | -94 (2038) | -94 (2038) | -93 (2038) | -43 (2038) | -88 (2059) | -74 | 579 | yes / yes |
| IV-1_r2 | married | FL | maxBequest | cycle | +1,959 (2058) | +1,959 (2058) | +2,473 (2058) | +1,794 (2060) | -10 (2032) | -2,693 | 18 | yes / yes |
| IV-1_r3 | married | TN | maxBequest | converged | -220 (2047) | -220 (2047) | -217 (2047) | +317 (2058) | -947 (2057) | -4,202 | 5,374 | yes / yes |
| IV-1_r4 | married | NV | maxBequest | converged | -22 (2058) | -22 (2058) | -19 (2036) | +2,192 (2058) | -54 (2035) | -3,754 | 164 | yes / yes |
| IV-1_r5 | married | WA | maxBequest | converged | -95 (2056) | -95 (2056) | -94 (2056) | +1,393 (2059) | -6 (2032) | -2,573 | 13 | yes / yes |
| IV-1_r6 | married | FL | maxBequest | cycle | -1,446 (2056) | -1,446 (2056) | -1,470 (2056) | +1,097 (2056) | -6 (2032) | -1,296 | 10 | yes / yes |
| IV-1_r7 | married | FL | maxBequest | converged | +58 (2058) | +58 (2058) | -5 (2036) | -5 (2036) | -87 (2035) | +11 | 98 | yes / yes |
| IV-2_r0 | married | TX | maxBequest | max iterations | +5,171 (2034) | +5,544 (2034) | -1,263 (2035) | +3,403 (2057) | -18,004 (2034) | -8,982 | 18,224 | yes / yes |
| IV-2_r1 | married | FL | maxBequest | converged | +194 (2056) | +194 (2056) | +125 (2057) | +77 (2057) | -374 (2055) | -1,704 | 3,331 | yes / yes |
| IV-2_r2 | married | TX | maxBequest | converged | -19 (2044) | -19 (2044) | -19 (2044) | +173 (2050) | -1,127 (2055) | -2,897 | 6,972 | yes / yes |
| IV-2_r3 | married | TN | maxBequest | cycle | +2,173 (2050) | +2,173 (2050) | +3,005 (2050) | +2,652 (2050) | -2 (2033) | -486 | 13 | yes / yes |
| IV-2_r4 | married | FL | maxBequest | cycle | +3,549 (2036) | +3,856 (2036) | -1,014 (2049) | +1,439 (2057) | -16,202 (2036) | -8,504 | 16,413 | yes / yes |
| IV-2_r5 | married | FL | maxBequest | converged | 0 | 0 | 0 | +33 (2056) | -107 (2055) | -282 | 678 | yes / yes |
| IV-2_r6 | married | NV | maxBequest | cycle | -2,555 (2038) | -2,576 (2038) | -2,567 (2038) | -2,567 (2038) | 0 | -4,813 | 2 | yes / yes |
| IV-2_r7 | married | WA | maxBequest | converged | 0 | 0 | 0 | +20 (2039) | -35 (2055) | -136 | 288 | yes / yes |
| IV-3_r0 | married | FL | maxBequest | converged | -31 (2033) | -31 (2033) | -30 (2033) | +1,740 (2055) | -201 (2041) | -3,049 | 1,574 | yes / yes |
| IV-3_r1 | married | WA | maxBequest | converged | -19 (2044) | -19 (2044) | -18 (2044) | +38 (2056) | -79 (2043) | -252 | 586 | yes / yes |
| IV-3_r2 | married | FL | maxBequest | converged | +109 (2055) | +109 (2055) | +82 (2056) | +104 (2054) | -772 (2054) | -2,750 | 7,071 | yes / yes |
| IV-3_r3 | married | TX | maxBequest | converged | +83 (2053) | +83 (2053) | +82 (2053) | +244 (2053) | -13 (2031) | -495 | 71 | yes / yes |
| IV-3_r4 | married | NV | maxBequest | converged | +6 (2028) | +6 (2028) | +6 (2028) | +1,311 (2055) | -39 (2036) | -1,829 | 255 | yes / yes |
| IV-3_r5 | married | TN | maxBequest | cycle | +638 (2039) | +815 (2039) | +235 (2039) | +2,273 (2056) | -2,586 (2039) | -4,183 | 3,122 | yes / yes |
| IV-3_r6 | married | TX | maxBequest | converged | -30 (2036) | -30 (2036) | -30 (2036) | +96 (2054) | -807 (2054) | -2,883 | 6,696 | yes / yes |
| IV-3_r7 | married | TN | maxBequest | converged | -34 (2036) | -34 (2036) | -33 (2036) | +2,049 (2055) | -59 (2032) | -2,888 | 285 | yes / yes |
| IV-4_r0 | single | FL | maxBequest | converged | -117 (2040) | -117 (2040) | -116 (2040) | -116 (2040) | -1 (2031) | +138 | 0 | yes / yes |
| IV-4_r1 | single | FL | maxBequest | converged | +157 (2060) | +157 (2060) | +107 (2061) | +107 (2061) | -33 (2059) | -47 | 126 | yes / yes |
| IV-4_r2 | single | TN | maxBequest | converged | +45 (2059) | +45 (2059) | +47 (2059) | +47 (2059) | -4 (2057) | +128 | 7 | yes / yes |
| IV-4_r3 | single | NV | maxBequest | converged | +65 (2044) | +65 (2044) | -7 (2045) | -7 (2045) | -235 (2044) | +49 | 236 | yes / yes |
| IV-4_r4 | single | TN | maxBequest | converged | -12 (2036) | -12 (2036) | -12 (2036) | +15 (2034) | -1 (2036) | +263 | 0 | yes / yes |
| IV-4_r5 | single | TX | maxBequest | converged | -53 (2052) | -53 (2052) | -53 (2052) | -53 (2052) | -10 (2032) | +138 | 12 | yes / yes |
| IV-4_r6 | single | TX | maxBequest | converged | -19 (2042) | -19 (2042) | -18 (2042) | -18 (2042) | -1 (2032) | +240 | 1 | yes / yes |
| IV-4_r7 | single | FL | maxBequest | converged | -21 (2057) | -21 (2057) | -21 (2057) | -21 (2057) | -4 (2033) | +158 | 0 | yes / yes |
| IV-5_r0 | married | NY | maxBequest | converged | +24 (2043) | +24 (2043) | +31 (2043) | +35 (2033) | -62 (2034) | -259 | 172 | yes / yes |
| IV-5_r1 | married | CA | maxBequest | cycle | -36 (2035) | -36 (2035) | -35 (2035) | -30 (2037) | -23 (2036) | +514 | 26 | yes / yes |
| IV-5_r2 | married | MN | maxBequest | converged | -17 (2036) | -23 (2036) | -21 (2036) | +31 (2034) | -194 (2035) | -415 | 1,453 | yes / yes |
| IV-5_r3 | married | MN | maxBequest | converged | -101 (2053) | -146 (2053) | -145 (2053) | -143 (2053) | -28 (2033) | +96 | 100 | yes / yes |
| IV-5_r4 | married | NJ | maxBequest | converged | +58 (2056) | +58 (2056) | +19 (2058) | +746 (2058) | -7 (2032) | -1,796 | 13 | yes / yes |
| IV-5_r5 | married | OR | maxBequest | cycle | -35 (2043) | -35 (2043) | -35 (2043) | +1,841 (2061) | -3 (2032) | -2,321 | 3 | yes / yes |
| IV-5_r6 | married | MN | maxBequest | converged | -88 (2046) | -128 (2046) | -127 (2046) | -126 (2046) | -27 (2034) | +59 | 149 | yes / yes |
| IV-5_r7 | married | CA | maxBequest | converged | +65 (2056) | +65 (2056) | -22 (2057) | +26 (2038) | -233 (2056) | +95 | 234 | yes / yes |
| IV-7_r0 | married | TX | maxBequest | converged | +71 (2051) | +71 (2051) | -15 (2052) | -15 (2052) | -255 (2051) | +101 | 256 | yes / yes |
| IV-7_r1 | married | TX | maxBequest | converged | +150 (2061) | +150 (2061) | +66 (2061) | +66 (2061) | -9 (2047) | -157 | 44 | yes / yes |
| IV-7_r2 | married | NV | maxBequest | converged | +85 (2037) | +85 (2037) | +118 (2037) | +676 (2060) | -6 (2033) | -2,165 | 10 | yes / yes |
| IV-7_r3 | married | WA | maxBequest | converged | -124 (2039) | -124 (2039) | -123 (2039) | +1,791 (2061) | -21 (2033) | -4,384 | 38 | yes / yes |
| IV-7_r4 | married | NV | maxBequest | converged | -35 (2054) | -35 (2054) | -33 (2054) | -32 (2054) | -11 (2050) | +102 | 47 | yes / yes |
| IV-7_r5 | married | TX | maxBequest | converged | 0 | 0 | 0 | +185 (2059) | -4 (2035) | -315 | 20 | yes / yes |
| IV-7_r6 | married | TX | maxBequest | converged | +77 (2059) | +77 (2059) | +41 (2059) | +37 (2059) | -15 (2034) | +24 | 35 | yes / yes |
| IV-7_r7 | married | FL | maxBequest | converged | -109 (2053) | -109 (2053) | -108 (2053) | +3,934 (2060) | -25 (2033) | -3,844 | 44 | yes / yes |
| SR-1_r0 | married | WA | maxSpending | converged | -8 (2057) | -8 (2057) | -7 (2057) | +1,376 (2057) | 0 | +0 | 0 | yes / no |
| SR-1_r1 | married | FL | maxSpending | cycle | +910 (2056) | +910 (2056) | +1,220 (2056) | +1,041 (2057) | 0 | +0 | 0 | no / no |
| SR-1_r2 | married | TX | maxSpending | converged | +54 (2054) | +54 (2054) | +71 (2054) | +1,331 (2054) | -65 (2031) | +0 | 125 | no / no |
| SR-1_r3 | married | NV | maxSpending | converged | -118 (2031) | -118 (2031) | -118 (2031) | +1,926 (2052) | 0 | +0 | 0 | yes / no |
| SR-1_r4 | married | NV | maxSpending | converged | -32 (2036) | -32 (2036) | -32 (2036) | +928 (2057) | 0 | +0 | 0 | yes / no |
| SR-1_r5 | married | NV | maxSpending | converged | -53 (2031) | -53 (2031) | -52 (2031) | +2,297 (2055) | 0 | +0 | 0 | yes / no |
| SR-1_r6 | married | TN | maxSpending | converged | -45 (2031) | -45 (2031) | -45 (2031) | +1,611 (2052) | -3 (2027) | +0 | 3 | yes / no |
| SR-1_r7 | married | WA | maxSpending | cycle | -12 (2034) | -12 (2034) | -12 (2034) | +1,785 (2058) | 0 | +0 | 0 | yes / no |
| SR-2_r0 | married | TX | maxSpending | cycle | +2,258 (2052) | +2,258 (2052) | -1,424 (2053) | -1,411 (2053) | -113 (2031) | +14,812 | 263 | yes / yes |
| SR-2_r1 | married | FL | maxBequest | max iterations | +1,484 (2048) | +1,484 (2048) | +1,652 (2048) | +2,789 (2056) | -25 (2031) | -3,024 | 48 | yes / yes |
| SR-2_r2 | married | FL | maxBequest | max iterations | +1,419 (2051) | +1,419 (2051) | +1,641 (2051) | +1,612 (2057) | -27 (2031) | -2,960 | 50 | yes / yes |
| SR-2_r3 | married | WA | maxBequest | max iterations | +1,468 (2053) | +1,468 (2053) | +1,729 (2053) | +2,493 (2054) | -38 (2031) | -2,399 | 97 | yes / yes |
| SR-2_r4 | married | WA | maxSpending | converged | -18 (2059) | -18 (2059) | -660 (2059) | +993 (2057) | -4 (2027) | +0 | 0 | no / no |
| SR-2_r5 | married | FL | maxBequest | converged | -82 (2031) | -82 (2031) | -82 (2031) | +2,150 (2055) | -38 (2030) | -2,223 | 88 | yes / yes |
| SR-2_r6 | married | NV | maxBequest | cycle | +853 (2050) | +853 (2050) | +837 (2050) | +789 (2050) | -10 (2031) | -360 | 24 | yes / yes |
| SR-2_r7 | married | WA | maxBequest | converged | -95 (2031) | -95 (2031) | -94 (2031) | +157 (2055) | -4 (2030) | -11 | 8 | yes / yes |
| SR-3_r0 | married | TN | maxBequest | converged | -84 (2052) | -84 (2052) | -82 (2052) | +382 (2052) | -34 (2031) | -1,074 | 65 | yes / yes |
| SR-3_r1 | married | NV | maxBequest | cycle | -1,647 (2050) | -1,647 (2050) | -1,668 (2050) | -1,665 (2050) | 0 | -75 | 1 | yes / yes |
| SR-3_r2 | married | TN | maxBequest | converged | -13 (2031) | -13 (2031) | -13 (2031) | +777 (2057) | -9 (2029) | -832 | 13 | yes / yes |
| SR-3_r3 | married | TX | maxBequest | cycle | -1,592 (2049) | -1,592 (2049) | -1,579 (2049) | -1,515 (2049) | -38 (2031) | -1,081 | 97 | yes / yes |
| SR-3_r4 | married | TN | maxBequest | cycle | +1,583 (2047) | +1,583 (2047) | +1,727 (2047) | +2,426 (2050) | -35 (2031) | -1,275 | 91 | yes / yes |
| SR-3_r5 | married | FL | maxBequest | cycle | +1,987 (2050) | +1,987 (2050) | +2,318 (2050) | +2,087 (2053) | -43 (2031) | -1,688 | 100 | yes / yes |
| SR-3_r6 | married | WA | maxBequest | max iterations | +1,666 (2045) | +1,666 (2045) | +1,960 (2045) | +2,423 (2050) | -37 (2031) | -1,576 | 94 | yes / yes |
| SR-3_r7 | married | TN | maxBequest | cycle | +917 (2050) | +917 (2050) | +1,259 (2045) | +1,101 (2050) | -28 (2031) | -490 | 75 | yes / yes |
| SR-4_r0 | single | WA | maxSpending | converged | -72 (2035) | -72 (2035) | -72 (2035) | -72 (2035) | 0 | +134 | 0 | yes / yes |
| SR-4_r1 | single | TX | maxSpending | cycle | -486 (2054) | -486 (2054) | -482 (2054) | +457 (2055) | -8 (2031) | +0 | 12 | yes / no |
| SR-4_r2 | single | TX | maxSpending | converged | -5 (2059) | -5 (2059) | -5 (2033) | +196 (2057) | 0 | +0 | 0 | yes / no |
| SR-4_r3 | single | NV | maxSpending | converged | -144 (2031) | -144 (2031) | -144 (2031) | +1,462 (2058) | 0 | +0 | 0 | yes / no |
| SR-4_r4 | single | TN | maxSpending | converged | -16 (2059) | -16 (2059) | -16 (2059) | +1,882 (2058) | 0 | +0 | 0 | yes / no |
| SR-4_r5 | single | NV | maxSpending | cycle | -455 (2028) | -455 (2028) | -455 (2028) | +1,143 (2053) | 0 | +0 | 0 | yes / no |
| SR-4_r6 | single | TN | maxSpending | cycle | +481 (2056) | +481 (2056) | +590 (2056) | +590 (2056) | 0 | +0 | 0 | no / no |
| SR-4_r7 | single | WA | maxSpending | converged | -17 (2030) | -17 (2030) | -16 (2030) | +250 (2057) | 0 | +0 | 0 | yes / no |
| SR-5_r0 | married | MN | maxSpending | converged | -12 (2057) | -19 (2057) | -18 (2057) | +3,122 (2057) | 0 | +0 | 0 | yes / no |
| SR-5_r1 | married | OR | maxSpending | converged | -15 (2036) | -15 (2036) | -15 (2036) | +1,074 (2057) | 0 | +0 | 0 | yes / no |
| SR-5_r2 | married | NY | maxSpending | converged | -28 (2032) | -28 (2032) | -28 (2032) | +1,170 (2051) | -24 (2031) | +0 | 42 | yes / no |
| SR-5_r3 | married | MN | maxSpending | converged | -21 (2058) | -32 (2058) | -31 (2058) | +2,047 (2058) | 0 | +0 | 0 | yes / no |
| SR-5_r4 | married | MN | maxSpending | converged | -55 (2031) | -80 (2031) | -79 (2031) | +2,639 (2055) | -20 (2029) | +0 | 19 | yes / no |
| SR-5_r5 | married | OR | maxSpending | converged | -37 (2037) | -37 (2037) | -37 (2037) | -37 (2037) | 0 | +202 | 0 | yes / yes |
| SR-5_r6 | married | CA | maxSpending | converged | -15 (2056) | -15 (2056) | -14 (2056) | -14 (2056) | 0 | +183 | 0 | yes / yes |
| SR-5_r7 | married | MN | maxSpending | converged | -26 (2031) | -40 (2031) | -41 (2031) | -41 (2031) | -1 (2031) | +75 | 0 | yes / yes |
| SR-7_r0 | married | WA | maxSpending | cycle | +1,593 (2048) | +1,593 (2048) | +1,957 (2048) | +2,169 (2058) | -17 (2031) | +0 | 26 | no / no |
| SR-7_r1 | married | TN | maxSpending | cycle | -1,525 (2055) | -1,525 (2055) | -1,547 (2055) | +2,318 (2057) | -7 (2031) | +0 | 7 | yes / no |
| SR-7_r2 | married | WA | maxSpending | converged | +69 (2055) | +69 (2055) | -66 (2054) | +379 (2055) | -16 (2031) | +0 | 23 | yes / no |
| SR-7_r3 | married | TN | maxSpending | converged | -22 (2028) | -22 (2028) | -22 (2028) | +716 (2058) | 0 | +0 | 0 | yes / no |
| SR-7_r4 | married | FL | maxSpending | converged | -16 (2060) | -16 (2060) | -16 (2060) | +110 (2060) | -1 (2031) | +0 | 1 | yes / no |
| SR-7_r5 | married | WA | maxSpending | converged | -68 (2030) | -68 (2030) | -68 (2030) | +2,545 (2059) | 0 | +0 | 0 | yes / no |
| SR-7_r6 | married | TX | maxSpending | converged | -30 (2058) | -30 (2058) | -30 (2058) | +2,168 (2059) | -19 (2031) | +0 | 28 | yes / no |
| SR-7_r7 | married | FL | maxSpending | max iterations | +1,486 (2058) | +1,486 (2058) | +1,962 (2058) | +2,473 (2059) | -7 (2031) | +0 | 7 | no / no |
