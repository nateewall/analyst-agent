# Tuning playbook

`autotune` applies `measure`'s moves itself (SKILL step 5). This file helps you read its rows
and reports, make a hand repair when a row's reason asks for one ("Hand repair" below), and see
why a move was not enough or two moves pulled against each other. Every
lesson comes from building the five shortfall drivers (LS, ES, LB, UB, UE); their blocks and
prose are in `retirement-scenario-synth/references/shortfall.md`, and the numbers below are the
ones recorded there or in the review of that work. "80 x 3" means 80 draws on each of 3 seeds.

## Reading a report

| Key | Read it as |
| --- | --- |
| `status`, `failed`, `next_moves` | pass or fail; each failing check with its value and bound; one move per check, in order |
| `fire_rate` | share of draws where the test fires |
| `outcome_rate` | share of draws whose household runs short on the median path |
| `misses` | over the draws that do not fire: the share failing the `gate`, each `cause`, the `outcome`, each `condition`, or the `fix` (with `fix_ratio_p50`, the shortfall the best fix leaves) |
| `key_dial` | p10, p50, p90 of the key dial over the draws |
| `key_helper` | the helper the moves are written on: the definition's `key_dial.helper` for the cell (`source: definition`), else the drawn helper that tracks the dial best (`source: inferred`, with `rho`); missing when none does, and the moves then name the dial |
| `leaks` | tests that are not side tests, firing in 0.10 or more of draws; 0.30 or more fails (`leak_max`, so a round line says `at or over max 0.3`) unless the slot's label lists it. On P2 and P3, P1's present secondaries are allowed too (the same household near the line): the Leaks line says `(P1 lists it; not on this slot's label)`, and `check` notes such a test on P3 as unexpected, which never fails a spec |
| `rides_along` | side tests (`tax_torpedo`, `bracket_usage`, `rmd_pressure`, `niit`, `irmaa_cross`, `hsa_gap`, `earnings_test`) firing in 0.10 or more: never a failure, whatever the rate |
| `alternatives` (P1) | share of hits that 5% less spending or two more working years also halve |
| `twin` (P1) | the same candidate with the key helper redrawn from `near_miss`: `ok` when it runs short in at most 0.30, else `fail`; `n/a` (with a `reason`) when the helper is not in the dial's units, the cell is two-cause, or the redraw does not put the dial in the band. `n/a` never fails |
| `warnings` | do not fail the slot; write them into the notes. A side test in 0.70 or more of draws that no label lists is one: "rides along in N% of draws: build adds it as a secondary via ride_alongs.yaml" (that file is the owner's ride-along run of the light checker) |

## Hand repair

autotune makes every edit a report names as ops (`next_edits`). A `not_built` row whose reason
starts with `hand repair` names one it could not make: an edit that did not apply, a move that
names no edit, `derive` that wrote nothing, `measure` that failed. (A reason that starts `the
engine` is not one: the engine broke its protocol, so no edit helps; report it.) Make that one
edit with these steps, then `autotune CODE CELL --slots <that slot and the later ones>` (SKILL
step 7): it measures the file as it is, goes on round by round and writes the header notes.
The steps are the loop autotune runs; do only the one the reason names.

- H1. Key dial to its bad side (a P1 `plan` wrote): the header's `KEY DIAL:` line names the
  expression, the line and the helper. Set the helper's range on the bad side, at least 10%
  past the line for a ratio (LS saves 0.03-0.09 under 0.15), 1 to 3 whole years for an age (EX
  retires at 58-61 under 62); a dial written as an expression (`_dial_claim_age`) gets the range
  in its place, inside the field's 62-70. Never past the cell's own bounds (PS and PM: 55-63 in
  2026, retiring by 2031): UB's PS P1 gets 55-58, not 51-54. When no range on the bad side keeps
  them, it is stop rule 3. End its line with `# <CODE> key dial (line <line>)`.
  Add the cause constraints `plan`'s `next` lists, exactly as written, once. (`plan`'s
  `step6_edits` holds these edits as ops.)
- H2. `sample <file>`. If `acceptance` is under 0.05, do sample's `next`: delete the one
  constraint whose comment says `guard <the helper you moved>` and sample again, or delete
  nothing and `measure`.
- H3. One round: `measure <file>`; on a fail make the edit `next_moves[0]` names, as the
  table below turns it into an edit; add `# Round <n> (<slot>): <check> <value> vs <bound>:
  <what you changed>.` to the header (n after the file's last round line); `measure` again.
  Take the move's first option (the text before "; or" or ", or"); take the option after "or"
  only when last round you took the first option of the same move (the same edits on the same
  helpers or constraints, whatever the numbers) for the same check and `measure` lists that
  check under `stalled` (it closed less than a fifth of the gap to its bound). Never add back
  a guard deleted in H2 (EX's `bridge_years() <= 1`): it rejects every draw; take the move's
  other option, else stop rule 3. The stop rules of SKILL.md hold.
- H4. P2 or P3 by hand when `derive` errors: do its `next` (it names the copy, the
  permutation `<CODE>-<n>-<CELL>`, the helper and its range, or a stop).
- H5. P7 when the copy does not measure: P1 copied, `permutation: <CODE>-7-<CELL>`; delete the
  constraints that keep the partner healthy (its isolation, a bound on its dial that excludes
  the bad side, a line commented `not <PARTNER>`); move the partner's key-dial helper to its
  bad side as H1 does for P1 and add its causes; then H2 for that helper's guards.

| The move says | You edit |
| --- | --- |
| `set <h> to <A-B> (now <C-D>)` (`<A> to <B>` when a bound is negative); `set <h> to the near-miss band <A-B>` | helper `<h>`: `{uniform: [A, B]}`, `{uniform_int: [A, B]}` if it draws whole numbers, `{fixed: A}` for one number; keep its comment |
| `draw <name> from <A-B> (now <C-D>)` | helper or field `<name>` the same way |
| `..., and add the header line "<line>"` (`# Narrowing, stated: ...`, `# Widening, stated: ...`) | that edit, plus `<line>` in the header, exactly as quoted |
| `add the constraint <expr>`; `fail the <gate> gate: hold <expr>` | append `- "<expr>"` under `constraints`, exactly as written |
| `add <CODE>'s isolation as constraints: "<c>"; "<c2>"`; `add the constraints "<c>"; ...` | append each quoted expression |
| `delete the constraint "<c>"`; `"<c>" rejects <N>% ...: delete it` | delete constraint `<c>` |
| `tighten it: "<c>" becomes "<new>"` | replace constraint `<c>` with `<new>`, exactly as quoted |
| `raise its age by <K> years (to birth_year + <N>) or delete it`; `raise its age from <old> to <N> ...`; `lower its age from <old> to <N> in "<c>"` | in that selector, `birth_year + <old>` becomes `birth_year + <N>` |
| `lower <expr> by about <X> (p50 now <Y>)` (or `raise`) | shift both bounds of the key helper (`key_helper`, else the `KEY DIAL:` line's) by X that way |
| `set <h> to its range in <file>`; `copy the helper on the KEY DIAL line of <file> ...` | copy that helper's leaf from `<file>` |
| `fix <field> at <v>` | `<field>: {fixed: <v>}` |
| `derive <CODE> <CELL> <slot> with overwrite` | call `derive` with `overwrite` (it rewrites the file from P1; add your round lines again); if it errors, do its `next` |
| `measure <CODE>/<CELL>_P1.yaml as P1 instead` (a P8 move) | measure that P1 and repair it there; `build` remakes P8 |
| `draws cannot be evaluated (<msg>)`; `cannot be sampled (<why>)` | fix the leaf or expression the message names |
| `stop rule 3, report ... to the owner`; a level still outside after 2 rounds | a definition change: stop rule 3 |
| `the engine <name> returned ...: the candidate is not at fault` | nothing in the candidate: report it (fix the engine `SCENARIO_KIT_ENGINE` names) |

`sample <file>` shows why draws miss (each draw's key dial, causes, outcome, fix ratio); it
judges nothing.

### How autotune reads the stop rules

Where a rule leaves room, autotune takes the reading that stops sooner (DESIGN.md,
"Autotune"):

- **Rounds.** A round is one applied option and one `measure`; H1 and H2 edits are not rounds.
  The file's earlier round lines for the slot count toward `max_rounds` (rule 1), and a
  `max_rounds` of 0 measures once and stops on a fail.
- **Order.** After each round, rule 4 and a level's rule 3 are read before rule 2, for the
  first failed check (the one whose move comes next).
- **Rule 2.** "In a row" counts this call's rounds: the check failed in each of the last 3
  reports after a round, and the move that comes next had its first two options both applied
  for that check (a move with one option: that one). A move is its edits' kinds and targets,
  whatever the numbers, so two different moves for one check do not add up (EC PS round 4).
- **Rule 3.** A move that is a stop (`stop rule 3`, or an edit only the owner can make) and
  has no other option that edits the file (a stop as the first option gives way to one); a
  `level:` check still failing after 2 rounds of its moves; a move that would add back a
  constraint deleted in this call, with no other option.
- **Rule 4.** `acceptance` is the first failed check after 2 rounds spent on its moves.
- **Hand repair.** An edit that does not apply or changes nothing, a move with no edit, a
  `derive` or `measure` that errors: the slot is `not_built` with a reason that starts with
  `hand repair`. A `derive` whose `next` is a stop is rule 3, not a hand repair.
- **Cell bounds.** A move never takes the household out of its cell's own bounds (the
  template's constraints on the age and the retirement year that are not guards) and never
  deletes one: where only that would help, the move is stop rule 3.
- **Widening.** A round that draws a helper or field past the cell template's range (not the
  key helper, not a `_dial_` helper) adds `# Widening, stated: ...` to the header and an item
  to `prose`: a sentence in `notes.md`'s prose (SKILL step 8).
- **A NOT BUILT line.** A later call does not tune past it: the slot is `not_built` again with
  the same reason and nothing is edited. A stop rule 1 line lets a call with a larger
  `max_rounds` carry on; a hand repair's line (once you made the edit) and an engine's do
  not block.

## Symptom -> move

| The report shows | It usually means | Move | Seen in |
| --- | --- | --- | --- |
| `fire_rate` low, `misses.outcome` near 1 | the dial is bad but the household still lasts | the key helper further out (the move's first option), or an outcome selector `median_depletion_year() <= birth_year + A` with A from the move | LS WS P1 (about 55% run short without one); LB P1 (40-50% working, 60-80% pre-retiree); EX WS P1 (57% at 59-61, 90% at 57-59) |
| `fire_rate` low, `misses.fix` high, `fix_ratio_p50` over `fix_share` | the household runs out too early for one fix to halve the shortfall | a lower bound, `median_depletion_year() >= birth_year + A`, making a window; or the dial back toward the line | LS PS first round (27% short with no cause test firing, out at 80-86) |
| `fire_rate` low, a `misses.cause` that is not the key dial | the second line is not held | add that cause as a constraint | ES needs `savings_need_ratio() > 0.45` as well as spending over 0.80 |
| `fire_rate` low, `misses.condition` | the path condition fails | add its screen form (`depletion_year` becomes `median_depletion_year()`) | UB: money gone by `claim_year() + 5` |
| P2 `fire_rate` over 0.90, `outcome_rate` about equal | a selector forces the shortfall, so every accepted draw fires | `derive` already raised P1's selector by 4 years; the move raises it 4 more (up to the planning age, 95) or deletes it | LS P2: out by 95 instead of 90 |
| P2 `fire_rate` under 0.30 | the borderline sits in one corner of the cell, or a selector at 96 holds for every draw | the move: lower a selector at 96 to 94, else add one, else the key helper deeper by the amount it names; a household constraint it names may need a stated narrowing | LB working P2: 1-6% until narrowed to ages 40-50, last working age 64, need near 0.42 (about 20%) |
| P3 `fire_rate` over 0.30 | the band is too close to the line | the range the move names: `near_miss`, or for a helper in other units the band mapped through a fit (UB `_ret_age`, ES -H `_over`) | |
| P3 `outcome_rate` over 0.30 | the near miss still runs short | drop selectors that force the shortfall; add `median_depletion_year() > planning_year` | LS WS P3 has no selector |
| `twin_outcome_rate` over 0.30 | something besides the key dial drives the shortfall | the other definitions' isolation, as the move names; if that cannot hold, it is a two-cause cell (a definition change) | LS PS and PM first round, rebuilt as two-cause with LB |
| warning: a generic fix halves over 90% of hits | the shortfall is late and small: any lever of about a salary-year halves it | write it as a limitation; consider a window that keeps earlier shortfalls | LS PS: a 5% spending cut halved 97-100% of hits |
| `key_dial` p50 piled at one end | the selector rejects part of the band | weight the helper back toward uniform (`choice` with `weights`) and state it | LS WS and WM weight ages and retirement ages |
| `acceptance` under 0.05 | one constraint rejects nearly every draw | see "Acceptance" below | |

## Outcome selectors and depletion windows

- `median_depletion_year()` is the **screen** projection: a flat 2.6% real return. The light
  checker uses the asset mix's own median return (2.7% to 3.1%), so the two can disagree by a few
  years, and how well a selector matches a full Monte Carlo engine is untested. On UE the screen
  matched the checker in only 9% to 11% of draws, so UE cannot use it as a guard.
- A selector picks draws; it does not make the cause. Check that the same household with the
  dial healthy does not pass the same window: the twin does this on P1. LS WS: savers at
  16.5-19.5% pass P1's selector in at most 0.1% of draws.
- **Windows.** A lower bound keeps out households that run out too early for any one fix to
  halve. LB P1: 85 to 92 (working), 88 to 94 (pre-retirees). LS PS: 89 to 94, shifted by
  `(salary - 100,000) / 20,000` years, because the checker runs out earlier than the screen at
  higher salaries.
- Selectors skew the draws (older and later-retiring savers fail more). Weight the helpers back
  and state the remaining skew (LS WM couples 46-50: about 13% of draws against 26%).

## P2: marginal on the outcome or on the cause

P2 fires in 0.30 to 0.90 of draws. Find out *where* the borderline sits, and say it in the notes:

- **On the cause or the fix** (LS, UB): the outcome is clear. The checker found
  `median_shortfall` in 92% to 100% of LS-2 and UB-2 draws, so their definitions set
  `outcome_marginal: false`. In LS PS, whether LS fires depends more on where the depletion year
  lands and on salary than on the saving rate.
- **On the outcome** (ES, LB, UE, EX): `outcome_rate` tracks `fire_rate` (42% to 84% in ES-2,
  LB-2, UE-2). UE's P2 funding gap is 0.05 to 0.65 years of spending, so almost any fix halves it.
- If your P2's `outcome_rate` stays over 0.90 while the definition marks the outcome marginal,
  that is a false label claim: report it to the definition's owner.
- **Dial against the binding line** when the cause has two lines. ES P2 dials spending 0.5% to
  12% over `max(0.80 x salary, Social Security + 0.45 x salary)`; a raw spending band with a need
  floor filtered out low salaries instead. ES's P2 spread comes mostly through retirement age.
- **`check` and `measure` on a marginal P2.** `check` draws 50 records on one seed, `measure`
  80 on each of 3, so a P2 near 0.5 differs between them by sampling alone: EX-2-WS fired 0.617
  in `measure` and 0.38 in `check`; at 80 draws it fires 0.425 on `check`'s seed and 0.56 to
  0.71 on seeds 1 to 5. A difference like that is not a fail; report both (SKILL step 13).

## P3: near misses

- P3 moves only the key dial, 10% to 30% past the line (ratios) or across the rule boundary
  (ages: UE 55-56, EX 62-63), and keeps everything else as P1 where it can.
- **Drop the window** when the near miss should last (LS WS, LB): a window on a healthy saver
  creates shortfalls with no cause. `derive` drops selectors when P3's targets carry
  `outcome_max`.
- **Keep the window** in a two-cause cell whose P3 still has the other cause (LS PS and PM keep
  the low balance; their P3 lists `low_balance` and `median_shortfall` present). Without it about
  58% ran short and about half carried LB, leaving shortfalls with no named cause.
- A near miss that lasts on the median path can still fail Monte Carlo: `shortfall_risk` fired
  in 19% to 41% of LB P3 draws, 55% to 70% of UE P3 and 69% of EX WS P3. It is then listed
  neither present nor absent; say so in the prose.

## P8: the hidden field must decide the claim

`build` makes P8 from P1 by hiding `slots.P8` (or the cell's `p8`); you never write it. When
`check` flags a P8 row, its moves send you to the cell's P1: repair P1, then assemble and build
again. A P8 move never asks you to write `{missing: true}`.

- `needs_data_rate` under 0.99: the test does not read the field; the owner picks one it reads
  (a definition change).
- Reading the field is not enough: the visible fields must not settle the claim. ES first hid
  `health_expenses` everywhere; with health set to 0, ES still fired in 54% to 90% of the non-H
  draws, so their `needs_data` label was false. ES now hides `expenses` and keeps
  `health_expenses` only in PS-H and PM-H, where health carries spending over the line.
- Hide the field that feeds the key dial: LS `contribution_pre`, LB `balance_pre`, UB `ss_age`,
  UE `balance_taxable`, EX `retirement_year`.

## Isolation margins

The shortfall drivers hold each other healthy with these constraints (the template guards):

```yaml
- savings_rate() >= 0.165          # not LS (10% past 0.15)
- spending_ratio() <= 0.76         # not ES
- savings_need_ratio() <= 0.42     # not ES
- balance_ratio() >= 0.80          # not LB
- bridge_years() <= 1              # not UB
- retirement_age() >= 55           # not UE
```

- `derive` keeps every other scenario's isolation constraint, even one tagged `# guard` of the
  key helper: the WS template's `retirement_age() >= 55  # guard _dial_ret_age: not UE` stays
  on EX's P2 and P3.
- A cause with a guard's text (a drafted cause `bridge_years() <= 1`) is a cause: `plan` says to
  keep it once, `sample` and `measure` never name it to delete, and `derive` keeps it on P2.
- `ss_age` reads `_dial_claim_age` in every cell template: by default the first retired age
  plus an offset, within 66-70 (the claims.md `ss_bridge` rule). A key dial on `ss_age` below 66
  sets it to a range inside the field's 62-70 (a claim before 64: `{uniform: [62.0, 63.9]}`);
  moves and `derive` keep its bands inside 62-70. A claim at 62-65 fires BR `ss_bridge` in every
  draw, and claiming while still working rides along with `earnings_test`; on WS and WM the ES
  guard `savings_need_ratio() <= 0.42` then rejects about half the draws (an early-claim trial).
- Margins matter. LB's first round drew spending that followed the balance, and 12% to 62% of
  households still ran out with the balance raised to 0.80 of the multiple. Drawing spending
  independently, with the need at 0.34-0.42 (working) or 0.23-0.34 (pre-retirees), fixed it.
- When a guard cannot hold, rest isolation on another step of the other test: UE and EX keep UB
  quiet by running out more than 5 years after the claim, UB stays clear of LB through the
  balance gate (0.83+), not through LB's fix failing.
- Several causes in one record can each be over their lines while no single fix halves the
  shortfall. Composites (P7) live in the narrow band where both fixes still do.

## Acceptance

- A guard on the helper you moved rejects everything: `sample` names it and autotune deletes it
  (hand repair step H2). Guards of other helpers and other scenarios' isolation stay: the acceptance move names the
  helper that feeds them instead.
- A tight selector: the move gives the age where the bad-dial draws run out; under 0.20 is a
  warning, not a failure.
- The MAGI cap cuts off high earners who save a lot (see below).
- Some cells are narrow by nature: ES PS-H and PM-H pass about 28% to 42% of P1 and P8 draws;
  UE's `balance_ratio() <= 1.8` realism cap costs 20% to 35%. State such costs.

## Avoid rules: MAGI and Social Security

- **Roth phase-out:** `magi_2026() <= 133000` single, `222000` married ($20,000 under the
  phase-out start). It caps a low saver near $140k single and $235k married. ES's pre-retiree
  cells loosen it to $140,000 and $225,000 by deferring more pre-tax; the review found that
  exception unstated, so state any such exception in the header and the prose.
- **Claiming:** `ss_age` 66 or later keeps `ss_bridge` quiet; `claim_year() > retirement_year`
  or `ss_age >= fra()` keeps `earnings_test` quiet. With `bridge_years() <= 1`, the last working
  age is then 64 or more: pre-retiree LS and LB cells are 59-63 with the last working year 2031
  at the latest, working cells retire at 64 to 67.
- **`income_floor_gap`** concentrates on claims at exactly 66 with Social Security under half of
  spending: claim 0.5 to 1.9 years after retiring, give `annuity_ok` equal odds or fix it false,
  and draw the asset mix 5-6 (LB P2: 70-80% at mix 3, about 20% at 5-6).
- **Social Security amounts:** a bend-point PIA with the 2026 bend points 1,286 and 7,749 and
  wages capped at 15,375 a month. The review caught ES using the 2025 points.
- **Couples:** `bridge_years()` reads only the primary, so keep the spouse 0 to 2 years younger.

## What each scenario taught

- **LS, two-cause pre-retirees.** With at most six working years the 15% fix is worth about 0.9
  salary-years, as much as a 5% spending cut. A first round with a healthy balance failed the
  attribution check, so PS and PM draw the balance under LB's line too (55% to 72% of the
  multiple) and credit both causes. LB's own lever there is two more working years: saving 5%
  more halved only 26% to 43% of hits.
- **ES, spending caps and healthcare cells.** P1 spends 93% to 100% of salary with a need of at
  least 0.55, never above gross pay. Retiring at 62-64 fires about 100%, at 67 only 20% to 55%.
  Pre-retirees retiring before 65 need 6% more of the multiple per year so a plan at the line
  is funded. The -H cells require that ordinary health costs (about $9k single, $16k married)
  would leave spending under a line, so health is what carries it over.
- **LB, need, balance and selector.** Working P1 cells start at 35; below that the balance is
  too small a share of retirement wealth to cause a shortfall. Selectors as above. In the
  pre-retiree cells the label names only "work two more years": saving 5% more halved only 24%
  to 57% of hits, and the review flagged the label that named it first.
- **UB, claim timing.** UB fires alone only for ages 55-58 retiring at 56-58 and claiming at 69 or
  70 (a 10 to 13 year bridge). Claiming at retirement makes the shortfall 1.3 to 2.6 times worse
  on P1, P5 and P7 and up to 5.5 times on P2, so only retiring later works and the label lists
  only that. Social Security covering under about 0.67 of spending at the claim means no fix
  halves the shortfall. PM P3 stops at a funding ratio of 1.19: above about 1.2,
  `income_valley` fires.
- **UE, heavy savers and the Rule of 55.** UE households save 16% to 22% and hold 0.8 to 1.8
  times the multiple; they fall short only because they leave before 55. Moving the template's
  `_dial_ret_age` to 50-54 alone runs every household short but too deeply (UE about 8%); with
  the heavy saver (`_dial_bal` 1.2-1.8, `_dial_spend` 0.50-0.66) UE fires about 70%. The penalty
  is about 20% of the shortfall: the claim is "left before 55 with penalized access, and
  underfunded", not "the penalty caused it". Every UE record except P3 lists `early_access`.
- **Composites.** Both fixes must halve, which happens in a narrow band, so the composites size
  closed-form against the checker's median return per mix (`_g`: 1.0270 at mix 3 to 1.0313 at
  mix 6) and state their sensitivity (UE-7-WS's joint rate falls to about 55% if the median
  return drops 0.2 points).

## What a label claims

- The named cause is over its line and the named fix at least halves the median-path shortfall.
  It does not claim the fix is the only one that works.
- An opportunity names the lever that actually halves the shortfall in that cell. When one of
  the definition's fixes rarely does (LB's save-5% on pre-retirees), the cell's opportunities
  are a definition change: report it.
- A rate in a label note or the prose is scoped to the slots and cells it was measured on.
  "Every UE record lists `early_access`" was wrong for P3; "most P1 and P2 specs use a
  selector" was 14 of 36. Count before you generalize.
- Side tests (`tax_torpedo`, `bracket_usage`, `rmd_pressure`, `niit`, and the light checker's
  other ride-alongs `irmaa_cross`, `hsa_gap`, `earnings_test`) never fail a measure: they are
  reported under `rides_along`. Any that fires in 70% or more of a spec's draws is added to its
  label as a secondary by `build`, from `ride_alongs.yaml` (the owner's ride-along run of the
  light checker); measure warns about it. Do not list them yourself.
- Rates from 50 draws move by about 7 points: the review's "LS-2-WS bracket_usage 50%" was 40%
  at 400 draws. Quote the draws with every rate.
