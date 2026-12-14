# mccheck_lite

A rough first checker for the benchmark range specs. It draws records from each spec, projects each one under its current strategy, runs rough versions of the signature tests, and reports which specs produce the claims their labels promise. It screens for broken ranges; it does not replace mccheck (Build Playbook Part 4) or decide what enters the benchmark set.

```bash
python3 -m benchmark.mccheck_lite.run IV-1 BU-3           # a few specs, with example details
python3 -m benchmark.mccheck_lite.run --all --draws 50    # every spec; writes results/
python3 -m benchmark.mccheck_lite.run --all --draws 50 --write-ride-alongs  # also refresh ranges/ride_alongs.yaml
python3 -m pytest benchmark/mccheck_lite/test_tax.py -q   # hand-worked tax checks
```

| File | What it does |
| --- | --- |
| `rules.py` | 2026 figures: brackets, deductions, gains zones, Social Security thresholds, NIIT, IRMAA tiers, plan limits, RMD tables, placeholder market set |
| `tax.py` | Federal tax with the stacked effects (benefit taxation, gains stacking, senior deduction phase-out, NIIT), a flat state rate, and the marginal rate on $1,000 more |
| `annuity.py` | Placeholder pricing for an inflation-adjusted immediate annuity from Gompertz mortality, a real pricing rate and a load: about 5.4% a year at 65 single life, 4.2% joint (approx) |
| `sampler.py` | The range language and the screen functions from the skill's `SKILL.md`; redraws until every constraint holds |
| `project.py` | One median-return path in 2026 dollars: contributions, Social Security with claiming factors and the earnings test, RMDs, inherited IRA rules, IRMAA, the withdrawal order, penalties and a tax fixed point each year; plus a 400-path Monte Carlo for success probability |
| `signatures.py` | Rough tests for the 11 claims and five ride-along tests, including the simple fixes they compare against |
| `run.py` | Runs specs and writes `results/report.md`, `results.csv` and `results.json` |

## Simplifications against mccheck

- One median path decides every test. "In X% of paths" conditions are read off that path, so P2 marginal specs tend to come out all or nothing.
- The Monte Carlo replays the median path's yearly net withdrawals under random returns; taxes do not respond to each path.
- Real dollars throughout; indexed thresholds stay constant, and unindexed ones shrink by 2.5% a year.
- Flat state rates, approximate IRMAA surcharges above the first tier, and a sampled Single Life Table.
- `irmaa_cross` counts only lumpy crossings, where MAGI rises $10,000 or more on the year.
- The `capacity_room` fix fills the room with whichever deferral type, pre-tax or Roth, does better; both fixes credit or charge the year's tax change to the taxable saving.
- Every household lives to `planning_year`. An annuity priced on pooled mortality therefore pays for longer than its pricing assumed, which flatters the `income_floor_gap` fix somewhat.
- Pre-retirement spending is not modeled: wages pay for taxes and living costs, and only the record's contributions are saved.
