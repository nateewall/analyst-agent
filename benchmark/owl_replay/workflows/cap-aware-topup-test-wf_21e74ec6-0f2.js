export const meta = {
  name: 'cap-aware-topup-test',
  description: 'Test a cap-aware top-up order (taxable, pre-tax up to the income cap, HSA, Roth, remaining pre-tax) against the current order and pre-tax-last, across the broad grid, with Owl as yardstick',
  phases: [
    { title: 'Build', detail: 'add V6 and V7 to the rule code, new counters, regression and unit checks' },
    { title: 'Run', detail: 'V0 (regression + new counters), V6, V7 on 100 and 1,000 paths, every scenario' },
    { title: 'Analyze', detail: 'failure rates, causes vs Owl, flips vs V0, Roth-last cost, guardrails, report text' },
    { title: 'Verify', detail: 'implementation audit, numbers recount, interpretation skeptic' },
    { title: 'Finalize', detail: 'apply confirmed findings, re-run as needed, final report text' },
  ],
}

const S = args.scratch
const B = `${S}/replay_scope/broad`
const T = `${B}/topup`
const PY = `${S}/integrate/.venv/bin/python`

const CTX = `
CONTEXT (shared by every agent in this workflow)

Scratch root S = ${S}. Broad-run folder B = ${B}. This test's folder T = ${T} (create it). Python: ${PY} (has numpy, pandas, pyarrow, owlplanner). The integrate worktree under S/integrate is the analyst-agent repo: do NOT modify it or any git repo. Work only in scratch.

What exists. The broad run replayed a "shares with guardrails" rule (variant V0) over 52 single-person retiree households (40 persona records: 8 each of BU-1, BU-2, BU-3, BU-5, IV-4; plus 12 earlier test cases "vcases"), two plans (optimized, base = no conversions), 11 scenarios (faster_healthcare_costs duplicates stress_healthcare and is left out of aggregates, so 10 count), two path banks (mc100 = 100 paths, with Owl per-path truth; s1001x1000 = 1,000 paths, rule only; the first 100 of the 1,000 are the mc100 paths).
- Read first: ${B}/report.md (the broad-run report), ${B}/rules/replay_report.md, ${B}/rules/rules.py (rule_variant, Variant, VARIANTS, Counters, _record, replay_v, figures_v, Year.start_of_year_view, Year.pretax_to_target, Year.fill, order_fill), ${B}/rules/run_cell.py, ${B}/rules/cases.py, ${B}/run/grid.py, ${B}/run/replay_phase.py, ${B}/rerun/rerun_replay.py, ${B}/rerun/topup_order_check.py, ${B}/rerun/meanpath_v0.py, ${B}/analysis/ (common.py, extract.py, b_why.py, df_figures.py etc.).
- Replay cells: ${B}/raw/replay/<case>/<plan>__<scenario>__<bank>__<variant>.json. Owl truth (yardstick only, do not re-run): ${B}/raw/truth/<case>/<plan>__<scenario>__mc100__owl-F03.json. Cases: ${B}/cases/manifest.json (status ok = 52).
- Account indices everywhere: 0 taxable, 1 pre-tax (tax-deferred), 2 Roth, 3 HSA (rules.ACCT). V0's top-up order is (0,1,3,2): taxable, pre-tax, HSA, Roth.
- Heavy runs hold the shared CPU lock ${S}/perf/cpu.lock (grid.cpu_lock or flock). Pin the date to 2026-12-06 (the setup cache key) as rerun_replay.py does (cases.date = FixedDate). Never call an Owl solve; plans come from the setup cache.
- Failure definitions (keep identical to the broad run): the rule fails a path if in some year spending < need x (1 - 2e-5). Owl fails a path if its best constant spending is below the need. Classes vs Owl at band 0.1%: market = rule fails and Owl spending < need x (1-0.001); rule failure = rule fails, rule spending < need x (1-0.001) and Owl spending > need x (1+0.001); tie = any other rule-failing path. Also report bands 0.2%, 0.31%, 0.64%.

WHY THIS TEST. The broad run found that 1,318 of 104,000 paths (100-path set, 10 scenarios, both plans) fail under V0 although Owl funds them. A side check (V6: top-up order taxable, HSA, Roth, pre-tax) funded 1,120 of those and broke 39 paths V0 funds. But the owner chose Roth LAST. The owner approved testing a middle option:

V7, the cap-aware top-up: taxable, then pre-tax only up to the income cap's remaining room, then HSA (within the HSA medical cap as now), then Roth, then any remaining pre-tax. Everything else exactly as V0 (shares, RMD floor, income cap read at the start of the year, HSA cap, surplus to taxable, conversion limit). Roth stays last in normal years, and the top-up stops undoing the income cap except when HSA and Roth are exhausted.

Precise V7 definition. In rule_variant step 4, with V.income_cap True: let P1cap = max(P1, rmd), where P1 is step 3's pre-tax outflow limit (w1 + x) from pretax_to_target under start_of_year_view. After the cap cut, the room for more pre-tax within the cap is L = max(0, P1cap - (w_base[:,1] + x)). Split the pre-tax top-up room r1 = rooms[:,1] into slot A = min(L, r1) and slot B = r1 - slot A. Fill E over five slots in order: taxable room, slot A, HSA room (capped as V0 caps it), Roth room, slot B. Map back: pre-tax take = A + B. V7 requires income_cap=True. Do not re-solve anything per path; this is a fixed per-year rule. If you find a reason this definition is wrong or ambiguous (for example taxable top-up raising taxable Social Security and so ordinary income), keep the definition, measure the effect with a counter, and report it.

HARD RULES. No path-level re-solve logic of any kind. Do not change V0's behaviour: V0's figures and per-path arrays must stay bit-identical. Do not re-run Owl. Do not modify git repos. Do not fabricate numbers: every number you report must come from a file you name. Writing style for any report text: plain English, short sentences, no "Part N" headings, never the word "playbook", no model names. If the environment refuses to let you write a .md report file, put the full text in your returned output instead and say so.
`

const BUILD_SCHEMA = {
  type: 'object',
  properties: {
    files_changed: { type: 'array', items: { type: 'string' } },
    archive_dir: { type: 'string' },
    v7_spec_as_built: { type: 'string' },
    new_counters: { type: 'array', items: { type: 'string' } },
    v0_regression_ok: { type: 'boolean' },
    v6_matches_side_check: { type: 'boolean' },
    v7_unit_checks_ok: { type: 'boolean' },
    mean_path: { type: 'string' },
    timing: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['files_changed', 'v0_regression_ok', 'v6_matches_side_check', 'v7_unit_checks_ok', 'mean_path', 'notes'],
}

const RUN_SCHEMA = {
  type: 'object',
  properties: {
    cells_run: { type: 'string' },
    errors: { type: 'integer' },
    v0_full_grid_identical: { type: 'boolean' },
    v6_matches_side_check_all_paths: { type: 'boolean' },
    wall: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['cells_run', 'errors', 'v0_full_grid_identical', 'v6_matches_side_check_all_paths', 'notes'],
}

const ANA_SCHEMA = {
  type: 'object',
  properties: {
    headline: { type: 'string' },
    report_path: { type: 'string' },
    report: { type: 'string' },
    tables_dir: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['headline', 'report', 'tables_dir'],
}

const FINDINGS_SCHEMA = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          severity: { type: 'string', enum: ['changes_numbers', 'changes_conclusion', 'wording', 'minor'] },
          claim: { type: 'string' },
          evidence: { type: 'string' },
          proposed_fix: { type: 'string' },
        },
        required: ['id', 'severity', 'claim', 'evidence', 'proposed_fix'],
      },
    },
    checked_ok: { type: 'array', items: { type: 'string' } },
  },
  required: ['findings', 'checked_ok'],
}

const FIN_SCHEMA = {
  type: 'object',
  properties: {
    headline: { type: 'string' },
    report: { type: 'string' },
    applied: { type: 'string' },
    rejected: { type: 'string' },
    reruns: { type: 'string' },
  },
  required: ['headline', 'report', 'applied', 'rejected', 'reruns'],
}

// ---------------------------------------------------------------- Build
phase('Build')
const build = await agent(`${CTX}

YOUR TASK: build V6 and V7 into the broad rule code, add counters, and prove V0 is unchanged.

1. Snapshot first: copy ${B}/rules/ and ${B}/run/ to ${B}/archive/2026-12-07_before_topup/ (rules/ and run/). Do not move any replay cells (the run agent does that).
2. In ${B}/rules/rules.py:
   - Add a Variant field for the top-up mode (for example topup: str = "order" | "cap_room"), defaulting to V0's behaviour.
   - Add VARIANTS["V6"] = V0 with order (0, 3, 2, 1) (taxable, HSA, Roth, pre-tax). It must reproduce ${B}/rerun/topup_order_check.py's V6 exactly.
   - Add VARIANTS["V7"] = V0 with the cap-aware top-up defined above.
   - Generalise _record so every counter works for V6 and V7 (for example hsa_cap_topup currently uses V.order.index(3); for V7 "after HSA" means Roth and slot B).
   - New counters (computed for V0, V6 and V7 whenever the income cap is on; add them to EVENTS, EVENT_DOC, PP_EVENTS as fits, and to computed_events):
     a. topup_pretax_in_room: pre-tax top-up dollars within L (min(take1, L)).
     b. topup_pretax_over_cap: pre-tax top-up dollars above L (take1 - min(take1, L)).
     c. roth_while_pretax_left: the top-up drew Roth while the pre-tax account still had top-up room left after the fill (rooms[:,1] - take[:,1] > EPS). $ = Roth drawn. This is the cost to the owner's "Roth last" preference. Structurally 0 for V0.
     d. topup_raised_income_over_cap: ordinary income at the end of the year's decisions (w, x after the top-up), read under start_of_year_view, exceeds max(cap target, ordinary income after step 3 under the same view) by more than TOL. $ = the excess. One extra taxes evaluation per year when tracking is fine. This captures both pre-tax above the cap and any taxable top-up effect through taxable Social Security.
   - Tracking-only code must not change any number the replay produces.
   - Update the module docstring / comments to describe V6 and V7. Set a new rules_rev (for example 2026-12-07a) only if run_cell writes it from rules; V0 numbers must not change.
3. Checks (write them as scripts under ${T}/checks/ and save outputs under ${T}/checks/out/):
   a. V0 regression: for every ok case, base scenario, both plans, mc100 (104 cells) plus 10 cells on s1001x1000 and 20 cells from other scenarios: run V0 with counters on and compare figures and every per_path array bit-for-bit with the stored cells in ${B}/raw/replay. Old counters must also match; only new counter keys may be added.
   b. V6 vs side check: on all ok cases x both plans x the 10 scenarios on mc100, V6 per-path success, first failing year, lifetime tax and bequest must equal ${B}/raw/checks/topup_order_paths.parquet exactly (or explain any difference to the cent).
   c. V7 unit checks with detail tracking on at least 12 cells chosen to include IV-4, BU-3, BU-5_r0, BU-5_r6, a vcases case with conversions, and stress scenarios: per path-year assert (i) cash identity: funded years pay the need within the fill tolerance; (ii) Roth is drawn only when taxable room and slot A are used up and HSA capped room is used up; (iii) slot B (pre-tax above the cap) is drawn only when Roth and capped HSA are used up; (iv) when L >= r1 in a year, V7's year decisions equal what V0's top-up would produce from the same start-of-year state; (v) no NaN, no negative balance, RMD met; (vi) V7 never reads realised-yield information in the cap room (L comes from step 3's start-of-year view).
   d. Mean path: adapt ${B}/rerun/meanpath_v0.py to run V0, V6 and V7 on Owl's own mean path for all ok cases x both plans; write ${T}/checks/out/meanpath_v0_v6_v7.json. Report funded counts and heirs vs Owl for each.
   e. Timing: one cell (demo optimized base, mc100 and s1001x1000) for V0, V6, V7.
4. Return the schema. In notes, list anything surprising, and state exactly how V7 is implemented (the code lines).`, { label: 'build V6/V7', phase: 'Build', schema: BUILD_SCHEMA })

log(`build: V0 regression ${build && build.v0_regression_ok}, V6 matches side check ${build && build.v6_matches_side_check}, V7 unit checks ${build && build.v7_unit_checks_ok}`)

// ---------------------------------------------------------------- Run
phase('Run')
const run = await agent(`${CTX}

The build agent has added V6 and V7 to ${B}/rules/rules.py and new counters. Its report:
${JSON.stringify(build, null, 1)}

YOUR TASK: run the grid for V0 (again, for the new counters and as a full regression), V6 and V7.
1. If the build report says V0 regression or V6 match failed, stop and return errors > 0 with the reason; do not run the grid.
2. Move the existing V0 replay cells (raw/replay/*/*__V0.json, both banks, all scenarios) to ${B}/archive/2026-12-07_before_topup/raw/replay/<case>/ (keep names). Keep V1-V5 cells where they are.
3. Extend ${B}/run/grid.py so V6 and V7 run like V0: every ok case, both plans, all 11 scenarios, both banks (mc100 and s1001x1000). Use a driver like ${B}/rerun/rerun_replay.py (date pinned to 2026-12-06, CPU lock held, 4 workers, resumable) saved as ${T}/run_topup.py, with its log at ${T}/run_topup.log. Run V0, V6, V7 (about 6,864 cells; the broad rerun did 8,528 cells in 54 minutes). Run it in the background if needed and poll its log; do not stop early.
4. After the run:
   a. Full V0 regression: for every V0 cell, compare figures and every per_path array bit-for-bit with the archived cell. Old counters must match; new counter keys may be added. Write ${T}/checks/out/v0_full_regression.json with counts.
   b. V6 vs side check: V6 mc100 per-path success, first failing year, lifetime tax and bequest vs ${B}/raw/checks/topup_order_paths.parquet on all 104,000 paths. Write ${T}/checks/out/v6_vs_side_check.json.
   c. Rebuild ${B}/raw/index.json (run/build_index.py, extended for V6 and V7) and write ${T}/checks/out/run_counts.json (ok / error / skipped by variant and bank).
5. Return the schema.`, { label: 'run grid', phase: 'Run', schema: RUN_SCHEMA })

log(`run: ${run && run.cells_run}; errors ${run && run.errors}; V0 identical ${run && run.v0_full_grid_identical}; V6 matches ${run && run.v6_matches_side_check_all_paths}`)

// ---------------------------------------------------------------- Analyze
phase('Analyze')
const ana = await agent(`${CTX}

Build report: ${JSON.stringify(build, null, 1)}
Run report: ${JSON.stringify(run, null, 1)}

YOUR TASK: analyse V7 (cap-aware top-up) against V0 (current order, Roth last), V6 (pre-tax last) and Owl, and write the report text. Put scripts in ${T}/analysis/ (reuse ${B}/analysis/common.py and extract.py patterns; a run_all.sh that rebuilds every table from raw in one go) and tables in ${T}/analysis/tables/ (CSV, plus .md per section). Exclude faster_healthcare_costs from aggregates, as the broad run did. Questions, in order of importance to the owner:

A. How often does each variant fail? Per group (BU-1, BU-2, BU-3, BU-5, IV-4, vcases) x plan, per scenario x plan, pooled; rule on 100 paths, Owl on the same paths, rule on 1,000 paths.
B. Why? Classes vs Owl (market / tie / rule) for V0, V6, V7 at bands 0.1%, 0.2%, 0.31%, 0.64%. Of V0's 1,318 rule failures (verify that count), how many does V7 fund, and V6? How many paths does V7 fail that V0 funds, and V6? By group and scenario. V7's remaining rule failures: size (shortfall % of need), timing (first failing year relative to the end, age), accounts at failure, and what distinguishes them (evidence, not guesses).
C. The paths V7 breaks (fails where V0 funds): list them, characterise them (case, scenario, depth, timing, which counters fire), and explain the mechanism with evidence from per-path data. Re-run individual paths with detail tracking if needed (cheap; no Owl).
D. Roth-last cost of V7: roth_while_pretax_left by group, scenario, plan (% path-years, % paths, $ per event-year, $ as % of lifetime need), the age profile, and how much pre-tax and Roth are left at the end on funded paths for V0 vs V7 (heirs pay the heirs' rate on pre-tax and HSA, nothing on Roth). Same measures for V6 for contrast.
E. The income cap under each top-up: cap_cut_then_topup_pretax, topup_pretax_over_cap, topup_raised_income_over_cap for V0, V6, V7. Top-up mix by account.
F. The seven figures (probability of success, shortfall severity, p10 sustainable spending, median heirs, health / early / inflation stress risk) for V6 and V7 against V0 and against Owl: mean / mean absolute / worst over cells; by group and by scenario; and the optimized-minus-base edge (does V7 keep the conversions' value, especially IV-4 and vcases). Lifetime tax and heirs per path vs V0, in years of the need, on paths both fund and on V0's rule failures.
G. 1,000-path check: failure rates and flips vs V0 on s1001x1000 for every scenario.
H. Mean path: from the build agent's meanpath file.
I. A recommendation section: which top-up order the rule should use by default, with the evidence and the trade-offs stated plainly. Frame it as a recommendation; the owner decides. Keep the owner's Roth-last preference central: say how often and how much V7 departs from it.
J. "What this cannot say" (for example couples not covered, SR-4 not solvable, HSA balances small, V7 judged against a hindsight yardstick).

Write the report to ${T}/report.md (if refused, return the full text in the report field and say so). Every number must cite its table file. Start with a short summary a non-specialist can read (how often V7 fails, how that compares with V0 and Owl, what it costs the Roth-last preference, and the recommendation), then the detail sections. Return the schema with the full report text in "report".`, { label: 'analyze', phase: 'Analyze', schema: ANA_SCHEMA })

log(`analyze: ${ana && ana.headline}`)

// ---------------------------------------------------------------- Verify
phase('Verify')
const reportText = ana ? ana.report : ''
const VERIFIERS = [
  {
    key: 'impl',
    prompt: `${CTX}

You are an adversarial implementation auditor. Assume the V6/V7 code is wrong until shown otherwise. The pre-change code is in ${B}/archive/2026-12-07_before_topup/rules/. Diff it against ${B}/rules/rules.py and read every changed line.
Check: (1) V7 implements exactly the definition in CONTEXT (slot A = min(L, r1), L from step 3's start-of-year P1cap, the five-slot order, HSA cap unchanged, mapping back); (2) no lookahead: L and every V7 decision use only start-of-year information; (3) V0 and V6 code paths are untouched in effect, and the regression evidence in ${T}/checks/out/ really compares what it claims (open the scripts and outputs); (4) each new counter measures what EVENT_DOC says, with the right units (real dollars) and masks, and the generalised hsa_cap_topup is right for V6 and V7; (5) the fill solver still converges for V7 (cash is still increasing in E across the slot boundary; check the fill's slope assumptions and the "funded end of bracket" fallback); (6) edge cases: RMD above the cap (L = 0), no income cap room at all, HSA empty, base plan with zero conversions, year 0, the last year, plan_edge shares; (7) the run used the intended code (rules_rev or file hashes in the cells) and covered the whole grid (${T}/checks/out/run_counts.json).
Run targeted tests yourself (pick cells and paths; detail tracking; small synthetic states). Report only confirmed or strongly evidenced problems as findings; list what you checked and found fine in checked_ok.

Build report: ${JSON.stringify(build)}
Run report: ${JSON.stringify(run)}`,
  },
  {
    key: 'numbers',
    prompt: `${CTX}

You are an adversarial numbers verifier. Recompute every headline and summary number in the report below independently, from the raw cells (${B}/raw/replay and ${B}/raw/truth) and the check outputs, with your own code (do NOT import the analysis scripts in ${T}/analysis/). At minimum: failure rates for V0, V6, V7 and Owl (100 paths) and rule rates on 1,000 paths; class counts at each band; V0's rule failures and how many V6 and V7 fund; paths V7 and V6 break; roth_while_pretax_left totals; the seven-figure deltas quoted in the summary; the IV-4 and vcases edge numbers; any per-group numbers in the summary. Also check that each cited table exists and contains the number. Report each mismatch as a finding with your value, the report's value and your method. List matches in checked_ok.

REPORT TO VERIFY:
${reportText}`,
  },
  {
    key: 'skeptic',
    prompt: `${CTX}

You are an adversarial reviewer of the report's reasoning and conclusions. Try to refute them. Questions to press: Does V7 really keep "Roth last in normal years", or does roth_while_pretax_left show frequent departures? Are V7's gains real or within Owl's own error (check the band sensitivity)? Are the paths V7 breaks explained by evidence, or by a story? Is the recommendation supported by the tables, and does it state the trade-offs (heirs, lifetime tax, Roth left at the end vs pre-tax left)? Are any comparisons unfair (different path sets, pooled plans, cells with low success distorting median heirs, faster_healthcare_costs double counting)? Is anything important missing from the analysis that the owner needs to decide on the top-up order? Check claims against the tables and raw data yourself (${T}/analysis/tables, ${B}/raw). Report only problems you can evidence as findings; list what held up in checked_ok.

REPORT TO REVIEW:
${reportText}`,
  },
]

const verdicts = await parallel(VERIFIERS.map(v => () =>
  agent(v.prompt, { label: `verify:${v.key}`, phase: 'Verify', schema: FINDINGS_SCHEMA })
    .then(r => r ? { key: v.key, ...r } : null)))
const findings = verdicts.filter(Boolean)
const nF = findings.reduce((a, v) => a + v.findings.length, 0)
log(`verify: ${nF} findings from ${findings.length} verifiers`)

// ---------------------------------------------------------------- Finalize
phase('Finalize')
const fin = await agent(`${CTX}

Build report: ${JSON.stringify(build)}
Run report: ${JSON.stringify(run)}

The analysis report (also at ${T}/report.md if it was written):
${reportText}

Verifier findings:
${JSON.stringify(findings, null, 1)}

YOUR TASK: finalize.
1. Re-check every finding against the code and data yourself. Apply those that hold. Reject those that do not, with the reason.
2. If a fix changes the rule code, re-run every affected cell (resumable driver ${T}/run_topup.py after moving the affected cells to an archive folder), re-run the regression checks (V0 bit-identical, V6 vs side check), and rebuild the analysis with ${T}/analysis/run_all.sh. If a fix changes only the analysis, rebuild the tables.
3. Update the report so every number matches the final tables. Add a short section "What was checked" (verifiers, findings applied, rejected, re-runs, what moved). Keep the summary short and readable for a non-specialist, and keep the owner's Roth-last preference central in the recommendation.
4. Write ${T}/report.md (if refused, return the full text in "report" and say so). Return the schema with the full final report text in "report".`, { label: 'finalize', phase: 'Finalize', schema: FIN_SCHEMA })

return { build, run, ana: ana ? { headline: ana.headline, report_path: ana.report_path, tables_dir: ana.tables_dir, notes: ana.notes } : null, findings, fin }
