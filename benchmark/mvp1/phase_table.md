# The cashflow phases of each MVP1 record

Owl plans pinned to 2026-12-06; market set `loop-v0`; comparison rules `phases-0.3`; written by `benchmark/mvp1/phase_table.py`. Engine `owl-2026.11.19+adapter8+replay5-v0hb0hr20261210`, scenario library `owl-placeholder-1`.

A phase is a run of consecutive plan years cut at events no strategy moves: pre-Social Security (pre-SS), partial-benefit (partial), full-benefit (full), early RMD and last ten years. A line has moved when the plans differ by more than its floor: $500 a year for a yearly dollar line (compared as its yearly average), the same amount for a total, half a point for the effective rate, a share of the paths for paths funded, any difference for a count of years. A phase has changed when a decision line moved (conversions, pre-tax, taxable-account or Roth withdrawals); its lead is the decision line with the largest change. Figures are on the average-return path, in today's dollars, optimized plan first.

The design-time counts were measured on the same 252 records with the outline's floors, shares of the need; a count marked * is one a floor decides, so it may differ here. Every other count must match.

## Totals

| What | This run | At design time |
|---|---|---|
| Records | 252: 252 answered | |
| Plans judged below / at the stated need | 57 / 195 | 57 / 195 |
| Phases | 1,055: pre-SS 178, partial 124, full 249, early RMD 252, last ten 252 | pre-SS 178, partial 124, full 249, early RMD 252, last ten 252 |
| Plans with three / four / five phases | 63 / 79 / 110 | 63 / 79 / 110 |
| One-year partial-benefit phases told with the next | 64 | 64 |
| Plans whose two plans differ on a marker | 0 | 0 |
| Plans with no full-benefit phase | IV-1_r12, IV-1_r4, IV-5_r6 | IV-1_r12, IV-1_r4, IV-5_r6 |
| One-year phases after the merge | pre-SS 22, full 12 | pre-SS 22, full 12 |
| Changed phases | 965: pre-SS 178, partial 104, full 213, early RMD 224, last ten 246; at least one on 252 plans | 936: pre-SS 178, partial 103, full 204, early RMD 213, last ten 238 * |
| Phases where only the RMD line moved | 33: early RMD 27, last ten 6 | 44: early RMD 32, last ten 12 * |
| Phases where only an HSA or surplus line moved | 0 | 0 * |
| Phases where an impact moved and no decision line did | 3, 3 of them with the RMD line moved | 14 * |
| Phases told in the prose (changed, impact or RMD moved) | 998 of 1,055 | 986 * |
| Bracket in most years lower / higher / only a tie differs | 423 / 303 / 20 | 423 / 303 / 20 |
| Phase sides with no strict majority | 82 of 2,110 | 82 |
| Swaps | 69: pre-SS 3, partial 0, full 0, early RMD 44, last ten 22; 66 with a pre-tax account running out inside the phase | 69: pre-SS 3, partial 0, full 0, early RMD 44, last ten 22; 66 |
| Share of converted dollars, by phase (%) | pre-SS 48.4, partial 11.2, full 19.7, early RMD 14.6, last ten 6.1 | pre-SS 48.4, partial 11.2, full 19.7, early RMD 14.6, last ten 6.1 |
| Lifetime tax lower / higher / about the same | 216 / 35 / 1 | 211 / 24 / 17 * |
| Where lifetime tax is higher, the lifetime rate lower / about the same / higher | 0 / 35 / 0 | |
| Estate after heirs' tax higher / about the same / lower | 195 / 57 / 0 | 195 / 57 / 0 * |
| A year after which the running tax stays below the base plan's | 188 plans | 167 * |
| Plans with a year short of the need, base / optimized (within the path tolerance) | 57 / 19 | 57 / 19 |
| Phase lines where paths funded moved / differ at all | 258 / 467 | |
| Identities: largest error of taxable income, total tax against its parts, the phases' tax against lifetime tax | 0.01, 0.02, 0.0; the phases partition the years on 252 of 252 | |

## Phases

| Phase | Plans | Years (shortest / median / longest) | Plan-years |
|---|---:|---|---:|
| pre-SS | 178 | 1 / 4.5 / 10 | 895 |
| partial | 124 | 2 / 3 / 5 | 410 |
| full | 249 | 1 / 5 / 13 | 1,254 |
| early RMD | 252 | 11 / 11 / 13 | 2,912 |
| last ten | 252 | 10 / 10 / 10 | 2,520 |

## The lead decision of a changed phase

Conversions, pre-tax, taxable-account and Roth withdrawals; at design time in the last column, in the same order.

| Phase | Conversions | Pre-tax | Taxable | Roth | At design time * |
|---|---:|---:|---:|---:|---|
| pre-SS | 164 | 14 | 0 | 0 | 164 / 14 / 0 / 0 |
| partial | 55 | 48 | 1 | 0 | 55 / 47 / 1 / 0 |
| full | 96 | 115 | 0 | 2 | 88 / 114 / 0 / 2 |
| early RMD | 3 | 221 | 0 | 0 | 1 / 212 / 0 / 0 |
| last ten | 0 | 236 | 0 | 10 | 0 / 229 / 0 / 9 |

## What the optimized plan does, by phase

Phases converting more than the floor a year (median a year), then higher / lower against the base plan; the bracket in most years lower / same / higher.

| Phase | Converts | Pre-tax withdrawals | Taxable income | Tax | Effective rate | Bracket |
|---|---|---|---|---|---|---|
| pre-SS | 178 of 178 ($57,726) | 71 / 55 | 150 / 28 | 141 / 22 | 124 / 37 | 19 / 36 / 123 |
| partial | 63 of 124 ($59,864) | 24 / 55 | 55 / 49 | 54 / 47 | 54 / 44 | 37 / 53 / 34 |
| full | 130 of 249 ($18,590) | 65 / 124 | 87 / 121 | 80 / 117 | 78 / 120 | 110 / 81 / 58 |
| early RMD | 69 of 252 ($19,426) | 2 / 220 | 8 / 216 | 2 / 204 | 1 / 204 | 161 / 91 / 0 |
| last ten | 45 of 252 ($12,413) | 128 / 118 | 115 / 131 | 102 / 110 | 101 / 111 | 96 / 68 / 88 |

## The worked examples

The spec's three worked examples, each printed line as the phase table shows it.

### BR-7_r3

**Pre-Social Security years, 2026–2028**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $97,300 | $0 | higher |
| Taxable-account withdrawals | $83,900 | $76,200 | higher |
| Taxable income | $67,900 | $0 | higher |
| Bracket in most years | 12% (3 of 3) | No taxable income (3 of 3) | higher |
| Tax | $7,700 | $0 | higher |
| Effective tax rate | 7.4% | 0.0% | higher |
| Paths funded through the phase | 1,000 | 1,000 | same |
| Tax paid to date | $22,956 | $0 | higher |
| Savings held | $1,431,820 | $1,455,888 | lower |
| Of which pre-tax | $1,004,013 | $1,309,889 | lower |
| Of which taxable (market value) | $98,384 | $122,452 | lower |
| Of which Roth | $319,251 | $13,375 | higher |
| Of which HSA | $10,172 | $10,172 | same |

**Partial-benefit years, 2029–2032**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $72,200 | $0 | higher |
| Pre-tax withdrawals | $22,300 | $7,900 | higher |
| Taxable-account withdrawals | $24,800 | $31,200 | lower |
| HSA withdrawals | $2,600 | $0 | higher |
| Taxable income | $94,500 | $3,200 | higher |
| Bracket in most years | 12% (4 of 4) | No taxable income (3 of 4) | higher |
| Tax | $10,900 | $300 | higher |
| Effective tax rate | 8.1% | 0.7% | higher |
| Paths funded through the phase | 1,000 | 1,000 | same |
| Pre-tax balance entering | $1,004,013 | $1,309,889 | lower |
| Tax paid to date | $66,466 | $1,285 | higher |
| Savings held | $1,358,681 | $1,429,760 | lower |
| Of which pre-tax | $700,548 | $1,403,935 | lower |
| Of which Roth | $658,133 | $14,668 | higher |
| Of which HSA | $0 | $11,156 | lower |

**Full-benefit years, 2033–2039**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $25,800 | $0 | higher |
| Pre-tax withdrawals | $21,900 | $16,100 | higher |
| Taxable income | $51,900 | $0 | higher |
| Bracket in most years | 10% (4 of 7) | No taxable income (7 of 7) | higher |
| Tax | $5,700 | $0 | higher |
| Effective tax rate | 5.1% | 0.0% | higher |
| Paths funded through the phase | 1,000 | 1,000 | same |
| Pre-tax balance entering | $700,548 | $1,403,935 | lower |
| Tax paid to date | $106,565 | $1,286 | higher |
| Savings held | $1,427,665 | $1,556,507 | lower |
| Of which pre-tax | $450,146 | $1,526,155 | lower |
| Of which taxable (market value) | $130 | $0 | same |
| Of which Roth | $977,389 | $17,240 | higher |
| Of which HSA | $0 | $13,112 | lower |

**Early RMD years, 2040–2050**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $9,100 | $0 | higher |
| Pre-tax withdrawals | $18,600 | $67,500 | lower |
| Of which RMD | $17,200 | $67,500 | lower |
| Surplus reinvested | $0 | $40,700 | lower |
| Taxable income | $24,800 | $91,300 | lower |
| Bracket in most years | 10% (11 of 11) | 12% (11 of 11) | lower |
| Tax | $2,500 | $10,700 | lower |
| Effective tax rate | 2.7% | 7.7% | lower |
| Paths funded through the phase | 997 | 998 | same |
| Pre-tax balance entering | $450,146 | $1,526,155 | lower |
| Tax paid to date | $133,844 | $118,920 | higher |
| Savings held | $1,604,563 | $1,667,517 | lower |
| Of which pre-tax | $227,874 | $1,115,104 | lower |
| Of which taxable (market value) | $189 | $513,290 | lower |
| Of which Roth | $1,376,500 | $22,222 | higher |
| Of which HSA | $0 | $16,901 | lower |

**Last ten years, 2051–2060**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $5,400 | $0 | higher |
| Pre-tax withdrawals | $19,700 | $73,400 | lower |
| Of which RMD | $10,100 | $73,400 | lower |
| Surplus reinvested | $1,100 | $42,300 | lower |
| Taxable income | $24,800 | $106,400 | lower |
| Bracket in most years | 10% (10 of 10) | 22% (10 of 10) | lower |
| Tax | $2,500 | $15,000 | lower |
| Effective tax rate | 2.8% | 9.3% | lower |
| Paths funded through the phase | 969 | 973 | same |
| Pre-tax balance entering | $227,874 | $1,115,104 | lower |
| Tax paid to date | $158,672 | $268,962 | lower |
| Savings held | $1,809,350 | $1,746,847 | higher |
| Of which pre-tax | $0 | $568,295 | lower |
| Of which taxable (market value) | $12,063 | $1,129,273 | lower |
| Of which Roth | $1,797,287 | $27,991 | higher |
| Of which HSA | $0 | $21,289 | lower |

Lifetime tax $158,672 against $268,962 (lower); the running tax is below the base plan's for good after 2051.
Estate after heirs' tax $1,809,350 against $1,569,972 (higher).

### BU-1_r0

**Full-benefit years, 2026–2030**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $1,800 | $0 | higher |
| Pre-tax withdrawals | $38,700 | $52,200 | lower |
| Taxable-account withdrawals | $3,700 | $3,700 | same |
| Roth withdrawals | $9,300 | $0 | higher |
| Taxable income | $50,400 | $67,600 | lower |
| Bracket in most years | 12% (5 of 5) | 22% (4 of 5) | lower |
| Tax | $5,800 | $10,000 | lower |
| Effective tax rate | 6.6% | 10.1% | lower |
| Paths funded through the phase | 1,000 | 1,000 | same |
| Tax paid to date | $29,079 | $50,140 | lower |
| Savings held | $1,321,224 | $1,299,047 | higher |
| Of which pre-tax | $704,990 | $644,043 | higher |
| Of which taxable (market value) | $3 | $0 | same |
| Of which Roth | $602,713 | $641,487 | lower |
| Of which HSA | $13,518 | $13,518 | same |

**Early RMD years, 2031–2043**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Pre-tax withdrawals | $36,000 | $57,200 | lower |
| Of which RMD | $27,200 | $15,900 | higher |
| Roth withdrawals | $15,600 | $800 | higher |
| Taxable income | $50,400 | $79,100 | lower |
| Bracket in most years | 12% (13 of 13) | 22% (13 of 13) | lower |
| Tax | $5,800 | $12,100 | lower |
| Effective tax rate | 7.0% | 11.6% | lower |
| Paths funded through the phase | 932 | 927 | same |
| Pre-tax balance entering | $704,990 | $644,043 | higher |
| Tax paid to date | $104,467 | $207,684 | lower |
| Savings held | $1,025,062 | $895,595 | higher |
| Of which pre-tax | $414,223 | $0 | higher |
| Of which taxable (market value) | $16 | $0 | same |
| Of which Roth | $592,119 | $876,892 | lower |
| Of which HSA | $18,704 | $18,704 | same |

**Last ten years, 2044–2053**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Pre-tax withdrawals | $46,900 | $0 | higher |
| Of which RMD | $21,100 | $0 | higher |
| Roth withdrawals | $6,300 | $45,800 | lower |
| HSA withdrawals | $2,100 | $0 | higher |
| Taxable income | $67,200 | $0 | higher |
| Bracket in most years | 22% (7 of 10) | No taxable income (10 of 10) | higher |
| Tax | $9,500 | $0 | higher |
| Effective tax rate | 10.1% | 0.0% | higher |
| Paths funded through the phase | 638 | 631 | higher |
| Pre-tax balance entering | $414,223 | $0 | higher |
| Tax paid to date | $199,423 | $207,684 | lower |
| Savings held | $681,555 | $622,486 | higher |
| Of which pre-tax | $7 | $0 | same |
| Of which taxable (market value) | $38 | $0 | same |
| Of which Roth | $681,509 | $598,475 | higher |
| Of which HSA | $0 | $24,010 | lower |

Lifetime tax $199,423 against $207,684 (lower); the running tax is below the base plan's for good after 2026.
Estate after heirs' tax $681,552 against $615,282 (higher).

### IV-1_r0

**Pre-Social Security years, 2026–2032**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $84,100 | $0 | higher |
| Pre-tax withdrawals | $16,100 | $9,000 | higher |
| Taxable-account withdrawals | $90,800 | $91,400 | lower |
| HSA withdrawals | $800 | $0 | higher |
| Taxable income | $68,700 | $3,900 | higher |
| Bracket in most years | 12% (7 of 7) | No taxable income (6 of 7) | higher |
| Tax | $7,700 | $400 | higher |
| Effective tax rate | 7.2% | 2.3% | higher |
| Paths funded through the phase | 1,000 | 1,000 | same |
| Tax paid to date | $54,234 | $2,768 | higher |
| Savings held | $1,935,011 | $1,992,048 | lower |
| Of which pre-tax | $1,256,861 | $1,966,225 | lower |
| Of which Roth | $678,149 | $19,860 | higher |
| Of which HSA | $0 | $5,963 | lower |

**Full-benefit years, 2033–2038; 2033 is a part year of benefits**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $31,200 | $0 | higher |
| Pre-tax withdrawals | $56,500 | $51,700 | higher |
| Taxable income | $100,800 | $60,200 | higher |
| Bracket in most years | 12% (6 of 6) | 12% (6 of 6) | same |
| Tax | $11,600 | $6,700 | higher |
| Effective tax rate | 8.0% | 6.2% | higher |
| Paths funded through the phase | 997 | 997 | same |
| Pre-tax balance entering | $1,256,861 | $1,966,225 | lower |
| Tax paid to date | $123,834 | $43,113 | higher |
| Savings held | $1,876,988 | $1,975,180 | lower |
| Of which pre-tax | $884,730 | $1,945,182 | lower |
| Of which Roth | $992,258 | $23,071 | higher |
| Of which HSA | $0 | $6,927 | lower |

**Early RMD years, 2039–2049**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Roth conversions | $2,700 | $0 | higher |
| Pre-tax withdrawals | $51,800 | $86,900 | lower |
| Of which RMD | $33,700 | $86,900 | lower |
| Surplus reinvested | $0 | $30,100 | lower |
| Taxable income | $67,700 | $102,900 | lower |
| Bracket in most years | 12% (11 of 11) | 22% (6 of 11) | lower |
| Tax | $7,600 | $12,600 | lower |
| Effective tax rate | 6.8% | 8.5% | lower |
| Paths funded through the phase | 924 | 918 | higher |
| Pre-tax balance entering | $884,730 | $1,945,182 | lower |
| Tax paid to date | $207,698 | $182,168 | higher |
| Savings held | $1,806,553 | $1,873,532 | lower |
| Of which pre-tax | $461,056 | $1,451,277 | lower |
| Of which taxable (market value) | $0 | $382,771 | lower |
| Of which Roth | $1,345,498 | $30,367 | higher |
| Of which HSA | $0 | $9,117 | lower |

**Last ten years, 2050–2059**

| Line | Optimized | Base | Moved |
|---|---:|---:|---|
| Pre-tax withdrawals | $51,500 | $96,400 | lower |
| Of which RMD | $20,800 | $96,400 | lower |
| Surplus reinvested | $0 | $35,100 | lower |
| Taxable income | $65,200 | $117,800 | lower |
| Bracket in most years | 12% (10 of 10) | 22% (10 of 10) | lower |
| Tax | $7,300 | $17,200 | lower |
| Effective tax rate | 6.7% | 10.1% | lower |
| Paths funded through the phase | 790 | 777 | higher |
| Pre-tax balance entering | $461,056 | $1,451,277 | lower |
| Tax paid to date | $280,981 | $353,805 | lower |
| Savings held | $1,727,256 | $1,700,669 | higher |
| Of which pre-tax | $0 | $753,802 | lower |
| Of which taxable (market value) | $0 | $896,181 | lower |
| Of which Roth | $1,727,256 | $38,983 | higher |
| Of which HSA | $0 | $11,703 | lower |

Lifetime tax $280,981 against $353,805 (lower); the running tax is below the base plan's for good after 2051.
Estate after heirs' tax $1,727,256 against $1,471,017 (higher).

## Records

| Record | Phases | Changed | Lead, by phase | Lifetime tax | Estate after heirs' tax | Running tax below after | Swaps |
|---|---|---:|---|---|---|---|---:|
| BR-7_r0 | pre-SS 2026–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2055 | 0 |
| BR-7_r1 | pre-SS 2026–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2057 | 0 |
| BR-7_r2 | pre-SS 2026–2029, partial 2030–2033, full 2034–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2050 | 0 |
| BR-7_r3 | pre-SS 2026–2028, partial 2029–2032, full 2033–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| BR-7_r4 | pre-SS 2026–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| BR-7_r5 | pre-SS 2026–2028, partial 2029–2033, full 2034–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| BR-7_r6 | pre-SS 2026–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2041 | 0 |
| BR-7_r7 | pre-SS 2026–2028, partial 2029–2032, full 2033–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2054 | 0 |
| BR-7_r8 | pre-SS 2026–2028, partial 2029–2032, full 2033–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| BR-7_r9 | pre-SS 2026–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| BR-7_r10 | pre-SS 2026–2029, full 2030–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| BR-7_r11 | pre-SS 2026–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| BR-7_r12 | pre-SS 2026–2028, partial 2029–2031, full 2032–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| BR-7_r13 | pre-SS 2026–2029, partial 2030–2033, full 2034–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| BU-1_r0 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-1_r1 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-1_r2 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-1_r3 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-1_r4 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-1_r5 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-1_r6 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-1_r7 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-1_r8 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-1_r9 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-1_r10 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-1_r11 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2027 | 0 |
| BU-1_r12 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-1_r13 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r0 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-2_r1 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r2 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-2_r3 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r4 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-2_r5 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-2_r6 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r7 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r8 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r9 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-2_r10 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-2_r11 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-2_r12 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-2_r13 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-3_r0 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-3_r1 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-3_r2 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-3_r3 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-3_r4 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-3_r5 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-3_r6 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 0 |
| BU-3_r7 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-3_r8 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | same | higher |  | 0 |
| BU-3_r9 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-3_r10 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 0 |
| BU-3_r11 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-3_r12 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 0 |
| BU-3_r13 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-4_r0 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-4_r1 | partial 2026–2029, full 2030–2031, early RMD 2032–2044, last ten 2045–2054 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r2 | partial 2026–2029, full 2030–2031, early RMD 2032–2044, last ten 2045–2054 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r3 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r4 | partial 2026–2028, full 2029–2030, early RMD 2031–2043, last ten 2044–2053 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r5 | partial 2026–2027, full 2028–2030, early RMD 2031–2043, last ten 2044–2053 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r6 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2027 | 0 |
| BU-4_r7 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r8 | partial 2026–2027, full 2028–2031, early RMD 2032–2044, last ten 2045–2054 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r9 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 0 |
| BU-4_r10 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 0 |
| BU-4_r11 | partial 2026–2028, full 2029–2031, early RMD 2032–2044, last ten 2045–2054 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r12 | partial 2026–2028, full 2029–2031, early RMD 2032–2044, last ten 2045–2054 | 4 of 4 | pretax, pretax, pretax, pretax | higher | higher |  | 2 |
| BU-4_r13 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 0 |
| BU-5_r0 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 0 |
| BU-5_r1 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-5_r2 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-5_r3 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-5_r4 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 2 |
| BU-5_r5 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-5_r6 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 1 |
| BU-5_r7 | full 2026–2029, early RMD 2030–2042, last ten 2043–2052 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-5_r8 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-5_r9 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 2 |
| BU-5_r10 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-5_r11 | full 2026–2031, early RMD 2032–2044, last ten 2045–2054 | 3 of 3 | pretax, pretax, pretax | lower | higher |  | 2 |
| BU-5_r12 | full 2026–2028, early RMD 2029–2041, last ten 2042–2051 | 3 of 3 | pretax, pretax, pretax | lower | higher | 2026 | 0 |
| BU-5_r13 | full 2026–2030, early RMD 2031–2043, last ten 2044–2053 | 3 of 3 | pretax, pretax, pretax | higher | higher |  | 2 |
| IV-1_r0 | pre-SS 2026–2032, full 2033–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-1_r1 | pre-SS 2026–2035, partial 2036–2039, full 2040–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, pretax, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-1_r2 | pre-SS 2026–2034, partial 2035–2036, full 2037–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2046 | 0 |
| IV-1_r3 | pre-SS 2026–2033, partial 2034–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-1_r4 | pre-SS 2026–2033, partial 2034–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, taxable, pretax, pretax | lower | higher | 2048 | 0 |
| IV-1_r5 | pre-SS 2026–2034, partial 2035–2038, full 2039–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2046 | 0 |
| IV-1_r6 | pre-SS 2026–2035, partial 2036–2038, full 2039–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, pretax, roth, pretax, pretax | lower | higher | 2047 | 0 |
| IV-1_r7 | pre-SS 2026–2033, full 2034–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2047 | 0 |
| IV-1_r8 | pre-SS 2026–2033, full 2034–2038, early RMD 2039–2049, last ten 2050–2059 | 3 of 4 | roth, –, pretax, pretax | lower | higher | 2046 | 0 |
| IV-1_r9 | pre-SS 2026–2034, partial 2035–2038, full 2039–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-1_r10 | pre-SS 2026–2035, partial 2036–2038, full 2039–2040, early RMD 2041–2051, last ten 2052–2061 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2050 | 0 |
| IV-1_r11 | pre-SS 2026–2034, partial 2035–2036, full 2037–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2052 | 0 |
| IV-1_r12 | pre-SS 2026–2034, partial 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 4 | roth, –, pretax, pretax | lower | higher | 2047 | 0 |
| IV-1_r13 | pre-SS 2026–2033, partial 2034–2035, full 2036–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 1 |
| IV-2_r0 | pre-SS 2026–2027, partial 2028–2031, full 2032–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-2_r1 | pre-SS 2026–2027, partial 2028–2029, full 2030–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-2_r2 | pre-SS 2026–2027, partial 2028–2032, full 2033–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-2_r3 | pre-SS 2026–2028, full 2029–2036, early RMD 2037–2047, last ten 2048–2057 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-2_r4 | pre-SS 2026–2027, partial 2028–2030, full 2031–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-2_r5 | pre-SS 2026–2027, partial 2028–2029, full 2030–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-2_r6 | pre-SS 2026–2027, partial 2028–2032, full 2033–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-2_r7 | pre-SS 2026–2028, full 2029–2036, early RMD 2037–2047, last ten 2048–2057 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-2_r8 | pre-SS 2026–2027, partial 2028–2029, full 2030–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-2_r9 | pre-SS 2026–2028, partial 2029–2031, full 2032–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-2_r10 | pre-SS 2026–2029, partial 2030–2033, full 2034–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| IV-2_r11 | pre-SS 2026–2027, partial 2028–2030, full 2031–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2053 | 0 |
| IV-2_r12 | pre-SS 2026–2027, partial 2028–2029, full 2030–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2052 | 0 |
| IV-2_r13 | pre-SS 2026–2027, partial 2028–2031, full 2032–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-3_r0 | pre-SS 2026–2026, partial 2027–2028, full 2029–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-3_r1 | pre-SS 2026–2026, partial 2027–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-3_r2 | pre-SS 2026–2026, full 2027–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-3_r3 | pre-SS 2026–2026, partial 2027–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | higher | higher |  | 0 |
| IV-3_r4 | pre-SS 2026–2026, partial 2027–2029, full 2030–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-3_r5 | pre-SS 2026–2026, full 2027–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-3_r6 | pre-SS 2026–2026, partial 2027–2028, full 2029–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-3_r7 | pre-SS 2026–2026, partial 2027–2028, full 2029–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | higher | higher |  | 0 |
| IV-3_r8 | pre-SS 2026–2027, partial 2028–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-3_r9 | pre-SS 2026–2026, full 2027–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2052 | 0 |
| IV-3_r10 | pre-SS 2026–2026, partial 2027–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-3_r11 | pre-SS 2026–2026, partial 2027–2029, full 2030–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-3_r12 | pre-SS 2026–2026, partial 2027–2028, full 2029–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | higher | higher |  | 0 |
| IV-3_r13 | pre-SS 2026–2027, partial 2028–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-4_r0 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-4_r1 | pre-SS 2026–2035, full 2036–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-4_r2 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-4_r3 | pre-SS 2026–2033, full 2034–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-4_r4 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-4_r5 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-4_r6 | pre-SS 2026–2035, full 2036–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-4_r7 | pre-SS 2026–2035, full 2036–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-4_r8 | pre-SS 2026–2034, full 2035–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-4_r9 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-4_r10 | pre-SS 2026–2035, full 2036–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-4_r11 | pre-SS 2026–2033, full 2034–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-4_r12 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-4_r13 | pre-SS 2026–2034, full 2035–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2047 | 0 |
| IV-5_r0 | pre-SS 2026–2033, full 2034–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2052 | 0 |
| IV-5_r1 | pre-SS 2026–2032, partial 2033–2034, full 2035–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-5_r2 | pre-SS 2026–2034, partial 2035–2037, full 2038–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-5_r3 | pre-SS 2026–2033, partial 2034–2038, full 2039–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2052 | 0 |
| IV-5_r4 | pre-SS 2026–2034, partial 2035–2037, full 2038–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, pretax, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-5_r5 | pre-SS 2026–2034, partial 2035–2039, full 2040–2040, early RMD 2041–2051, last ten 2052–2061 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2055 | 0 |
| IV-5_r6 | pre-SS 2026–2035, partial 2036–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-5_r7 | pre-SS 2026–2035, partial 2036–2039, full 2040–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, roth, roth, roth, pretax | lower | higher | 2056 | 0 |
| IV-5_r8 | pre-SS 2026–2035, partial 2036–2037, full 2038–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2052 | 0 |
| IV-5_r9 | pre-SS 2026–2033, partial 2034–2036, full 2037–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 5 | roth, –, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-5_r10 | pre-SS 2026–2034, full 2035–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-5_r11 | pre-SS 2026–2034, partial 2035–2036, full 2037–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2049 | 0 |
| IV-5_r12 | pre-SS 2026–2033, full 2034–2039, early RMD 2040–2050, last ten 2051–2060 | 3 of 4 | roth, –, pretax, pretax | lower | higher | 2047 | 0 |
| IV-5_r13 | pre-SS 2026–2033, partial 2034–2037, full 2038–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-7_r0 | pre-SS 2026–2034, partial 2035–2038, full 2039–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-7_r1 | pre-SS 2026–2035, partial 2036–2038, full 2039–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 1 |
| IV-7_r2 | pre-SS 2026–2035, partial 2036–2037, full 2038–2040, early RMD 2041–2051, last ten 2052–2061 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2051 | 0 |
| IV-7_r3 | pre-SS 2026–2035, partial 2036–2039, full 2040–2040, early RMD 2041–2051, last ten 2052–2061 | 4 of 5 | roth, pretax, –, pretax, pretax | lower | higher | 2056 | 0 |
| IV-7_r4 | pre-SS 2026–2034, partial 2035–2039, full 2040–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-7_r5 | pre-SS 2026–2033, partial 2034–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2048 | 0 |
| IV-7_r6 | pre-SS 2026–2034, full 2035–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-7_r7 | pre-SS 2026–2034, partial 2035–2037, full 2038–2040, early RMD 2041–2051, last ten 2052–2061 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2053 | 0 |
| IV-7_r8 | pre-SS 2026–2035, partial 2036–2038, full 2039–2040, early RMD 2041–2051, last ten 2052–2061 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-7_r9 | pre-SS 2026–2033, partial 2034–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 0 |
| IV-7_r10 | pre-SS 2026–2032, partial 2033–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2050 | 0 |
| IV-7_r11 | pre-SS 2026–2033, partial 2034–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-7_r12 | pre-SS 2026–2033, full 2034–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, pretax | lower | higher | 2051 | 0 |
| IV-7_r13 | pre-SS 2026–2033, partial 2034–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, roth, pretax, pretax | lower | higher | 2049 | 1 |
| SR-1_r0 | pre-SS 2026–2029, partial 2030–2034, full 2035–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2032 | 2 |
| SR-1_r1 | pre-SS 2026–2031, partial 2032–2034, full 2035–2037, early RMD 2038–2048, last ten 2049–2058 | 4 of 5 | pretax, pretax, roth, –, pretax | lower | same | 2027 | 0 |
| SR-1_r2 | pre-SS 2026–2026, partial 2027–2031, full 2032–2034, early RMD 2035–2045, last ten 2046–2055 | 5 of 5 | roth, roth, pretax, pretax, pretax | lower | same | 2031 | 1 |
| SR-1_r3 | pre-SS 2026–2027, partial 2028–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2028 | 0 |
| SR-1_r4 | pre-SS 2026–2030, partial 2031–2035, full 2036–2036, early RMD 2037–2047, last ten 2048–2057 | 3 of 5 | pretax, pretax, –, –, pretax | lower | same | 2027 | 0 |
| SR-1_r5 | pre-SS 2026–2028, partial 2029–2030, full 2031–2034, early RMD 2035–2045, last ten 2046–2055 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2028 | 2 |
| SR-1_r6 | pre-SS 2026–2028, full 2029–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2028 | 1 |
| SR-1_r7 | pre-SS 2026–2030, partial 2031–2033, full 2034–2037, early RMD 2038–2048, last ten 2049–2058 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2030 | 0 |
| SR-1_r8 | pre-SS 2026–2030, partial 2031–2033, full 2034–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2031 | 0 |
| SR-1_r9 | pre-SS 2026–2032, partial 2033–2036, full 2037–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 5 | roth, pretax, roth, –, pretax | lower | same | 2026 | 0 |
| SR-1_r10 | pre-SS 2026–2031, partial 2032–2036, full 2037–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 5 | roth, pretax, –, pretax, pretax | lower | same | 2028 | 0 |
| SR-1_r11 | pre-SS 2026–2030, full 2031–2037, early RMD 2038–2048, last ten 2049–2058 | 3 of 4 | pretax, pretax, –, pretax | higher | same |  | 0 |
| SR-1_r12 | pre-SS 2026–2027, partial 2028–2032, full 2033–2034, early RMD 2035–2045, last ten 2046–2055 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2028 | 1 |
| SR-1_r13 | pre-SS 2026–2029, partial 2030–2031, full 2032–2034, early RMD 2035–2045, last ten 2046–2055 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2028 | 0 |
| SR-2_r0 | pre-SS 2026–2029, partial 2030–2032, full 2033–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, pretax, pretax, pretax, roth | lower | higher | 2031 | 0 |
| SR-2_r1 | pre-SS 2026–2029, partial 2030–2034, full 2035–2037, early RMD 2038–2048, last ten 2049–2058 | 3 of 5 | roth, pretax, –, –, pretax | lower | higher | 2030 | 0 |
| SR-2_r2 | pre-SS 2026–2031, full 2032–2037, early RMD 2038–2048, last ten 2049–2058 | 2 of 4 | roth, –, –, pretax | lower | higher | 2028 | 0 |
| SR-2_r3 | pre-SS 2026–2030, full 2031–2035, early RMD 2036–2046, last ten 2047–2056 | 3 of 4 | roth, –, pretax, pretax | lower | higher | 2044 | 0 |
| SR-2_r4 | pre-SS 2026–2031, partial 2032–2035, full 2036–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 5 | roth, pretax, roth, roth, – | higher | higher |  | 0 |
| SR-2_r5 | pre-SS 2026–2027, partial 2028–2029, full 2030–2034, early RMD 2035–2045, last ten 2046–2055 | 5 of 5 | roth, pretax, pretax, pretax, roth | lower | higher | 2026 | 0 |
| SR-2_r6 | pre-SS 2026–2029, full 2030–2036, early RMD 2037–2047, last ten 2048–2057 | 2 of 4 | roth, –, –, pretax | higher | higher |  | 0 |
| SR-2_r7 | pre-SS 2026–2027, partial 2028–2029, full 2030–2034, early RMD 2035–2045, last ten 2046–2055 | 2 of 5 | roth, pretax, –, –, – | lower | higher | 2027 | 0 |
| SR-2_r8 | pre-SS 2026–2028, partial 2029–2031, full 2032–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | higher | 2030 | 0 |
| SR-2_r9 | pre-SS 2026–2029, full 2030–2037, early RMD 2038–2048, last ten 2049–2058 | 3 of 4 | roth, pretax, –, roth | lower | higher | 2029 | 0 |
| SR-2_r10 | pre-SS 2026–2031, partial 2032–2036, full 2037–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 5 | pretax, pretax, roth, –, pretax | lower | same | 2029 | 0 |
| SR-2_r11 | pre-SS 2026–2027, full 2028–2035, early RMD 2036–2046, last ten 2047–2056 | 3 of 4 | roth, pretax, pretax, – | lower | higher | 2032 | 0 |
| SR-2_r12 | pre-SS 2026–2031, partial 2032–2033, full 2034–2037, early RMD 2038–2048, last ten 2049–2058 | 1 of 5 | roth, –, –, –, – | lower | higher | 2030 | 0 |
| SR-2_r13 | pre-SS 2026–2029, partial 2030–2032, full 2033–2036, early RMD 2037–2047, last ten 2048–2057 | 3 of 5 | pretax, pretax, –, –, pretax | higher | higher |  | 0 |
| SR-3_r0 | pre-SS 2026–2031, full 2032–2037, early RMD 2038–2048, last ten 2049–2058 | 2 of 4 | roth, –, –, pretax | higher | higher |  | 0 |
| SR-3_r1 | pre-SS 2026–2028, partial 2029–2030, full 2031–2035, early RMD 2036–2046, last ten 2047–2056 | 1 of 5 | roth, –, –, –, – | higher | higher |  | 0 |
| SR-3_r2 | pre-SS 2026–2029, partial 2030–2032, full 2033–2036, early RMD 2037–2047, last ten 2048–2057 | 3 of 5 | roth, –, roth, –, pretax | lower | higher | 2051 | 0 |
| SR-3_r3 | pre-SS 2026–2028, partial 2029–2033, full 2034–2035, early RMD 2036–2046, last ten 2047–2056 | 2 of 5 | roth, –, –, –, pretax | lower | higher | 2055 | 0 |
| SR-3_r4 | pre-SS 2026–2028, partial 2029–2031, full 2032–2034, early RMD 2035–2045, last ten 2046–2055 | 2 of 5 | roth, –, –, –, pretax | higher | higher |  | 0 |
| SR-3_r5 | pre-SS 2026–2030, full 2031–2036, early RMD 2037–2047, last ten 2048–2057 | 2 of 4 | roth, –, –, pretax | higher | higher |  | 0 |
| SR-3_r6 | pre-SS 2026–2028, partial 2029–2032, full 2033–2034, early RMD 2035–2045, last ten 2046–2055 | 3 of 5 | roth, pretax, –, –, pretax | higher | higher |  | 0 |
| SR-3_r7 | pre-SS 2026–2028, partial 2029–2030, full 2031–2034, early RMD 2035–2045, last ten 2046–2055 | 2 of 5 | roth, –, –, –, pretax | higher | higher |  | 0 |
| SR-3_r8 | pre-SS 2026–2030, full 2031–2035, early RMD 2036–2046, last ten 2047–2056 | 2 of 4 | roth, –, –, pretax | lower | higher | 2054 | 0 |
| SR-3_r9 | pre-SS 2026–2032, partial 2033–2036, full 2037–2038, early RMD 2039–2049, last ten 2050–2059 | 3 of 5 | roth, –, –, pretax, pretax | lower | higher | 2031 | 0 |
| SR-3_r10 | pre-SS 2026–2027, partial 2028–2030, full 2031–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 5 | roth, pretax, pretax, pretax, – | lower | higher | 2042 | 0 |
| SR-3_r11 | pre-SS 2026–2030, partial 2031–2034, full 2035–2036, early RMD 2037–2047, last ten 2048–2057 | 3 of 5 | roth, –, –, pretax, pretax | higher | higher |  | 0 |
| SR-3_r12 | pre-SS 2026–2028, full 2029–2036, early RMD 2037–2047, last ten 2048–2057 | 2 of 4 | roth, –, –, pretax | higher | higher |  | 0 |
| SR-3_r13 | pre-SS 2026–2030, partial 2031–2032, full 2033–2038, early RMD 2039–2049, last ten 2050–2059 | 2 of 5 | roth, –, –, –, pretax | higher | higher |  | 0 |
| SR-4_r0 | pre-SS 2026–2030, full 2031–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | pretax, roth, pretax, pretax | lower | same | 2027 | 0 |
| SR-4_r1 | pre-SS 2026–2030, full 2031–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2028 | 0 |
| SR-4_r2 | pre-SS 2026–2031, full 2032–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | pretax, pretax, pretax, pretax | lower | same | 2028 | 0 |
| SR-4_r3 | pre-SS 2026–2029, full 2030–2037, early RMD 2038–2048, last ten 2049–2058 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2031 | 2 |
| SR-4_r4 | pre-SS 2026–2031, full 2032–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2030 | 0 |
| SR-4_r5 | pre-SS 2026–2027, full 2028–2034, early RMD 2035–2045, last ten 2046–2055 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2030 | 2 |
| SR-4_r6 | pre-SS 2026–2031, full 2032–2037, early RMD 2038–2048, last ten 2049–2058 | 3 of 4 | pretax, roth, –, pretax | lower | same | 2028 | 0 |
| SR-4_r7 | pre-SS 2026–2028, full 2029–2036, early RMD 2037–2047, last ten 2048–2057 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2028 | 2 |
| SR-4_r8 | pre-SS 2026–2030, full 2031–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2028 | 0 |
| SR-4_r9 | pre-SS 2026–2029, full 2030–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2035 | 1 |
| SR-4_r10 | pre-SS 2026–2028, full 2029–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2033 | 0 |
| SR-4_r11 | pre-SS 2026–2026, full 2027–2034, early RMD 2035–2045, last ten 2046–2055 | 4 of 4 | roth, roth, pretax, roth | lower | same | 2035 | 1 |
| SR-4_r12 | pre-SS 2026–2028, full 2029–2036, early RMD 2037–2047, last ten 2048–2057 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2032 | 0 |
| SR-4_r13 | pre-SS 2026–2030, full 2031–2037, early RMD 2038–2048, last ten 2049–2058 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2033 | 0 |
| SR-5_r0 | pre-SS 2026–2028, partial 2029–2031, full 2032–2036, early RMD 2037–2047, last ten 2048–2057 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2029 | 1 |
| SR-5_r1 | pre-SS 2026–2030, partial 2031–2034, full 2035–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2031 | 2 |
| SR-5_r2 | pre-SS 2026–2028, partial 2029–2030, full 2031–2034, early RMD 2035–2045, last ten 2046–2055 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2030 | 2 |
| SR-5_r3 | pre-SS 2026–2031, full 2032–2037, early RMD 2038–2048, last ten 2049–2058 | 3 of 4 | pretax, pretax, –, pretax | higher | same |  | 0 |
| SR-5_r4 | pre-SS 2026–2028, full 2029–2034, early RMD 2035–2045, last ten 2046–2055 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2027 | 1 |
| SR-5_r5 | pre-SS 2026–2031, partial 2032–2034, full 2035–2038, early RMD 2039–2049, last ten 2050–2059 | 3 of 5 | pretax, pretax, –, –, pretax | lower | same | 2030 | 0 |
| SR-5_r6 | pre-SS 2026–2030, partial 2031–2034, full 2035–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 5 | roth, pretax, roth, –, roth | lower | same | 2028 | 0 |
| SR-5_r7 | pre-SS 2026–2029, full 2030–2037, early RMD 2038–2048, last ten 2049–2058 | 3 of 4 | pretax, pretax, –, pretax | higher | same |  | 0 |
| SR-5_r8 | pre-SS 2026–2031, partial 2032–2034, full 2035–2037, early RMD 2038–2048, last ten 2049–2058 | 5 of 5 | roth, pretax, roth, pretax, roth | lower | same | 2030 | 2 |
| SR-5_r9 | pre-SS 2026–2028, partial 2029–2033, full 2034–2035, early RMD 2036–2046, last ten 2047–2056 | 4 of 5 | roth, pretax, –, pretax, pretax | lower | same | 2028 | 1 |
| SR-5_r10 | pre-SS 2026–2030, partial 2031–2032, full 2033–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | pretax, pretax, roth, pretax, pretax | lower | same |  | 0 |
| SR-5_r11 | pre-SS 2026–2029, partial 2030–2034, full 2035–2035, early RMD 2036–2046, last ten 2047–2056 | 5 of 5 | pretax, pretax, roth, roth, pretax | lower | same | 2026 | 0 |
| SR-5_r12 | pre-SS 2026–2030, partial 2031–2033, full 2034–2037, early RMD 2038–2048, last ten 2049–2058 | 5 of 5 | pretax, pretax, roth, pretax, pretax | lower | same | 2027 | 0 |
| SR-5_r13 | pre-SS 2026–2030, partial 2031–2034, full 2035–2036, early RMD 2037–2047, last ten 2048–2057 | 4 of 5 | roth, pretax, –, pretax, roth | lower | same | 2029 | 1 |
| SR-7_r0 | partial 2026–2027, full 2028–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, roth | lower | same | 2031 | 1 |
| SR-7_r1 | pre-SS 2026–2026, partial 2027–2028, full 2029–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, roth, pretax, pretax, pretax | lower | same | 2032 | 0 |
| SR-7_r2 | pre-SS 2026–2026, partial 2027–2030, full 2031–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2028 | 0 |
| SR-7_r3 | pre-SS 2026–2026, full 2027–2039, early RMD 2040–2050, last ten 2051–2060 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2028 | 2 |
| SR-7_r4 | pre-SS 2026–2027, partial 2028–2032, full 2033–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2031 | 0 |
| SR-7_r5 | partial 2026–2027, full 2028–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, pretax, pretax, roth | lower | same | 2037 | 1 |
| SR-7_r6 | partial 2026–2027, full 2028–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2031 | 0 |
| SR-7_r7 | pre-SS 2026–2027, partial 2028–2029, full 2030–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2033 | 0 |
| SR-7_r8 | pre-SS 2026–2026, partial 2027–2028, full 2029–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, roth, pretax, pretax, pretax | lower | same | 2032 | 0 |
| SR-7_r9 | pre-SS 2026–2026, full 2027–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, roth, pretax, roth | lower | same | 2035 | 1 |
| SR-7_r10 | pre-SS 2026–2026, partial 2027–2030, full 2031–2038, early RMD 2039–2049, last ten 2050–2059 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2028 | 1 |
| SR-7_r11 | pre-SS 2026–2026, full 2027–2037, early RMD 2038–2048, last ten 2049–2058 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2030 | 0 |
| SR-7_r12 | pre-SS 2026–2026, partial 2027–2029, full 2030–2039, early RMD 2040–2050, last ten 2051–2060 | 5 of 5 | roth, pretax, pretax, pretax, pretax | lower | same | 2027 | 0 |
| SR-7_r13 | partial 2026–2028, full 2029–2038, early RMD 2039–2049, last ten 2050–2059 | 4 of 4 | roth, pretax, pretax, pretax | lower | same | 2034 | 0 |
