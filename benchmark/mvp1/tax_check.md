# Yearly taxes on the mean path, checked against Owl

Owl plans pinned to 2026-12-06; base assumptions, under which the 2025 tax law has no end date (Owl's senior bonus deduction still ends after 2028); written by `benchmark/mvp1/tax_check.py`. Engine `owl-2026.11.19+adapter7+replay4-v0hb0hr20261210`, scenario library `owl-placeholder-1`. Each record's optimized plan, as Owl solved it, and its years as the engine reports them (`SimulateResult.yearly`). All amounts are in today's dollars; a difference is ours less Owl's.

- **Owl's reported taxes** are what its last linear program charged. Owl solves inside a self-consistent loop: taxable Social Security, the deduction's senior phase-out, NIIT, Medicare premiums and the capital-gains brackets are fixed in each solve from the previous one. **Owl's loop** says how it stopped: converged; a cycle between plans; or the iteration cap. When it stops before settling, the values it charged can differ from what its own plan implies.
- **Pinned formula check:** our tax formulas on Owl's own flows (its draws, conversions and deposits, at its rates), with the values Owl charged pinned: its taxable Social Security, its deduction and its MAGI two years back for Medicare. Taxable Social Security is pinned, so it is not shown. Not pinned: the room in the capital-gains brackets and NIIT, which Owl carries from its previous solve, so a capital-gains or NIIT difference here is Owl's loop (see the line on the tax Owl's own plan implies; Owl reports its own NIIT residual); any other difference is in the formulas.
- **Exact formulas on Owl's flows:** the same, with nothing pinned: taxable Social Security by IRS Publication 915, the senior deduction's phase-out and Medicare on these flows' own income. A difference is Owl's loop error.
- **V0 / V0h on the mean path:** the plan replayed on its mean path, the single market path on which every year earns the average rates the plan was solved at (6% stocks, 4% Baa bonds, 3.3% Treasury notes, 2.8% inflation), at the spending the engine judges every path at (the target). V0 is the study's rule; V0h is the engine's, and its rows are the engine's yearly rows. Here the replay makes its own draws, so differences add the rule's choices (its income cap, the HSA from 65) to the formulas and Owl's loop error.
- **Max in a year:** the largest difference in any one year, and the record and year; **over $50:** how many records have a year that differs by more than $50. **Lifetime:** the sum over the plan's years.
- **Conversions:** the replay's Roth conversions against Owl's plan. **Heirs:** the estate after the last year (the heirs pay their rate on tax-deferred and HSA money) against Owl's bequest.
- **Income cap:** the rule holds each year's ordinary income to the plan's, cutting a conversion first. Its effect is the replay against the same rule without the cap, on the mean path: conversions cut, and the estate's change. The cap's target is the ordinary income of the plan's own flows by the exact formulas (taxable Social Security by Publication 915 on them). **Owl's charged target** is the one the engine used before 2026-12-09: what Owl's last linear program charged, whose taxable Social Security is the share Owl fixed from its loop's previous iteration. Both are shown on the same Owl solve.
- **Funded:** whether the mean path funds the target in every year, within the replay's own precision (the 1,000-path figures also count a path short by less than the solve's precision as funded). For a plan solved for the most it can spend, the target is the most the plan as it stands can spend, from its own solve, and Owl's own first-year spending in the optimized plan can differ from it (the headline names where), so its draws and taxes differ for that reason too.
- **HSA floor:** V0h's floor on each year's HSA draw from the year the HSA holder turns 65. **Beyond medical** (the engine's, since 2026-12-09): the balance beyond what the later plan years' medical costs will use, over the years left. **Even** (MVP1 step 2b's): the whole balance over the years left. **None:** no floor (the HSA still pays for anything from 65). The last year is the plan's last; Owl's planned HSA draw is in its plan at its own spending.
- **B0h / B0:** the base plan's rows by the engine's rule, B0h (from 65 the HSA, still drawn last, pays for anything, the part above the year's medical costs taxed as ordinary income), and by the study's B0 (the HSA within the year's medical costs in every year). B0h's are the engine's yearly rows for the plan as it stands.

## Headline

- Records: 144; checked 144; handed off 0.
- Owl's loop: converged 100, cycle 38, max iterations 6.
- Pinned formula check (Owl's flows, Owl's charged values), max in a year: federal $0.00, 0 over $50; capital gains $360 (IV-2_r0 2033), 4 over $50; NIIT $18 (IV-3_r6 2056), 0 over $50; penalty $0.00, 0 over $50; state $0.00, 0 over $50; Medicare $0.00, 0 over $50; total $360 (IV-2_r0 2033), 4 over $50.
- Exact formulas on Owl's flows (Owl's loop error), max in a year: federal $2,480 (SR-7_r6 2027), 82 over $50; capital gains $413 (IV-2_r4 2034), 4 over $50; NIIT $18 (IV-3_r6 2056), 0 over $50; penalty $0.00, 0 over $50; state $399 (SR-5_r4 2030), 4 over $50; Medicare $0.00, 0 over $50; taxable SS $24,913 (SR-7_r6 2027), 137 over $50; total $2,734 (IV-2_r0 2033), 82 over $50.
- V0 on the mean path, max in a year: federal $2,480 (SR-7_r6 2027), 82 over $50; capital gains $417 (IV-2_r4 2034), 4 over $50; NIIT $18 (IV-3_r6 2056), 0 over $50; penalty $0.00, 0 over $50; state $557 (SR-5_r4 2030), 5 over $50; Medicare $0.00, 0 over $50; taxable SS $24,856 (SR-7_r6 2027), 137 over $50; total $2,734 (IV-2_r0 2033), 83 over $50.
- V0h on the mean path (the engine's rows), max in a year: federal $2,480 (SR-7_r6 2027), 82 over $50; capital gains $417 (IV-2_r4 2034), 4 over $50; NIIT $18 (IV-3_r6 2056), 0 over $50; penalty $0.00, 0 over $50; state $557 (SR-5_r4 2030), 5 over $50; Medicare $0.00, 0 over $50; taxable SS $24,856 (SR-7_r6 2027), 137 over $50; total $2,734 (IV-2_r0 2033), 83 over $50.
- Pinned formula check (Owl's flows, Owl's charged values), total over the plan: largest IV-2_r0 $360, IV-2_r4 $319, SR-4_r4 $220.
- Exact formulas on Owl's flows (Owl's loop error), total over the plan: largest SR-7_r6 $9,259, SR-4_r4 $2,270, SR-5_r4 $1,163.
- V0 on the mean path, total over the plan: largest SR-7_r6 $8,935, SR-4_r4 $2,114, SR-1_r1 $1,106.
- V0h on the mean path (the engine's rows), total over the plan: largest SR-7_r6 $8,935, SR-4_r4 $2,114, SR-1_r1 $1,106.
- Pinned capital gains against the tax Owl's own plan implies (its exact stacking on the same charged values), max in a year: $0.00; so a difference from Owl's charge is its loop's.
- Owl's loop error on the 100 records whose loop converged: taxable Social Security up to $1,353 in a year, federal tax up to $170.
- Owl's loop error on the 44 records whose loop did not converge: taxable Social Security up to $24,913 in a year, federal tax up to $2,480.
- Owl's own first-year spending differs from the target by more than $1 on 0 records.
- The income cap's target: Owl's charged ordinary income differs from the exact ordinary income of its own flows by more than $50 in a year on 137 records; largest SR-7_r6 $24,913 in 2027 (Owl's loop: max iterations), IV-2_r3 -$16,464 in 2050 (Owl's loop: cycle), SR-3_r0 $13,270 in 2057 (Owl's loop: cycle), SR-2_r0 $11,400 in 2053 (Owl's loop: cycle).
- V0 conversions differ from Owl's over the plan by more than $100 on 3 records; the largest in a year: IV-5_r2 -$42 in 2058, BR-7_r3 -$32 in 2058, IV-5_r6 -$23 in 2059.
- V0 income cap: cuts conversions on the mean path on 19 records, $870 in all; largest IV-5_r2 $239 (most in a year $42 in 2058; heirs -$15), BR-7_r3 $195 (most in a year $32 in 2058; heirs -$6.79), IV-5_r6 $119 (most in a year $23 in 2059; heirs -$6.24), IV-4_r3 $75 (most in a year $15 in 2057; heirs -$6.91).
- V0 income cap at Owl's charged target instead (the old one, same Owl solve): it would cut conversions on 26 records, $19,355 in all, more than $1,000 in a year on 2; it cuts more than the exact target on 18 records. Largest IV-2_r0 $10,937 (most in a year $10,937 in 2033; exact target $0.00), IV-2_r4 $4,974 (most in a year $5,199 in 2034; exact target $0.00), SR-7_r5 $591 (most in a year $618 in 2027; exact target $0.00), IV-7_r1 $438 (most in a year $251 in 2054; exact target -$0.01).
- V0 heirs less Owl's bequest: median $64, range -$2,763 to $350.
- V0 mean path not funded on 11 records (11 short in the plan's last year only): SR-1_r1 (maxSpending, from 2058, 1 year, lowest 98.1% of the need), SR-1_r4 (maxSpending, from 2057, 1 year, lowest 98.5% of the need), SR-1_r7 (maxSpending, from 2058, 1 year, lowest 99.2% of the need), SR-4_r3 (maxSpending, from 2058, 1 year, lowest 99.0% of the need), SR-4_r4 (maxSpending, from 2059, 1 year, lowest 94.8% of the need), SR-4_r6 (maxSpending, from 2058, 1 year, lowest 99.9% of the need), SR-5_r0 (maxSpending, from 2057, 1 year, lowest 98.9% of the need), SR-5_r4 (maxSpending, from 2055, 1 year, lowest 97.5% of the need), SR-7_r2 (maxSpending, from 2059, 1 year, lowest 99.9% of the need), SR-7_r5 (maxSpending, from 2059, 1 year, lowest 99.9% of the need), SR-7_r6 (maxSpending, from 2059, 1 year, lowest 91.6% of the need).
- V0 at Owl's own first-year spending: mean path not funded on 11 records: SR-1_r1 (from 2058, lowest 98.1%), SR-1_r4 (from 2057, lowest 98.5%), SR-1_r7 (from 2058, lowest 99.2%), SR-4_r3 (from 2058, lowest 99.0%), SR-4_r4 (from 2059, lowest 94.8%), SR-4_r6 (from 2058, lowest 99.9%), SR-5_r0 (from 2057, lowest 98.9%), SR-5_r4 (from 2055, lowest 97.5%), SR-7_r2 (from 2059, lowest 99.9%), SR-7_r5 (from 2059, lowest 99.9%), SR-7_r6 (from 2059, lowest 91.6%).
- V0h conversions differ from Owl's over the plan by more than $100 on 3 records; the largest in a year: IV-5_r2 -$42 in 2058, BR-7_r3 -$32 in 2058, IV-5_r6 -$23 in 2059.
- V0h income cap: cuts conversions on the mean path on 19 records, $870 in all; largest IV-5_r2 $239 (most in a year $42 in 2058; heirs -$15), BR-7_r3 $195 (most in a year $32 in 2058; heirs -$6.79), IV-5_r6 $119 (most in a year $23 in 2059; heirs -$6.24), IV-4_r3 $75 (most in a year $15 in 2057; heirs -$6.91).
- V0h income cap at Owl's charged target instead (the old one, same Owl solve): it would cut conversions on 26 records, $19,355 in all, more than $1,000 in a year on 2; it cuts more than the exact target on 18 records. Largest IV-2_r0 $10,937 (most in a year $10,937 in 2033; exact target $0.00), IV-2_r4 $4,974 (most in a year $5,199 in 2034; exact target $0.00), SR-7_r5 $591 (most in a year $618 in 2027; exact target $0.00), IV-7_r1 $438 (most in a year $251 in 2054; exact target -$0.01).
- V0h heirs less Owl's bequest: median $64, range -$2,763 to $350.
- V0h mean path not funded on 11 records (11 short in the plan's last year only): SR-1_r1 (maxSpending, from 2058, 1 year, lowest 98.1% of the need), SR-1_r4 (maxSpending, from 2057, 1 year, lowest 98.5% of the need), SR-1_r7 (maxSpending, from 2058, 1 year, lowest 99.2% of the need), SR-4_r3 (maxSpending, from 2058, 1 year, lowest 99.0% of the need), SR-4_r4 (maxSpending, from 2059, 1 year, lowest 94.8% of the need), SR-4_r6 (maxSpending, from 2058, 1 year, lowest 99.9% of the need), SR-5_r0 (maxSpending, from 2057, 1 year, lowest 98.9% of the need), SR-5_r4 (maxSpending, from 2055, 1 year, lowest 97.5% of the need), SR-7_r2 (maxSpending, from 2059, 1 year, lowest 99.9% of the need), SR-7_r5 (maxSpending, from 2059, 1 year, lowest 99.9% of the need), SR-7_r6 (maxSpending, from 2059, 1 year, lowest 91.6% of the need).
- V0h at Owl's own first-year spending: mean path not funded on 11 records: SR-1_r1 (from 2058, lowest 98.1%), SR-1_r4 (from 2057, lowest 98.5%), SR-1_r7 (from 2058, lowest 99.2%), SR-4_r3 (from 2058, lowest 99.0%), SR-4_r4 (from 2059, lowest 94.8%), SR-4_r6 (from 2058, lowest 99.9%), SR-5_r0 (from 2057, lowest 98.9%), SR-5_r4 (from 2055, lowest 97.5%), SR-7_r2 (from 2059, lowest 99.9%), SR-7_r5 (from 2059, lowest 99.9%), SR-7_r6 (from 2059, lowest 91.6%).
- V0h, HSA floor beyond medical: mean path not funded on 11 records; of the 32 plans solved for the most they can spend, 11 short in their last year (lowest last year of any plan: SR-7_r6, 91.6% of the need, HSA draw $0.00 against Owl's $0.00); a year from 65 draws less from the HSA than Owl planned on 0 records; HSA left at the end on 0 records.
- V0h, HSA floor even: mean path not funded on 27 records; of the 32 plans solved for the most they can spend, 27 short in their last year (lowest last year of any plan: SR-7_r6, 91.2% of the need, HSA draw $0.00 against Owl's $0.00); a year from 65 draws less from the HSA than Owl planned on 139 records; HSA left at the end on 0 records.
- V0h, HSA floor none: mean path not funded on 11 records; of the 32 plans solved for the most they can spend, 11 short in their last year (lowest last year of any plan: SR-7_r6, 91.6% of the need, HSA draw $0.00 against Owl's $0.00); a year from 65 draws less from the HSA than Owl planned on 0 records; HSA left at the end on 0 records.
- B0h (the base plan) mean path not funded on 32 records, 59 years in all; in 0 of those years the HSA still holds money at the year's end. HSA money taxed as ordinary income on 20 records, 23 years, $164,504 in all.
- B0 (the base plan) mean path not funded on 32 records, 68 years in all; in 29 of those years the HSA still holds money at the year's end, up to $25,849. HSA money taxed as ordinary income on 0 records.
- B0h's rows equal B0's on 124 of 144 records: the base plan needs no HSA money beyond the year's medical costs on their mean path.

## By record

Largest difference in a year, ours less Owl's: federal tax and the total (taxes and Medicare) under each check, then V0h's conversions and heirs against Owl's, the income cap's cut on V0h's conversions at the exact target and at Owl's charged target, whether the mean path is funded (V0 / V0h), V0h's last year under each HSA floor (the share of the need funded: beyond medical / even / none) and whether the base plan's mean path is funded (B0h / B0).

| Record | Filing | State | Solved for | Owl's loop | Federal, exact | Total, exact | Total, V0 | Total, V0h | Conversions V0h | Heirs V0h | Cap cut V0h, exact / Owl's | Funded V0 / V0h | Last year V0h by floor | Funded B0h / B0 |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| BR-7_r0 | married | FL | maxBequest | converged | -25 (2037) | -25 (2037) | -25 (2037) | -25 (2037) | 0 | +84 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r1 | married | NV | maxBequest | converged | +77 (2055) | +77 (2055) | +82 (2055) | +82 (2055) | 0 | -40 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r2 | married | FL | maxBequest | converged | -70 (2060) | -70 (2060) | -77 (2060) | -77 (2060) | 0 | +43 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r3 | married | FL | maxBequest | converged | -114 (2035) | -114 (2035) | -114 (2035) | -114 (2035) | -32 (2058) | +182 | 195 / 161 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r4 | married | FL | maxBequest | converged | -33 (2055) | -33 (2055) | -33 (2055) | -33 (2055) | 0 | +180 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r5 | married | WA | maxBequest | converged | -19 (2039) | -19 (2039) | -19 (2039) | -19 (2039) | 0 | +193 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r6 | married | WA | maxBequest | max iterations | +962 (2056) | +962 (2056) | +984 (2056) | +984 (2056) | 0 | -66 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BR-7_r7 | married | WA | maxBequest | converged | +30 (2042) | +30 (2042) | +38 (2042) | +38 (2042) | 0 | -222 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r0 | widowed | WA | maxBequest | converged | -15 (2046) | -15 (2046) | -15 (2046) | -15 (2046) | 0 | +43 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r1 | widowed | TX | maxBequest | converged | -95 (2027) | -95 (2027) | -94 (2027) | -94 (2027) | 0 | +135 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r2 | widowed | FL | maxBequest | converged | -14 (2046) | -14 (2046) | -13 (2046) | -13 (2046) | 0 | +89 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r3 | widowed | TN | maxBequest | converged | +170 (2048) | +170 (2048) | +213 (2048) | +213 (2048) | 0 | -172 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r4 | widowed | TN | maxBequest | converged | -91 (2029) | -91 (2029) | -90 (2029) | -90 (2029) | 0 | +139 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r5 | widowed | WA | maxBequest | converged | -10 (2029) | -10 (2029) | -10 (2029) | -10 (2029) | 0 | +191 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r6 | widowed | TX | maxBequest | converged | -45 (2053) | -45 (2053) | -45 (2053) | -45 (2053) | 0 | +60 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-1_r7 | widowed | TX | maxBequest | converged | -69 (2029) | -69 (2029) | -68 (2029) | -68 (2029) | 0 | +167 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r0 | widowed | NV | maxBequest | cycle | +898 (2039) | +898 (2039) | +1,147 (2039) | +1,147 (2039) | 0 | -327 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r1 | widowed | FL | maxBequest | cycle | +966 (2045) | +966 (2045) | +1,053 (2045) | +1,053 (2045) | 0 | -710 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r2 | widowed | WA | maxBequest | cycle | +847 (2042) | +847 (2042) | +957 (2042) | +957 (2042) | 0 | -711 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r3 | widowed | TN | maxBequest | converged | -21 (2038) | -21 (2038) | -20 (2038) | -20 (2038) | 0 | +162 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r4 | widowed | FL | maxBequest | converged | -41 (2034) | -41 (2034) | -41 (2034) | -41 (2034) | 0 | +170 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r5 | widowed | FL | maxBequest | converged | -48 (2038) | -48 (2038) | -48 (2038) | -48 (2038) | 0 | +64 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r6 | widowed | WA | maxBequest | converged | -18 (2040) | -18 (2040) | -17 (2040) | -17 (2040) | 0 | +190 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-2_r7 | widowed | TX | maxBequest | converged | -50 (2040) | -50 (2040) | -50 (2040) | -50 (2040) | 0 | +91 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r0 | widowed | WA | maxBequest | converged | +42 (2044) | +42 (2044) | +41 (2044) | +41 (2044) | 0 | +61 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r1 | widowed | WA | maxBequest | cycle | +629 (2042) | +629 (2042) | +628 (2042) | +628 (2042) | 0 | +10 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r2 | widowed | TN | maxBequest | cycle | -121 (2041) | -121 (2041) | -120 (2041) | -120 (2041) | 0 | +22 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r3 | widowed | TX | maxBequest | max iterations | -756 (2048) | -756 (2048) | +805 (2045) | +805 (2045) | 0 | -658 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r4 | widowed | FL | maxBequest | cycle | +592 (2045) | +592 (2045) | +596 (2045) | +596 (2045) | 0 | -93 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r5 | widowed | TX | maxBequest | cycle | -309 (2042) | -309 (2042) | +328 (2039) | +328 (2039) | 0 | +14 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r6 | widowed | FL | maxBequest | converged | -30 (2040) | -30 (2040) | -30 (2040) | -30 (2040) | 0 | +119 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-3_r7 | widowed | TN | maxBequest | cycle | +703 (2042) | +703 (2042) | +797 (2042) | +797 (2042) | 0 | +28 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r0 | married | TN | maxBequest | converged | -23 (2029) | -23 (2029) | -23 (2029) | -23 (2029) | 0 | +26 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r1 | married | TX | maxBequest | converged | -127 (2031) | -127 (2031) | -126 (2031) | -126 (2031) | 0 | +181 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r2 | married | TN | maxBequest | converged | -86 (2028) | -86 (2028) | -86 (2028) | -86 (2028) | 0 | +146 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r3 | married | NV | maxBequest | converged | -30 (2036) | -30 (2036) | -29 (2036) | -29 (2036) | 0 | +156 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r4 | married | FL | maxBequest | converged | -92 (2028) | -92 (2028) | -92 (2028) | -92 (2028) | 0 | +162 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r5 | married | TN | maxBequest | converged | -53 (2028) | -53 (2028) | -53 (2028) | -53 (2028) | 0 | +96 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r6 | married | TN | maxBequest | converged | -19 (2029) | -19 (2029) | -19 (2029) | -19 (2029) | 0 | +23 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-4_r7 | married | WA | maxBequest | converged | -73 (2031) | -73 (2031) | -72 (2031) | -72 (2031) | 0 | +198 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r0 | widowed | CA | maxBequest | converged | -68 (2042) | -68 (2042) | -67 (2042) | -67 (2042) | 0 | +169 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r1 | widowed | NY | maxBequest | converged | -55 (2042) | -55 (2042) | +56 (2037) | +56 (2037) | 0 | +63 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r2 | widowed | CA | maxBequest | converged | -46 (2026) | -46 (2026) | -46 (2026) | -46 (2026) | 0 | +152 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r3 | widowed | OR | maxBequest | converged | -17 (2049) | -17 (2049) | -17 (2049) | -17 (2049) | 0 | +122 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r4 | widowed | MN | maxBequest | converged | -13 (2052) | -21 (2052) | -20 (2052) | -20 (2052) | 0 | +94 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r5 | widowed | NY | maxBequest | converged | -16 (2053) | -16 (2053) | -15 (2053) | -15 (2053) | 0 | +44 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r6 | widowed | NY | maxBequest | cycle | +1,181 (2043) | +1,181 (2043) | +1,701 (2043) | +1,701 (2043) | 0 | -1,084 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| BU-5_r7 | widowed | NJ | maxBequest | cycle | +1,155 (2041) | +1,155 (2041) | +2,147 (2041) | +2,147 (2041) | 0 | -1,174 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r0 | married | TX | maxBequest | converged | +24 (2044) | +24 (2044) | +28 (2044) | +28 (2044) | 0 | -186 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r1 | married | TN | maxBequest | converged | -133 (2038) | -133 (2038) | -132 (2038) | -132 (2038) | -6 (2059) | +179 | 40 / 79 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r2 | married | FL | maxBequest | cycle | -856 (2045) | -856 (2045) | -853 (2045) | -853 (2045) | 0 | -409 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r3 | married | TN | maxBequest | converged | +44 (2058) | +44 (2058) | +47 (2058) | +47 (2058) | -5 (2057) | +237 | 6 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r4 | married | NV | maxBequest | converged | +36 (2046) | +36 (2046) | +46 (2046) | +46 (2046) | 0 | +132 | 0 / 162 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r5 | married | WA | maxBequest | converged | +45 (2060) | +45 (2060) | +45 (2060) | +45 (2060) | 0 | +85 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r6 | married | FL | maxBequest | converged | -51 (2059) | -51 (2059) | -52 (2059) | -52 (2059) | -1 (2054) | +75 | 10 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-1_r7 | married | FL | maxBequest | converged | +50 (2040) | +50 (2040) | +64 (2040) | +64 (2040) | 0 | +64 | 0 / 226 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r0 | married | TX | maxBequest | max iterations | +2,374 (2033) | +2,734 (2033) | +2,734 (2033) | +2,734 (2033) | 0 | -2,763 | 0 / 10,937 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r1 | married | FL | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r2 | married | TX | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r3 | married | TN | maxBequest | cycle | +1,976 (2050) | +1,976 (2050) | +2,245 (2050) | +2,245 (2050) | 0 | -177 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r4 | married | FL | maxBequest | max iterations | +891 (2034) | +1,304 (2034) | +1,304 (2034) | +1,304 (2034) | 0 | -1,131 | 0 / 4,974 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r5 | married | FL | maxBequest | converged | +61 (2051) | +61 (2051) | +70 (2051) | +70 (2051) | 0 | -204 | 0 / 225 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r6 | married | NV | maxBequest | converged | -37 (2037) | -37 (2037) | -37 (2037) | -37 (2037) | -1 (2039) | +77 | 1 / 1 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-2_r7 | married | WA | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | +0 | 1 / 1 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r0 | married | FL | maxBequest | converged | -113 (2054) | -113 (2054) | -117 (2054) | -117 (2054) | 0 | +49 | 0 / 11 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r1 | married | WA | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r2 | married | FL | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r3 | married | TX | maxBequest | converged | -45 (2036) | -45 (2036) | -45 (2036) | -45 (2036) | 0 | +192 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r4 | married | NV | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r5 | married | TN | maxBequest | cycle | -469 (2039) | -511 (2039) | -509 (2039) | -509 (2039) | 0 | -612 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r6 | married | TX | maxBequest | converged | -72 (2055) | -72 (2055) | -72 (2055) | -72 (2055) | 0 | +94 | -0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-3_r7 | married | TN | maxBequest | converged | -36 (2036) | -36 (2036) | -35 (2036) | -35 (2036) | 0 | +141 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r0 | single | FL | maxBequest | converged | -20 (2043) | -20 (2043) | -19 (2043) | -19 (2043) | 0 | +115 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r1 | single | FL | maxBequest | converged | -30 (2044) | -30 (2044) | -30 (2044) | -30 (2044) | -1 (2059) | +44 | 3 / 3 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r2 | single | TN | maxBequest | converged | -11 (2043) | -11 (2043) | -10 (2043) | -10 (2043) | -2 (2058) | +74 | 10 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r3 | single | NV | maxBequest | converged | +19 (2059) | +19 (2059) | +19 (2059) | +19 (2059) | -15 (2057) | +167 | 75 / 8 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r4 | single | TN | maxBequest | converged | -162 (2059) | -162 (2059) | -162 (2059) | -162 (2059) | 0 | +172 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r5 | single | TX | maxBequest | converged | -113 (2046) | -113 (2046) | -112 (2046) | -112 (2046) | -4 (2058) | +134 | 28 / 23 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r6 | single | TX | maxBequest | converged | -112 (2060) | -112 (2060) | -111 (2060) | -111 (2060) | 0 | +210 | 1 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-4_r7 | single | FL | maxBequest | converged | -115 (2048) | -115 (2048) | -114 (2048) | -114 (2048) | -5 (2059) | +148 | 19 / 28 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r0 | married | NY | maxBequest | converged | +42 (2046) | +42 (2046) | +51 (2046) | +51 (2046) | 0 | -154 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r1 | married | CA | maxBequest | converged | +37 (2038) | +37 (2038) | +37 (2038) | +37 (2038) | -4 (2057) | +116 | 15 / 262 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r2 | married | MN | maxBequest | converged | -74 (2037) | -116 (2037) | -115 (2037) | -115 (2037) | -42 (2058) | +134 | 239 / 216 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r3 | married | MN | maxBequest | converged | -97 (2050) | -152 (2050) | -150 (2050) | -150 (2050) | -13 (2058) | +184 | 56 / 35 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r4 | married | NJ | maxBequest | converged | -54 (2056) | -54 (2056) | -54 (2056) | -54 (2056) | 0 | +80 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r5 | married | OR | maxBequest | cycle | -24 (2050) | -24 (2050) | -23 (2050) | -23 (2050) | 0 | +261 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r6 | married | MN | maxBequest | converged | -88 (2046) | -139 (2046) | -137 (2046) | -137 (2046) | -23 (2059) | +158 | 119 / 102 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-5_r7 | married | CA | maxBequest | converged | +39 (2055) | +39 (2055) | +39 (2055) | +39 (2055) | -3 (2055) | +94 | 13 / 178 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r0 | married | TX | maxBequest | converged | +39 (2047) | +39 (2047) | +46 (2047) | +46 (2047) | -4 (2050) | +86 | 1 / 254 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r1 | married | TX | maxBequest | converged | +55 (2054) | +55 (2054) | +70 (2054) | +70 (2054) | -14 (2056) | +3 | -0 / 438 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r2 | married | NV | maxBequest | cycle | -169 (2061) | -169 (2061) | -215 (2061) | -215 (2061) | 0 | +7 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r3 | married | WA | maxBequest | converged | -36 (2038) | -36 (2038) | -36 (2038) | -36 (2038) | 0 | +51 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r4 | married | NV | maxBequest | converged | -39 (2049) | -39 (2049) | -39 (2049) | -39 (2049) | -2 (2059) | +58 | 7 / 15 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r5 | married | TX | maxBequest | converged | 0 | 0 | 0 | 0 | 0 | -0 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r6 | married | TX | maxBequest | cycle | -24 (2041) | -24 (2041) | -24 (2041) | -24 (2041) | 0 | +287 | 0 / 33 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| IV-7_r7 | married | FL | maxBequest | converged | -44 (2061) | -44 (2061) | -44 (2061) | -44 (2061) | 0 | +127 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-1_r0 | married | WA | maxSpending | converged | -18 (2057) | -18 (2057) | -18 (2057) | -18 (2057) | 0 | +86 | 0 / 0 | yes / yes | 100.0% / 98.5% / 100.0% | no / no |
| SR-1_r1 | married | FL | maxSpending | cycle | +314 (2054) | +314 (2054) | +386 (2054) | +386 (2054) | 0 | +0 | 0 / 0 | no / no | 98.1% / 96.4% / 98.1% | no / no |
| SR-1_r2 | married | TX | maxSpending | cycle | +1,364 (2043) | +1,364 (2043) | +1,481 (2043) | +1,481 (2043) | 0 | +92 | 0 / 0 | yes / yes | 100.0% / 99.2% / 100.0% | no / no |
| SR-1_r3 | married | NV | maxSpending | converged | -29 (2056) | -29 (2056) | -29 (2056) | -29 (2056) | 0 | +98 | 0 / 0 | yes / yes | 100.0% / 98.8% / 100.0% | no / no |
| SR-1_r4 | married | NV | maxSpending | cycle | +389 (2053) | +389 (2053) | +478 (2053) | +478 (2053) | 0 | +0 | 0 / 0 | no / no | 98.5% / 98.3% / 98.5% | no / no |
| SR-1_r5 | married | NV | maxSpending | converged | -23 (2053) | -23 (2053) | -23 (2053) | -23 (2053) | 0 | +104 | 0 / 0 | yes / yes | 100.0% / 97.6% / 100.0% | no / no |
| SR-1_r6 | married | TN | maxSpending | converged | -115 (2036) | -115 (2036) | -114 (2036) | -114 (2036) | 0 | +150 | 0 / 0 | yes / yes | 100.0% / 98.9% / 100.0% | no / no |
| SR-1_r7 | married | WA | maxSpending | cycle | -1,043 (2046) | -1,043 (2046) | +1,270 (2042) | +1,270 (2042) | 0 | +0 | 0 / 0 | no / no | 99.2% / 97.5% / 99.2% | no / no |
| SR-2_r0 | married | TX | maxBequest | cycle | -1,368 (2053) | -1,368 (2053) | -1,433 (2053) | -1,433 (2053) | 0 | -389 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r1 | married | FL | maxBequest | cycle | -842 (2053) | -842 (2053) | -863 (2053) | -863 (2053) | 0 | -52 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r2 | married | FL | maxBequest | cycle | -584 (2049) | -584 (2049) | -582 (2049) | -582 (2049) | 0 | +212 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r3 | married | WA | maxBequest | cycle | -1,156 (2045) | -1,156 (2045) | -1,158 (2045) | -1,158 (2045) | 0 | -208 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r4 | married | WA | maxBequest | converged | +41 (2039) | +41 (2039) | +52 (2039) | +52 (2039) | 0 | +78 | 0 / 195 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r5 | married | FL | maxBequest | cycle | -1,162 (2049) | -1,162 (2049) | -1,204 (2049) | -1,204 (2049) | 0 | -13 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r6 | married | NV | maxBequest | converged | +39 (2031) | +39 (2031) | +45 (2031) | +45 (2031) | 0 | -186 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-2_r7 | married | WA | maxBequest | cycle | -108 (2044) | -108 (2044) | -107 (2044) | -107 (2044) | 0 | +35 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r0 | married | TN | maxBequest | cycle | -1,592 (2057) | -1,592 (2057) | -1,755 (2057) | -1,755 (2057) | 0 | +56 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r1 | married | NV | maxBequest | converged | -26 (2031) | -26 (2031) | -26 (2031) | -26 (2031) | 0 | +87 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r2 | married | TN | maxBequest | converged | -62 (2056) | -62 (2056) | -61 (2056) | -61 (2056) | 0 | +98 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r3 | married | TX | maxBequest | converged | +37 (2045) | +37 (2045) | +42 (2045) | +42 (2045) | 0 | -220 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r4 | married | TN | maxBequest | cycle | -380 (2055) | -380 (2055) | -495 (2055) | -495 (2055) | 0 | -27 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r5 | married | FL | maxBequest | cycle | -435 (2052) | -435 (2052) | -447 (2052) | -447 (2052) | 0 | -252 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r6 | married | WA | maxBequest | converged | -58 (2055) | -58 (2055) | -91 (2055) | -91 (2055) | 0 | -58 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-3_r7 | married | TN | maxBequest | cycle | -541 (2053) | -541 (2053) | +676 (2052) | +676 (2052) | 0 | +20 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | yes / yes |
| SR-4_r0 | single | WA | maxSpending | converged | -106 (2050) | -106 (2050) | -105 (2050) | -105 (2050) | 0 | +126 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | no / no |
| SR-4_r1 | single | TX | maxSpending | cycle | -1,089 (2053) | -1,089 (2053) | -1,114 (2053) | -1,114 (2053) | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 99.2% / 100.0% | no / no |
| SR-4_r2 | single | TX | maxSpending | converged | -121 (2040) | -121 (2040) | -121 (2040) | -121 (2040) | 0 | +186 | 0 / 0 | yes / yes | 100.0% / 99.9% / 100.0% | no / no |
| SR-4_r3 | single | NV | maxSpending | cycle | +141 (2057) | +255 (2026) | +256 (2026) | +256 (2026) | 0 | +0 | 0 / 0 | no / no | 99.0% / 98.2% / 99.0% | no / no |
| SR-4_r4 | single | TN | maxSpending | cycle | +500 (2059) | +500 (2059) | +614 (2053) | +614 (2053) | 0 | +0 | 0 / 0 | no / no | 94.8% / 92.9% / 94.8% | no / no |
| SR-4_r5 | single | NV | maxSpending | converged | -20 (2055) | -20 (2055) | -20 (2055) | -20 (2055) | 0 | +97 | 0 / 0 | yes / yes | 100.0% / 98.4% / 100.0% | no / no |
| SR-4_r6 | single | TN | maxSpending | cycle | +31 (2040) | +31 (2040) | +30 (2040) | +30 (2040) | 0 | +0 | 0 / 0 | no / no | 99.9% / 99.9% / 99.9% | no / no |
| SR-4_r7 | single | WA | maxSpending | converged | -90 (2035) | -90 (2035) | -90 (2035) | -90 (2035) | 0 | +129 | 0 / 0 | yes / yes | 100.0% / 99.7% / 100.0% | no / no |
| SR-5_r0 | married | MN | maxSpending | cycle | +384 (2029) | +590 (2029) | +696 (2029) | +696 (2029) | 0 | +0 | 0 / 0 | no / no | 98.9% / 95.2% / 98.9% | no / no |
| SR-5_r1 | married | OR | maxSpending | converged | -16 (2048) | -16 (2048) | -16 (2048) | -16 (2048) | 0 | +168 | 0 / 0 | yes / yes | 100.0% / 99.2% / 100.0% | no / no |
| SR-5_r2 | married | NY | maxSpending | converged | +67 (2038) | +67 (2038) | +67 (2038) | +67 (2038) | 0 | +22 | 0 / 0 | yes / yes | 100.0% / 98.7% / 100.0% | no / no |
| SR-5_r3 | married | MN | maxSpending | converged | -21 (2035) | -32 (2035) | -32 (2035) | -32 (2035) | 0 | +302 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | no / no |
| SR-5_r4 | married | MN | maxSpending | max iterations | +746 (2030) | +1,145 (2030) | +1,599 (2030) | +1,599 (2030) | 0 | +0 | 0 / 0 | no / no | 97.5% / 94.9% / 97.5% | no / no |
| SR-5_r5 | married | OR | maxSpending | converged | -17 (2059) | -17 (2059) | -16 (2059) | -16 (2059) | 0 | +185 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | no / no |
| SR-5_r6 | married | CA | maxSpending | converged | -26 (2053) | -26 (2053) | -25 (2053) | -25 (2053) | -1 (2042) | +164 | 3 / 6 | yes / yes | 100.0% / 100.0% / 100.0% | no / no |
| SR-5_r7 | married | MN | maxSpending | converged | -15 (2031) | -24 (2031) | -24 (2031) | -24 (2031) | 0 | +350 | 0 / 0 | yes / yes | 100.0% / 100.0% / 100.0% | no / no |
| SR-7_r0 | married | WA | maxSpending | converged | -111 (2059) | -111 (2059) | -110 (2059) | -110 (2059) | 0 | +143 | 0 / 0 | yes / yes | 100.0% / 97.8% / 100.0% | no / no |
| SR-7_r1 | married | TN | maxSpending | converged | +69 (2047) | +69 (2047) | +75 (2047) | +75 (2047) | 0 | +47 | 0 / 0 | yes / yes | 100.0% / 99.1% / 100.0% | no / no |
| SR-7_r2 | married | WA | maxSpending | cycle | -926 (2051) | -926 (2051) | -941 (2051) | -941 (2051) | 0 | +0 | 0 / 0 | no / no | 99.9% / 99.3% / 99.9% | no / no |
| SR-7_r3 | married | TN | maxSpending | converged | -119 (2030) | -119 (2030) | -118 (2030) | -118 (2030) | 0 | +180 | 0 / 0 | yes / yes | 100.0% / 99.6% / 100.0% | no / no |
| SR-7_r4 | married | FL | maxSpending | cycle | -399 (2053) | -399 (2053) | -411 (2053) | -411 (2053) | 0 | +0 | 0 / 0 | yes / yes | 100.0% / 99.9% / 100.0% | no / no |
| SR-7_r5 | married | WA | maxSpending | converged | +74 (2027) | +74 (2027) | +74 (2027) | +74 (2027) | 0 | +0 | 0 / 591 | no / no | 99.9% / 97.7% / 99.9% | no / no |
| SR-7_r6 | married | TX | maxSpending | max iterations | -2,480 (2027) | -2,480 (2027) | -2,480 (2027) | -2,480 (2027) | -29 (2028) | +0 | 29 / 192 | no / no | 91.6% / 91.2% / 91.6% | no / no |
| SR-7_r7 | married | FL | maxSpending | cycle | +836 (2049) | +836 (2049) | +834 (2049) | +834 (2049) | 0 | +127 | 0 / 0 | yes / yes | 100.0% / 99.8% / 100.0% | no / no |
