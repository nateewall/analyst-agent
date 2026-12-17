# mccheck_lite

A rough first checker for the benchmark range specs. It draws records from each spec, projects each one under its current strategy, runs rough versions of the signature tests, and reports which specs produce the claims their labels promise. It screens for broken ranges; it does not replace mccheck (Build Playbook Part 4) or decide what enters the benchmark set.

```bash
python3 -m benchmark.mccheck_lite.run IV-1 BU-3           # a few specs, with example details
python3 -m benchmark.mccheck_lite.run --all --draws 50    # every spec; writes results/
python3 -m benchmark.mccheck_lite.run --all --draws 50 --write-ride-alongs  # also refresh ranges/ride_alongs.yaml
python3 -m pytest benchmark/mccheck_lite -q              # hand-worked tax, earnings-test and shortfall checks
```

| File | What it does |
| --- | --- |
| `rules.py` | 2026 figures: brackets, deductions, gains zones, Social Security thresholds, NIIT, IRMAA tiers, plan limits, RMD tables, placeholder market set |
| `tax.py` | Federal tax with the stacked effects (benefit taxation, gains stacking, senior deduction phase-out, NIIT), a flat state rate, and the marginal rate on $1,000 more |
| `annuity.py` | Placeholder pricing for an inflation-adjusted immediate annuity from Gompertz mortality, a real pricing rate and a load: about 5.4% a year at 65 single life, 4.2% joint (approx) |
| `sampler.py` | The range language and the screen functions from the skill's `SKILL.md`; redraws until every constraint holds |
| `project.py` | One median-return path in 2026 dollars: contributions, Social Security with claiming factors, the earnings test and its credit at full retirement age, RMDs, inherited IRA rules, IRMAA, the withdrawal order, penalties and a tax fixed point each year; plus a 400-path Monte Carlo for success probability. Options replay the path with a fix: deferral changes, a claiming age, an annuity, extra taxable saving, retiring later or a new spending level |
| `signatures.py` | Rough tests for the 17 claims, `median_shortfall` and five ride-along tests, including the simple fixes they compare against |
| `run.py` | Runs specs and writes `results/report.md`, `results.csv` and `results.json`. A note flags a listed secondary (not marked marginal) that fires in under 50% of draws, one marked marginal that fires outside 30% to 90%, or one ruled out that fires in over 30%; needs_data (P8) specs skip this check |
| `test_tax.py`, `test_earnings_test.py`, `test_shortfall.py` | Hand-worked tax checks; the earnings test's withholding and its credit at full retirement age (full and partial withholding, one spouse of a couple, households never withheld, the cap at FRA); the savings rate, balance multiple, spending ratios, fix options, the halving line, a hand-built household where each cause test fires, the hidden-field gate and the retired gate behind the shortfall drivers |

## Simplifications against mccheck

- One median path decides every test. "In X% of paths" conditions are read off that path, so P2 marginal specs tend to come out all or nothing.
- The Monte Carlo replays the median path's yearly net withdrawals under random returns; taxes do not respond to each path.
- Real dollars throughout; indexed thresholds stay constant, and unindexed ones shrink by 2.5% a year.
- Flat state rates, approximate IRMAA surcharges above the first tier, and a sampled Single Life Table.
- `irmaa_cross` counts only lumpy crossings, where MAGI rises $10,000 or more on the year.
- The `capacity_room` fix fills the room with whichever deferral type, pre-tax or Roth, does better; both fixes credit or charge the year's tax change to the taxable saving.
- Every household lives to `planning_year`. An annuity priced on pooled mortality therefore pays for longer than its pricing assumed, which flatters the `income_floor_gap` fix somewhat.
- The earnings test runs in whole years on age at year end (year minus birth year): a person is tested in each year they have claimed, the household works and that age is under FRA, and $1 of their share of the benefit is withheld for every $2 of their own wages over $24,480. With an FRA of 67 the year they turn 67 is not tested (the real test of that year's months before FRA, at a higher limit, is skipped). An FRA in months (births 1955 to 1959) does not arise in the projected years: everyone born 1959 or earlier is 67 or older at the end of 2026, so past FRA on that age; in the years before 2026 that count toward the credit (next item), the year such a person reaches FRA is tested in full.
- Withheld benefits are credited back as SSA does: each year's withholding counts whole checks, ceil(withheld / monthly benefit) and at most 12, and from the year they reach FRA (age at year end at or over FRA) the benefit is paid as if claimed one month later for each month withheld, never past FRA, with that person's own FRA and claiming factors. The credited benefit is paid from January of that year, while SSA starts it in the FRA month, so up to 11 months early. The dollars withheld are exact, not whole checks. Years claimed before 2026 while still working count toward the credit too, by the same test on 2026 wages and the record's own retirement year; only their months enter the projection, not their dollars (no committed spec draws a claim before FRA in a year before 2026 while still working). Couples are simplified three ways: every share's base benefit uses the primary's claiming factors, and only the credit uses the share owner's own; each share is tested only against its owner's wages, while SSA also withholds the spouse's spousal benefit for the worker's excess earnings; and a one-earner couple's whole benefit, spousal top-up included, is withheld on the worker's wages and credited at the worker's FRA with the worker's factors, while SSA adjusts a spousal benefit at the spouse's FRA with spousal reduction factors (25/36% a month for the first 36 months).
- Pre-retirement spending is not modeled: wages pay for taxes and living costs, and only the record's contributions are saved; Social Security claimed while still working (after any earnings-test withholding) is saved too, on the median path only. A working year's Monte Carlo need is minus its contributions, so the Monte Carlo sees Social Security, credited or not, only in retired years.
- The five shortfall-driver tests read only households still working in 2026; a retiree running short is `shortfall_risk`. Each fires when its cause is over its line and its own fix at least halves the median-path shortfall. Other fixes may halve it too.
- The screen functions' `median_depletion_year()` uses a flat 2.6% real return, while the projection uses the asset mix's median return, so the two can disagree by a few years.
