export const meta = {
  name: 'married-full-grid',
  description: 'Run all married specs (M1, Tier 1) plus Tier 2 for two-holder couples with Owl truth, then a combined single+married report with adversarial verification',
  phases: [
    { title: 'Prepare', detail: 'feasibility of 88 records, grid lists, state-tax checks' },
    { title: 'Tier2', detail: 'build rules2.py for two holders, checks E8/E9, audit and fix' },
    { title: 'Run', detail: 'record grid, truth, single versions, survivor arms, Tier 2 couples (resumable)' },
    { title: 'Analyze', detail: 'married results by spec, refinement decision, combined single+married picture' },
    { title: 'Verify', detail: 'implementation, numbers, interpretation verifiers' },
    { title: 'Finalize', detail: 'apply findings, final report text' },
  ],
}

const S = args.scratch
const B = `${S}/replay_scope/broad`
const M = `${S}/replay_scope/married`
const PY = `${S}/integrate/.venv/bin/python`

const COMMON = `
CONTEXT (you have no other context; read what is named)
- The owner's request: after a one-spec married pilot, "test out the performance of the married specs so we have a complete picture of this methodology for both single and married retirees." Also determine whether any rule refinement is needed for married retirees.
- The method: Owl (owlplanner + HiGHS) solves a deterministic plan; a rule replays it year by year on market paths with NO re-solve. V0 = shares with guardrails (rules_rev 2026-12-06b); V1-V5 drop or change single guardrails; V6 = pre-tax last; V7 = cap-aware top-up; candidate refinements VM1 (bracket-edge cap), VM4 (IRMAA guard), VM5 (cap-aware, Roth last), VS1 (pre-death bracket fill), and for two holders VM2 (household xmax) and VM3 (older spouse first). Owl's per-path hindsight re-solve (truth, CFG=F03) is the yardstick; classes market / tie / rule at 0.1% (also 0.2/0.31/0.64% and the married band b_m).
- Read first: ${M}/design.md (the design, with review log), ${M}/pilot_report.md (the finished IV-1 pilot: no refinement for IV-1 couples; its 'full_grid_notes' items are repeated below), ${B}/report.md (single broad run), ${B}/topup/report.md (single top-up test). Code: ${M}/cases (convert_married.py, catalog_married.py, manifest.json), ${M}/rules (Tier 1 in replay_base.py, rules.py with variants and counters, cases.py Setup with setup cache keyed doc_hash-owl-date-arm plus a code stamp), ${M}/run (grid_married.py, drivers, run_all.sh), ${M}/checks (E1-E11 scripts, vm4_overlap.py), ${M}/analysis (pilot analysis scripts and run_all.sh). Raw cells: ${M}/raw/replay/<case_id>/ and ${M}/raw/truth/<case_id>/; the pilot's IV-1 cells and the single side grid are there and must be reused, not re-run.
- PILOT CARRY-OVER NOTES:
  1. VM4: run checks/vm4_overlap.py on new records; report G_vm4_mechanism (cut, short, undone in cut years, missed). VM4 stays as built (vm4-1 threshold); it can only act in years with a conversion left to cut. BU-4 (early RMDs, MAGI near the joint IRMAA tier-1 edge) is where it matters.
  2. T6 (married minus single version) by plan, with record-cluster CIs.
  3. b_m: use "today" truth where it exists; single-version b_m figures are approximate.
  4. T5 clause b's 2x threshold is an analysis choice; state it.
  5. Survivor edge events: flag cells where the RMD floor or "plan's pre-tax at 0" fire and check them against setup convergence (iteration-limit plans).
  6. Heirs: on paths both fund, next to all-path medians.
  7. Pre-65 Medicare gap: report against the record, separately from T6.
  8. Power: show per-record concentration of rule failures.
  9. V6/V7 for couples: report Roth-last cost relatively as well as per 100 paths.
  10. Tier 2, the vcases couples, T3/T4, E8, E9 are built in THIS step.
- SCOPE OF THIS STEP:
  a. Records: the 11 married specs not yet run, 8 draws each (r0-r7): BU-4, IV-2, IV-3, IV-5, IV-7, BR-7, SR-1, SR-2, SR-3, SR-5, SR-7 (88 records), mapping M1 (Tier 1). Feasibility first; a record Owl cannot fund at its need is owl_failed with a maxSpending probe, as in the single run, and is reported, not dropped silently.
  b. For each feasible M1 record: the same per-record cell set the pilot ran (grid.replay_cells 252 + VM1 22 + VM5 22 + VM4 11) and Owl truth F03 (10 distinct scenarios x 2 plans). "today" truth (base x 2 plans) for draws r0 and r1 of every spec.
  c. Single versions (<record>@single) for draws r0-r3 of every spec (V0, V6, V7, VM1, VM5 on mc100 x 10 scenarios x 2 plans + VM4 optimized, and F03 20 each), for the paired married-minus-single test (T6).
  d. Survivor arms: S2 in full on BU-4 r0-r7 (as the pilot ran S2 on IV-1); S2, S2-60 and S1 base-scenario only on every other feasible record. No xmax167.
  e. Tier 2 (design B.4, C.5): rules2.py with Year2, year_taxes2, per-person shares/RMD/penalty/xmax, household HSA group room, death transfer, eta deposits; checks E8 (Tier 2 vs Tier 1 on M1 and S2 plans) and E9 (vcases couples mean path, roth_early_blocked count, spouse-order test). Then the two-person vcases from ${S}/perf/damping/verify/vcases.py (see ${M}/map/vcases_couples.json; pension_couple is refused) with V0-V7, VM1, VM4, VM5, VM2, VM3, VS1 where it applies, on both banks / all scenarios as the single vcases ran, and F03 truth. VM2/VM3 results are read only if the spouse-order test passes.
- Owner defaults (no need to ask): M1 mapping; option B Social Security; doubled pre-65 Medicare gap reported as a known gap; a spouse under 59 1/2 holding Roth in Tier 2 is blocked from Roth top-up (roth_early_blocked counted), not refused; V6/V7 and any variant breaking Roth last are reported, never adopted; the Roth retainer is tracked and reported, not enforced.
- HARD RULES: no path-level re-solve logic of any kind. Roth stays last for any adoptable variant. Start-of-year information only. Never edit anything under ${B}; do not change finished pilot cells; never touch a git repo (/home/user/analyst-agent and ${S}/integrate stay clean). Work under ${M}. Single-person cells must stay bit-identical (re-run E1/E6 after any rule-code change). No model names in files. Plain wording; avoid "playbook" and "Part N".
- COMPUTE: 4 CPUs; Python ${PY}. Every Owl solve or batch holds ${S}/perf/cpu.lock (flock), date pinned to 2026-12-06 (FixedDate), date_pin recorded in cells. Foreground commands at most 10 minutes; background commands at most 2 hours, so long jobs are resumable drivers started detached (setsid nohup, pid file) in chunks, waited on with Monitor until-loops, never sleep. Drivers skip finished cells. The container can restart: on start, check ps against pid files, remove partial/temporary cell files, and resume. Two agents may be working at once (record grid runner and Tier 2 builder): both take the flock for any CPU-heavy job, and the runner releases it between chunks so the other can get in.
- OUTPUT: code, JSON, CSV and tables under ${M}. Subagent writes of report*.md files are refused; return report text in structured output.
`

const GEN = {
  type: 'object',
  properties: { ok: { type: 'boolean' }, summary: { type: 'string' }, files: { type: 'array', items: { type: 'string' } }, notes: { type: 'string' } },
  required: ['ok', 'summary', 'files', 'notes'],
}
const AUD = {
  type: 'object',
  properties: { issues: { type: 'array', items: { type: 'object', properties: {
    severity: { type: 'string', enum: ['blocker', 'major', 'minor'] }, where: { type: 'string' }, issue: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' } },
    required: ['severity', 'where', 'issue', 'evidence', 'fix'] } } },
  required: ['issues'],
}
const RUN = {
  type: 'object',
  properties: { complete: { type: 'boolean' }, counts: { type: 'string' }, errors: { type: 'integer' }, notes: { type: 'string' } },
  required: ['complete', 'counts', 'errors', 'notes'],
}

async function runUntilDone(label, task, maxTries) {
  let r = null
  for (let k = 1; k <= maxTries; k++) {
    r = await agent(`${COMMON}\n${task}\n(attempt ${k}; if an earlier attempt left drivers running, wait for them rather than starting new ones)`, { label: `${label}:${k}`, phase: 'Run', schema: RUN })
    if (r && r.complete) return r
    log(`${label} attempt ${k} incomplete: ${r ? r.notes.slice(0, 200) : 'agent failed'}`)
  }
  return r
}

// Two independent tracks, run concurrently: (A) records: prepare -> run; (B) Tier 2: build -> audit/fix -> run couples
const trackA = (async () => {
  phase('Prepare')
  const prep = await agent(`${COMMON}
YOUR TASK (records, prepare): 
1. Build setups (feasibility) for the 88 new M1 records, then the single versions (r0-r3 of each spec), then the survivor arms in scope (S2 full on BU-4; S2, S2-60, S1 on the other feasible records), under the lock with the date pinned. Report per spec: ok / owl_failed (with the maxSpending probe result as a share of the need) / refused, with reasons.
2. Run E2, E4 and E10-style data checks on every new ok plan (as the pilot did), plus a state-tax check on the specs with a state income tax (IV-5, SR-5 and any other): Owl's married state tax vs the replay's state tax on the mean path.
3. Run E3 (mean path) on every new ok M1 plan and arm, and E7 (Owl pinned) on at least 2 records per spec and every BU-4 S2 plan.
4. Extend ${M}/run/grid_married.py with the full-grid sets (names distinct from the pilot sets), and print cell counts by set and the expected compute (use the pilot's measured per-cell times).
Write JSON under ${M}/checks/out/full_*.json. Return ok=false with the reason if a gate fails.`, { label: 'prepare', phase: 'Prepare', schema: GEN })
  const run = await runUntilDone('run-records', `Preparation result: ${JSON.stringify(prep)}
YOUR TASK (records, run): run every full-grid record cell from grid_married.py: M1 replay and F03 truth for feasible records, "today" truth for r0/r1 of each spec, single versions, survivor arms. Order: M1 truth + replay spec by spec (BU-4 first), then single versions, then survivor arms, then "today". Release the CPU lock between chunks (a Tier 2 builder may need it briefly). When all are finished, write ${M}/raw/run_counts_full.json and rebuild the index. Do not return until finished unless something is broken that you cannot fix.`, 10)
  return { prep, run }
})()

const trackB = (async () => {
  phase('Tier2')
  const t2 = await agent(`${COMMON}
YOUR TASK (Tier 2 build): implement design B.4 and C.5 in ${M}/rules/rules2.py (Year2, year_taxes2, per-person state; V0-V7, VM1, VM4, VM5 per person; VM2, VM3, VS1), its run_cell entry, the vcases couples as cases (convert from ${S}/perf/damping/verify/vcases.py; see ${M}/map/vcases_couples.json; refuse pension_couple with the reason), setups for them (and their spouse-reversed versions for the spouse-order test), and checks: E5 Tier 2 unit tests (Year2 at P=2 and P=3 against a per-path loop, deposit split, transfer timing, pro rata splits, HSA group room, deceased share 0 after death), E8 (Tier 2 against Tier 1 on the 8 IV-1 M1 plans within $0.01 per path-year, and on the IV-1 S2 plans within the tie band), E9 (vcases couples: mean path to E3's bars, roth_early_blocked counts, spouse-order test on mc100 base), E7 for tests_couple and modest_couple. Single cells must stay bit-identical (rules2.py is a new module; confirm rules.py/replay_base.py unchanged or re-run E1/E6). Add the Tier 2 cell sets to grid_married.py (distinct set names): the same per-case set as the single vcases had in the broad run plus VM1/VM4/VM5/VM2/VM3 (and VS1 where a death falls inside the horizon), with F03 truth. CPU-heavy checks take the flock; another agent may be running the record grid, so expect to wait for the lock between its chunks.`, { label: 'tier2:build', phase: 'Tier2', schema: GEN })
  let issues = []
  const auds = await parallel([
    () => agent(`${COMMON}\nAdversarial audit of the Tier 2 build (${JSON.stringify(t2)}). Lens: does rules2.py reproduce Owl's two-holder model exactly (per-person RMDs, death transfer timing and fractions, filing switch, eta deposits, HSA group room, per-person xmax, Medicare for two, SS survivor), keep every V0 guardrail's meaning, and pass E8/E9 for real? Re-run E8 on 2 plans and E9 on 1 couple yourself. Report only real issues with evidence.`, { label: 'tier2:audit-model', phase: 'Tier2', schema: AUD }),
    () => agent(`${COMMON}\nAdversarial audit of the Tier 2 build (${JSON.stringify(t2)}). Lens: rule definitions and experiment validity: VM2/VM3/VS1 against design D.1, start-of-year info only, no re-solve, Roth last, flags-off = V0 bit for bit, the spouse-order test's logic and thresholds, the vcases couples conversions (ages, horizons, balances by person, refusals), and the Tier 2 cell lists. Report only real issues with evidence.`, { label: 'tier2:audit-rules', phase: 'Tier2', schema: AUD }),
  ])
  issues = auds.filter(Boolean).flatMap(a => a.issues)
  let fix = null
  for (let k = 1; k <= 2 && issues.some(i => i.severity !== 'minor'); k++) {
    fix = await agent(`${COMMON}\nTier 2 audit issues (round ${k}): ${JSON.stringify(issues, null, 1)}\nVerify each against the code; fix real ones; re-run affected checks (E5 Tier 2, E8, E9, E7, and E1/E6 if any shared code changed). Record verdicts in ${M}/checks/out/tier2_audit_round${k}.json.`, { label: `tier2:fix${k}`, phase: 'Tier2', schema: GEN })
    const re = await agent(`${COMMON}\nRe-audit the Tier 2 fixes (issues ${JSON.stringify(issues)}; fixer ${JSON.stringify(fix)}). Confirm each fix with a re-run; report remaining issues only.`, { label: `tier2:reaudit${k}`, phase: 'Tier2', schema: AUD })
    issues = re ? re.issues : []
  }
  const blocked = issues.some(i => i.severity === 'blocker')
  if (blocked) { log('Tier 2 gate closed: blocker issues remain; couples grid not run'); return { t2, issues, fix, run: null } }
  const run = await runUntilDone('run-tier2', `Tier 2 build: ${JSON.stringify(t2)}; remaining minor issues: ${JSON.stringify(issues)}.
YOUR TASK (Tier 2 run): run every Tier 2 cell set in grid_married.py (vcases couples replay and F03 truth, and the spouse-order cells). Another agent may be running the record grid; take the flock per chunk and release it between chunks. When finished, write ${M}/raw/run_counts_tier2.json.`, 8)
  return { t2, issues, fix, run }
})()

const [A, Bt] = await Promise.all([trackA, trackB])

phase('Analyze')
const ANA = {
  type: 'object',
  properties: { headline: { type: 'string' }, refinement_decision: { type: 'string' }, combined_picture: { type: 'string' }, report: { type: 'string' }, tables_dir: { type: 'string' }, notes: { type: 'string' } },
  required: ['headline', 'refinement_decision', 'combined_picture', 'report', 'tables_dir', 'notes'],
}
const ana = await agent(`${COMMON}
Records track: ${JSON.stringify(A)}
Tier 2 track: ${JSON.stringify(Bt)}
YOUR TASK: analyse the full married run and write the combined report. Extend ${M}/analysis (keep one run_all.sh that rebuilds everything from raw; pool the pilot IV-1 cells with the new records; tables under ${M}/analysis/tables_full/).
Sections:
A. What ran: specs, records, feasibility by spec (owl_failed with maxSpending share), cells and truth counts, known mapping gaps (SS option B residual, pre-65 Medicare, state tax check), Roth retainer.
B. How often the method fails for couples: V0 vs Owl by spec, plan and scenario; 1,000-path bank; V1-V7 and VM variants side by side.
C. Why: classes at 0.1% / b_m (+ the wider bands), where rule failures fall (first_fail_year, how short, per-record concentration), "rule funds, Owl fails".
D. Guardrails for couples: the broad run's event table (how often each guardrail fires, per spec), with single comparisons.
E. Married vs single: T6 paired by spec and plan (with CIs); and the unpaired comparison of every married spec with the single broad run.
F. Survivor arms: S2 in full on BU-4; S2 / S2-60 / S1 on all; T5; VS1; edge events.
G. Two holders (Tier 2): vcases couples results, E8/E9, spouse-order test, VM2/VM3 (T3/T4), roth_early_blocked.
H. Triggers T1-T6 and the adoption rule (design D.3) for every candidate on all married data and on the single side grid; married-or-general test; V6/V7 Roth-last cost for couples (relative and per 100 paths).
I. REFINEMENT DECISION for married retirees, with power stated.
J. THE COMBINED PICTURE for single and married retirees: one table and a short narrative: failure rate vs Owl, gap, rule-caused failures per 100 paths at 0.1% and at the wider band, guardrail activity, top-up order effects (V0/V6/V7), heirs vs Owl, by household type and persona; what the method can and cannot be trusted for; recommended defaults and the owner's open choices (V7 / Roth last).
K. What this cannot say; open items.
Return the full report text in 'report' (plain wording; every number cites its table), plus the combined picture as a standalone short text in 'combined_picture'.`, { label: 'analyze', phase: 'Analyze', schema: ANA })

phase('Verify')
const VF = {
  type: 'object',
  properties: { findings: { type: 'array', items: { type: 'object', properties: {
    severity: { type: 'string', enum: ['blocker', 'major', 'minor'] }, claim: { type: 'string' }, problem: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' } },
    required: ['severity', 'claim', 'problem', 'evidence', 'fix'] } } },
  required: ['findings'],
}
const LENSES = [
  { key: 'implementation', lens: 'Implementation and provenance: cells made by the audited code (hashes, file times, date pin, code stamp); complete cell counts per set; re-run at least 8 random cells across M1, single version, S2, Tier 2 and side grid and compare exactly; single bit-identity still holds; Tier 2 E8/E9 real; no re-solve logic anywhere.' },
  { key: 'numbers', lens: 'Numbers: independently recount every headline and table number the report relies on from raw cells with your own script (fail rates by spec, classes, rule failures, guardrail rates, T6 deltas and CIs, survivor results, Tier 2 results, adoption items, the combined single+married table against broad/report.md and topup/report.md). Report every mismatch.' },
  { key: 'interpretation', lens: 'Interpretation skeptic: does the refinement decision follow from the adoption rule and the evidence, with power stated? Is the combined single vs married picture fair (different personas, funded ratios, mapping offsets)? Are infeasible specs, mapping gaps, Tier 2 limits and survivor-arm modelling choices stated plainly? Anything overclaimed?' },
]
const vres = await parallel(LENSES.map(l => () => agent(`${COMMON}
You are an adversarial verifier of the full married run. Report:
<<<REPORT
${ana ? ana.report : '(analysis failed)'}
REPORT>>>
Tables: ${M}/analysis/tables_full/. Lens: ${l.lens}
Report only real problems with evidence.`, { label: `verify:${l.key}`, phase: 'Verify', schema: VF })))
const findings = vres.filter(Boolean).flatMap((r, i) => r.findings.map(f => ({ ...f, verifier: LENSES[i].key })))
log(`${findings.length} verifier findings`)

phase('Finalize')
const fin = await agent(`${COMMON}
YOUR TASK: finalize the full married report. Check every verifier finding against code and data yourself; apply or reject with reasons; re-run cells or tables if anything changes (keep run_all.sh as the single rebuild). Return the final report text with a closing section "What was checked" (gates, audits, verifier findings and verdicts), the final combined single+married picture as standalone text, and the refinement decision.
Analysis: ${JSON.stringify(ana ? { headline: ana.headline, refinement_decision: ana.refinement_decision, notes: ana.notes } : null)}
Draft report:
<<<REPORT
${ana ? ana.report : ''}
REPORT>>>
Draft combined picture:
<<<CP
${ana ? ana.combined_picture : ''}
CP>>>
Findings: ${JSON.stringify(findings, null, 1)}`, { label: 'finalize', phase: 'Finalize', schema: {
  type: 'object', properties: { headline: { type: 'string' }, refinement_decision: { type: 'string' }, combined_picture: { type: 'string' }, report: { type: 'string' }, applied: { type: 'string' }, rejected: { type: 'string' }, reruns: { type: 'string' } },
  required: ['headline', 'refinement_decision', 'combined_picture', 'report', 'applied', 'rejected', 'reruns'] } })

return { A, Bt, ana: ana && { headline: ana.headline, refinement_decision: ana.refinement_decision, notes: ana.notes }, findings_count: findings.length, fin }
