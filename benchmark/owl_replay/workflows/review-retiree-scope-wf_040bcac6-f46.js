export const meta = {
  name: 'review-retiree-scope',
  description: 'Review the retirees-only scope commit (ed3c9da): scope rule, benchmark selector, docs; verify each finding',
  phases: [
    { title: 'Review', detail: 'three reviewers over git show ed3c9da' },
    { title: 'Verify', detail: 'two refuters per finding' },
  ],
}

const REPO = args.repo
const BASE = `You are reviewing one commit in the git worktree at ${REPO}: \`git -C ${REPO} show ed3c9da\` ("Scope the Owl prototype to people already in retirement"). Context: an analyst-agent scaffold (src/analyst_agent) runs a base retirement plan through evaluate -> optimize -> simulate -> compare -> explain. For prototyping, Owl (python package owlplanner 2026.11.19, installed in ${REPO}/.venv; source under ${REPO}/.venv/lib/python3.*/site-packages/owlplanner/) is the optimizer and simulator via src/analyst_agent/engines/owl/. The user asked that the prototype only cover people already in retirement. The commit adds engines.base.OutOfScope (a CannotRepresent with reason_code 'out_of_scope'), a check in engines/owl/case.py that refuses nonzero wages/months worked/contributions in the timeseries, a harness _handoff helper, CLI handling, benchmark/ranges/retirees.py (selects range specs whose records are all retired before 2026 and have no inherited IRA, by sampling with benchmark/mccheck_lite/sampler.py) with a test, and doc updates (docs/agent-spec/README.md, docs/prototype-plan/README.md, README.md, benchmark/README.md, .env.example, docs/counterfactual-tools/*.md). Run commands with \`cd ${REPO} && uv run ...\` (tests/test_owl.py takes about a minute). Do NOT edit repo files; scratch only under /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/review-scratch2/. Report only real defects in this commit (wrong behavior, a working client that slips through, a wrong doc claim, a broken command), each with a concrete failure scenario. No style nits. At most 8, most severe first.`

const FINDINGS = {
  type: 'object',
  properties: { findings: { type: 'array', items: { type: 'object', properties: {
    file: { type: 'string' }, line: { type: 'integer' }, title: { type: 'string' },
    detail: { type: 'string' }, failure_scenario: { type: 'string' }, evidence: { type: 'string' },
  }, required: ['file', 'line', 'title', 'detail', 'failure_scenario'] } } },
  required: ['findings'],
}
const VERDICT = {
  type: 'object',
  properties: {
    refuted: { type: 'boolean' },
    severity: { type: 'string', enum: ['important', 'minor', 'not_a_bug'] },
    reasoning: { type: 'string' },
    suggested_fix: { type: 'string' },
  },
  required: ['refuted', 'severity', 'reasoning'],
}

const DIMENSIONS = [
  { key: 'scope-rule', prompt: `${BASE}\n\nDIMENSION: the scope rule and its wiring. Can a client who is still working get through the Owl case check by another route (other Owl case keys or sections, e.g. fixed_income, savings_assets, solver options, timeseries columns such as 'other inc', zero-length or string values, years outside the plan)? Does a refused case reach the advisor as out_of_scope on every path (Analyst.run base simulate, optimize, optimized simulate; the counterfactual workbench and CLI; the contract tests)? Is OutOfScope raised before anything expensive? Do existing catch sites of CannotRepresent still behave? Is the response/log carrying the right reason_code and detail? Check against Owl's real semantics of 'months worked' and the ctrb columns (read owlplanner's plan.py setContributions / timeLists handling).` },
  { key: 'benchmark-selector', prompt: `${BASE}\n\nDIMENSION: benchmark/ranges/retirees.py and its test. Is the in-scope rule right given the record definition in benchmark/skills/retirement-scenario-synth/SKILL.md (retirement_year = last calendar year with wages; records are in 2026)? Could a spec be misclassified because sampling misses rare draws, because constraint redraws fail (sample returns fewer records), or because the inherited-IRA field is missing/None/hidden (P8 data-gap slots hide values in helpers)? Does adding benchmark/ranges/__init__.py break \`python3 benchmark/ranges/build.py\`, \`python3 -m benchmark.mccheck_lite.run IV-1\`, or pytest collection of benchmark/mccheck_lite/test_tax.py? Run them. Is the test deterministic and reasonably fast?` },
  { key: 'docs', prompt: `${BASE}\n\nDIMENSION: documentation accuracy for the retiree scope. Check every concrete claim the commit adds against code and data: the 21-of-77 count and the claim names (run \`uv run python -m benchmark.ranges.retirees\`), which of the eleven weaknesses retirees can or cannot show (read benchmark/skills/retirement-scenario-synth/references/claims.md and SKILL.md personas), the record-to-Owl mapping bullets in docs/prototype-plan/README.md versus Owl's actual case schema (owlplanner/config/schema.py: accounts, taxable_cost_basis, social_security_pia_amounts, life_expectancy, Medicare options), the out_of_scope outcome rows, and consistency between agent spec, prototype plan, README and .env.example (no doc still says accumulators are in scope; no contradiction about the stub). Also check docs/agent-spec/README.md and docs/prototype-plan/README.md do not reference other build-playbook parts ("Part N", "playbook").` },
]

const results = await pipeline(
  DIMENSIONS,
  d => agent(d.prompt, { label: `review:${d.key}`, phase: 'Review', schema: FINDINGS }),
  (review, d) => parallel((review && review.findings ? review.findings : []).map((f, i) => () =>
    parallel([0, 1].map(k => () => agent(
      `${BASE}\n\nAn earlier reviewer claimed the defect below. Try to REFUTE it by reading and running the code. ${k === 0 ? 'Focus on whether the failure scenario can really happen.' : 'Focus on whether the behavior is actually wrong by the commit\'s own stated intent (prototype = people already in retirement, on Owl).'} If uncertain, default to refuted=true. If real, give a minimal concrete fix.\n\nCLAIM (${d.key} #${i}):\nfile: ${f.file}:${f.line}\ntitle: ${f.title}\ndetail: ${f.detail}\nfailure scenario: ${f.failure_scenario}\nevidence: ${f.evidence || ''}`,
      { label: `verify:${d.key}#${i}.${k}`, phase: 'Verify', schema: VERDICT })))
      .then(vs => {
        const votes = vs.filter(Boolean)
        return { dimension: d.key, ...f, upheld: votes.filter(v => !v.refuted && v.severity !== 'not_a_bug').length, votes }
      })
  ))
)
const all = results.flat().filter(Boolean)
log(`${all.length} findings, ${all.filter(f => f.upheld >= 1).length} upheld by at least one verifier`)
return {
  confirmed: all.filter(f => f.upheld >= 1),
  refuted: all.filter(f => f.upheld === 0).map(f => ({ dimension: f.dimension, file: f.file, line: f.line, title: f.title, why: f.votes.map(v => v.reasoning).join(' | ') })),
}