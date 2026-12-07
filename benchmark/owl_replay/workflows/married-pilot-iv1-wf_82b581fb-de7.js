export const meta = {
  name: 'married-pilot-iv1',
  description: 'Build married support (Tier 1, M1 mapping, refinement variants, survivor arms) and run the IV-1 pilot with Owl truth; decide whether married rules need refinement',
  phases: [
    { title: 'Build', detail: 'copy broad code, converter M1 + arms, feasibility, Tier 1 + variants + counters, checks E1-E7, E11' },
    { title: 'Audit', detail: 'adversarial pre-run audit of mapping and rule code; fix loop' },
    { title: 'Run', detail: 'pilot grid, truth, single versions, single side grid, survivor arms (resumable, loops until complete)' },
    { title: 'Analyze', detail: 'tables, triggers T1-T6, adoption rule, survivor results, refinement decision' },
    { title: 'Verify', detail: 'implementation, numbers, interpretation verifiers' },
    { title: 'Finalize', detail: 'apply findings, final pilot report text' },
  ],
}

const S = args.scratch
const B = `${S}/replay_scope/broad`
const M = `${S}/replay_scope/married`
const PY = `${S}/integrate/.venv/bin/python`

const COMMON = `
CONTEXT (you have no other context; read what is named)
- Goal set by the owner: "take one of the married specs, build support for these personas, determining if any rule refinement is needed". The one spec is IV-1 (newly_retired_couple, income_valley), draws r0-r7. After this pilot, a later step runs every married spec, so this pilot must leave a reusable, verified married code path.
- The method: Owl (owlplanner + HiGHS) solves a deterministic plan; a rule replays that plan year by year on market paths with no re-solve. V0 = shares with guardrails (rules_rev 2026-12-06b). V1-V5 drop or change single guardrails; V6 = pre-tax last; V7 = cap-aware top-up. Owl's per-path hindsight re-solve (truth, CFG=F03) is the yardstick; classes market / tie / rule at a 0.1% band (also 0.2/0.31/0.64%). Single-person results: ${B}/report.md (broad run) and ${B}/topup/report.md (top-up test: V0 33.50% fail, V7 32.71%, V6 32.27%, Owl 31.97%; V7 breaks "Roth last" in 40% of its top-up years, so the owner decides on V7).
- THE DESIGN TO IMPLEMENT is ${M}/design.md (settled after a 32-issue adversarial review; see its Review log). Notes: ${M}/map/owl_married.md, ${M}/map/replay_single_assumptions.md, ${M}/map/married_specs.md, ${M}/map/married_draws.json, probes in ${M}/map/. Follow the design unless an override below says otherwise.
- OVERRIDES TO THE DESIGN (the owner asked for ONE pilot spec):
  1. Pilot records = IV-1 r0-r7 only (8 records). BU-4 is NOT in the pilot; it goes to the full married grid later.
  2. Single versions (<record>@single) for the 8 IV-1 records, as F.4 defines.
  3. Single side grid on the 52 broad single cases exactly as F.4 (E1 cells + VM1/VM5/VM4), using the stored single truth.
  4. S2 runs IN FULL on IV-1 r0-r7 (V0, V7, VS1 on mc100 x 10 scenarios x 2 plans + V0 base s1001x1000 x 2 = 62 replay + 20 F03 each). S2-60 and S1 base-scenario on the 8 (6 replay + 2 F03 each). xmax167 on the 8 (base scenario, optimized plan, V0/V7 mc100 + 1 F03 each).
  5. Tier 2 (rules2.py) and the two-person vcases are NOT built in this pilot; they belong to the full-grid step. Do not start them.
  6. "today" truth: base scenario x 2 plans for the 8 married IV-1 records only.
  7. Owner defaults for design G.2: M1 accepted; option B for Social Security accepted; the doubled pre-65 Medicare gap is accepted and reported as a known gap; survivor arms as designed; any variant that breaks Roth last (V6, V7) is reported, never adopted; the Roth retainer is tracked and reported, not enforced.
- HARD RULES: no path-level re-solve logic of any kind (no rule may call Owl or any optimizer per path/year). Roth stays last in the top-up for any adoptable variant (roth_while_pretax_left must be 0). Decisions use start-of-year information only. Never edit anything under ${B} (read and copy only) and never touch any git repo (/home/user/analyst-agent and ${S}/integrate must stay clean). Work under ${M}. Do not put model names in files. Plain wording; avoid the words "playbook" and "Part N".
- COMPUTE: 4 CPUs. Python: ${PY} (has owlplanner, pyarrow). Any Owl solve or batch must hold ${S}/perf/cpu.lock the way ${B}/run/replay_phase.py and ${B}/topup/run_topup.py do. Pin the date to 2026-12-06 with run_topup.py's FixedDate (design F.2 step 2) for every setup, replay and truth job, and record date_pin in cells. A single foreground command may run at most 10 minutes; a background command at most 2 hours, so long jobs must be resumable drivers that skip finished cells, started detached (setsid nohup ... &, pid written to a file) and waited on with Monitor until-loops on the log / pid, never with sleep.
- OUTPUT FILES: write code, JSON, CSV and tables under ${M}. The environment refuses subagent writes of report files (any file named like report*.md); return report text in your structured output instead.
`

const BUILD_SCHEMA = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' },
    files: { type: 'array', items: { type: 'string' } },
    checks: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, pass: { type: 'boolean' }, detail: { type: 'string' }, json: { type: 'string' } }, required: ['id', 'pass', 'detail'] } },
    feasibility: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['ok', 'files', 'checks', 'feasibility', 'notes'],
}

phase('Build')
const b1 = await agent(`${COMMON}
YOUR TASK (build step 1 of 2: Owl side).
1. Copy ${B}/rules, ${B}/run and ${B}/cases into ${M}/{rules,run,cases} (exclude raw outputs and __pycache__) and record md5s of every copied source in ${M}/checks/out/copy_md5.json. Copy the broad setup cache as design F.2 step 1 says.
2. Write ${M}/cases/convert_married.py and catalog_married.py per design section A (mapping M1, option B Social Security, netSpending = expenses + health - 2*B0, household xmax $100k, Jan-15 dates of birth, refusals per A.6) and the case ids for the arms: IV-1_r<k> (M1), IV-1_r<k>@single, @S2, @S2-60, @S1, @xmax167 (design C.3/C.4 for the S-arms including the $1 pre-tax token on p2). Draw the 8 IV-1 records with the same seed rule as the single run (married_draws.json already has them; verify they match). Write ${M}/cases/manifest.json (plan_start_year 2026).
3. Make Setup (${M}/rules/cases.py) build these cases and cache them under ${M}/rules/out/setup_cache/<case_id>.pkl. Run feasibility (design F.2 step 5): IV-1_r2 first, then the rest, then all arms. A record Owl cannot fund at its need is owl_failed with a maxSpending probe.
4. Run checks E2, E4 and E10 (design section E) for every IV-1 M1 plan and the arms they apply to, writing JSON under ${M}/checks/out/. Also E7 (Owl pinned to the replay's mean-path decisions) if the rule side is not needed for it; otherwise leave E7 to step 2 and say so.
Return ok=false with a precise reason if anything blocks.`, { label: 'build:owl', phase: 'Build', schema: BUILD_SCHEMA })

const b2 = await agent(`${COMMON}
Build step 1 (Owl side) returned:
${JSON.stringify(b1, null, 1)}

YOUR TASK (build step 2 of 2: rule side), in ${M}/rules and ${M}/run:
1. Tier 1 (design B.1, B.3): the holder branch in params_from_plan, the rule_params lines, run_cell.py / truth_cell.py / truth_phase.py plumbing for married case ids and arms, survivor holder switch at n_d (design C.2). The N_i=1 single path must stay bit-identical.
2. Variants VM1, VM4, VM5, VS1 (design D.1) as Variant entries with flags off = V0 bit for bit; VM2/VM3 are not built here. New tracking counters per design B.5 (income_cap_cut_headroom, irmaa_tier_above_plan, irmaa_guard_undone, rmd_over_cap per holder, roth_retainer_breach, death_transfer, first_fail_year vs n_d, plan_info counts of plan-years at a bracket edge and with head_n >= $5k).
3. ${M}/run/grid_married.py listing every pilot cell per the design F.3/F.4 WITH THE OVERRIDES in the context (IV-1 only; S2 in full on IV-1; S2-60, S1, xmax167 on the 8; single versions; single side grid on the 52 broad cases; today truth for the 8 married records). Print the cell counts by set.
4. Checks: E1 (single bit-identity, all parts), E3 (mean path on the 8 M1 plans and the S-arms, including tracing the S2 $506.64 taxable gap from the probe before any S2 cell runs; fix the cause if it is a replay bug), E5 (unit tests that apply to Tier 1 and the variants), E6 (counters on/off and flags-off identity on 20 single + 20 married cells), E7 (generalized owl_pinned on the 8 M1 plans x 2 plans and S2 on 4 records), E11 (retainer floor). Write JSON under ${M}/checks/out/ and a short checks summary ${M}/checks/out/build_checks.json.
Return ok=false with a precise reason if any gate fails and you could not fix it.`, { label: 'build:rule', phase: 'Build', schema: BUILD_SCHEMA })

phase('Audit')
const AUD_SCHEMA = {
  type: 'object',
  properties: { issues: { type: 'array', items: { type: 'object', properties: {
    severity: { type: 'string', enum: ['blocker', 'major', 'minor'] }, where: { type: 'string' }, issue: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' } },
    required: ['severity', 'where', 'issue', 'evidence', 'fix'] } } },
  required: ['issues'],
}
const AUDITS = [
  { key: 'owl_side', lens: `the Owl side: convert_married.py and the arms against the record semantics (SKILL.md, mccheck_lite/project.py) and Owl's married model; option B Social Security; netSpending and Medicare for two; the $1 token; S2/S2-60/S1/xmax167 definitions; the setup cache keys and date pin; feasibility results; E2/E4/E10 actually test what they claim.` },
  { key: 'rule_side', lens: `the rule side: the Tier 1 holder branch, the survivor holder switch, VM1/VM4/VM5/VS1 against design D.1 (start-of-year info only, Roth last, no re-solve, flags-off = V0), the new counters, grid_married.py cell lists against the overrides, and whether E1/E3/E5/E6/E7/E11 really pass (re-run a sample yourself: at least 3 single cells bit-identity, 1 married mean path, 1 S2 mean path).` },
]
let audits = await parallel(AUDITS.map(a => () => agent(`${COMMON}
You are an adversarial pre-run auditor. Nothing may run on the grid until the code is right. Build results:
OWL SIDE: ${JSON.stringify(b1)}
RULE SIDE: ${JSON.stringify(b2)}
Audit ${a.lens}
Read the code under ${M}, re-run checks or small probes yourself. Report only real issues with evidence; default to reporting when a claim cannot be confirmed.`, { label: `audit:${a.key}`, phase: 'Audit', schema: AUD_SCHEMA })))
let issues = audits.filter(Boolean).flatMap(a => a.issues)
let fixRound = 0
let fixRes = null
while (issues.some(i => i.severity !== 'minor') && fixRound < 2) {
  fixRound++
  log(`audit round ${fixRound}: ${issues.filter(i => i.severity === 'blocker').length} blocker, ${issues.filter(i => i.severity === 'major').length} major`)
  fixRes = await agent(`${COMMON}
Pre-run audit issues (round ${fixRound}):
${JSON.stringify(issues, null, 1)}
YOUR TASK: verify each issue against the code yourself; fix the real ones (blocker and major; minor if cheap); re-run every affected check (E1-E7, E10, E11 as relevant) and update ${M}/checks/out/build_checks.json. Record each issue's verdict (fixed / rejected with reason) in ${M}/checks/out/audit_round${fixRound}.json.`, { label: `fix:r${fixRound}`, phase: 'Audit', schema: BUILD_SCHEMA })
  const re = await agent(`${COMMON}
You are an adversarial re-auditor. The fixer handled these issues: ${JSON.stringify(issues)}.
Fixer result: ${JSON.stringify(fixRes)}. Read ${M}/checks/out/audit_round${fixRound}.json.
Confirm each fix is real (re-run the relevant checks or probes) and look for anything the fixes broke, including single bit-identity (E1) and flags-off identity (E6). Report remaining issues only.`, { label: `reaudit:r${fixRound}`, phase: 'Audit', schema: AUD_SCHEMA })
  issues = re ? re.issues : []
}
const gateOpen = !issues.some(i => i.severity === 'blocker')
log(`pre-run gate ${gateOpen ? 'open' : 'CLOSED'}; ${issues.length} issues left`)
if (!gateOpen) {
  return { b1, b2, issues, fixRes, stopped: 'blocker issues remain before the grid run' }
}

phase('Run')
const RUN_SCHEMA = {
  type: 'object',
  properties: {
    complete: { type: 'boolean' },
    counts: { type: 'string' },
    errors: { type: 'integer' },
    notes: { type: 'string' },
  },
  required: ['complete', 'counts', 'errors', 'notes'],
}
let run = null
for (let attempt = 1; attempt <= 6; attempt++) {
  run = await agent(`${COMMON}
Build and audit are done (remaining minor issues: ${JSON.stringify(issues)}).
YOUR TASK (run, attempt ${attempt}): run every pilot cell listed by ${M}/run/grid_married.py: married replay cells, Owl truth F03 and today, single versions, the single side grid, S2 / S2-60 / S1 / xmax167. Order: truth and replay for the 8 M1 records first, then single versions, S2, the side grid, and the small arms last.
- Use resumable drivers under ${M}/run/ that skip finished cells (a cell file that exists with status ok/owl_failed/excluded/unsupported is finished), 4 workers for replay, the truth phase's own pool for F03, the CPU lock, the date pin, and a log at ${M}/raw/run.log.
- RESTART NOTE: the container restarted at about 07:00 UTC on 2026-12-07 while an earlier run attempt was mid-way (chunk A truth and chunk B single_version replay were running). No driver survived; their pid files were renamed to ${M}/raw/pilot_A.pid.stale_before_restart and pilot_B.pid.stale_before_restart. Finished cells are on disk (see ${M}/raw/run.log and ${M}/raw/run_counts.json). Check for and remove any partial/temporary cell files, then resume with the existing drivers.
- If a driver from an earlier attempt is still running (check ${M}/raw/*.pid against ps, and the log), do not start another; wait for it.
- Start long jobs detached (setsid nohup, pid file) in chunks under 2 hours, and wait with Monitor until-loops. Do not return until every cell is finished, unless something is broken that you cannot fix; then return complete=false with the reason.
- When everything is finished, write ${M}/raw/run_counts.json (counts by set, case, variant, bank and status; errors; summed cell time; wall time) and rebuild an index like ${B}/run/build_index.py does.
Errors: investigate each failed cell; fix real bugs only if they cannot change finished cells (otherwise stop and report).`, { label: `run:${attempt}`, phase: 'Run', schema: RUN_SCHEMA })
  if (run && run.complete) break
  log(`run attempt ${attempt} incomplete: ${run ? run.notes.slice(0, 200) : 'agent failed'}`)
}

phase('Analyze')
const ANA_SCHEMA = {
  type: 'object',
  properties: {
    headline: { type: 'string' },
    refinement_decision: { type: 'string' },
    report: { type: 'string' },
    tables_dir: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['headline', 'refinement_decision', 'report', 'tables_dir', 'notes'],
}
const ana = await agent(`${COMMON}
Run result: ${JSON.stringify(run)}
YOUR TASK: analyse the pilot. Scripts under ${M}/analysis/ (re-root what you can from ${B}/analysis and ${B}/topup/analysis), tables in ${M}/analysis/tables/, one run_all.sh that rebuilds everything from raw.
Sections:
A. Feasibility and the mapping: which IV-1 records solve, plan shape (conversions, valley years, SS and RMD timing for both spouses), known gaps (SS option B residual, pre-65 Medicare), Roth retainer.
B. Failure rates V0-V7, VM1/VM4/VM5 against Owl F03 for married IV-1 by plan and scenario (faster_healthcare_costs excluded), and on the 1,000-path bank; the "today" truth and the married band b_m.
C. Classes market/tie/rule at 0.1% and b_m (with 0.2/0.31/0.64%); where rule failures happen (first_fail_year), how short; "rule funds, Owl fails" paths and whether they carry a Roth retainer breach.
D. Guardrails: how often each V0 guardrail fires for couples (same event table as ${B}/report.md), side by side with the single broad run and with the 8 single versions.
E. Married vs single, paired (T6): married IV-1 records against their own single versions; and IV-1 against IV-4 for context.
F. Survivor arms S2 (full), S2-60, S1, xmax167: failure rates, classes, first_fail_year around n_d, rmd_over_cap after n_d, T5, VS1.
G. Triggers T1-T6 (design D.1) with numbers, and the adoption rule (D.3) for VM1, VM4, VM5, VS1 on married data and on the single side grid; the married-or-general test. V6/V7 reported against V0 for couples too (Roth-last cost included).
H. REFINEMENT DECISION: is any rule refinement needed for married retirees? State the evidence for and against each candidate, and what the full married grid must confirm. Be explicit about statistical power (number of rule failures).
I. What this cannot say; open items for the full married grid (BU-4 and other specs, Tier 2 for vcases couples).
Return the full report text (plain wording, every number with its table or file) in 'report'.`, { label: 'analyze', phase: 'Analyze', schema: ANA_SCHEMA })

phase('Verify')
const V_SCHEMA = {
  type: 'object',
  properties: { findings: { type: 'array', items: { type: 'object', properties: {
    severity: { type: 'string', enum: ['blocker', 'major', 'minor'] }, claim: { type: 'string' }, problem: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' } },
    required: ['severity', 'claim', 'problem', 'evidence', 'fix'] } } },
  required: ['findings'],
}
const VERIFIERS = [
  { key: 'implementation', lens: 'Implementation and provenance: were the cells produced by the audited code (md5/sha, file times, date pin, rules_rev)? Are cell counts complete per the grid lists? Re-run at least 6 random cells (married, single version, S2, side grid) and compare exactly. Check that no variant used start-of-year-violating or re-solve logic, and that VM5 keeps Roth last.' },
  { key: 'numbers', lens: 'Numbers: independently recount every headline number in the report from raw cells with your own script (fail rates, classes, rescues/breaks, guardrail counts, trigger values, adoption-rule items, survivor results, paired married-vs-single deltas and CIs). Report every mismatch.' },
  { key: 'interpretation', lens: 'Interpretation skeptic: does the refinement decision follow from the evidence and the design\'s adoption rule? Is power adequate? Are married-specific effects separated from general rule effects? Are known gaps (SS option B residual, pre-65 Medicare, Roth retainer, survivor-arm modelling choices) stated fairly? Is anything overclaimed?' },
]
const vres = await parallel(VERIFIERS.map(v => () => agent(`${COMMON}
You are an adversarial verifier of the IV-1 married pilot. Report text:
<<<REPORT
${ana ? ana.report : '(analysis failed)'}
REPORT>>>
Tables: ${M}/analysis/tables/. Lens: ${v.lens}
Report only real problems with evidence.`, { label: `verify:${v.key}`, phase: 'Verify', schema: V_SCHEMA })))
const findings = vres.filter(Boolean).flatMap((r, i) => r.findings.map(f => ({ ...f, verifier: VERIFIERS[i].key })))
log(`${findings.length} verifier findings`)

phase('Finalize')
const fin = await agent(`${COMMON}
YOUR TASK: finalize the IV-1 married pilot report. Check every verifier finding against code and data yourself; apply or reject with reasons; re-run cells or tables if code or analysis changes (keep run_all.sh as the single rebuild). Then return the final report text with a closing section "What was checked" (build gates, audit rounds, verifier findings and their verdicts).
Analysis result: ${JSON.stringify(ana ? { headline: ana.headline, refinement_decision: ana.refinement_decision, notes: ana.notes } : null)}
Report draft:
<<<REPORT
${ana ? ana.report : ''}
REPORT>>>
Findings:
${JSON.stringify(findings, null, 1)}`, { label: 'finalize', phase: 'Finalize', schema: {
  type: 'object', properties: { headline: { type: 'string' }, refinement_decision: { type: 'string' }, report: { type: 'string' }, applied: { type: 'string' }, rejected: { type: 'string' }, reruns: { type: 'string' }, full_grid_notes: { type: 'string' } },
  required: ['headline', 'refinement_decision', 'report', 'applied', 'rejected', 'reruns', 'full_grid_notes'] } })

return { b1, b2, audit_issues_left: issues, run, ana: ana && { headline: ana.headline, refinement_decision: ana.refinement_decision, notes: ana.notes }, findings_count: findings.length, fin }
