# Persona records as single-person Owl cases

This step turns benchmark persona records into Owl cases that the replay can run. It also lists every single-person case from `perf/damping/verify/vcases.py`. Each case was built through the adapter and solved in Owl the way the replay prototype does it. No replay was run on market paths. No re-solve logic was built.

All paths below are relative to `replay_scope/broad/cases/` unless they say otherwise. Every number comes from `manifest.json` or `out/<id>.json`, both written by `run_cases.py`, or from the Owl source file named next to it.

## Files

- `convert.py`: one record in, one `PlanDocument` (schema `owl-case-1`) out. It refuses what the replay cannot represent and says why.
- `catalog.py`: the case list. Six single-person specs, 8 draws each, plus the vcases singles.
- `run_cases.py`: builds each case, solves it in Owl, writes `out/<id>.json` and `manifest.json`. It holds `perf/cpu.lock` while Owl solves.
- `load.py`: `get_doc(case_id)` returns the `PlanDocument`. `case_ids()` lists the runnable cases. `setup(case_id)` returns the prototype's `Setup` (`replay_scope/rules_hsa/cases.py`) for that case.
- `manifest.json`: one entry per case. It holds the id, the source, the record values, how to build it, the mapping numbers, Owl's results and a status.

## Counts

From `manifest.json` (`counts`):

| Source | Cases | ok | Owl infeasible at the need | Replay refuses | Excluded |
| --- | --- | --- | --- | --- | --- |
| Persona records | 48 | 40 | 8 (all of SR-4) | 0 | 0 |
| vcases | 15 | 12 | 1 (demo_ns64) | 1 (demo_aca12) | 1 (working_bypass) |
| Total | 63 | 52 | 9 | 1 | 1 |

"ok" means: the adapter accepted the document, Owl solved both the optimized plan and the base plan, and the replay accepts both plans (`rules.rule_params` runs every assertion in `replay_base.params_from_plan`).

No record was refused by the converter. Every drawn record from the six specs is retired, has no contributions, no inherited IRA and no after-tax basis in the pre-tax account (`manifest.json`, `record` of each case).

## How a record becomes an Owl case

The record's fields are defined in `integrate/benchmark/skills/retirement-scenario-synth/SKILL.md` ("The record"). Money is in 2026 dollars as of January 2026. Owl source paths are under `integrate/.venv/lib/python3.13/site-packages/owlplanner/`.

| Record field | Owl input | Why |
| --- | --- | --- |
| `birth_year` | `date_of_birth` = 15 January of that year | The record has a year only. A January birthday keeps Owl's age in a calendar year equal to the record's `age(y) = y - birth_year`. The 15th avoids Owl's special rules for people born on the 1st or 2nd (`socialsecurity.py`, `getFRAs` line 126, `getSelfFactor` line 284). |
| `planning_year` | `life_expectancy` = `planning_year - birth_year` | Owl plans run to birth year plus life expectancy, inclusive (adapter `engines/owl/case.py` near line 202). All six specs give 95. |
| `state` | `basic_info.state` | Owl knows every state in the draws (`tax_state.valid_states()`). None of them has a pension exemption, which the replay refuses (`replay_base.py` line 111). |
| `filing_status` | one person, so Owl files single | A widowed record files as single (SKILL.md: "Widowed files as single"). |
| sex (not in the record) | `sexes = ["F"]` | Owl's own default for one person (`config/plan_bridge.py` line 326). Owl only stores it. |
| `balance_pre` | `tax_deferred_savings_balances` | Pre-tax 401(k). |
| `balance_roth` | `tax_free_savings_balances` | Roth 401(k). |
| `balance_taxable` | `taxable_savings_balances` | Brokerage and cash. |
| `balance_hsa` | `hsa_savings_balances` | Owl's HSA account (`config/schema.py` line 84). |
| taxable basis | not set | The record's simulator assumes 70% basis. Setting `taxable_cost_basis` (`config/schema.py` line 85) switches Owl to its gain-fraction model. The replay refuses that model (`replay_base.py` line 90). So Owl's legacy approximation is used. |
| `basis_balance` | refused if above 0 | It is after-tax basis inside the pre-tax 401(k). Owl has no pro-rata basis. Every in-scope spec fixes it at 0. |
| `target_asset_mix` | stocks = (mix + 1) x 10 %, the rest in Owl's Baa bond class, the same in every account and every year | SKILL.md defines the stock share. Owl's "individual" allocation applies to all four accounts, the HSA included (`plan.py`, `setAllocationRatios` near line 2165). Baa bonds follow the demo fixture. |
| `ss_income`, `ss_age` | `social_security_pia_amounts` and `social_security_ages` | See "Social Security" below. |
| `expenses`, `health_expenses` | `solver_options.netSpending` and `optimization_parameters.other_medical_expenses` | See "Spending and health costs" below. |
| retirement | no wages, no contributions, no timeseries | Every in-scope record retired before 2026. |
| not in the record | `maxRothConversion` 100 ($k a year), heirs' rate 30%, spending profile flat, objective maxBequest | The conversion cap and heirs' rate are the demo fixture's values (`integrate/src/analyst_agent/fixtures.py`, `job_loss_at_58_owl`). Flat spending matches the record's flat real spending. |

### Social Security

- `ss_income` is the yearly benefit at `ss_age`, in 2026 dollars.
- Owl takes a monthly PIA in today's dollars and a claiming age. It snaps the age to whole months (`plan.py`, `setSocialSecurity` line 1344). It casts the PIA to a whole number of dollars (line 1337).
- Owl pays PIA x factor x 12 a year from the month after the claim (`socialsecurity.py`, `compute_social_security_benefits` line 679, `_payment_start` line 381). The factor comes from Owl's own full retirement age for the birth date.
- So the converter sets PIA = round(`ss_income` / 12 / factor), with Owl's factor for the snapped age.
- Check: Owl's yearly benefit after the first payment year differs from the record's `ss_income` by at most $7.17 (`manifest.json`: `facts.ss_first_full_year_today` against `mapping.ss_annual_record`). The gap is the whole-dollar PIA.
- 32 of the 48 records are already paid for all of 2026, so Owl pays them in full from the first year. The other 16 (all IV-4 and SR-4) start later (computed from `manifest.json`, `mapping.ss_claim_age` and `record.birth_year`, with Owl's `_payment_start` rule).
- The widowed persona "claimed a survivor benefit". With one person, Owl models it as the person's own benefit, set to the same yearly amount.

### Spending and health costs

- Owl's `netSpending` is spending after tax and after Medicare premiums. Owl's cash-flow row puts the premiums on the outflow side, next to spending (`plan.py`, `_add_net_cash_flow` line 3861).
- The record's `expenses` exclude health. Its `health_expenses` is the whole health bill, premiums included.
- So `netSpending` = `expenses` + `health_expenses` - B0.
- B0 is Owl's own base Medicare premium for a full year with no surcharge: $2,434.80 for the medical-insurance premium plus $0 for the drug-plan base premium (`tax_federal.py` lines 69 and 77, first entry of each fee table). The drug-plan base premium is 0 because the replay refuses `medicarePartDBasePremium` (`replay_base.py` line 126).
- Income-related surcharges are left to Owl. They are a real extra cost on top of the record's flat health figure.
- `other_medical_expenses` = `health_expenses` - B0. In Owl this number only caps HSA withdrawals: the cap is the year's Medicare premiums plus this amount (`plan.py`, `_add_hsa_medical_cap` line 3524, `setMedicalExpenses` line 1884). It adds nothing to spending, so nothing is counted twice. Without it, Owl would forbid any HSA withdrawal before 65.
- Ranges across the 48 records (`manifest.json`, `mapping`): spending need $49,440 to $93,478 a year; other medical expenses $3,801 to $7,908 a year; HSA balance $478 to $17,365.

**Known gap before 65.** Owl charges no Medicare premium before 65. So in those years the need is B0 below the record's. That is 4.1% to 4.9% of the need for the 8 IV-4 records, for 4 or 5 years each, and 2.8% to 3.3% for the 6 SR-4 records with 1 to 3 such years (computed from `manifest.json` `mapping.medicare_base_annual`, `mapping.net_spending`, `mapping.pre_medicare_years`). The two Owl ways to add the cost back are refused by the replay: ACA premiums (`replay_base.py` line 127) and big-ticket items (`Lambda_in`, line 87). The BU records are all 67 or older, so they have no such years.

## What the converter refuses

`convert.check_record` raises `ConvertRefused` with the reason for: a married record or one with a spouse; an empty field other than the three nullable ones; still working in 2026; any contribution, match or profit share; an inherited IRA; after-tax basis in the pre-tax account; a claiming age outside 62 to 70; an asset mix outside 2 to 7; a state Owl does not know; a planning year not after 2026. None of the 48 drawn records hit any of these (`manifest.json`).

## The 12 married specs, excluded

`python -m benchmark.ranges.retirees` lists 18 in-scope retiree specs. Twelve of them draw only married records in the 8 draws taken here (`manifest.json`, `in_scope_specs`): BR-7, BU-4, IV-1, IV-2, IV-3, IV-5, IV-7, SR-1, SR-2, SR-3, SR-5 and SR-7. They are listed in `manifest.json` under `married_specs_excluded` and get no case entries.

Why: the replay covers one person only. `replay_base.params_from_plan` asserts a single person (line 84). A couple needs the transfer of accounts at the first death, the switch from joint to single filing, and survivor benefits. The rule's income cap is also a household figure, so a couple needs a rule for which spouse to cut (`replay_scope/scope.md`, section 7). A married record was not turned into a single person, because that would change the household.

## The vcases cases

`vcases.CASES` has 15 one-person cases (`run_cases.py` asserts this against the file). The manifest holds 14 of them. Each is built by `vcases.CASES[name]()`, exactly as the prototype builds it.

- demo_aca12 is kept but marked `unsupported`: it sets an ACA premium before 65 and the replay refuses ACA (`replay_base.py` line 127). Owl solved it.
- demo_ns64 is `owl_failed`: Owl finds no plan that funds $64,000 a year at mean rates. Owl's maximum is 93.06% of that need (`manifest.json`, `owl.max_spending_probe`).
- working_bypass is `excluded`: `vrun.py` adds wages and 401(k) contributions past the adapter's retirees-only refusal. The document alone would describe a different, retired household.
- Most vcases documents share the plan id `demo-job-loss-58-owl`. Key results by the manifest id, never by the plan id.

## What Owl did with the cases

Each case was solved as `replay_scope/rules_hsa/cases.Setup` does it: the target (`core.target`), the optimized plan (`core.settle` under the base scenario), and the base plan (`core.solve` with zero conversions pinned in every year). Owl is the committed version (no speed patch), owlplanner 2026.11.19.

- **Speed.** Median 0.54 s per record case for all three solves, at most 0.95 s, imports excluded (`manifest.json`, `wall_s`). The whole run, spec screening and imports included, took about 50 s (estimate, from one timed run; not stored in a file).
- **Conversions.** 33 of the 40 solved record cases convert at all; all 12 solved vcases cases do (`owl.optimized.converts`).
  - IV-4 (income valley, single): all 8 convert in 19 to 33 years, $660k to $1,280k in total, nominal. Five of the 8 hit the $100k cap in the first year. The optimized plan leaves heirs 16.3% to 20.8% more than the base plan (`owl.optimized_minus_base_pct`).
  - BU-3: all 8 convert for 6 years, $41k to $70k in total, worth 0.16% to 0.60% more to heirs.
  - BU-1, BU-2, BU-5: conversions are small or absent. 7 of these 24 records do not convert at all: BU-1_r4, r5, r6, BU-2_r4, r5, BU-5_r3, r7. Most others convert in one year only.
- **Optimized below base.** In BU-1_r0 the optimized plan leaves heirs 0.81% less than the zero-conversion base plan. In BU-5_r4 it is 0.12% less. Both are beyond the loop's own gap (`owl.optimized_below_base_beyond_gap`). BU-2_r2 (-0.11%) and BU-5_r5 (-0.03%) are below too, but within the gap. This is Owl's self-consistent loop settling at a worse point; `engines/owl/core.py` (`settle`) describes the effect.
- **Loop convergence.** 72 of the 80 record solves settled "oscillatory"; 8 stopped at the iteration cap and carry the oscillation in their gap (`owl.<plan>.convergence`).
- **HSA.** Every record holds an HSA. In 20 of the 40 solved record cases, Owl's HSA withdrawals reach the medical cap in at least one year (`owl.<plan>.hsa_years_at_medical_cap`). None of the vcases cases holds an HSA.
- **Sanity check on one path.** The rule (R7 in `rules.py`, shares with the income cap) was replayed on Owl's own mean-rate path for both plans of every ok case. It funds the need in all 104 plan runs. Heirs differ from Owl's plan by -0.32% to +0.04% on the record cases and by +0.01% to +0.53% on the vcases cases (`owl.<plan>.mean_path_r7`). This only shows the cases load and replay correctly. It is not a result of the broad run.

## Surprising, or worth knowing before the broad run

1. **SR-4 gives no runnable case.** All 8 shortfall-risk records are infeasible at the need under Owl's mean rates. Owl can fund only 38.65% to 85.03% of the need (`owl.max_spending_probe.share_of_need`). The spec asks for a funded ratio of 1.10 or more on purpose, and Owl's placeholder means are lower than the record's own 2.6% real growth. So the broad run has no shortfall-persona case unless the need is changed, which would change the record.
2. **The BU cases barely test conversions.** For all 32 BU records the optimized plan's heirs are within -0.81% to +0.60% of the base plan's (`owl.optimized_minus_base_pct`), and 7 do not convert. They test withdrawals, RMDs and the income cap more than conversions. IV-4 is the conversion-heavy set.
3. **The $100k conversion cap binds** in the first year of 5 IV-4 records. The record has no such field. The cap is the fixture's value, so IV-4 results depend on it.
4. **The optimized plan can start below the base plan.** In BU-1_r0 and BU-5_r4 Owl's own optimum is worse than zero conversions at mean rates. Any comparison of the two plans on paths should expect this.
5. **The HSA cap is now live.** The replay does not apply Owl's HSA medical cap yet (`replay_scope/scope.md`, section 7, item 11). With these records, Owl reaches the cap in 20 of 40 cases. On Owl's mean path the rule reproduces Owl's HSA draws through the shares. On other paths the fallback can draw HSA money Owl could not. That will show up as a parity gap in the broad run.
6. **The cases are tied to 2026.** Owl plans start in the current calendar year, and the record cases carry absolute birth years. From 1 January 2027 every age would shift by one year and the solved numbers in the manifest would no longer match. `load.get_doc` refuses in another year unless `allow_other_year=True`.
7. **Owl solves these cases fast.** Three solves take about half a second per case (`manifest.json`, `wall_s`). The Owl yardstick on 100 paths per plan should cost seconds per case (estimate).

## Rebuild

From this directory, with the venv Python and `ANALYST_AGENT_ENGINES=owl`:

```
python run_cases.py            # build, solve every case, write out/ and manifest.json
python run_cases.py --assemble # rewrite manifest.json from out/ without solving
```
