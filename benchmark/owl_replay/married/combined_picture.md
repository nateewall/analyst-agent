COMBINED PICTURE: single and married retirees (V0 = shares with guardrails, against Owl's per-path hindsight re-solve F03)

**How to read the tables**
- Every row uses 100 paths per cell and both plans.
- The married band b_m is 0.44%. It is conservative: on paths within 2% of the need, Owl's two truths differ by at most 0.12%.
- The guardrail columns give V0's share of path-years.
- The heirs column is the median per-path gap of V0's heirs to Owl's, on the paths both fund.
- V6 and V7 break Roth last, so they are reported only.
- Source: tables_full/J_combined.csv; per-plan rows are in tables_full/J.md.

**Single households**

| household / persona | records | V0 fail % | Owl fail % | gap (points) | rule fails per 100 paths at 0.1% | at b_m | income cap binding % | Roth top-up % | gap V6 / V7 | heirs vs Owl |
|---|---|---|---|---|---|---|---|---|---|---|
| single, all (broad run) | 52 | 33.50 | 31.97 | +1.53 | 1.27 | 0.43 | 29.6 | 16.0 | 0.30 / 0.75 | -3.4% |
| widowed retiree (BU-1, BU-2, BU-3, BU-5) | 32 | 36.11 | 34.07 | +2.05 | 1.72 | 0.63 | 29.4 | 20.8 | 0.29 / 0.85 | -4.4% |
| couple recast as single (IV-4) | 8 | 2.37 | 2.29 | +0.08 | 0.04 | 0.01 | 27.5 | 8.0 | 0.04 / 0.07 | -0.8% |
| hand-built single cases | 12 | 47.30 | 46.16 | +1.14 | 0.88 | 0.21 | 31.9 | 10.5 | 0.49 / 0.92 | -3.4% |
| single versions of the married records | 32 | 30.07 | 28.99 | +1.08 | 0.84 | 0.25 | 24.7 | 11.7 | 0.72 / 0.86 | -2.6% |

**Married households.** M1 rows hold all money on one spouse. The Tier 2 row holds money on both spouses.

| household / persona | records | V0 fail % | Owl fail % | gap (points) | rule fails per 100 paths at 0.1% | at b_m | income cap binding % | Roth top-up % | gap V6 / V7 | heirs vs Owl |
|---|---|---|---|---|---|---|---|---|---|---|
| married, all (M1) | 70 | 32.49 | 31.82 | +0.67 | 0.45 | 0.06 | 30.5 | 10.5 | 0.37 / 0.50 | -2.8% |
| newly retired couple, income valley | 40 | 20.53 | 19.94 | +0.59 | 0.43 | 0.07 | 30.5 | 10.3 | 0.37 / 0.50 | -1.9% |
| newly retired couple, Social Security bridge | 8 | 29.05 | 27.84 | +1.21 | 0.83 | 0.16 | 29.7 | 10.6 | 0.66 / 1.04 | -4.2% |
| newly retired couple, shortfall risk | 14 | 61.28 | 60.70 | +0.58 | 0.36 | 0.01 | 29.9 | 6.8 | 0.35 / 0.33 | -6.8% |
| widowed retiree recast as a couple (BU-4) | 8 | 45.37 | 44.69 | +0.68 | 0.34 | 0.00 | 32.5 | 19.1 | 0.08 / 0.25 | -4.0% |
| hand-built couples (Tier 2, two holders) | 6 | 26.29 | 24.38 | +1.91 | 1.58 | 0.73 | 27.8 | 12.5 | 0.57 / 1.56 | -3.1% |

**Survivor arms.** These are modelling choices, not taken from the records:
- S2: p1 dies at 85 and everything passes to p2; the need is unchanged.
- S2-60: as S2, but the survivor's need falls to 60% of the couple's.
- S1: p2 dies at 85.

Every S2 and S2-60 survivor phase lasts exactly 10 years.

| arm and scope | records | V0 fail % | Owl fail % | gap (points) | rule fails per 100 paths at 0.1% | at b_m | income cap binding % | Roth top-up % | gap V7 | heirs vs Owl |
|---|---|---|---|---|---|---|---|---|---|---|
| S2, IV-1 and BU-4, 10 scenarios | 16 | 43.14 | 42.82 | +0.32 | 0.16 | 0.01 | 33.7 | 17.1 | 0.14 | -3.7% |
| S2, all records, base scenario | 60 | 29.48 | 28.89 | +0.59 | 0.33 | 0.00 | 33.7 | 11.4 | 0.43 | -2.7% |
| S2-60, base scenario | 70 | 15.24 | 14.65 | +0.59 | 0.39 | 0.04 | 34.6 | 11.5 | 0.39 | -1.9% |
| S1, base scenario | 64 | 29.98 | 29.35 | +0.63 | 0.48 | 0.02 | 33.8 | 10.8 | 0.54 | -2.6% |

V6 was not run on the survivor arms.

**What it shows**

- **Failure rates.** V0's failure rate is within +0.1 to +1.2 points of Owl's hindsight yardstick for most personas. Three exceptions:
  - widowed singles: +2.05;
  - hand-built Tier 2 couples: +1.91;
  - the broad singles pooled: +1.53, pulled up by the widowed group.
- **By-spec levels are approximate.** On 100 paths they can be several points off. The 1,000-path bank moves them by -3.5 to +2.9 points per spec, though the pooled rates agree.
- **One-holder couples (M1) are easier than singles.** On the same 32 households run both ways, couples have half the rule failures: 0.42 against 0.84 per 100 paths, a difference of -0.43 [-0.57, -0.30].
  - The unpaired comparison with the broad singles is larger (-0.82). It mixes in differences in persona and funded ratio.
  - IV-4, the only single group with the same persona as the income-valley couples, goes the other way: married specs are higher by +0.23 to +0.78 per 100.
- **The advantage may not hold when both spouses hold money.** The six Tier 2 couples have the highest rule-failure rate of any set: 1.58 per 100, against 0.88 for the hand-built single cases (2.50 against 1.14 on optimized plans). Six couples is a small, unpaired sample, but it is the only test with money on both spouses.
- **How the rule fails.** The rule's failures are small and late:
  - the highest steady spending the rule could have paid on these paths is a median 0.35% below the need;
  - in the failing year, the rule pays a median 86% of that year's need;
  - all fall within the last 3 plan years, 94% in the last year;
  - the median age is 95.
- **Survivor arms.** The S2-60 failures come in the last two years. In every survivor arm, the rule tracks Owl as well as M1 does on the same records: S2 +0.59 against M1 +0.77, S2-60 +0.59 against +0.78, S1 +0.63 against +0.76 (base scenario, same records).
- **Guardrails.**
  - The income cap binds in about 30% of path-years for every household type.
  - Couples and their paired single versions hit the conversion ceiling and conversion cuts at the same rate.
  - Roth top-ups run at 7-13% of path-years, except for BU-4 couples (19.1%) and widowed singles (20.8%).
- **Heirs** run 1-7% below Owl's on paths both fund. The gap is larger for optimized plans: -3.9% for couples and -4.2% for the broad singles.

**What it can and cannot be trusted for**

- **Trusted:**
  - pooled success rates, to within about 1-2 points of the hindsight yardstick;
  - the statement that rule-caused failures are rare and are small last-year misses: under 0.5 per 100 paths for M1 couples, about 1.3 for singles and 1.6 for the six two-holder couples at 0.1%.
- **Not trusted:**
  - single cells: the worst married cell is off by 7.0 points, and 93 of 1,400 are off by more than 2;
  - per-spec fail levels on 100 paths, to better than a few points;
  - heirs, to better than a few percent;
  - households Owl cannot fund: SR-1, SR-5 and SR-7 have no feasible plan;
  - survivor Social Security under the option B mapping: the survivor gets 33% less than the record on BU-4, and a median 11-21% less on IV-3, IV-5, IV-7 and SR-3;
  - the doubled pre-65 Medicare cost;
  - couples who split their money between spouses: there are only six two-holder couples, and their heirs depend on Owl's per-person conversion split;
  - couples with a pension: pension_couple was refused.

**Recommended defaults**

- V0 for single and married retirees.
- Roth last.
- Mapping M1 with option B Social Security.
- The Roth retainer tracked, not enforced.
- No VM or VS refinement.

**The owner's open choices**

1. **Whether to give up Roth last.** This is one decision for everyone. By the design's test, V6 and V7 are general changes, not married ones.
   - V7, couples:
     - saves 0.17 failures per 100 paths, of which 0.13 are rule-caused at 0.1% and 0.02 at b_m;
     - closes 26% of V0's gap to Owl;
     - draws Roth while pre-tax is left on 50% of paths;
     - changes heirs by +0.02%.
   - V6, couples:
     - saves 0.30 per 100 paths;
     - closes 45% of the gap;
     - changes heirs by -0.14%.
   - Relative to the starting level, couples gain about as much as singles: V6 -47% against -37%, V7 -23% against -24%.
   - In absolute terms singles gain more:
     - single broad run: V7 saves 0.79 per 100 paths and V6 saves 1.23;
     - single versions: V7 saves 0.22 and V6 saves 0.36.
   - BU-4 couples gain the most: V6 closes 89% of their gap and V7 closes 63%.
2. **Whether to test an IRMAA guard that also limits pre-tax draws.** T2 fires for couples, and VM4, which cuts conversions only, cannot reach most of the crossings. Such a guard would draw Roth or taxable earlier and has not been tested.