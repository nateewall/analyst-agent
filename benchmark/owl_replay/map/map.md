# Replay simulator: code and parity map

`file:line` citations into `src/` are to the code at commit 7220b7c, before the MVP1 changes; the code has moved since.

Path prefixes used below:

- `src/` is `scratchpad/integrate/src/analyst_agent/` (worktree, branch `claude/counterfactual-single-run`).
- `tests/` is `scratchpad/integrate/tests/`.
- `owl/` is `scratchpad/integrate/.venv/lib/python3.13/site-packages/owlplanner/` (owlplanner 2026.11.19).
- `proto/` is `scratchpad/perf/replay/`.

Nothing was measured for this map. All speed and accuracy numbers are quoted from `scratchpad/perf/speed_verified.md`, section "GROUP replay" (from line 1697). All effort figures are estimates.

## 0. In short

- **Where replay goes.** The replay belongs inside `OwlCore.simulate` (`src/engines/owl/core.py:364-416`), selected by the `Carry` form.
  - Both `OwlSimulator` (the single run) and `OwlScenarioSimulator` (counterfactual) already go through `core.simulate`.
  - So both pick replay up at once, and the stage-0 equality (single-run metrics == counterfactual base figures) keeps holding.
- **Proportional decisions.** Proportional decisions (withdrawal share, conversion share, bracket-fill target) can be exported from the solved Owl plan when the strategy is built (`core.strategy`, `core.py:245-255`), as new keys in `OptimizeResult.decisions`. Three things block them today:
  - `Carry` refuses `StrategyForm.RULE` (`src/counterfactual/strategies.py:73-74`).
  - `Strategy.fingerprint` rounds every decision to 2 decimals (`strategies.py:51`), which would merge share values.
  - The decisions docstring says "nominal dollars" (`src/contracts/runs.py:24-27`).
- **Tail re-solve.** The top- and bottom-decile re-solve reuses the existing per-path Owl solve (`core._on_path` / `core._many`, `core.py:342-362`) on a subset of path indices.
  - The subset must be chosen by a statistic that does not depend on the strategy, so base and optimized runs stay paired.
  - Cost on 4 threads is about 0.13 s of wall time per Owl solve, with 1 to 2 solves per tail path. On a 100-path set that is about 3 to 5 s; on a 1000-path set, about 30 to 40 s (estimate).
- **Owl has no fixed-strategy mode.** Every Owl multi-path tool re-optimizes every path. Owl can pin Roth conversions but not withdrawals.
- **Parity.** The prototype covers the single-person tax core. The gaps:
  - Missing: couples, ACA, pensions and SPIA, the timeseries columns (other income, net investment, big-ticket items, QCD), tracked basis, and the five-year Roth rule.
  - Partial: state-tax details and HSA.
  - Effort (estimate): 1 to 1.5 weeks for full single-person parity, plus 4 to 6 days for couples, plus 3.5 to 5.5 days of integration (rules, tails, contract, records).
  - Working clients do not need parity: the adapter refuses them.

## 1. Seams

### 1.1 Simulator contract and SimulateResult

**What is there**

- `Simulator` Protocol, at `src/engines/base.py:65-75`:
  `simulate(self, plan, solution: OptimizeResult | None, market_set: MarketSet) -> SimulateResult`.
- The contract rules are in the docstring at `base.py:7-29`, and `ENGINE_CONTRACT_VERSION = "0.3.0"` is at `base.py:41`.
- `Engines` (`base.py:78-88`) has `version = f"{optimizer.version}+{simulator.version}"` and a `counterfactual` field.
- `SimulateResult` (`src/contracts/runs.py:41-52`) has these fields:
  - `plan_id`, `strategy_id`;
  - `metrics: dict[str, float]` (at least every metric);
  - `unfunded_rate: float = 0.0` (line 52).
- `Frozen` is `ConfigDict(frozen=True, extra="forbid")` (`src/contracts/common.py:6-13`).
- `OptimizeResult` (`runs.py:20-38`): `decisions` is a dict of named decisions, one value per plan year, "in nominal dollars" (docstring 24-27).

**Stays**

- The Protocol signature.
- `metrics` keys: the seven `METRICS` keys (`src/placeholders.py:49-105`).
- `CannotRepresent` and `OutOfScope` (`base.py:44-54`).

**Changes**

- *Form and tail-check fields.* Putting the form or the tail-check results on `SimulateResult` as typed fields is a contract change, because of `extra="forbid"`. It needs an `ENGINE_CONTRACT_VERSION` bump (`base.py:41`).
  - The alternative is extra keys inside `metrics`, which the contract allows.
  - But `harness/run.py:_check_simulation` (`src/harness/run.py:117-126`) checks only the `METRICS` subset, and compare and claims ignore unknown keys.
  - The stage-0 tests also require `metrics == PathOutcomes.figures` exactly (`tests/contract/test_counterfactual_contract.py:35-40`, `tests/test_owl.py:399-404`). So any extra key must also be in `figures`.
- *`unfunded_rate` becomes real.* Replay has paths where the policy cannot fund the need even with the fallback. Owl always returns 0.0 (`core.py:415`; docstring 38-42).
  - Once the value is above 0, the unfunded sentence in `src/explain/claims.py:219-233` appears.
  - Decide whether "unfunded" counts paths where the fallback had to fire, or only paths where all accounts together could not fund the need. The prototype's failure test is the second (`proto/replay.py:319`).
- *Decisions docstring.* `OptimizeResult.decisions` must allow unitless share decisions, so the "nominal dollars" docstring (`runs.py:24-27`) needs a rewrite. The type (named per-year values) stays.

### 1.2 OwlSimulator

**What is there**

- `OwlSimulator.simulate` (`src/engines/owl/__init__.py:122-145`, method at 126) works in this order:
  1. The strategy is `core.as_it_stands()` when `solution` is None, otherwise `strategy_from_optimize(solution)` (`src/counterfactual/strategies.py:90`).
  2. `bank = market.bank_for(market_set, core.horizon())`, run under the BASE scenario.
  3. It calls `core.simulate(strategy, scenario, bank, OWL_SIMULATOR_CARRY)` (line 137).
  4. `SolveFailed` is mapped to `CannotRepresent`.
- `OWL_SIMULATOR_CARRY = Carry(StrategyForm.COMMIT_AND_RECOURSE, 1)` (`__init__.py:151`).
- `OwlScenarioSimulator` (`__init__.py:228-238`) has `carry = OWL_SIMULATOR_CARRY` (231), and its `simulate_under` calls `core.simulate` (237).
- `OwlCounterfactualEngines` (`__init__.py:241-254`) and `owl_engines` (`__init__.py:257-271`). The version string at 260 is shared by the optimizer and the simulator.
- `_Cores` is an LRU of 8 keyed by `plan_version` (`__init__.py:60-79`). One `OwlCore` per plan, so the replay `Params` (built from the plan once) can be cached on the core.

**Stays**

- How the strategy is derived, the bank, the BASE scenario, the error mapping, and the `_Cores` cache.

**Changes**

- `OWL_SIMULATOR_CARRY` becomes the replay form, for example `Carry(StrategyForm.RULE, ...)` with a rule id, or a new `StrategyForm.REPLAY`. Both simulators read the same constant, so one edit moves both.
- The tail spec comes in. Either it lives in the carry, or it is a separate simulator setting fed into the cache key (see 1.6).
- A base withdrawal policy is needed. `core.as_it_stands()` (`core.py:257-263`) returns only zero `roth_conversion` decisions, with no withdrawals. Owl doesn't need withdrawals because it re-plans; replay does.
  - The prototype took the withdrawals of Owl's optimum with conversions pinned to zero (`proto/common.py:40-45`).
  - In the adapter, the cheapest equivalent is to build the base strategy from one settled Owl solve of the as-it-stands plan (conversions pinned at zero), through `core.strategy`. That is one extra Owl solve per plan.
- Option: register replay as its own simulator class (for example `OwlReplaySimulator`), selected in `src/bootstrap.py:44-55`, and keep the re-solving one for tail checks. That keeps a switch back to full Owl.

### 1.3 Counterfactual simulate_under, PathOutcomes, StrategyForm, Carry

**What is there**

- `workbench.simulate_under` (`src/counterfactual/workbench.py:166-`):
  - `carry = bench.simulator.carry` (175).
  - The run key (176-185) is: simulator.version, scenario_id, values_hash, `strategy.fingerprint` (182), `carry.key` (183), `bench.bank.fingerprint` (184).
  - The record gets `carry=carry.key` (194) and `market_set=bench.bank.fingerprint` (195).
- `PathOutcomes` (`src/counterfactual/engines.py:127-147`) is a frozen `@dataclass`, not a pydantic `Frozen`. Its fields:
  - `scenario_id`, `strategy_fingerprint`, `bank`, `draw_mode`;
  - `per_path` (keys success, spending, shortfall, net_to_heirs);
  - `figures`, `unfunded_rate`;
  - `per_path_better`.
- `SimulatorEngine` Protocol (`engines.py:150-157`): `carry` and `simulate_under`. Rule 6 of the engine rules (`engines.py:28-29`): every simulated figure is labelled with its form.
- `StrategyForm` (`strategies.py:20-26`): `SCHEDULE`, `COMMIT_AND_RECOURSE`, `RULE`.
- `Carry` (`strategies.py:62-82`):
  - `__post_init__` raises `NotImplementedError` for `RULE` (73-74).
  - `key` (79-82) is `"schedule"` or `"<form>:<committed_years>"`.
  - `OPTIMIZER_DEFAULT` (86); `SIMULATOR_DEFAULT = Carry(SCHEDULE)` (87).
- `Strategy.fingerprint` (`strategies.py:42-51`) rounds each value with `round(float(v), 2)` (51).
- Readers of `carry.key`:
  - card `ThreeRuns.carry` (`src/counterfactual/card.py:46-47`), `simulated_carry` (97-98), and the simulate_under calls with `sim_carry` (136-140);
  - regret: simulated layer carry (`src/counterfactual/regret.py:273`), optimizer layer (233), and the `LEVEL_METRICS` loop (260);
  - CLI: `src/cli.py:136` prints the optimizer form.

**Stays**

- The `simulate_under` flow, the `PathOutcomes` shape, `compare_paired` (`workbench.py:228`), and the card and regret wiring. All of them read `carry.key` generically.

**Changes**

- *Allow the rule form.* Allow `RULE` in `Carry`, carrying a rule id (for example `rule:shares-v1`). The key must name the rule version and the tail spec. `committed_years` has no meaning for a rule, so either a new field `rule: str` or a separate small dataclass.
- *Fingerprint.* Share decisions need finer rounding. Options:
  - 6 decimals for keys with a share prefix, keeping 2 for dollars;
  - storing shares in basis points.

  Changing the fingerprint changes every cache key. That is fine together with a version bump.
- *Tail results.* `PathOutcomes` can hold them as a new optional field without a contract bump, because it is an internal dataclass. Examples: indices, Owl-vs-replay figures on the tail paths, and per-path deltas.
- *Test.* The form label assertion `"commit_and_recourse:1"` in `tests/test_owl.py:415-423` changes with the form.

### 1.4 The seven figures

The metric names are those in `placeholders.METRICS` (`src/placeholders.py:49-105`; `MetricSpec` 35-45; `LEVEL_METRICS` 109). Owl's computation is in `core.simulate` (`core.py:364-416`) and `core._stress` (`core.py:418-458`).

**Shared definitions**

- `target`: `core.target()` (`core.py:320-331`).
  - For maxBequest cases, `netSpending` times the unit.
  - For maxSpending cases, the base plan's maximum first-year spending with no conversions (one Owl solve).
- Owl's per-path `spending` is a `maxSpending` solve on that path (`core.py:375-380`), with options from `_spending_options` (`core.py:335-337`): the bequest floor (or 0) and `withSSAges=None`.

| Metric | Owl definition (file:line) | Replay definition (`proto/replay.py`) | Seam note |
|---|---|---|---|
| `probability_of_success` | Mean of `spending >= target*(1-1e-6)` (`core.py:381`, 393) | A path is funded when every year's need is met within 1e-3 (`proto/replay.py:319`) | Pick one tolerance. Replay must also honour the maxSpending bequest floor. |
| `shortfall_severity` | Median over failing paths of `clip((target-spending)/target,0,1)` (`core.py:388`, 394) | Needs the per-path maximum sustainable spending: either a 16-step bisection (`proto/replay.py:372-382`) or the cheap 10-step version on failing paths only (`proto/followup.py:26-41`) | Bisection cost dominates replay time: 0.42 s cheap, 0.89 s full. |
| `sustainable_spending` | `quantile(spending, 0.10)` (`core.py:396`) | Same quantile of the bisected spending | Same as above. |
| `median_net_to_heirs` | Median of `heirs`; heirs = a `maxBequest` solve on funded paths, 0 on failing paths (`core.py:382-387`, 397). Options from `_bequest_options` (`core.py:339-340`). | After-tax estate of the fixed policy, with `nu` on tax-deferred and HSA (`proto/replay.py:349`) | The meaning differs: Owl maximizes the bequest with hindsight, while replay reports what the policy leaves. Verified out of sample: replay runs 20 to 22% lower. |
| `healthcare_risk` | Base rate on the first k paths minus the rate under a case rebuilt with `medical_inflation_excess + 0.02` (`core.py:446-451`, 455) | `med_excess * 1.02^n` (`proto/replay.py:408-410`) | Mismatch; see 5.2. |
| `early_retirement_risk` | Same, with `rates[:, :10, 0] += -0.05` (`core.py:442-443`, 456) | Same path edit | `k = min(n, max(10, n//4))` (`core.py:432`) |
| `inflation_risk` | Same, with `rates[:, :, 3] += 0.02` (`core.py:444-445`, 457) | Same path edit | Same k. |

The stress metric specs are at `placeholders.py:80-103`. Downstream readers of the figures:

- weakness rules use success and shortfall (`src/weaknesses/stub.py:42`, `:50`);
- the path-count disclosure is in `src/explain/claims.py:235-247`.

A fixed policy is more pessimistic than Owl. Verified optimized success was 0.645 for replay against 0.675 for Owl, with 6 paths funded by Owl only. So weakness thresholds may fire more often under replay.

### 1.5 How the simulator form is recorded

**What is there**

- *Single run.* `harness/run.py:_simulate` (`src/harness/run.py:92-115`) builds a harness `RunRecord` (`src/contracts/runs.py:55-69`) with these fields:
  - `kind`, `subject`;
  - `input_hash`, which hashes the plan, the solution, the market-set name and the seed (105-110);
  - `version = simulator.version` (111);
  - `market_set`, `seed`.

  There is no form field. The version string is the only label of the form.
- *Counterfactual.* `records.RunRecord` (`src/counterfactual/records.py:26-44`) has a `carry` field, filled with `carry.key` (`workbench.py:194`).
- *Claims.* `src/explain/claims.py` discloses the path count (235-247) but not the form.

**Changes**

- Give the single-run record a form label. Either add a field (contract bump) or keep it in the version string, for example `owl-2026.11.19+adapter3+replay-shares1`.
- Feed any advisor-chosen tail spec into `input_hash` or `version`, so cached single runs do not mix.
- Add a claim sentence naming the form, for example "figures replay a fixed proportional policy; the top and bottom decile were re-solved with Owl".

### 1.6 Cache key and ADAPTER_VERSION

**What is there**

- `ADAPTER_VERSION = "2"` (`src/engines/owl/__init__.py:47`; comment: "Bump it with any such change"). `OWL_VERSION_PIN` is at 44.
- The version string is `f"owl-{_owl_version()}+adapter{ADAPTER_VERSION}"` (`__init__.py:260`). The optimizer and the simulator share it.
- Counterfactual cache:
  - `records.run` builds `full_key = (kind, plan_version, *key)` (`records.py:101`), and the run id is a sha1 of that (107).
  - `RunKind = Literal["solve", "evaluate_fixed", "sensitivities", "simulate"]` (`records.py:22`).
  - The key parts come from `workbench.py:176-185`.
- Harness cache: `input_hash` + `version` (`harness/run.py:105-111`).

**Changes**

- Give the simulator its own version (for example `...+replay1`) so the optimizer version stays stable, or bump `ADAPTER_VERSION` to the next number (`"3"` is now the planning-date pin and `"4"` the spending-need fallback). `Engines.version` (`base.py:78-88`) joins both parts in either case.
- The tail re-solve key can go either way:
  - inside the simulate key, through `carry.key` or an extra key element: tail fraction, ranking statistic id;
  - or as a new `RunKind` `"tail_resolve"` (`records.py:22`), with the key (scenario_id, values_hash, strategy fingerprint, bank fingerprint, tail spec, ranking statistic). Then replay runs stay cached when the advisor toggles tails.

### 1.7 Tail re-solve seam

**What is there**

- `core._on_path` (`core.py:342-356`) deepcopies the template, sets `tau_kn = rates[:N].T` and `gamma_n = gen_gamma_n(...)` (`owl/rates.py:86-103`), resets `_adjustedParameters`, and solves.
- `core._many` (`core.py:358-362`) maps over a `ThreadPool` of `min(8, cpu)` workers.
- `core.simulate` already runs `maxSpending` on every path, then `maxBequest` on funded paths. Restricting it to an index subset is a small change: pass `rates[idx]`.

**Selection**

- Rank the paths once per bank by a statistic that does not depend on the strategy. Candidates:
  - the real cumulative return of the plan's own initial allocation over the first 10 years (sequence risk);
  - the real terminal wealth of a no-withdrawal reference portfolio;
  - the base plan's replay outcome, computed once and reused for every strategy.
- Ranking by each strategy's own replay outcome would select different paths for the base and optimized runs, and break `compare_paired` (`workbench.py:228`).

**Output**

- Re-solve the bottom and top 10% indices with Owl commit-and-recourse (the current `core.simulate` path).
- Report, on those paths, replay vs Owl for success, spending and heirs. The gap is the cost of holding a fixed policy at the margins: the bottom tail shows the risk, the top tail shows the upside given up.

**Cost (estimate)**

- Basis: 0.13 s of wall time per Owl solve on a 4-thread pool (31 s for about 235 solves); 0.356 s for one solve alone (`speed_verified.md` "GROUP replay").
- Per tail path: 1 `maxSpending` solve, plus 1 `maxBequest` solve if funded.

| Paths in set | Tail paths | Owl solves | Wall time, 4 threads (estimate) |
|---|---|---|---|
| 100 (`owl-mc-v0`) | 20 | about 20 to 30 | 3 to 5 s |
| 1000 (`loop-v0`) | 200 | about 250 to 300 | 30 to 40 s |

- These costs are per strategy, per scenario. A card runs three strategies, and a stress applied to tails multiplies the count again.

**Advisor-chosen shocks**

- They are already addressable by scenario id: `simulate_under(..., scenario_id)`, and the CLI `--scenario` / `--matrix` (`src/cli.py:241-246`, validated at 98-100).
- The tail option can ride on the same call, as a setting per request. Default off: replay only.

**Market set**

- Owl defaults to `owl-mc-v0` (100 paths, seed 1001) because every path is a solve (`src/config.py:45-48`, `:86`; `src/placeholders.py:24-32`).
- A replay simulator can afford `loop-v0` (1000 paths). The switch is at `config.py:86`. Replay cost at 1000 paths was not measured.

## 2. Policy inputs: fields of a solved Owl Plan

**Units.** Owl's LP variables are nominal dollars. `gamma_n` is the cumulative inflation at the start of each year: shape (N_n+1), `gamma_0 = 1`. Reported bequest figures are divided by `gamma_n[-1]` (today's dollars).

**Dimensions** (`owl/plan.py:456-460`):

- `N_i` people;
- `N_j = 4` accounts: taxable, tax_deferred, tax_free, hsa (`src/engines/owl/core.py:73`);
- `N_k = 4` asset classes: S&P 500, Baa, T-notes, cash;
- `N_t = 7` brackets;
- `N_irmaa = 6`;
- `N_p = 3` LTCG bands;
- `N_n` years (505).

Results are extracted in `_aggregateResults` (`owl/plan.py:7590-7822`). Parameters are set in `_adjustParameters` (`owl/plan.py:2810-2933`).

### Decision variables (nominal)

| Field | Shape | Units | Where |
|---|---|---|---|
| `b_ijn` | (N_i, N_j, N_n+1) | nominal, start of year | `plan.py:7606-7623` (block `b`, offset map 2936-3019) |
| `b_ijkn` | (N_i, N_j, N_k, N_n+1) | nominal, by asset class | `plan.py:7606-7623` |
| `w_ijn` | (N_i, N_j, N_n) | nominal withdrawals, net of surplus round trips (`_netSurplusRoundTrip` 6014-6042) | `plan.py:7606-7623` |
| `w_ijn_lp` | (N_i, N_j, N_n) | nominal, before netting | `plan.py:7753` |
| `x_in` | (N_i, N_n) | nominal Roth conversions | `plan.py:7606-7623` |
| `d_in` | (N_i, N_n) | nominal surplus deposits to taxable | `plan.py:7606-7623` |
| `g_n` | (N_n) | nominal net spending | `plan.py:7606-7623` |
| `f_tn` | (N_t, N_n) | nominal ordinary income per bracket | `plan.py:7606-7623` |
| `e_n` | (N_n) | nominal deduction used | `plan.py:7606-7623` |
| `s_n` | (N_n) | nominal surplus | `plan.py:7606-7623` |
| `m_n`, `maca` | (N_n) | nominal Medicare and ACA costs. `m` is pinned to 0 in loop mode (4661-4679), and the costs come from `_computeNLstuff` (7557, 7574). Properties: `aca_costs_n` 7825, `medicare_n` 7830-7838. | `plan.py:7606-7623` |

### Derived results (nominal)

| Field | Shape | Units | Where |
|---|---|---|---|
| `G_n` | (N_n) | nominal taxable ordinary income | `plan.py:7635` |
| `Q_n` | (N_n) | nominal qualified dividends + LTCG | `plan.py:7638-7648` |
| `q_pn` | (3, N_n) | nominal LTCG per rate band | `plan.py:7650` |
| `U_n` | (N_n) | nominal NIIT | `plan.py:7651` |
| `MAGI_n` | (N_n) | nominal | `plan.py:7674-7681` |
| `MAGI_aca_n` | (N_n) | nominal | `plan.py:7691` |
| `I_n` | (N_n) | nominal net investment income | `plan.py:7694-7699` |
| state tax | (N_n) | nominal | `plan.py:7706-7715` |
| `T_n`, `P_n` | (N_n) | nominal federal tax, 10% penalty | `plan.py:7717-7724` |
| `rmd_in`, `dist_in`, `qcd_rmd_in` | (N_i, N_n) | nominal required, extra and QCD parts of tax-deferred withdrawals | `plan.py:7761-7764` |
| `sources_in`, `savings_in` | dicts of (N_i, N_n) | nominal | `plan.py:7780-7809` |
| `partialBequest`, `bequest` | scalar or (N_n) | nominal; reported in today's dollars | `plan.py:7726-7750`, `7811-7818` |
| `basis` | scalar | spending basis | `plan.py:7820` |
| `xnet` | scalar | `1 - oppCostX/100`; exists only after `solve` | `plan.py:5456` |

### Parameters and schedules

| Field | Shape | Units | Where |
|---|---|---|---|
| `gamma_n` | (N_n+1) | cumulative inflation factor | `owl/rates.py:86-103` |
| `sigmaBar_n`, `theta_tn`, `Delta_tn` | (N_n), (N_t,N_n), (N_t,N_n) | today's dollars (unindexed), rates | `plan.py:2818-2820`; `owl/tax_federal.py:1051-1112` |
| `DeltaBar_tn` | (N_t, N_n) | nominal (`Delta * gamma`) | `plan.py:2840` |
| `zeta_in` / `zetaBar_in` | (N_i, N_n) | today's dollars / nominal | `plan.py:1403-1453`, `2845` |
| `pi_in` / `piBar_in` | (N_i, N_n) | today's dollars if indexed, else nominal / nominal | `plan.py:1211-1259`, `2851-2862`; `owl/pension.py:87-132` |
| `xi_n` | (N_n) | unitless spending profile | `plan.py:1530-1559`; `owl/spending.py:26-74` |
| `rho_in` | (N_i, N_n) | RMD divisor fractions | `plan.py:674`; `tax_federal.py:1221-1275` |
| `Psi_n` | (N_n) | SS taxable fraction, from the loop | `plan.py:7500-7519` |
| `prevMAGI` | (2) | nominal, used for the IRMAA lag | `plan.py:650`, `5475-5477` |
| `mu` | scalar | dividend yield (0.0172) | `plan.py:532` |
| `nu` | scalar | heirs' tax rate (0.30) | `plan.py:536` |
| `chi` | scalar | survivor spending fraction | `plan.py:531` |
| `phi_j` | (N_j) | beneficiary fractions | `plan.py:544` |
| `eta` | scalar | spousal surplus split | `plan.py:542` |
| IRMAA thresholds | (N_irmaa, N_n) | indexed, except the top tier, which is frozen in nominal terms until 2028 | `tax_federal.py:55-63`, `383-394` |

### Ratios a rule can be built from

All of these are per year:

| Ratio | Formula | Note |
|---|---|---|
| Withdrawal share | `w_ijn / b_ijn[:, :, :N]` | Use `w_ijn_lp` if round-trip netting must be kept. |
| Account mix of the need | `w_ijn / w_ijn.sum(j)` | |
| Conversion share | `x_in / b_ijn[:, 1, :N]` | |
| Bracket-fill target (conversions) | `t* = max{t : f_tn > 0}` and `f_{t*,n} / DeltaBar_{t*,n}` | Or the real taxable-income level `(sum_{t<t*} DeltaBar_tn + f_{t*,n}) / gamma_n`. |
| Deduction use | `e_n / sigmaBar_n` | |
| Real spending | `g_n / gamma_n[:N]` | |
| IRMAA headroom | IRMAA thresholds minus `MAGI_{n-2}` | |
| Forced vs voluntary tax-deferred | `rmd_in` vs `dist_in` | |
| LTCG band use | `q_pn` | |

### Candidate rule forms and what each needs

1. **Real-dollar schedule.** This is the prototype: amounts times `gamma_path/gamma_plan` (`proto/replay.py:263`, `288`), plus a fallback (order 0,1,2, `GROSS_UP 1.25`, 296-315). It overdraws on bad paths, so the fallback carries those paths.
2. **Balance shares.** Withdrawal and conversion as shares of the start-of-year balance. Never overdraws, scales with path wealth. Spending is a fixed real need, so a closure is still needed: draw the remaining need by the plan's account mix and deposit any surplus to taxable (`plan.py:3782-3810`).
3. **Tax-target rules.** Conversions fill to the plan's real bracket level. Withdrawals meet the need by the plan's account mix. Adapts to RMD and inflation paths.

All three need, as `OptimizeResult.decisions` keys exported in `core.strategy` (`core.py:245-255`):

- the existing nominal `roth_conversion:{name}` and `withdrawal:{account}:{name}`;
- new keys such as `withdrawal_share:{account}:{name}`, `conversion_share:{name}` and `conversion_bracket:{name}`.

`core.pins` (`core.py:268-301`) reads only `roth_conversion:*`, so Owl's pins are unaffected and the tail re-solve still pins first-year conversions.

**Edge cases**

- A share is undefined where `b = 0`: define it as 0 and let the closure fund the need.
- Scenarios that lengthen the horizon (`longer_life`) need decisions past the plan's last year. `pins` holds zero beyond the strategy's length (`core.py:291-294`). For shares, either repeat the last year or use a terminal rule.

## 3. Parity inventory: Owl model vs `proto/replay.py`

**Status values**

- covered: replay matches Owl's arithmetic for the single-person case.
- partial: some pieces are missing.
- missing: not modelled; `params_from_plan` asserts it is absent (`proto/replay.py:77-166`, asserts at 79-84, 105, 120-121).

All effort figures are estimates for one engineer, including a parity test against Owl on fixed paths.

**Prototype anchors**

- `params_from_plan`: `proto/replay.py:77-166`.
- `year_taxes`: 176-244.
- `replay`: 247-364.
- Estate: 349.
- Indexing: brackets, standard deduction and LTCG thresholds scale with the path's gamma. The statutory nominal items are not scaled: NIIT thresholds, SS thresholds, senior-bonus threshold and amount.

| # | Owl piece | Owl source | replay.py | Status | Effort (estimate) |
|---|---|---|---|---|---|
| 1 | Federal brackets and indexing (OBBBA and pre-TCJA tables, `DeltaBar = Delta*gamma`) | `tax_federal.py:47-52`, `95-103`, `1051-1112`; `plan.py:2840`, `3096-3099` | `taxParams` at gamma 1 (86), `_bracket_tax` 169-173, brackets 197 | covered | 0 |
| 2 | Standard deduction, 65+ extra, senior bonus ($6,000, unindexed 75k/150k phase-out) | `tax_federal.py:107`, `110`, `266-268`, `1115-1137`; `plan.py:3101-3117` | `seniorBonusSchedule` 87, 192 | covered | 1 h (tests) |
| 3 | OBBBA expiry (`obbba_expiration_year`; bonus expiry 2028) | `plan.py:492`, `496`; `tax_federal.py:44`; `src/engines/owl/case.py:217-254` | Comes through `taxParams` of the plan `Params` was built from | covered for the plan's year. Per-scenario `Params` needed for `tax_cuts_expire_early`. | 1 h |
| 4 | LTCG and qualified-dividend stacking on the unused deduction (`capGainRates * gamma`) | `tax_federal.py:116-121`; `plan.py:4186-4300` | 198-203 | covered | 0 |
| 5 | NIIT (200k/250k, unindexed) | `tax_federal.py:243-244`, `1180-1193`; `plan.py:7551` | 204 | covered without the net-investment column | 0.5 h (with item 18) |
| 6 | SS taxability (25k/34k, 32k/44k unindexed; Psi damping 0.3) | `tax_federal.py:273-279`, `284-347`; `plan.py:7500-7519` | 184-189, exact per path, no damping needed | covered for singles | part of couples |
| 7 | State tax (conformity, SS exclusion, pension exemption, PA/MS conversion exclusion, `dl` deduction slack, credit cap, retirement-exemption income cap) | `plan.py:1984`, `2043`, `2825-2836`, `3119-3217`, `5503-5519` | `st_schedule` at gamma 1 and 2, linearized as a + b(γ−1), 91-108, 207-225 | partial: pension exemption, pension eligibility and the `dl` slack are missing; linearization not validated | 3-4 h, plus 2-4 h to validate the linearization |
| 8 | Medicare B/D, IRMAA with two-year MAGI lag, top tier frozen until 2028, `medical_n = gamma*(1+excess)^n`, months in the first year | `tax_federal.py:55-78`, `350-434`, `445-500`, `578-615`; `plan.py:1909-1937`, `4661-4679`, `7557` | 118, 155-160, 228-242; `magi2` lag 294 (zeros for n < 2) | covered for singles. `previousMAGIs` (the lag starts at zero) and the Part D base premium (asserted None/0 at 120) are missing. | 1 h; couples part of item 15 |
| 9 | ACA (SLCSP, FPL, coverage, subsidy) | `tax_federal.py:183-236`, `628-828`; `plan.py:546-547`, `1939-1982`, `2922-2928`, `7574` | slcsp asserted 0 (121) | missing | 1-1.5 d |
| 10 | RMD (start age 70/72/73/75 by birth year; Table II when the spouse is more than 10 years younger; QCD offsets) | `tax_federal.py:1221-1275`; `plan.py:3069-3093`, `7761-7764` | `rho` from the solved plan; floor at 292 | covered; QCD offset missing | with item 18 |
| 11 | HSA (medical cap on withdrawals; `nu` at death) | `plan.py:1885-1907`, `3524-3536` | estate applies `nu` to HSA (349); the fallback never draws HSA | partial | 3-4 h |
| 12 | Taxable basis and gain fraction (tracked basis, step-up at first death; legacy `max(0, tau_prev - mu)`) | `plan.py:5998-6012`, `6101-6158` | legacy `cgr` 267-268; `gain_fraction_in` asserted None (84) | covered (legacy); tracked basis missing | 4-6 h |
| 13 | Dividends and interest (`mu`; `fak` positive bond/note/cash returns as ordinary income) | `plan.py:532`, `3930-3973` | `fak` 266, `cgr` 267 | covered | 0 |
| 14 | Spending profile (`xi_n`, flat or smile) | `owl/spending.py:26-74`; `plan.py:1530-1559` | `xi` from the plan | covered | 0 |
| 15 | Couples (filing-status switch, first-death transfer with `phi_j`, survivor SS, `chi`, `eta`, per-person accounts and RMDs) | `plan.py:519-525`, `531`, `542-544`, `3813-3859`; `tax_federal.py:1169-1177` | asserted single (79) | missing | 4-6 d |
| 16 | Pensions (indexed flag, survivor fraction) | `owl/pension.py:87-132`; `plan.py:1211-1259`, `2851-2862` | asserted none (105) | missing | 2-3 h |
| 16b | SPIA (premium, payout) | `plan.py:2864-2900`, `3813-3859` | asserted none (81-82) | missing | 2-3 h |
| 17 | 10% penalty on tax-deferred before 59½ (`n595`) | `plan.py:511`, `3861-3918` | 205 | covered | 0 |
| 18 | Other income (negative = deduction), net investment income, big-ticket items (Lambda), QCD | `plan.py:515`, `596-609`, `2415-2480`, `3861-3918` | asserted zero (81-82) | missing | 1 d |
| 19 | Heirs' rates and liquidation (`nu` 0.30 on tax-deferred/HSA, liquidation rates, partial bequest) | `plan.py:536-538`, `7726-7750`, `7811-7818`, `3745-3768` | 349 | covered. Liquidation n/a (fixed assets refused). The meaning differs (see 1.4). | 0 |
| 20 | Five-year Roth rule (maturation) and the pre-59½ Roth basis limit | `plan.py:3229-3294`, `3297-3330` | none | missing | 0.5-1 d |
| 21 | Surplus deposits to taxable (and spousal split `eta`) | `plan.py:3782-3810` | carryover 337-346 | covered for singles | 0 |
| 22 | maxSpending bequest floor in the success test | `core.py:335-337`; `plan.py:3745-3768` | none | missing | 1 h |
| 23 | `minTaxableBalance` safety net | `plan.py:3492-3509`; `case.py:96-106` | none | missing | 1 h |
| 24 | `withMedicare` "none" and numeric `withSSTaxability` (fixed Psi) | `plan.py:5827-5858`; `case.py:96-106` | none | missing | 1 h |
| 25 | Success tolerance (Owl 1e-6 relative on spending; replay 1e-3 on yearly need) | `core.py:381`; `proto/replay.py:319` | n/a | decision needed | 0.5 h |
| 26 | Params for an unsolved scenario plan (`longer_life`: N, rho, xi and Medicare months change; others change taxParams, zeta, medical) | `plan.py:2810-2933`; `case.py:217-254` | `params_from_plan` needs a solved plan for `x_plan`, `w_plan`, `gamma_plan`, rho (161-165) | missing | 2-4 h |
| 27 | Healthcare stress parity (see 5.2) | `core.py:446-451` | 408-410 | mismatch | 1-2 h |

**Not applicable through the adapter** (refused upstream, so no parity work):

- start-date back-projection: the start date is forced to 01-01 (`case.py:352-374`);
- wages, payroll tax and the earnings test: working columns are `OutOfScope` (`case.py:107-112`, `406-416`);
- fixed assets and debts;
- `taxable_first` ordering (`case.py:80`);
- HFP (`case.py:288-290`);
- `spendingSlack` (`case.py:307-311`);
- the mixed-integer optimize modes (`case.py:91-93`).

**Totals (estimate)**

| Block | Effort (estimate) |
|---|---|
| Single-person parity (items 3, 5, 7-12, 16, 16b, 18, 20, 22-27) | 5.5 to 8 days, about 1 to 1.5 weeks; consistent with `speed_verified.md` |
| Couples | 4 to 6 days |
| Integration (rule export, `Carry`/fingerprint, replay in `core.simulate`, stage-0 tests, tail re-solve, records/claims, version bump) | 3.5 to 5.5 days |

**Verification bed.** `scratchpad/perf/damping/verify/vcases.py` already holds single and couple cases:

- singles: demo, aca12, CA, widow72_FL, modest_single, torpedo_single (TX), late_claim_62_70, other_inc_single;
- couples: age_gap_couple, pension_couple.

These can serve as the parity bed.

## 4. Owl's multi-path tools

**Every Owl multi-path tool re-optimizes every path:**

| Tool | Entry point | Per-path work |
|---|---|---|
| Historical range | `plan.runHistoricalRange` (`plan.py:5096-5124`) → `stresstests.run_historical_range` (`owl/stresstests.py:1308-1417`) | `setRates` + `solve` for every start year (1382-1383) |
| Monte Carlo | `plan.runMC` (`plan.py:5128-5129`) → `stresstests.run_mc` (1452-1510) | `regenRates` + `solve` per path (1488-1489) |
| Stochastic spending | `plan.runStochasticSpending` (`plan.py:5133-5161`) | Solves every scenario to get its basis, then a small recourse LP (`_stochastic_lp`, `stresstests.py:131`). This finds one committed first-year spending `g*`. Non-anticipativity is imposed only on year 1 (`owl/MODELING_CAPABILITIES.md:40`). |
| Conversion regret | `plan.runConversionRegret` (`plan.py:5165-5205`) → `stresstests.py:712-760` | Phase B re-solves each path with the first-year conversion pinned (solves at 573, 595) |
| Frontiers | `plan.py:5209-5309` | Base solve at `stresstests.py:1881` |
| Scenario worker | `stresstests._scenario_worker` (82-123) | `p.solve("maxSpending")` (119) |

The adapter's own simulate is the same pattern: `core._on_path` / `core._many` (`core.py:342-362`), described in the module docstring (`core.py:32-37`) as "commit and recourse with hindsight".

**No fixed or rule-based evaluation mode exists:**

- *Only conversions can be pinned.* Through `rothXfixed_in` / `myRothX_in` (`plan.py:611-615`; constraints 3466-3489, inside the conversion block 3385-3489).
- *Withdrawals cannot be pinned.* They have only the upper bound `w <= b`, with QCD consuming capacity (`plan.py:3512-3522`).
  - The prototype pinned them by monkeypatching `Plan._add_withdrawal_limits` (`proto/owl_eval.py:14-33`).
  - Fully pinned Owl with the fallback decisions rejected 10 to 12 paths as infeasible (`speed_verified.md` "GROUP replay"). So pinned Owl cannot stand in for the replay.
- *`withdrawalOrder` `taxable_first` is still an optimization.* A MIP (`plan.py:3654-3717`), refused by the adapter (`case.py:80`).
- *The assistant's `compare_to_baseline`* (`owl/assistant/tools.py:2530-2579`) compares against restricted re-optimizations, not replays.
- *The SC loop* (`MODELING_CAPABILITIES.md:44`; `plan.py:6160-6500`) is per solve and fixes:
  - Psi, damped by `_PSI_DAMP` 0.3 (`plan.py:116`);
  - NIIT, LTCG room, IRMAA, ACA, the senior bonus and the gain fraction.

  Loop constants: `MAX_ITERATIONS` 29 (118), `ABS_TOL` 100 (121), `REL_TOL` 5e-5 (122), `GAP` 1e-4 (115). Replay computes these exactly per path in its own fixed-point loop: `MAX_INNER` 12, tolerance 0.5, `proto/replay.py:296-315`.

The `evaluate_fixed` path in the adapter (`src/engines/owl/__init__.py:179-190`) is a re-optimization with conversions pinned (`OwlScenarioOptimizer.exact = False`). It is not a replay.

## 5. Shocks

### 5.1 Scenario library

Source: `src/engines/owl/market.py:52-123`, `LIBRARY_VERSION = "owl-placeholder-0"` at 29.

**Assumptions** (57-67):

| Assumption | Default | Step |
|---|---|---|
| `return_sp500` | 0.060 | 0.01 |
| `return_bonds_baa` | 0.040 | 0.01 |
| `return_tnotes` | 0.033 | 0.01 |
| `inflation` | 0.028 | 0.005 |
| `volatility_scale` | 1.0 | none (no cost class) |
| `ss_benefit_cut` | 0 | 0.05 |
| `ss_cut_year` | 2034 | |
| `obbba_expiration_year` | 2032 | |
| `medical_inflation_excess` | 0 | 0.01 |
| `life_expectancy_shift` | 0 | 1 |

**Market and resolution plumbing**

- Series order: S&P 500, Baa, T-notes, inflation (27). The cash class earns inflation.
- The bank covers the horizon + `EXTRA_YEARS = 10` (32). `LOWER_BOUNDS` (34), `history` (38).
- `bank_for` (126-130); `paths` (133-152).
- `ShockBank` draw modes: parametric (`src/counterfactual/shocks.py:108-118`), resampled (120-134); fingerprint 64-79.
- Scenario resolution: `src/counterfactual/scenarios.py:147-160`; `values_hash` 91-102.

**What each scenario does to a replay**

| id | Line | What it changes | Replay needs |
|---|---|---|---|
| `lower_returns` | 71 | S&P −0.01, Baa −0.005, T-notes −0.005 (means) | Paths, plus the plan's planning means. Re-derive the plan schedule only if the strategy is rebuilt under the scenario. |
| `higher_inflation` | 81 | inflation +0.01 | Paths (gamma per path). Unindexed thresholds bite harder; replay already indexes per path. |
| `social_security_cut` | 87 | `ss_benefit_cut` 0.23 from 2034 | Params rebuild (`zeta_in` trim; `case.py:217-254`) |
| `longer_life` | 93 | `life_expectancy_shift` +3 years | Params rebuild: N, rho, xi, Medicare months. Decisions must be extended past the plan horizon (2, edge cases). |
| `tax_cuts_expire_early` | 99 | `obbba_expiration_year` 2028 | Params rebuild (`taxParams`) |
| `faster_healthcare_costs` | 105 | `medical_inflation_excess` 0.02 | Params rebuild: `med_excess`, plus ACA and other medical once those are modelled |
| `higher_volatility` | 111 | `volatility_scale` 1.25 | Paths only |
| `resampled_history` | 117 | `draw_mode` "resampled" | Paths only |

**Advisor-chosen shocks with tails.** Any of these ids can be paired with the tail re-solve:

- The replay runs all paths under the scenario.
- Owl re-solves the scenario's top and bottom deciles. Rank on the scenario's own bank, by the same strategy-independent statistic.
- Cost is per scenario, per strategy (see 1.7).

### 5.2 The three stress tests in core.py

Source: `core._stress`, `src/engines/owl/core.py:418-458`. Constants at 88-92.

**Mechanics**

- Each runs on the first `k = min(n, max(10, n//4))` paths (432), with `maxSpending` per path (438-440).
- Each risk = the base success rate on those k paths (`success[:k].mean()`, 453) minus the stressed rate.

| Metric | Shock | Line |
|---|---|---|
| `early_retirement_risk` | `EARLY_SHOCK = -0.05` added to S&P 500 returns in each of the first `EARLY_YEARS = 10` years | 442-443, 456 |
| `inflation_risk` | `INFLATION_SHOCK = 0.02` added to inflation every year | 444-445, 457 |
| `healthcare_risk` | `HEALTHCARE_SHOCK = 0.02` added to `medical_inflation_excess`; the case is rebuilt (`self.case.build(stressed)`) and re-pinned | 446-451, 455 |

**Replay notes**

- The early and inflation stresses are path edits. They carry over unchanged to a vectorized replay: one extra replay pass each, plus bisection.
- The healthcare stress does not match:
  - Owl rebuilds the case, so `_medical_n` becomes `gamma*(1+e+0.02)^n` (`plan.py:1934-1937`). That also scales ACA and `other_medical_k` (568).
  - The prototype multiplies its Medicare factor by `1.02^n` (`proto/replay.py:408-410`).
  - The verified base healthcare risk was 0.20 for replay against 0.04 for Owl. The share of that gap due to the formula, as opposed to the fixed policy not adapting conversions to higher IRMAA costs, was not isolated.
- `healthcare_risk` overlaps with the `faster_healthcare_costs` scenario. That is why stress metrics are kept off the card and matrix: `MetricSpec.kind` "stress" (`placeholders.py:42-45`); `LEVEL_METRICS` (109). A replay keeps that split.
