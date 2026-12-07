export const meta = {
  name: 'broad-shares-rule-run',
  description: 'Broad run of the shares rule with guardrails (no re-solve logic) across single-retiree persona records, existing cases and scenarios: failure rates, causes, guardrail invocation counts',
  phases: [
    { title: 'Build', detail: 'persona-record converter; replay with HSA cap, guardrail counters and ablations' },
    { title: 'Run', detail: 'replay grid plus Owl per-path truth for evaluation only' },
    { title: 'Analyze', detail: 'failure rates and causes; guardrail invocations by spec and scenario' },
    { title: 'Verify', detail: 'independent number check and implementation audit' },
    { title: 'Finalize', detail: 'apply confirmed findings, re-run what they affect' },
  ],
}

const S = args.scratch
const B = `${S}/replay_scope/broad`
const PY = `${S}/integrate/.venv/bin/python`

const COMMON = `
CONTEXT (read this first; it is the only briefing you get)
- Scratch root S = ${S}. Work ONLY under ${B} (create it). The git worktree ${S}/integrate (branch claude/counterfactual-single-run) is READ ONLY: never edit, commit or push it. Never touch /home/user/analyst-agent.
- Python: ${PY}. Always export ANALYST_AGENT_ENGINES=owl. Heavy CPU work must hold the shared lock: \`flock ${S}/perf/cpu.lock <cmd>\` (another agent may be running). Owl is owlplanner 2026.11.19 with HiGHS.
- What exists (read the code, do not trust this summary blindly):
  * ${S}/replay_scope/rules_hsa/ : the replay prototype. rules.py holds the rule R7 (function rule_R7) and the year loop (the function containing \`for n in range(N)\`), replay_base.py the tax arithmetic (year_taxes) and Params read from a solved Owl plan, cases.py the Setup/case loader (uses ${S}/perf/damping/verify/vcases.py) and rule_params_for, evaluate.py the comparison against saved Owl truth, truth.py the Owl per-path ground-truth runner, probe.py / probe_rmd.py instrumentation examples, compare.py. ORDER in rules.py is already (0,1,3,2): shortfall top-up from taxable, then pre-tax, then HSA, then Roth (Roth last, the owner's choice).
  * ${S}/replay_scope/scope/e2e.py : end-to-end pipeline incl. scenario handling (social_security_cut by swapping in the scenario's Social Security amounts, higher_inflation via the bank) and \`--truth\` (OwlCore.simulate on every path). IGNORE its band/window/tail re-solve logic; reuse only its scenario and truth plumbing.
  * ${S}/perf/damping/verify/vpatch.py : env CFG=today|F03 selects Owl as committed vs the "safe set" speed patch (warm start, relTol 1e-3, 4-process pool, damping 0.3). F03 moves path answers by <=0.09% but can flip a path within ~0.1% of the need.
  * ${S}/replay_scope/scope.md : the scope (sections 2.2 rule definition and guarantee, 2.6 failure modes, 7 parity table). ${S}/replay_scope/rules/report.md and ${S}/replay_scope/verify_rules/verification.md : earlier measurements.
  * Owl scenario library: ${S}/integrate/src/analyst_agent/engines/owl/market.py (owl_library): lower_returns, higher_inflation, social_security_cut, longer_life, tax_cuts_expire_early, faster_healthcare_costs, higher_volatility, resampled_history. Adapter: ${S}/integrate/src/analyst_agent/engines/owl/{case.py,core.py,__init__.py}. Owl source: ${S}/integrate/.venv/lib/python3.13/site-packages/owlplanner/plan.py (HSA medical cap: _add_hsa_medical_cap near line 3524; config schema ${S}/integrate/.venv/lib/python3.13/site-packages/owlplanner/config/schema.py has savings_assets.hsa_savings_balances and optimization_parameters.other_medical_expenses).
  * Persona specs: ${S}/integrate/benchmark/ranges/ (README.md, manifest.csv, retirees.py, specs/<ID>_record_params.yaml), sampler ${S}/integrate/benchmark/mccheck_lite/sampler.py: sample(params, n, seed). Field meanings: ${S}/integrate/benchmark/skills/retirement-scenario-synth/ (references). \`python -m benchmark.ranges.retirees\` (run from ${S}/integrate) lists 18 in-scope retiree specs; only BU-1, BU-2, BU-3, BU-5, IV-4, SR-4 are single people; the other 12 (BR-7, BU-4, IV-1/2/3/5/7, SR-1/2/3/5/7) are married.
- THE RULE UNDER TEST ("shares with guardrails"): from Owl's one solve of the plan at mean rates, per year n: conversion share fx_n, withdrawal shares fw_jn, planned ordinary income OBar_n. Each path, each year, using only start-of-year information: (1) shares applied to the path's balances (conversion capped at the plan's xmax); (2) RMD floor on the pre-tax withdrawal; (3) income cap: pre-tax outflow cut so ordinary income <= OBar_n x s_n (s_n = path price level / plan price level), conversions cut first, never below the RMD; (4) shortfall top-up taxable -> pre-tax -> HSA -> Roth; (5) surplus deposited to taxable. Base plan: same rule from Owl's solve with zero conversions pinned in every year.
- HARD SCOPE LIMIT FROM THE OWNER: do NOT build, test or propose any path-level Owl re-solve logic (no band, no rank windows, no tail re-solves, no re-planning triggers). Owl per-path truth (OwlCore.simulate on every path, unchanged) is used ONLY as an evaluation yardstick to tell whether a rule failure is caused by the markets (Owl with hindsight also fails) or by the rule (Owl funds the path).
- Single-person households only (the replay has no couple support). Couples are reported as excluded, with counts; do not single-ize a married record.
- Writing rules for any .md you write: plain English, short sentences, every number cites the output file it came from or is labelled "estimate". Do not use the words "playbook" or "Part N". No model names or ids anywhere.
`

const CONVERT = `${COMMON}
YOUR TASK (convert): make persona records runnable as single-person Owl cases.
1. Read the 29-field record semantics (skill references, sampler, retirees.py) and the Owl case document format (vcases.py builds PlanDocuments via the adapter; case.py validates; schema.py lists keys).
2. Write ${B}/cases/convert.py: record -> Owl PlanDocument (schema owl-case-1) for a single retiree, objective maxBequest with solver_options.netSpending = the annual spending need (decide carefully how expenses and health_expenses map: Owl models Medicare Part B/D premiums and IRMAA itself, so avoid double counting premiums; map non-Medicare qualified medical spending to optimization_parameters.other_medical_expenses so Owl's HSA withdrawal cap is right; document every choice). Map: birth_year, planning_year -> life expectancy, state, Social Security (ss_income at ss_age -> Owl's PIA/claiming inputs; check Owl's units and the age adjustment), balances pre-tax / Roth / taxable (with basis) / HSA (hsa_savings_balances), target_asset_mix -> asset allocation (find what the integer means), retirement already happened (no wages or contributions). Refuse (with a reason) anything the single-person replay cannot represent.
3. Draw 8 records from each single in-scope spec (BU-1, BU-2, BU-3, BU-5, IV-4, SR-4) with sample(params, 8, zlib.crc32(spec.encode())) so draws are reproducible = 48 records. Also include every SINGLE-person case in vcases.py (demo, demo_ns42/46/58/64, demo_maxspend, demo_CA, demo_aca12, widow72_FL, modest_single, torpedo_single, torpedo_maxspend, late_claim_62_70, other_inc_single; check the list yourself). Keep demo_aca12 in the manifest but mark it unsupported (the replay refuses ACA premiums).
4. For every case: build it through the adapter, run the optimizer exactly as the prototype does (OwlCore settle / OwlOptimizer under the base scenario), and the base plan solve (zero conversions pinned). Record solve status, objective, first-year conversions, whether it converts at all, HSA balance, other medical expenses, state, filing status, ages. Any case Owl cannot solve stays in the manifest with the error.
5. Write ${B}/cases/manifest.json (one entry per case: id, source spec or vcases, record values, how to build it, status) and ${B}/cases/convert_report.md (mapping choices with Owl source references, the 12 married specs excluded and why, counts, anything surprising). Make loading a case for the replay a single function call, e.g. ${B}/cases/load.py: get_doc(case_id) -> PlanDocument, usable by the replay's Setup.
Return the structured summary.`

const REPLAY = `${COMMON}
YOUR TASK (replay): produce the replay variant used for the broad run, with full guardrail instrumentation. Work in ${B}/rules/ (start from a copy of ${S}/replay_scope/rules_hsa/*.py; do not edit rules_hsa).
1. HSA medical cap (new guardrail, in both the shares step and the top-up): total HSA withdrawals in a year <= that year's Medicare premiums (Part B/D and IRMAA as the replay computes them) + other_medical_expenses (Owl's, inflated as Owl inflates it, incl. medical_inflation_excess). Read Owl's exact constraint (plan.py _add_hsa_medical_cap and what m_n / M_n mean there, and what happens before Medicare) and match it. Excess top-up beyond the HSA room goes to Roth. Params must read other_medical_expenses from the solved plan.
2. Guardrail counters: per path-year events, aggregated per (case, plan, scenario, bank, variant), as counts of path-years, counts of paths ever affected, and dollar totals (real dollars), for: income cap binding (conversion cut; pre-tax withdrawal cut; dollars cut), RMD floor binding (share withdrawal raised to the RMD; dollars added), RMD alone above the cap (the case the cap cannot fix), xmax binding, a share clipped by an empty/short account, Owl-plan edge where the plan's balance is 0 but the path holds money (share undefined), top-up invoked (by account drawn: taxable, pre-tax, HSA, Roth; dollars), top-up exhausted (failure year), HSA cap binding (shares and top-up; dollars blocked; HSA balance left at failure = stranded HSA), surplus deposit (count, dollars). Also per path: first failure year (and age), balances by account at failure, total lifetime tax, lifetime conversions. Counters must not change any figure: prove it (identical figures with counters on/off).
3. Ablation switches (same code path, a parameter): V0 primary = the rule as defined + HSA cap; V1 no income cap (plain shares); V2 old top-up order (Roth before HSA); V3 no HSA cap; V4 no conversions (x = 0) [optimized plan only]; V5 fixed real dollars (the earlier R0 prototype, for reference).
4. Success test tolerance: primary uses 2e-5 of the need (closer to Owl's 1e-6); also count "ties" (paths short by less than 0.1%). Sustainable spending bisection: 20 steps (the 10-step one was biased).
5. Scenarios: the replay must run the base scenario, the 3 stress tests the figures already use, and these library scenarios with the strategy (shares, cap) built under the BASE scenario and only markets/inputs changed: lower_returns, higher_inflation, higher_volatility, resampled_history (paths only), social_security_cut (swap the scenario's Social Security amounts, as e2e.py does), faster_healthcare_costs (medical factor; check that it also scales other_medical_expenses and the HSA cap), and tax_cuts_expire_early if you can swap in the scenario's tax tables cleanly (else document why not). longer_life is out (horizon change) - say so.
6. Regression and checks (write them as scripts under ${B}/rules/checks/ and save outputs): (a) with HSA = 0 and the old tolerance/bisection, V0 reproduces rules_hsa R7 figures exactly on the 7 original cases (mc100); (b) mean-path check: on Owl's own mean path, V0 reproduces Owl's conversions to the dollar and heirs within 0.6%, including at least two cases you build with an HSA and other_medical_expenses set (one on Medicare, one retiring before 65) - use vcases.with_body on demo; (c) Owl pinned to V0's decisions on its mean path for those HSA cases lands at the need (show the HSA cap matches Owl's); (d) timing of V0 at 100 and 1,000 paths on demo.
7. Expose one entry point the run phase will call, e.g. ${B}/rules/run_cell.py <case_id> <plan> <scenario> <bank> <variant> -> JSON with the seven figures, per-path arrays needed for analysis (success, sustainable spending, heirs, first-fail year, failure balances), and the counters. It must load cases by id from vcases.py AND from ${B}/cases/load.py (another agent is writing it now; if it is not there yet, code against the interface get_doc(case_id) and test with vcases cases).
Write ${B}/rules/replay_report.md (what changed vs rules_hsa, check results with files). Return the structured summary.`

const BUILD_SCHEMA = { type: 'object', properties: {
  manifest: { type: 'string' }, report: { type: 'string' }, n_cases: { type: 'number' }, n_supported: { type: 'number' },
  excluded: { type: 'string' }, notes: { type: 'string' } }, required: ['manifest', 'report', 'n_cases', 'n_supported', 'excluded', 'notes'] }
const REPLAY_SCHEMA = { type: 'object', properties: {
  code_dir: { type: 'string' }, report: { type: 'string' }, regression_ok: { type: 'boolean' }, mean_path_ok: { type: 'boolean' },
  hsa_cap_matches_owl: { type: 'string' }, scenarios_supported: { type: 'array', items: { type: 'string' } }, timing: { type: 'string' }, notes: { type: 'string' } },
  required: ['code_dir', 'report', 'regression_ok', 'mean_path_ok', 'hsa_cap_matches_owl', 'scenarios_supported', 'timing', 'notes'] }
const RUN_SCHEMA = { type: 'object', properties: {
  raw_dir: { type: 'string' }, index: { type: 'string' }, completed: { type: 'string' }, missing: { type: 'string' }, compute_time: { type: 'string' }, notes: { type: 'string' } },
  required: ['raw_dir', 'index', 'completed', 'missing', 'compute_time', 'notes'] }
const REPORT_SCHEMA = { type: 'object', properties: {
  report: { type: 'string' }, headline: { type: 'string' } }, required: ['report', 'headline'] }
const FINDINGS_SCHEMA = { type: 'object', properties: { findings: { type: 'array', items: { type: 'object', properties: {
  claim: { type: 'string' }, problem: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' },
  severity: { type: 'string', enum: ['wrong', 'missing', 'misleading', 'bug_changes_numbers', 'minor'] } },
  required: ['claim', 'problem', 'evidence', 'fix', 'severity'] } } }, required: ['findings'] }
const FINAL_SCHEMA = { type: 'object', properties: {
  report: { type: 'string' }, applied: { type: 'string' }, rejected: { type: 'string' }, reruns: { type: 'string' }, headline: { type: 'string' } },
  required: ['report', 'applied', 'rejected', 'reruns', 'headline'] }

phase('Build')
const [conv, rep] = await parallel([
  () => agent(CONVERT, { label: 'convert', phase: 'Build', schema: BUILD_SCHEMA }),
  () => agent(REPLAY, { label: 'replay', phase: 'Build', schema: REPLAY_SCHEMA }),
])
if (!conv || !rep) throw new Error('build failed: ' + JSON.stringify({ conv: !!conv, rep: !!rep }))
log(`cases: ${conv.n_supported}/${conv.n_cases} supported; replay regression ${rep.regression_ok}, mean path ${rep.mean_path_ok}`)

phase('Run')
const RUN = `${COMMON}
YOUR TASK (run): run the broad grid. Do NOT write any re-solve logic.
Inputs: case manifest ${conv.manifest} (report ${conv.report}); replay ${rep.code_dir} (report ${rep.report}). Build summaries: ${JSON.stringify({ conv, rep })}
Grid:
- Cases: every supported case in the manifest (unsupported ones listed with the reason).
- Plans: optimized and base.
- Scenarios: base plus ${JSON.stringify(rep.scenarios_supported)} (and the 3 stress tests inside each, as the figures define them).
- Replay variants: V0 on banks owl-mc-v0 (100 paths, seed 1001) and a 1,000-path bank (seed 1001, as e2e.py builds s1001x1000) for every scenario; V1-V5 on owl-mc-v0 for every scenario, and on the 1,000-path bank for the base scenario.
- Owl per-path truth (evaluation only): OwlCore.simulate unchanged on every path of owl-mc-v0, both plans, every scenario, with CFG=F03 (safe set). Save per-path Owl sustainable spending, success and heirs (and Owl's per-path conversions and withdrawals by account if the recording hook makes that cheap). Additionally run CFG=today truth for the base scenario on the 48 persona records' owl-mc-v0 so the F03 flips can be counted. Reuse saved truth where it already exists (${S}/replay_scope/rules/out/truth_*) only if the configuration matches; otherwise recompute.
Execution: the replay is single-threaded - run replay cells in 3-4 parallel processes; Owl truth uses its own 4-process pool, so run truth cells one at a time under flock ${S}/perf/cpu.lock and do not overlap them with replay processes. Order the work so the base scenario for all cases finishes first, then scenarios. Make every cell resumable (skip if its output exists), log progress to ${B}/raw/run.log, and use background runs with polling rather than one giant foreground command. Expect about 2-3 hours; if something will clearly exceed 5 hours, cut the 1,000-path ablations first and say so.
Output: ${B}/raw/ with one JSON per cell and ${B}/raw/index.json listing every cell and its status. Return the structured summary (what completed, what is missing and why, total compute time).`
const run = await agent(RUN, { label: 'run', phase: 'Run', schema: RUN_SCHEMA })
if (!run) throw new Error('run failed')
log(`run: ${run.completed} | missing: ${run.missing}`)

phase('Analyze')
const ANALYZE = `${COMMON}
YOUR TASK (analyze): answer the owner's questions from the raw outputs only. No re-solve logic, no recommendations about re-solving.
Inputs: ${run.raw_dir}, index ${run.index}; manifest ${conv.manifest}; reports ${conv.report}, ${rep.report}. Run summary: ${JSON.stringify(run)}
Owner's questions: (1) How often does the shares rule with guardrails fail (paths that cannot fund the spending need), and WHY; (2) how many times is each guardrail invoked, across the persona specs and scenarios; overall: is this a good approach for carrying Owl's optimized conversions and withdrawals across market scenarios?
Required analysis (write scripts under ${B}/analysis/, save tables):
A. Failure rates: rule (V0) failure rate per case, plan, scenario (owl-mc-v0 and 1,000 paths), grouped by persona spec (BU-1/2/3/5, IV-4, SR-4, vcases cases). Owl's failure rate on the same paths beside it.
B. Why: classify every V0-failing path on owl-mc-v0: (i) market - Owl with hindsight also fails; (ii) rule - Owl funds it (give the rule's margin below the need and Owl's margin above); (iii) tie (within 0.1%). For (ii) attribute using the ablations: does the failure disappear without the income cap (V1), with the old order (V2), without the HSA cap (V3), without conversions (V4)? Report first-failure ages, which accounts are empty at failure, stranded HSA at failure, and lifetime tax vs Owl if recorded. Also the reverse: paths the rule funds that Owl fails.
C. Guardrail invocations: for each guardrail, % of path-years and % of paths affected, and dollars, by spec group x scenario x plan (tables), plus which guardrails co-occur with failure. Highlight the RMD-above-cap case, HSA cap, and top-up account mix.
D. Ablation effects on all seven figures (success, sustainable spending p10, median heirs, shortfall severity, 3 stress risks) vs V0 and vs Owl, by spec group and scenario.
E. Approach-level failures: cases Owl could not solve, cases the replay refused, mean-path reproduction misses, any numerical problems (NaN, negative balances, top-up not converging), F03 vs today flips.
F. Errors of V0 vs Owl on the seven figures (mean, worst) by spec group and scenario, for context.
Write ${B}/report.md: start with a short plain summary for a non-specialist (what was run, how often the rule fails and the main reasons, which guardrails fire and how often, is the approach sound, known gaps incl. couples), then the detailed sections with tables and file citations. Return the report path and a 3-5 sentence headline.`
const ana = await agent(ANALYZE, { label: 'analyze', phase: 'Analyze', schema: REPORT_SCHEMA })
if (!ana) throw new Error('analyze failed')

phase('Verify')
const V1 = `${COMMON}
YOUR TASK (verify numbers): adversarially check ${ana.report}. Default to doubting it.
- Recompute every number in the summary and at least 25 table cells from ${run.raw_dir} with your own script (do not import the analysis scripts). Check groupings, denominators (path-years vs paths), units (real vs nominal), and that "rule" vs "market" failure classification uses the same path bank, plan and scenario on both sides.
- Independently re-run 3 random cells end to end (replay via ${rep.code_dir} and Owl truth) and confirm they match the raw files.
- Check every claim of cause (attribution via ablations) actually follows from the per-path data.
Return findings (empty list if none survive your own re-check). Each finding: the exact claim quoted, the problem, evidence (file + numbers), the fix, severity.`
const V2 = `${COMMON}
YOUR TASK (audit implementation): adversarially audit the code and inputs behind ${ana.report}. Default to doubting it.
- Converter ${B}/cases/convert.py and ${conv.report}: are record fields mapped correctly to Owl (Social Security PIA/age adjustment and units, life expectancy, spending need vs Medicare premiums double counting, other_medical_expenses, HSA, taxable basis, asset mix, state)? Spot-check 5 records by hand against the built Owl plan.
- Replay ${rep.code_dir}: does the HSA cap match Owl's constraint exactly (incl. before Medicare and with medical_inflation_excess)? Do the guardrail counters count what they say (trace 3 path-years by hand, including one with the cap binding, one with the RMD above the cap, one with an HSA top-up)? Do counters leave figures unchanged? Are the ablations implemented as described? Is each scenario applied correctly (strategy built under base; scenario inputs swapped)? Any look-ahead (using information not known at the start of the year)?
- Run what you need to check (small runs, under the CPU lock).
Return findings (empty list if none survive your own re-check). Severity 'bug_changes_numbers' when a fix would change reported numbers.`
const [f1, f2] = await parallel([
  () => agent(V1, { label: 'verify:numbers', phase: 'Verify', schema: FINDINGS_SCHEMA }),
  () => agent(V2, { label: 'verify:implementation', phase: 'Verify', schema: FINDINGS_SCHEMA }),
])
const findings = [...((f1 && f1.findings) || []), ...((f2 && f2.findings) || [])]
log(`verify: ${findings.length} findings (${findings.filter(f => f.severity === 'bug_changes_numbers').length} change numbers)`)

phase('Finalize')
const FINAL = `${COMMON}
YOUR TASK (finalize): the verifiers raised these findings on ${ana.report}:
${JSON.stringify(findings, null, 1)}
For each: re-check it yourself against the code and raw data. If it holds, fix it: correct the code and re-run the affected cells and analysis (keep the old outputs in a dated subfolder) when numbers change; correct the text otherwise. If it does not hold, reject it with evidence. Then make sure the summary at the top of ${B}/report.md still matches every table. Add a short "What was checked" section listing the verification and what changed. Return what you applied, what you rejected and why, what you re-ran, and the final 3-5 sentence headline.`
const fin = await agent(FINAL, { label: 'finalize', phase: 'Finalize', schema: FINAL_SCHEMA })
return { conv, rep, run, ana, findings, fin }
