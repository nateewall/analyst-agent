export const meta = {
  name: 'replay-simulator-scope',
  description: 'Test proportional replay rules against Owl, prototype tail re-solves and shocks, map parity work, then write and review a scope',
  phases: [
    { title: 'Experiment', detail: 'proportional rules; tail re-solves and shocks; code and parity map' },
    { title: 'Verify', detail: 'independent re-runs and audits' },
    { title: 'Scope', detail: 'write the scope' },
    { title: 'Review', detail: 'adversarial review of the scope' },
  ],
}
const S = args.scratch
const W = S + '/integrate'
const OUT = S + '/replay_scope'
const CTX = `Context (read carefully; you are one of several agents).
- Scratch dir: ${S}. Repository worktree: ${W} (branch claude/counterfactual-single-run). Do NOT modify any repository file. Write all scripts and outputs under ${OUT}/<your subdir>.
- Python: ${W}/.venv/bin/python with env ANALYST_AGENT_ENGINES=owl (owlplanner 2026.11.19, highspy 1.16.1). The Owl package source is under ${W}/.venv/lib/python3.13/site-packages/owlplanner.
- The machine has 4 cores shared with other agents. Wrap every timed or CPU-heavy command in \`flock ${S}/perf/cpu.lock <cmd>\` and keep each locked command under about 20 minutes so others can run.
- How the prototype simulates today: ${W}/src/analyst_agent/engines/owl/core.py (OwlCore.simulate). Every path is a full Owl re-solve with hindsight: maxSpending per path gives first-year spending and success (spending >= the need); maxBequest at the need on funded paths gives heirs; 3 stress tests on the first quarter of paths. Conversions are pinned (base plan: zero in every year; optimized plan: first year only); withdrawals are always re-planned. Owl cannot pin withdrawals.
- An earlier replay prototype exists: ${S}/perf/replay/replay.py (single person only; fixed yearly schedule in real dollars plus a fallback rule; re-implements Owl's tax rows from Owl's own tax tables), ${S}/perf/replay/common.py (setup on the demo case), ${S}/perf/replay/followup.py (cheap bisection for sustainable spending). Its verified results are in ${S}/perf/speed_verified.md from the line "######## GROUP replay" (about line 1697) to "######## GROUP llm": all seven figures 0.42 s per plan against 31 s for Owl; out of sample the optimized plan's success is 0.645 on the replay against Owl's 0.675 (6 paths Owl-only), base matches; heirs -20 to -22%; sustainable spending p10 -2 to -3%; base healthcare risk 0.20 vs Owl 0.04; with fallback decisions a fully pinned Owl rejects 10-12 paths as infeasible.
- Owl speed patch (the "safe set": warm start, relTol 1e-3, 4-process pool, damping 0.3): ${S}/perf/damping/verify/vpatch.py, selected with env CFG=today|F03|F07 (F03 is the safe set). How runs are driven: ${S}/perf/damping/verify/vrun.py. Test cases: ${S}/perf/damping/verify/vcases.py CASES. Single-person cases: demo, demo_ns42, demo_ns46, demo_ns58, demo_maxspend, demo_aca12, demo_CA, widow72_FL, modest_single, torpedo_single, torpedo_maxspend, late_claim_62_70, other_inc_single.
- Path banks: owl-mc-v0 (100 paths, seed 1001) and out-of-sample MarketSet(name, 200, 2002); build them with market.bank_for and market.paths as in perf/replay/common.py.`

const map = () => agent(`${CTX}

Your job: a code and parity map for a fast replay simulator. Write it to ${OUT}/map/map.md and return its full text.

1. Seams. Read ${W}/src/analyst_agent (contracts, engines/base.py, engines/owl/__init__.py, core.py, market.py, counterfactual package, placeholders METRICS and MARKET_SETS, the harness that picks engines). Describe exactly where a replay simulator and a "tail re-solve" check would plug in: the Simulator contract and SimulateResult fields, OwlSimulator, the counterfactual simulate_under / PathOutcomes / StrategyForm / Carry, how each of the seven figures is defined, how the figures' meaning is recorded (simulator form), the cache key and ADAPTER_VERSION. Say what would change in each and what can stay.
2. Policy inputs. List the fields of a solved Owl Plan that give per-year decisions and states usable to derive rules (balances by person/account/year, withdrawals w_ijn, conversions x_in, deposits, spending g_n, taxable income, bracket fill, MAGI, RMD factors, gamma_n, tau_kn), with names, shapes, units (nominal vs real) and file:line in Owl.
3. Parity inventory for the retiree scope: every piece of Owl's model a replay must re-implement to match Owl's figures, marked covered / partial / missing in ${S}/perf/replay/replay.py, with an effort estimate each (hours or days, labelled estimate). Include at least: federal brackets and indexing; standard deduction and senior bonus; OBBBA expiry; LTCG/qualified-dividend stacking; NIIT; Social Security taxability; state tax (tax_state); Medicare B/D and IRMAA with its two-year lag; ACA premiums and credits before 65; RMD tables and start age; HSA rules; taxable basis and gain fraction; dividends; spending profile; couples (first-death transfer, filing-status switch, survivor benefit, spending change at death); pensions indexed or not; other income, net inv, big-ticket items, QCD; heirs' rates and liquidation; the five-year Roth rule if Owl models it.
4. Confirm in Owl's source whether its Monte Carlo and historical-range tools re-optimize every path, and whether Owl has any mode that evaluates a fixed or rule-based strategy without re-optimizing (cite file:line).
5. List the scenario library entries the advisor could choose as shocks (market.owl_library(): ids and what each changes) and the three stress tests in core.py.
Be precise and cite file:line. No measurements needed.`, { label: 'map', phase: 'Experiment' })

const rules = () => agent(`${CTX}

Your job: test the user's idea. They asked: instead of replaying fixed yearly dollars, could we pass "proportional" decisions on conversions and withdrawals, taken from Owl's one solve at average rates, that adapt on each path? Measure which rule family tracks Owl's per-path re-solve best, and how fast it is. Work in ${OUT}/rules/ (copy and extend replay.py there; do not edit ${S}/perf/replay). Single person only.

Rule families (implement all; add a better one if you find it, and explain):
- R0: fixed real dollars plus the existing fallback (baseline; must reproduce the prior verified figures on the demo).
- R1, balance shares: each year's conversion and each account's withdrawal as the share of that account's start-of-year balance in Owl's mean-path solution, applied to the path's balances. Shortfalls against the need are covered by the fallback order; surpluses are deposited to taxable as Owl does.
- R2, need-driven: each year, total withdrawals sized to fund the real need after tax on the path (gross-up iteration as the prototype does), split across accounts by Owl's year-n withdrawal mix; conversions as in R0.
- R3, bracket target: each year, ordinary taxable income targeted at Owl's year-n level in real terms (indexed by the path's realised inflation, as brackets are). RMD first, then pre-tax withdrawals and conversions fill up to the target (conversion = target minus other ordinary income minus the pre-tax withdrawals the need takes, floored at 0); the rest of the need from taxable, then Roth, then HSA.
- R4: R3 with conversions also capped at Owl's year-n share of the pre-tax balance, so bad paths convert less.
Every rule may use only what is known at the start of year n on that path: balances, realised past returns and inflation, and the plan's own year-n parameters. No look-ahead. Define each rule precisely in your report.

Base plan = the plan as it stands (Owl's solve with zero conversions pinned in every year; see base_params in common.py). Optimized plan = Owl's settled optimum (OwlCore.settle).

Ground truth = Owl as committed (CFG=today or no patch): per path, maxSpending first-year spending and success, and maxBequest heirs on funded paths, exactly as OwlCore.simulate computes them, including the three stress tests. Compute it once per case, plan and bank, save it, and reuse it across rules. Ground truth is about 30 s per plan per 100 paths on 4 threads; budget accordingly.

Cases: demo, widow72_FL, modest_single, torpedo_single, late_claim_62_70, other_inc_single, demo_ns58 (more if time allows). Banks: owl-mc-v0 and the 200-path seed-2002 bank.

Report for every case x plan x bank x rule:
- success (rule vs Owl), path-level verdict agreement and which way the disagreements go;
- sustainable spending p10, median heirs, shortfall severity, the three stress risks, each against Owl;
- the optimized-minus-base gain in success under each rule against Owl's (the number the run explains to the client);
- wall time per plan for all seven figures at 100 and 1,000 paths (cheap bisection), under flock;
- a mean-path check: on Owl's own mean-rate path, each rule should reproduce Owl's solution (spending, heirs, conversions); report the error.
Then: which rule you recommend and why, its failure modes, what blocks couples, and every script and output path. Return the report as markdown, and also save it to ${OUT}/rules/report.md.`, { label: 'rules', phase: 'Experiment' })

const tails = () => agent(`${CTX}

Your job: prototype and measure the second half of the user's design. They want the replay on every path for speed, plus a full Owl re-solve on the margins (the bottom 10% and top 10% of paths) to formally evaluate cost and risk, and they want the advisor to be able to pick extra "shock" treatments that also get a full re-solve. Work in ${OUT}/tails/. Single person only.

Another agent is testing proportional replay rules in parallel in ${OUT}/rules/. To rank paths, use the fixed-dollar replay from ${S}/perf/replay/replay.py (mode "fallback") unless ${OUT}/rules/report.md already names a recommended rule, in which case also show the ranking under that rule.

1. Ranking. Compare candidate ways to pick the tails: replay terminal real wealth; replay worst-year funded ratio or shortfall; realised real return over the first 10 years (sequence risk); a market-only statistic that needs no replay. Pick one and justify it. Report how stable the selected set is across plans (base vs optimized) and between rules.
2. Meaning. Define formal measures for what a tail re-solve tells the advisor. On bottom paths, Owl's hindsight re-plan shows what re-planning could recover against the fixed rule (spending or success recovered, shortfall avoided). On top paths, it shows what the rule leaves on the table (extra spending or bequest). Compute these for the demo and at least two other single cases (e.g. widow72_FL, torpedo_single), for both plans, on owl-mc-v0 and the 200-path seed-2002 bank.
3. Cost. Time the tail re-solves for 10+10 paths (100-path bank), 20+20 (200 paths) and 100+100 (1,000 paths), both plans, including any heirs solves the measures need, with Owl as committed (CFG=today) and with the safe set (CFG=F03 in vpatch.py; warm start applying to path solves). All timings under flock.
4. Advisor shocks. List the shocks available (scenario library in ${W}/src/analyst_agent/engines/owl/market.py owl_library(), and the three stress tests in core.py). For two shocks (e.g. social_security_cut and higher_inflation, or an early market drop), measure the replay on all paths under the shock plus the Owl re-solve on its tails: wall time and figures.
5. Latency. Total engine time for a run whose simulator is the replay (both plans) plus the tail check, at 100 and 1,000 paths, with the safe set. Say whether the tail check could run after the first answer is shown.
Return a markdown report with numbers, precise definitions, and every script and output path; also save it to ${OUT}/tails/report.md.`, { label: 'tails', phase: 'Experiment' })

const verify = (which, report) => agent(`${CTX}

You are an independent verifier. Another agent produced the report below for the "${which}" work, with scripts under ${OUT}/${which}/. Default to scepticism.
1. Read its scripts. Audit for errors: look-ahead (a rule or ranking using a path's future returns or inflation, or Owl's path-specific solution), wrong year indexing, nominal vs real mix-ups, tax arithmetic that departs from Owl's, ground truth not computed the way OwlCore.simulate computes it, timings not under the lock or including imports.
2. Re-run a meaningful subset yourself (your own scripts in ${OUT}/verify_${which}/), and check the reported numbers against the saved outputs.
3. Test at least one case or bank it did not use (e.g. demo_CA, torpedo_maxspend, demo_aca12, or a 200-path bank with seed 7331).
4. Return: CONFIRMED items, CORRECTIONS (with your numbers and evidence paths), NEW findings, and what you could not check. Save it to ${OUT}/verify_${which}/verification.md and return the text.

The report:
${report}`, { label: `verify:${which}`, phase: 'Verify' })

const [rulesOut, tailsOut, mapOut] = await parallel([
  () => pipeline([0], () => rules(), r => verify('rules', r || '(the rules agent returned nothing; check its directory)').then(v => ({ report: r, verification: v }))).then(x => x[0]),
  () => pipeline([0], () => tails(), r => verify('tails', r || '(the tails agent returned nothing; check its directory)').then(v => ({ report: r, verification: v }))).then(x => x[0]),
  () => map(),
])

phase('Scope')
const scope = await agent(`${CTX}

Write the scope for a replay simulator built for speed, with proportional decision rules, plus full Owl re-solves on the tails and on advisor-chosen shocks. The reader is the project owner, who cares most about speed (a typical user should not wait minutes) and needs to decide what to build. Save it to ${OUT}/scope.md and return its full text.

Inputs (read them all; where a verification corrects a report, the verification wins):
- Rules report: ${OUT}/rules/report.md and verification ${OUT}/verify_rules/verification.md
- Tails report: ${OUT}/tails/report.md and verification ${OUT}/verify_tails/verification.md
- Code and parity map: ${OUT}/map/map.md
- Earlier verified replay results: ${S}/perf/speed_verified.md (GROUP replay)
- The current coverage and speed doc: ${W}/docs/owl-coverage/README.md

Cover, in this order:
1. What is proposed, in a few sentences, and what the figures would then mean (a stated rule on every path, with Owl's hindsight re-plan as a check on the tails), against today's meaning.
2. The decision rule: which proportional rule to use and why, defined precisely, with the measured evidence (success and gain against Owl, other figures, mean-path reproduction), and its known failure modes.
3. The tail check: how paths are picked, the formal cost and risk measures, how they are shown, and measured cost.
4. Advisor shocks: what can be chosen, what runs (replay on all paths, re-solve on tails), measured cost.
5. Speed budget: measured engine time for a run, at 100 and 1,000 paths, with today's Owl and the safe set for the re-solves; what can run after the first answer.
6. Where it plugs into the code (seams, what changes, the figures' labels, cache key and adapter version).
7. Parity work to match Owl's model for the retiree scope: a table of items with covered / partial / missing and effort estimates; what blocks couples.
8. Validation plan with acceptance criteria (replay against Owl on many cases and banks; what agreement is required).
9. Phases with rough effort (labelled estimates), and the decisions the owner must make.
Style: plain language, short sentences, concrete numbers with units, every estimate labelled, measured numbers cited to the output file they came from. Do not use the words "playbook" or "Part N". Do not edit the repository.`, { label: 'scope', phase: 'Scope' })

phase('Review')
const FIND = { type: 'object', properties: { findings: { type: 'array', items: { type: 'object', properties: {
  quote: { type: 'string' }, problem: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' }, severity: { type: 'string', enum: ['wrong', 'misleading', 'missing'] } },
  required: ['quote', 'problem', 'evidence', 'fix', 'severity'] } } }, required: ['findings'] }
const review = await agent(`${CTX}

Adversarially review the scope at ${OUT}/scope.md against its evidence: ${OUT}/rules/, ${OUT}/verify_rules/, ${OUT}/tails/, ${OUT}/verify_tails/, ${OUT}/map/map.md, ${S}/perf/speed_verified.md (GROUP replay). Check every number against the output it cites, every claim about Owl or the code against the source, that the rule definitions have no look-ahead, that estimates are labelled, and that nothing important from the reports or verifications is missing (especially corrections and failure modes). Report only real problems; quote the scope's text exactly.`, { label: 'review', phase: 'Review', schema: FIND })

return { scope_path: OUT + '/scope.md', review: review, map_len: (mapOut || '').length, rules_verified: !!rulesOut?.verification, tails_verified: !!tailsOut?.verification }