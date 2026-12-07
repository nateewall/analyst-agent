export const meta = {
  name: 'married-support-map',
  description: 'Read-only map of what married retirees need in the replay stack and Owl, then a design with adversarial review',
  phases: [
    { title: 'Map', detail: 'parallel readers: Owl married model, replay single-person assumptions, married specs and draws' },
    { title: 'Design', detail: 'mapping + per-spouse rule generalization + refinement candidates + pilot choice' },
    { title: 'Review', detail: 'adversarial reviewers try to break the design' },
    { title: 'Settle', detail: 'final design doc' },
  ],
}

const S = args.scratch
const B = `${S}/replay_scope/broad`
const M = `${S}/replay_scope/married`
const OWL = `${S}/integrate/.venv/lib/python3.13/site-packages/owlplanner`
const PY = `${S}/integrate/.venv/bin/python`

const COMMON = `
CONTEXT (read carefully; you have no other context)
- We have a working "replay" methodology for SINGLE retirees: Owl (owlplanner, HiGHS) solves a deterministic plan (objective maxBequest with a netSpending need). A rule ("V0, shares with guardrails", rules_rev 2026-12-06b) then replays that plan's year-by-year decisions on stochastic market paths, one year at a time, with no re-solving. Owl's own per-path hindsight re-solve (OwlCore.simulate, "truth", config F03) is the yardstick: a rule failure that Owl funds on the same path is "rule-caused".
- V0 steps per year: (1) apply the plan's withdrawal SHARES to the path's balances; (2) cap the Roth conversion at xmax; (3) the conversion cannot take the RMD's room; (4) HSA share capped at the medical cap; (5) RMD floor on the pre-tax withdrawal; (6) income cap: pretax_to_target under start_of_year_view, cut conversions first, then pre-tax withdrawal, never below RMD; (7) top-up shortfall via Year.fill/order_fill in order taxable -> pre-tax -> HSA(capped) -> Roth (Roth last is the owner's explicit preference); (8) surplus deposited to taxable. Variants V1-V5 drop or change single guardrails; V6 = top-up order taxable, HSA, Roth, pre-tax; V7 = cap-aware top-up (taxable, pre-tax only up to the income cap's room, HSA, Roth, then any remaining pre-tax). Account indices: 0 taxable, 1 pre-tax, 2 Roth, 3 HSA.
- Code for the single replay lives in ${B}: cases/ (convert.py turns benchmark persona records into Owl PlanDocuments and REFUSES married records; catalog.py; load.py; run_cases.py; manifest.json lists 12 married specs excluded: BR-7, BU-4, IV-1, IV-2, IV-3, IV-5, IV-7, SR-1, SR-2, SR-3, SR-5, SR-7), rules/ (replay_base.py params_from_plan with assertions, rules.py the rule and variants, cases.py Setup, run_cell.py, truth_cell.py, truth.py, owl_pinned.py), run/ (grid.py, replay_phase.py, truth_phase.py). Read ${B}/cases/convert_report.md and ${B}/rules/replay_report.md for how the single mapping was done. A V6/V7 top-up test is running right now and may edit ${B}/rules/rules.py and ${B}/run/grid.py: DO NOT EDIT ANY FILE under ${B} or the repo. This workflow is READ-ONLY except for writing your own notes under ${M}/map/.
- The adapter is ${S}/integrate/src/analyst_agent/engines/owl/ (case.py accepts one or two names; core.py has OwlCore.simulate/_many/_on_path/pins). Owl source: ${OWL} (plan.py, socialsecurity.py, tax_federal.py, config/). Benchmark: ${S}/integrate/benchmark/ (skills/retirement-scenario-synth/SKILL.md defines the record; ranges/specs/<ID>_record_params.yaml; mccheck_lite/project.py is the record's own reference simulator). Hand-built cases: ${S}/perf/damping/verify/vcases.py (has several two-person cases).
- Python with owlplanner and pyarrow: ${PY}. Running small read-only probes (build an Owl plan in memory, inspect matrices, solve ONE deterministic plan) is fine, but do not run any batch/grid and keep any single probe under ~3 minutes of CPU: a 4-worker grid may be running on this 4-CPU machine. If ${S}/perf/cpu.lock exists and is held, prefer reading code over solving.
- The record semantics for married (SKILL.md "The record"): money fields are household totals; p1 (birth_year) owns balance_pre; spouse_birth_year is p2; both claim Social Security at ss_age, each in their own year; planning_year is the last year of the plan for the household; filing_status married files jointly. mccheck_lite/project.py: ss_split p1 = 1-share, p2 = share when spouse_salary_share > 0, else p1 gets all; RMD only from p1's pre-tax; n65 counts both people; no death modeled.
- Cite file:line for every claim about code. Say plainly when you could not confirm something.
`

const MAP_SCHEMA = {
  type: 'object',
  properties: {
    notes_path: { type: 'string' },
    findings: { type: 'array', items: { type: 'object', properties: {
      topic: { type: 'string' }, fact: { type: 'string' }, evidence: { type: 'string' }, implication_for_replay: { type: 'string' },
    }, required: ['topic', 'fact', 'evidence', 'implication_for_replay'] } },
    open_questions: { type: 'array', items: { type: 'string' } },
  },
  required: ['notes_path', 'findings', 'open_questions'],
}

const READERS = [
  { key: 'owl_married', prompt: `${COMMON}
YOUR TASK: map Owl's two-person (married) model as it bears on a year-by-year replay of a plan. Write notes to ${M}/map/owl_married.md.
Answer, with file:line:
1. Account structure for two people: are taxable/pre-tax/Roth/HSA per individual (index i)? How are withdrawals w_ijn, conversions x_in, deposits, balances indexed? Is maxRothConversion (xmax) per person or household? Can a person with zero pre-tax convert?
2. Death of the first spouse: how n_d (first death year) and i_d (who dies) are determined from life expectancies; what happens to each account at death (spousal transfer fraction phi_j, partial bequest to heirs, which year); filing status switch to single (which year exactly); survivor spending fraction chi and the spending profile; what happens if both have the same last calendar year (no survivor phase?).
3. RMDs: per individual by own age and own pre-tax balance? What table? What happens to an inherited spouse's pre-tax for the survivor's RMD?
4. Taxes for married: MFJ brackets/standard deduction (+65 additions per spouse), switch at death; IRMAA thresholds married vs single and the two-year look-back; NIIT; SS taxation with married thresholds; how Owl counts Medicare premiums for two people (each person's own Part B from 65?).
5. HSA: medical cap per person or household (_add_hsa_medical_cap and setMedicalExpenses); HSA ownership and transfer at death.
6. Social Security: own PIA per person, spousal benefit (automatic? can it be turned off? exact formula and timing, reduction for early claim), survivor benefit stream and survivor_claim_age. Given a household record paying ss_income split p1=1-share / p2=share from each person's own claim year (share in [0,0.5], 0 means p1 gets it all), what PIAs and options reproduce that household income in Owl as closely as possible? Quantify any residual gap for typical draws (spousal top-up when p2's PIA < half of p1's).
7. Objective and bequest: maxBequest for two people — bequest measured at the end of the last survivor; the heirs' rate; partial bequest at first death; how netSpending is defined for a couple (household) and how it changes after the first death.
8. The adapter: does engines/owl/case.py + core.py fully support two people end to end (PlanDocument fields, pins of year-1 conversion per person, simulate/_many per path, figures like net_to_heirs)? Anything that assumes one person?
Return findings with implications for a per-spouse replay rule.` },
  { key: 'replay_single', prompt: `${COMMON}
YOUR TASK: list every single-person assumption in the replay stack, and what a two-person version needs. Write notes to ${M}/map/replay_single_assumptions.md.
Read fully: ${B}/rules/replay_base.py, ${B}/rules/rules.py, ${B}/rules/cases.py, ${B}/rules/run_cell.py, ${B}/rules/truth_cell.py, ${B}/rules/owl_pinned.py, ${B}/cases/convert.py, ${B}/cases/load.py, ${B}/cases/catalog.py, ${B}/cases/run_cases.py, ${B}/run/grid.py, ${B}/run/replay_phase.py, ${B}/run/truth_phase.py.
For each: file:line, what it assumes (one individual axis, single filing, one RMD, one HSA cap, one conversion, one SS stream, Medicare premiums for one, IRMAA single thresholds, death/no-death, assertions in params_from_plan that refuse two people), and the concrete change needed for two people (with and without a first-death year inside the horizon). Pay special attention to: how plan quantities (shares, conversions x, RMD factor rho, the income target O_plan, Year.pretax_to_target, Year.start_of_year_view, Year.hsa_room, Year.fill, order_fill) would generalize to accounts indexed (person, type); how the tax function used by pretax_to_target computes tax (does it reuse Owl's own tax code or reimplement it?) and whether it can do MFJ and the switch to single; how per-path market returns are applied; the success test (spending < need*(1-2e-5)); per_path outputs; counters. Also note how the 'vcases' singles were built and whether two-person vcases exist in ${S}/perf/damping/verify/vcases.py and what life expectancies/survivor phases they have.
Estimate the size of the change (lines/functions) and the main risks.` },
  { key: 'married_specs', prompt: `${COMMON}
YOUR TASK: characterize the 12 married specs and their draws, and recommend ONE pilot spec. Write notes to ${M}/map/married_specs.md.
1. Read each ${S}/integrate/benchmark/ranges/specs/<ID>_record_params.yaml and <ID>.md for BR-7, BU-4, IV-1, IV-2, IV-3, IV-5, IV-7, SR-1, SR-2, SR-3, SR-5, SR-7: persona, claim, ranges (ages, spouse gap, ss_age, spouse_salary_share, balances, expenses, health, state, mix), constraints.
2. Find out exactly how the single run drew its 8 records per spec (seed rule in ${B}/cases/manifest.json 'seed_rule', the sampler code in ${S}/integrate/benchmark/mccheck_lite/sampler.py and ${B}/cases/run_cases.py / catalog.py). Using the SAME rule, draw the 8 records for each married spec in a throwaway script under ${M}/map/ (do not run Owl), and save them to ${M}/map/married_draws.json. Summarize per spec: p1/p2 ages in 2026, years until each claims SS, years until p1's RMDs, pre-tax share of wealth, need vs SS, funded_ratio, the ss_split, state (any state income tax? any pension exemption the replay refuses?).
3. List anything in these records the single converter refuses besides 'married' (working in 2026? contributions? inherited IRA? basis?). BR-7 is a ss_bridge slot P7 interaction; BU-4 is a widowed persona flipped to married: describe them.
4. Two-person vcases in ${S}/perf/damping/verify/vcases.py: list them with ages, life expectancies (is there a survivor phase, how many years), balances by person, SS, and whether anything in them would be refused.
5. Recommend ONE pilot spec for building married support: it should be representative of most married specs, feasible in Owl at its need, and exercise conversions, the income cap, RMDs and Social Security timing for both spouses. Give the reason and a runner-up.` },
]

phase('Map')
const maps = await parallel(READERS.map(r => () => agent(r.prompt, { label: `map:${r.key}`, phase: 'Map', schema: MAP_SCHEMA })))
const mapText = maps.map((m, i) => m ? `### ${READERS[i].key}\nnotes: ${m.notes_path}\n` + m.findings.map(f => `- [${f.topic}] ${f.fact} (evidence: ${f.evidence}) => ${f.implication_for_replay}`).join('\n') + `\nOpen: ${m.open_questions.join(' | ')}` : `### ${READERS[i].key}\n(reader failed)`).join('\n\n')

phase('Design')
const DESIGN_SCHEMA = {
  type: 'object',
  properties: {
    design_path: { type: 'string' },
    pilot_spec: { type: 'string' },
    summary: { type: 'string' },
  },
  required: ['design_path', 'pilot_spec', 'summary'],
}
const design = await agent(`${COMMON}
YOUR TASK: write the design for married support of the replay methodology, at ${M}/design.md. You may read any notes under ${M}/map/ and any source. Mapping results from three readers:

${mapText}

The design must cover, concretely enough that a build agent can implement it without guessing:
A. Record -> Owl married PlanDocument mapping (convert): names/sexes/DOBs/life expectancies (faithful to the record: both alive through planning_year, so no survivor phase, unless Owl forces one), account ownership for each account type (p1 owns pre-tax per the record; choose and justify for taxable/Roth/HSA), Social Security PIAs and any Owl option to match the record's household benefit (quantify the residual gap), spending need for a couple (netSpending with TWO Medicare base premiums once each person is 65; the pre-65 gap per person), other_medical_expenses / HSA cap, conversion cap (xmax per person vs household: keep the single run's $100k household-equivalent meaning and say how), heirs' rate, objective. List what is refused and why.
B. Replay rule generalization to two people for V0..V7, step by step (shares per (person, account); conversions per person; RMD per person; HSA cap; income cap with MFJ tax; top-up order across persons — define a deterministic tie rule, e.g. within each account type fill the person with the larger RMD pressure first, or proportional to room, and justify; surplus to whose taxable). The single-person path must stay bit-identical (regression).
C. Survivor phase support (needed for two-person vcases with different life expectancies, and for a survivor sensitivity): what the replay must do in the first-death year (account transfers exactly as Owl, filing switch timing, spending drop, RMD of inherited pre-tax, SS survivor stream which is deterministic), and what happens to the plan's shares for the deceased's accounts.
D. Candidate rule refinements specific to married households that the pilot should TEST (each as a variant with a clear on/off definition), e.g.: income-cap target under MFJ vs the survivor's single brackets after first death; per-person vs household conversion cap; top-up person order; IRMAA joint thresholds. For each say what evidence would show it is needed (e.g. rule-caused failures concentrated around first death, or a measurable heirs/tax gap vs Owl with no failure difference). Respect: no path-level re-solve logic of any kind; Roth last in the top-up is the owner's preference.
E. Checks for the build: single-person bit-identical regression on existing cells; two-person mean-path check (replaying the plan on Owl's own mean/deterministic path reproduces the plan's withdrawals, conversions, taxes and spending to tight tolerance, before AND after a first death); per-person RMD check; SS check vs Owl's own benefit arrays; unit checks of each step.
F. Pilot choice (one spec, 8 draws) plus a survivor sensitivity on it (e.g. p1 dies at a fixed earlier age, all else equal), the cells to run (plans x scenarios x banks x variants), Owl truth F03 on mc100, and compute estimates (measure one married deterministic solve time and one married per-path simulate time on mc100 if the lock is free, else estimate from LP size). Then the full married grid plan (12 specs x 8 draws + two-person vcases; plans, scenarios, banks, variants, truth) with compute estimates, keeping the analysis comparable with the single broad run (${B}/report.md) and the top-up test (${B}/topup/report.md when it exists).
G. Risks, open questions, and anything you could not confirm.
Return the path, the pilot spec, and a 10-line summary.`, { label: 'design', phase: 'Design', schema: DESIGN_SCHEMA })

phase('Review')
const REV_SCHEMA = {
  type: 'object',
  properties: {
    issues: { type: 'array', items: { type: 'object', properties: {
      severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
      section: { type: 'string' }, issue: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' },
    }, required: ['severity', 'section', 'issue', 'evidence', 'fix'] } },
  },
  required: ['issues'],
}
const LENSES = [
  { key: 'owl_fidelity', lens: 'Owl fidelity: does every claim about Owl\'s married model (accounts per person, death transfer, filing switch timing, RMDs, SS spousal/survivor, HSA cap, Medicare for two, IRMAA, xmax) match the Owl source? Re-read the cited lines and try to prove each claim wrong. Also check the record->Owl mapping reproduces the record (SS household totals, ownership, need).' },
  { key: 'rule_correctness', lens: 'Rule correctness: will the per-person generalization of V0..V7 reproduce the plan exactly on the deterministic path (before and after a first death), keep the single-person cells bit-identical, and keep every guardrail meaning the same (RMD floor per person, income cap under MFJ, HSA cap, top-up order with Roth last)? Find cases where the design is ambiguous or would double-count or lose money (transfers at death, surplus deposit, conversions from a person with no pre-tax).' },
  { key: 'experiment_design', lens: 'Experiment design: will the pilot and full grid actually answer "is any rule refinement needed for married retirees" and give a complete picture comparable with the single broad run? Check the variants tested, the classification (market/tie/rule at 0.1% band), the survivor sensitivity, sample sizes, compute estimates (are they plausible?), and that nothing introduces path-level re-solve logic.' },
]
const reviews = await parallel(LENSES.map(l => () => agent(`${COMMON}
You are an adversarial reviewer. Read the design at ${design ? design.design_path : M + '/design.md'} and the notes under ${M}/map/. Lens: ${l.lens}
Report only real issues with evidence (file:line or a probe you ran). Default to reporting an issue when a claim cannot be confirmed from source.`, { label: `review:${l.key}`, phase: 'Review', schema: REV_SCHEMA })))
const issues = reviews.filter(Boolean).flatMap((r, i) => r.issues.map(x => ({ ...x, lens: LENSES[i].key })))
log(`${issues.length} review issues: ${issues.filter(x => x.severity === 'blocker').length} blocker, ${issues.filter(x => x.severity === 'major').length} major`)

phase('Settle')
const fin = await agent(`${COMMON}
YOUR TASK: settle the design. Read ${M}/design.md and these adversarial review issues. For each, check it against source yourself, then either fix the design or reject it with a reason. Update ${M}/design.md in place and append a section "Review log" listing each issue, verdict (fixed / rejected) and reason. Keep plain wording.

ISSUES:
${JSON.stringify(issues, null, 1)}

Return: the final pilot spec, a 15-line summary of the design (mapping, rule generalization, survivor handling, refinement variants to test, checks, pilot cells, full-grid cells, compute estimates), and the list of open questions that only running code can settle.`, { label: 'settle', phase: 'Settle', schema: {
  type: 'object', properties: { pilot_spec: { type: 'string' }, summary: { type: 'string' }, open_questions: { type: 'array', items: { type: 'string' } }, fixed: { type: 'integer' }, rejected: { type: 'integer' } },
  required: ['pilot_spec', 'summary', 'open_questions', 'fixed', 'rejected'] } })

return { maps: maps.map(m => m && m.notes_path), design, issues_count: issues.length, fin }
