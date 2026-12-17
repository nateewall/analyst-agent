# Tuning playbook

`measure`'s `next_moves` come first: follow them. This file helps when a move is not enough, when
two moves pull against each other, or when you plan a cell before its first measure. Every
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
| `leaks` | tests that are not side tests, firing in 0.10 or more of draws; 0.30 fails unless a label lists it |
| `rides_along` | side tests (`tax_torpedo`, `bracket_usage`, `rmd_pressure`, `niit`, `irmaa_cross`, `hsa_gap`, `earnings_test`) firing in 0.10 or more: never a failure, whatever the rate |
| `alternatives` (P1) | share of hits that 5% less spending or two more working years also halve |
| `twin` (P1) | the same candidate with the key helper redrawn from `near_miss`: `ok` when it runs short in at most 0.30, else `fail`; `n/a` (with a `reason`) when the helper is not in the dial's units, the cell is two-cause, or the redraw does not put the dial in the band. `n/a` never fails |
| `warnings` | do not fail the slot; write them into the notes. A side test in 0.70 or more of draws that no label lists is one: "rides along in N% of draws: build adds it as a secondary via ride_alongs.yaml" (that file is the owner's ride-along run of the light checker) |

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

- A guard on the helper you moved rejects everything: `sample` names it; delete it (SKILL step
  7). Guards of other helpers and other scenarios' isolation stay: the acceptance move names the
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
