# Cashflow phases: explaining what the plan changed

As of 2026-12-17. A design the owner has approved in outline; build steps 1 to 5 (the
engine's path outcomes, the phases with their figures and changes, the weakness tags,
the links and what reads worse, and packet 2 with its phase table and code-written
reply, built beside packet 1 and not yet served; see the plan) are built and the rest is
not. The owner's three additions of 2026-12-17 (a most impactful label in each phase, the
change that costs heirs the most in the strongest markets, and savings by account at each
phase end) are designed under [Labels](#labels-the-most-impactful-change-the-strongest-markets-savings-by-account)
as build steps 5b and 5c. Step 5b, the label and savings by account, is built into packet
2; step 5c, the strongest markets, is not.
It changes how the analyst agent's explanation is organised on the Owl prototype (MVP1).
[`README.md`](README.md) is the spec of what runs today; the build steps for this design
are in [`cashflow-phases-plan.md`](cashflow-phases-plan.md). Where this page and the
README disagree, the README describes what runs and this page what is to be built.

## What changes, and why

Today's explanation is organised by weakness: each weakness either plan shows is named,
given a status and its figures, and the metrics follow. The first paid slice (ten plans)
showed the limit of that. A weakness says that a plan had a problem. It does not say what
the optimizer did, when, or what that did to the client's taxes and income. And a
weakness can read "resolved" for a reason that is not the change an advisor would point
to (see RMD tax pressure under [Weakness tags](#weakness-tags)).

The explanation is rebuilt around what the optimized plan changed, in six layers:

1. **Phases.** A plan's years are cut into cashflow phases at events no strategy moves.
2. **Decisions.** In each phase, what the optimized plan does with Roth conversions and
   with withdrawals from each account, against the base plan.
3. **Impacts.** What that does in the same phase to taxable income, the tax bracket, the
   tax paid, the effective tax rate, and the plan's ability to cover its spending.
4. **Result.** How the phases add up: lifetime tax, the estate, and the seven metrics.
5. **Causes.** Where a figure is higher, lower or worse, why, when code has tested the
   reason; and a plain sentence that the run does not show the reason when it has not.
6. **Weakness tags.** Last, and only where a coded rule ties a weakness to a change in
   a phase. Where no rule does, no weakness is named.

Weaknesses stay in the benchmark as the way plans are generated and labelled. In the
explanation they become supporting language.

Nothing here changes who does what. The engines do the math, code builds every figure
and every conclusion, the model only words them, and the output guard checks the wording.

## Evidence base

Every count on this page comes from one offline run of the 252 benchmark plans (the
`benchmark/mvp1` records, 14 draws of each of the 18 specs) on 2026-12-15 at commit
`19338bf`: market set `loop-v0`, the Owl engines, the interim weakness library
(`interim-0.3`) and no model call. It read both plans' yearly rows on the mean path
(`SimulateResult.yearly`) and each path's outcome from the replay. All counts use the
rules of this page: the phase cut, the floors and the tag rules below. The build recounts
them from the code it writes ([plan](cashflow-phases-plan.md)); a count that differs is
to be reconciled, not forced.

195 of the 252 plans fund their stated need. 57 are judged below it, at the most the
optimized plan can fund.

## Phases

A phase is a run of consecutive plan years. Phases are cut at boundaries, in time order;
a year belongs to the latest boundary it has passed. Each boundary is an event that no
strategy in this prototype moves.

| Phase | Id | Runs from | Status |
| --- | --- | --- | --- |
| Pre-Social Security years | `pre_ss` | The plan's first year, while no benefit is paid | Built first |
| Partial-benefit years | `partial_benefit` | The first year any Social Security benefit is paid | Built first |
| Full-benefit years | `full_benefit` | The first year the household's full benefit is paid | Built first |
| Early RMD years | `early_rmd` | The first year an RMD is due | Built first |
| Last ten years | `last_ten` | The plan's last ten years | Built first |
| Working years | `working` | The plan's first year, through the last year a household member has wages | Reserved |
| Penalty years | `penalty` | The plan's first year, through the last year a pre-tax withdrawal would pay the early-withdrawal penalty | Reserved |
| Survivor years | `survivor` | The first year in which one spouse of a couple is no longer alive | Reserved |

Rules of the cut:

- **Markers come from both plans' rows.** Each marker is read from the yearly rows of the
  base plan and of the optimized plan: the first year `social_security` is above zero,
  the first year it is at its highest (within a rounding allowance), the first year
  `rmd` is above zero. A phase opens at the earlier of the two plans' markers. When the
  plans differ on a marker (an optimizer that moves a claim, or that empties the pre-tax
  account before RMD age), the differing year is reported as a change with both years.
  It is never a run failure. On the benchmark the two plans agree on every marker on all 252 plans.
- **Boundaries, not yearly tests.** "An RMD is due" opens the early RMD years; it is not
  tested again each year. A base plan that empties its pre-tax account has no RMD in the
  years after, and those years still belong to the early RMD years (50 base plans, 129
  plan-years).
- **Rows only.** No tax-law rule is restated in the agent, and a plan's facts are not
  read to cut phases.
- **What must match.** The two plans' rows must agree on the calendar year, the ages and
  the need in every year. If they do not, the run fails: those are inputs, not decisions.
- **Precedence.** A year takes the first of these it has reached: last ten years,
  survivor years, early RMD years, working years, penalty years, full-benefit,
  partial-benefit, pre-Social Security. The order among the three reserved phases is
  provisional.
- **A one-year partial-benefit phase is told with the phase after it**, with a clause
  naming the part year ("2033 is a part year of benefits"). 64 plans; on 60 of them the
  year is a benefit that starts partway through the calendar year. The partial-benefit
  phases that remain are all couples whose claims start in different years (124 plans).
  The merge applies only to a phase that opens at the first benefit: a partial-benefit
  phase cut short by a reserved phase stays its own phase.
- **No other merging.** The frame stays fixed so that replies can be compared.
- **Labels are not weakness names.** No phase label occurs in any text the packet carries
  today, and no phase id is a weakness id. In text a phase is identified by its calendar
  span, which code owns.

On the benchmark:

| Phase | Plans | Years (shortest / median / longest) | Plan-years |
| --- | ---: | --- | ---: |
| Pre-Social Security years | 178 | 1 / 4.5 / 10 | 895 |
| Partial-benefit years | 124 | 2 / 3 / 5 | 410 |
| Full-benefit years | 249 | 1 / 5 / 13 | 1,254 |
| Early RMD years | 252 | 11 / 11 / 13 | 2,912 |
| Last ten years | 252 | 10 | 2,520 |

Plans have three, four or five phases (63, 79 and 110 plans), 1,055 phases in all. Three
plans have no full-benefit phase: their full benefit starts in their first RMD year.
After the merge, 34 phases are still one year long (22 pre-Social Security, 12
full-benefit).

### The reserved phases

No benchmark plan reaches a reserved phase: every plan is retired, the replay refuses a
plan in which a spouse dies before the plan's end, and no plan pays the penalty. They are
defined now so that the frame does not change when such plans arrive.

| Phase | What the rows must carry first | Notes |
| --- | --- | --- |
| Working years | Wages and contributions by year (two new row fields) | People still working are out of scope today |
| Penalty years | Whether a pre-tax withdrawal that year would pay the penalty (one new row field, set by the engine, which knows who holds the account) | 42 plans have someone under 60 in their first year; on all 42 that person holds no pre-tax money, so a test on ages alone would open the phase wrongly |
| Survivor years | Nothing new: `ages` is None for a person who has died | The filing status changes, so brackets do |

A reserved phase is tested on synthetic rows before its rule is called built, and is
switched on for real plans only when an engine supplies the fields and a benchmark plan
reaches it.

## What is measured in a phase

For each phase and each plan, code computes the figures below from that plan's rows. The
contract holds sums over the phase and the number of years; code makes a yearly average
once, at display. All amounts are in today's dollars on the mean path (in text: "the
average-return path").

| Group | Line | From the rows | Shown as |
| --- | --- | --- | --- |
| Decision | Roth conversions | `roth_conversion` | Dollars a year |
| Decision | Pre-tax withdrawals | `pretax_withdrawal`, the RMD included | Dollars a year |
| Decision | Taxable-account withdrawals | `taxable_withdrawal` | Dollars a year |
| Decision | Roth withdrawals | `roth_withdrawal` | Dollars a year |
| Rule | Of which RMD | `rmd` | Dollars a year |
| Rule | HSA withdrawals | `hsa_withdrawal` | Dollars a year |
| Rule | Surplus reinvested | `taxable_deposit` | Dollars a year |
| Impact | Taxable income | `taxable_income` | Dollars a year |
| Impact | Bracket in most years | The bracket of each year, see below | A rate and "k of n years" |
| Impact | Tax | `total_tax` | Dollars a year |
| Impact | Effective tax rate | Tax over all income received | Percent |
| Impact | Medicare surcharge years | Years with `irmaa_tier` above 0 | Years |
| Cover | Years short of the need | Years not funded within the path tolerance | Years, with the amount |
| Cover | Paths funded through the phase | Paths with no short year up to the phase's last year | Paths of the set |
| Running | Pre-tax balance entering the phase | `tax_deferred_balance` at the end of the year before | Dollars |
| Running | Tax paid to date | `total_tax` summed to the phase's last year | Dollars |
| Running | Savings held | The four balances at the end of the phase's last year | Dollars |

A line is printed in a phase unless both plans' figures round to zero. The pre-tax balance
entering is not printed for the phase that holds the plan's first year: no row holds it,
and both plans enter with the same balance.

Definitions that needed choosing:

- **Decision and rule lines.** Conversions and the three account withdrawals are what
  the optimizer chose. A decision is always said against the base plan's withdrawal
  order in the same years (the base plan makes no conversions and draws the RMD first,
  then taxable, pre-tax and Roth accounts, the HSA last), so a reader sees what the
  optimized plan departs from. The RMD is set by law from the balance. The HSA lines follow the
  two replay rules (the base plan draws its HSA last; the optimized plan's rule spends it
  down from 65), and the surplus is what a forced withdrawal leaves over. A rule line is
  printed and may be said. It is never the lead change of a phase, and it is worded as a
  rule ("the base plan draws its health savings account last"), not as a recommendation.
- **Income** means income that tax is charged on. The reply says so once.
- **Tax** is federal income tax, capital gains tax, the net investment income tax, the
  early-withdrawal penalty and state tax (`total_tax`). Medicare premiums are apart, as
  in the rows.
- **The bracket of a year** is the federal bracket that holds the year's taxable income
  less a small allowance, so that a few dollars over a bracket's top do not move the year
  up a bracket. A year with taxable income under the allowance has none ("no taxable
  income"). It is read from the last dollar of taxable income, never from the row's
  `marginal_rate`, which is the rate on the next dollar and reads one bracket high
  whenever the optimizer fills a bracket to its top.
- **The bracket in most years** is the bracket with the most years in the phase, always
  shown with its count ("12% in 6 of 6 years"). The word "most" is used only on a strict
  majority. Where one bracket has the most years without a majority it is named with its
  count, and where brackets tie for the most years each is named with its count (82 of
  2,110 phase sides have no strict majority). The line's direction compares the bracket
  with the most years on each side, the higher one on a tie; where that is equal and only
  a tie differs, the line reads as the same bracket and both sides' counts are shown. The
  highest bracket reached and the years filled to a bracket's top are kept and may be
  said; they are never called the "top bracket" alone.
- **The effective tax rate** is tax over all income received: the whole Social Security
  benefit, other income, pre-tax withdrawals, conversions, interest, dividends and gains
  (`magi` with the whole benefit in place of its taxable part). It is always said beside
  the dollars. Where tax is higher and the rate lower (5 phases, all with conversions),
  one sentence carries both, dollars first, and says that conversions count as income.
- **A bracket is never reworded as a marginal rate.** In 131 phases the bracket is lower
  under the optimized plan while the tax on the last dollar is higher by a point or more,
  mostly because of how Social Security is taxed. "Bracket" means the statutory figure.
- **Years short of the need** uses the same tolerance by which a simulated path counts as
  funded, so a year inside it is not told as a shortfall. On a plan judged below its
  stated need the line opens with the level from the need claim ("At {judged need} a
  year, the base plan is short in {k} of these years, the optimized plan in {j}"). Since
  build step 1 the rows carry that test (`funded_within_tolerance`). By the rows'
  `funded` flag, which is stricter, the base plan has short years on the mean path on all
  57 such plans and on no other, and the optimized plan is short in its last year on 23
  of the 57; within the path tolerance (recounted at step 1) the base plan is still short
  on all 57 and the optimized plan on 19. That the base plan is short follows from
  judging both plans at what the optimized plan can fund, and the line is a fact with no
  cause.

### Floors: what counts as changed

A line has moved when the two plans differ by more than a floor. The owner set the
dollar floors on 2026-12-15: a dollar line has changed when the plans differ by more
than $500, for now. They are display rules and may be disclosed; they are not weakness
thresholds.

| Line | Floor |
| --- | --- |
| A decision or rule line, taxable income and tax (yearly averages) | $500 a year |
| Sustainable spending | $500 a year |
| A total over several years (lifetime tax, the estate) | $500 |
| The effective tax rate | Half a point |
| The bracket in most years | The bracket differs |
| Paths funded through a phase | 0.5% of the paths |
| Probability of success, shortfall severity, median net to heirs, the stress risks | The two figures show differently, as today |

Direction is decided on the unrounded difference against the floor, then the figure is
rounded for display: yearly averages to the nearest $100, totals and metrics as today.
Under the floor a line reads "about the same" and both figures may still be shown. A
yearly line is compared as its yearly average, so a phase's length does not shrink the
floor. The bracket allowance (a few dollars over a bracket's top do not move a year up a
bracket) is not a change floor and stays a small share of the need.

The counts on this page were measured with the floors of the approved outline, shares of
the need (2% for decision lines and taxable income, 0.5% for tax and sustainable
spending, 2% of one year's need for totals). The benchmark's needs run from $34,339 to
$168,382 a year, so the old 2% floors were $687 to $3,368 and the $500 floor counts more
decision lines as moved; the old 0.5% floors were $172 to $842, so for tax and
sustainable spending the $500 floor is higher on 193 plans and lower on 59. Build step 2
recounted every count a floor decides; both sets are in the plan's
[Step 2's recount](cashflow-phases-plan.md#step-2s-recount), and the main ones are given
below beside the design-time ones.

A phase has **changed** when a decision line moved. On the benchmark that is 936 of the
1,055 phases (178 of 178, 103 of 124, 204 of 249, 213 of 252 and 238 of 252, in phase
order), and at least one phase on every plan. In 44 more phases only the RMD line moved
(32 early RMD, 12 last ten): the optimized plan's required withdrawals differ while its
pre-tax withdrawals in all do not. In none did only an HSA or surplus line move. In 14
phases an impact moved and no decision did (8 of them among the 44). A phase is told in
the prose when it changed, an impact moved or the RMD line moved: 986 of the 1,055.
Under the $500 floor (build step 2): 965 changed (178, 104, 213, 224, 246), RMD line only
33 (27 early RMD, 6 last ten), an impact and no decision 3 (all three with the RMD line
moved), told in the prose 998.

The floors are the owner's: $500 for a dollar line (2026-12-15), and the effective rate's
half point and the paths' 0.5% share, kept at the end of build step 2 (2026-12-16), all
for now.

### What the optimized plan does, by phase

| Phase | Converts above the floor (median a year) | Pre-tax withdrawals higher / lower | Taxable income higher / lower | Tax higher / lower | Effective rate higher / lower |
| --- | --- | --- | --- | --- | --- |
| Pre-Social Security | 177 of 178 ($58,165) | 63 / 50 | 146 / 27 | 143 / 25 | 124 / 37 |
| Partial-benefit | 58 of 124 ($71,754) | 23 / 53 | 55 / 48 | 54 / 47 | 54 / 44 |
| Full-benefit | 112 of 249 ($25,535) | 55 / 123 | 84 / 121 | 81 / 120 | 78 / 120 |
| Early RMD | 65 of 252 ($19,638) | 2 / 211 | 3 / 211 | 1 / 207 | 1 / 204 |
| Last ten | 43 of 252 ($12,604) | 123 / 110 | 111 / 126 | 104 / 117 | 101 / 111 |

No base plan converts. 218 optimized plans convert in some year, 204 of them above the
floor in some phase. Of every dollar converted, 48.4% is converted in the pre-Social
Security years, 11.2% in the partial-benefit years, 19.7% in the full-benefit years,
14.6% in the early RMD years and 6.1% in the last ten.

The lead decision of a changed phase (the decision line with the largest change):

| Phase | Conversions | Pre-tax withdrawals | Taxable-account withdrawals | Roth withdrawals |
| --- | ---: | ---: | ---: | ---: |
| Pre-Social Security | 164 | 14 | 0 | 0 |
| Partial-benefit | 55 | 47 | 1 | 0 |
| Full-benefit | 88 | 114 | 0 | 2 |
| Early RMD | 1 | 212 | 0 | 0 |
| Last ten | 0 | 229 | 0 | 9 |

The bracket in most years, optimized against base (lower / same / higher): 19 / 36 / 123
before Social Security, 37 / 53 / 34 with part of the benefit, 110 / 81 / 58 with the
full benefit, 161 / 91 / 0 in the early RMD years and 96 / 68 / 88 in the last ten. It
is lower in 423 phases and higher in 303; in 20 of those counted as the same, only a tie
differs. The base plan reinvests a surplus above the floor in 95 early RMD
phases and 98 last-ten phases; the optimized plan has Medicare surcharge years on the
mean path in 8 plan-years against the base plan's 109.

The pattern an advisor would recognise is in the tables: the optimized plan pays more
tax early, at low brackets, and less from the first RMD year on. On 226 plans tax is
higher in some phases and lower in others. That is why a phase's tax, income, bracket and
rate are never called better or worse (see [Causes](#causes)).

### A change of direction inside a phase

A phase average can hide a swap. In 69 phases (44 early RMD, 22 last ten, 3 pre-Social
Security) pre-tax or Roth withdrawals are higher in some years and lower in others, each
way adding up to half a year's need or more. In 66 of them a plan's pre-tax account runs
out inside the phase. The base plan's pre-tax account runs out on 131 plans, first in the
last ten years on 69.

Code marks the year each plan's pre-tax account runs out. Where that year falls inside a
phase and the swap test passes, the decision line is told in two spans ("through 2043
the base plan draws {amount} a year from pre-tax accounts; from 2044 it has none left")
and the phase table prints the two spans. Where the test passes with no such year, the
line says in how many years it is higher and in how many lower.

## The result: how the phases add up

After the phases the reply gives the roll-up, from the rows, the path outcomes and the
mean-path estate the engine reports:

- **Lifetime tax**, the sum of the phases, with the split before and after the first RMD
  year. Lower on 211 plans, higher on 24, about the same on 17 (under the $500 floor:
  216, 35 and 1).
- **The year the running tax falls below the base plan's for good**, said only when
  lifetime tax is lower and the running total was above the base plan's by the floor in
  some year (167 plans; 188 under the $500 floor).
- **The estate on the average-return path**, after heirs' tax, with the amounts each plan
  ends with. Higher on 195 plans, about the same on 57, lower on none. It is labelled
  apart from the median net to heirs, which is over the 1,000 paths. The engine reports
  the estate before and after heirs' tax; the agent does not hold the heirs' tax rate.
- **Paths funded through each phase**, which ends at the probability of success. 62.6% of
  the base plans' failing paths and 63.5% of the optimized plans' first fall short in the
  last ten years, and under 2% before the early RMD years.
- **The seven metrics**, as today.

The lifetime effective tax rate is never said without the dollar line. On the 24 plans
where lifetime tax is higher, the lifetime rate is within half a point of the base
plan's (lower on 14, higher on 10), so it reads about the same beside higher dollars.
Under the $500 floor lifetime tax is higher on 35 plans, and the lifetime rate reads about
the same on all 35.

## Causes

The owner's rule: every change in conversions and withdrawals is tied to what it did to
income, brackets and rates, and where a measure decreased or got worse the explanation
says how the optimized plan caused it. The design's rule: a cause is said only when code
has tested it.

**Higher and lower are not better and worse.** In a phase, tax, taxable income, the
bracket and the effective rate are "higher", "lower" or "about the same". A higher tax
before Social Security is the strategy working, not a cost. "Better" and "worse" are kept
for the seven metrics and the weaknesses, as today.

**Two grades of cause, and a third for the labels.**

- `exact`: an identity or arithmetic on figures the packet holds. Code may write
  "because" or "made up of", and the model may keep it.
- `pattern`: a tested fact about named paths. The two facts are set side by side with
  the count of paths, and no cause word is used.
- `replay` (designed for steps 5b and 5c, under
  [Labels](#labels-the-most-impactful-change-the-strongest-markets-savings-by-account)):
  a figure code computed by replaying the optimized plan with one named change taken out
  of a named span and every other year left to the plan's rules, on a named path or group
  of paths. It is valid only after the replay with nothing taken out has reproduced the
  run's own figure. Code writes it as a conditional ("would"), with the path it was read
  on. The model may keep it but not strengthen it. It never takes a cause word, a share
  of the plan's gain or a sum across phases, since effects do not add, and it takes a
  superlative only for the ranking code did.

Where no test passes, the claim ends: "The run does not show which change in the plan
leads to this." The model may not add a cause to any claim.

| Link | Grade | What is said | Tested on the run as | On the benchmark |
| --- | --- | --- | --- | --- |
| `income_parts` | exact | Taxable income is higher or lower by an amount made up of conversions, pre-tax withdrawals, taxed Social Security, interest and the taxed part of HSA withdrawals, each in dollars | Ordinary income is the sum of its parts; taxable income is ordinary income less the deduction used | Taxable income is ordinary income less the deduction, to the cent the rows are rounded to, in all 15,982 plan-years. It is higher in 399 phases; conversions and pre-tax withdrawals together are higher in 398 and carry at least half the rise in 396 |
| `bracket_from_income` | exact | The bracket, the tax or the effective rate is higher, or lower, because income is | Ordinary income moved the same way in the phase, by more than the dollar floor a year. "Because" also needs taxable income to have moved that way with ordinary income carrying at least half its change and, for the tax and the rate, the tax at the ordinary rates carrying at least half the change in total tax | In all 383 phases with higher tax, all 358 with a higher rate and all 303 with a higher bracket |
| `pretax_balance` | exact | RMDs are lower in these years because the pre-tax balance entering them is lower, with both balances; the balance is lower because more was converted or withdrawn before | The RMD's share of the prior balance is equal on both plans in every year of the phase; the balance entering is lower; conversions plus pre-tax withdrawals before are higher | The share is equal, to one part in ten thousand, in all 4,367 plan-years where both plans have an RMD and a prior balance over $1,000. RMDs are lower on 124 plans; all 124 enter with a lower balance and had converted or drawn more |
| `account_empty` | exact | A plan draws nothing from pre-tax accounts from a year on because the account is empty | The plan's `tax_deferred_balance` is zero from that year | 131 base plans |
| `lifetime_parts` | exact | Lifetime tax is the phases' tax added up | The sum | Every plan |
| `estate_parts` | exact | The estate is what each account holds at the end, less heirs' tax on pre-tax and HSA money | The last row's four balances add to the estate before heirs' tax that the engine reports | Every plan |
| `stress_arithmetic` | exact | A stress risk is success without the stress less success under it, on the stress paths, with the funded counts | The subtraction | All 756 readings |
| `severity_mix` | exact | Severity is a median over failing paths. The optimized plan funds paths the base plan fails with shortfalls shallower than the base plan's typical one, so the paths left are deeper; on the paths both plans fail it is one figure against the other | Each path only the optimized plan funds has a base shortfall under the base plan's median; the like-for-like figures | 41 of the 63 worse readings are not deeper like for like |
| `success_paths` | exact | Success differs by the paths one plan funds and the other does not | The two counts | Every plan |
| `path_tax` | pattern | On the paths only one plan funds, the other had paid more tax before the year it first fell short, with the amounts, and what the funding plan still held | Tax paid to date and savings held on those paths (see below) | See below |

Build step 4 recounted the links under the $500 floor
([`worse_table.md`](../../benchmark/mvp1/worse_table.md)). `income_parts`: taxable income
is higher in 415 phases; conversions and pre-tax withdrawals together are higher by more
than the floor a year in 411 of them, and carry at least half the rise in ordinary income
in 409. It is lower in 545; they are lower by more than the floor in 511 of them, and
carry at least half the fall in 500. `bracket_from_income` passes in all 379 phases with
higher tax, all 358 with a higher rate and all 303 with a higher bracket, with "because"
in 378, 358 and 302. Where they are lower it fails in 25, 47 and 33 phases, 105 links on
54 phases, as ordinary income did not fall by more than the floor a year. In each the
deduction used is higher; taxable income is lower on 35 of the 54 phases, higher on 18
and about the same on 1, and the terms are listed side by side. `pretax_balance` is tested in the 251 phases with lower RMDs, on 130 plans,
and passes in all of them; what was converted or drawn before carries at least half the
lower balance in 234. `account_empty` is written on the 130 base plans whose pre-tax
account runs out before the plan's last year; the optimized plan's runs out only in a
last year, where nothing is drawn after it. `lifetime_parts`, `estate_parts`,
`success_paths` and the 756 `stress_arithmetic` readings pass on every plan.

A "because" is written only when the tested term carries at least half of the change;
otherwise the terms are listed side by side. In one phase of the benchmark (the early RMD
years of BU-4_r2) taxable income is higher while conversions and pre-tax withdrawals
together are not, because the two plans swap direction inside the phase; that is the
case the two-span line exists for. In three more, each decision line is under its floor
and their sum is higher.

The owner asked for dollar amounts. Every link carries them: "Ordinary income is $636,827
higher over these years: $589,048 of conversions and $49,700 more pre-tax withdrawals,
less $1,921 of interest."

### When a metric reads worse

Today 399 readings on 189 plans show worse. Under this design:

| Metric | Reads worse today | Under this design |
| --- | ---: | --- |
| Probability of success | 16 | Must-say, as today. The claim gives the paths only the base plan funds and the `path_tax` facts on them. The count is always stated and "most" is never used: eight of the 16 plans have one such path, five have two |
| Shortfall severity | 63 | Must-say, said as "larger" with the like-for-like figures. 41 are not deeper on the paths both plans fail (`severity_mix`). 22 are deeper: 15 have at least ten such paths and get the `path_tax` facts (the test passes on all 15); 7 have fewer and state the count with no pattern |
| Sustainable spending | 35 | A reading moves only at the floor. 33 of the 35 are under the outline's floor (the median drop is $54) and read "about the same"; under the $500 floor 34 are. The one that remains (BR-7_r3, $555.03 a year lower) is must-say with the no-cause sentence: no test separates the plans where it fell from those where it rose |
| The three stress risks | 285 | Must-say, said as "larger" with the funded counts. A stress reading is called worse only when the optimized plan funds fewer paths under the stress. Of the 285 larger readings it funds more on 225, as many on 42 and fewer on 18. Three more readings fund fewer without reading larger and are must-say too: 21 worse in all, 18 of them by one or two paths of 250 |

A stress reading that is smaller only because success without the stress fell is not
said as an improvement. The stress paths are the first 250 of the set, and the direction
on them differs from the direction on all 1,000 on 38 plans, so the reply keeps the two
sets apart.

Lifetime tax that is higher (24 plans, by $1,233 to $32,581; under the $500 floor 35
plans, by $608 to $32,581) is said with the estate line only when the estate gain exceeds
the extra tax (22 of the 24; 32 of the 35). Otherwise the reply
says what the plan funds at the need it is judged at.

The `path_tax` facts also answer a point the README lists as open: why the optimized
plan's success is below the base plan's on a few records.

### Per-path tax detail, kept small

The `path_tax` facts need each path's tax, which the replay computes every year and
discards. The design keeps the least of it:

- **Always kept, and logged.** For every path: the first year it falls short (the year
  the replay first finds it short at the target; none on a path that counts as funded,
  including one funded only within the tolerance), the cut it would need, and whether it
  is funded under each stress. About 16 to 26 KB a simulation as JSON (median about
  20 KB), measured over the 252 records at build step 1.
- **Kept in memory behind a switch, never logged.** For every path and year: tax paid to
  date and savings held at the start of the year, in today's dollars. Two values for
  1,000 paths over the plan's 26 to 36 years, for each plan. No second replay is run; the values
  are written down as the replay passes them. The tax summed is the rows' `total_tax`,
  without Medicare premiums.
- **Logged from it.** Only what a test read: for each test the number of paths, on how
  many the statement holds, the smallest, median and largest difference, and, for the
  paths only the base plan funds (37 on the whole benchmark), each path's year and both
  plans' figures.

The tests read a path at the year the plan that fails it first falls short:

| Paths | Tested statement | On the benchmark |
| --- | --- | --- |
| Only the base plan funds (37 paths, 21 plans) | The optimized plan had paid more tax before the year it first fell short | 36 of 37; a median $43,652 more; the base plan still held a median $30,994; 35 are in the plan's last year |
| Only the optimized plan funds (2,865 paths, 213 plans; median 11, most 58) | The base plan had paid more tax before the year it first fell short | 2,733 of 2,865 as designed, a measurement that summed Medicare premiums in (2,728 as built, where the difference must exceed $500 and the tax leaves premiums out); a median $26,034 more. On 124 of the 125 plans with at least ten such paths it holds on over half |
| Both plans fail, where severity is deeper as shown | The optimized plan had paid more tax before the earlier of the two first short years | Passes on all 15 plans with at least ten such paths |

The statement about the paths only the optimized plan funds is may-say: it is the
improvement's own story, with dollars. Under ten paths a sentence states the count and
the range of the amounts and uses no pattern word. The test is read at the first short
year and nothing coarser. On the 16 plans whose success reads lower, the statement holds
there on 31 of the 32 paths only the base plan funds and on 15% to 41% of the paths both
plans fund; read at the start of the last ten years instead, it holds on 41% to 76% of
the paths both fund and separates nothing.

The switch (`ANALYST_AGENT_PATH_TAX_DETAIL`, on by default) turns the in-memory part off.
With it off, or on an engine that reports no path outcomes, the claims state the counts
and the no-cause sentence. The build step that adds it measures its cost in seconds and
memory a plan; if the cost is material the switch is turned off and nothing else changes.
Build step 1 measured no cost beyond the run-to-run noise, and the owner kept the switch
on (2026-12-16).

## Weakness tags

A weakness is named in a phase only when all three hold:

1. The library's verdict or measure for it moved between the two plans.
2. The library places it in that phase.
3. The decision the rule responds to moved the matching way in that phase, above the
   floor.

Placement is computed **inside the weakness library**, which alone knows which years a
rule counted. The library is handed the phases and the phase changes, and returns, per
weakness, the phase ids it acts in and, for a measure with two sides, which side moved.
No year a rule counted leaves the library: not in a measure, a claim, the packet or a
committed table. A list of counted years would give away how many years a rule reads,
which is a protected threshold.

| Weakness | Placed in | The decision that must have moved |
| --- | --- | --- |
| Income valley | Each phase holding a year the rule counted on either plan | Conversions or pre-tax withdrawals higher, where the measure fell; lower, where it grew or is new |
| Tax bracket usage | Each phase holding a year the rule counted on either plan | Pre-tax withdrawals lower, where it fell; higher, where it grew |
| RMD tax pressure | See below | See below |
| Shortfall risk | The result, never a phase: it is one less the probability of success | None |
| Bridge to Social Security | Never tagged: its value is the same on both plans | None |
| Early retirement income gap | The penalty years | Not reached |

**RMD tax pressure** measures how far the tax on the last dollar of the first RMD years
is above the tax on one more dollar in the plan's first years. It fell on all 162 plans
that have it (resolved on 111). But the first-RMD-years side is lower on only 75 of
them; on the other 87 it is the same or higher, and the measure fell only because
conversions raised the first-years side. So:

- The phase holding the first RMD year is tagged only when the RMD-years side fell,
  pre-tax withdrawals are lower there, and the `pretax_balance` link passes.
- A phase before the first RMD year is tagged for its conversions when the RMD-years side
  fell and that link passes, or when it holds the plan's first year and the first-years
  side rose.
- The weakness claim always says which side moved, in the library's words. For the 87:
  the measure is lower because the tax on one more dollar in the plan's first years is
  higher under the optimized plan, and the tax on the last dollar of the first RMD years
  is not lower. That is arithmetic on two numbers the library has.

Placing by "the phase holding the plan's first year" and "the phase holding the first RMD
year" names one phase each, so the reply cannot show how many years the rule reads.

Other rules:

- **One relation.** A tag says the change in this phase counts toward the weakness. It is
  "addresses" where the measure fell and "adds to" where it grew or is new.
- **A tag names its decision**, and that decision's line becomes must-say in the phase.
  Where the income valley grew, the tag is earned by lower pre-tax withdrawals while
  conversions are higher in the same phase; the sentence must say which.
- **A tag carries no figure.** The weakness's values stay in its own claim.
- **A one-year phase carries no tag**, and the weakness claim never names a one-year
  phase (19 tags fall away for this on the benchmark).
- **Each weakness keeps one claim** (label, status, values, what it measures), which
  closes with one of: the spans its change is in; "Its change is in a single-year phase,
  not shown apart."; or "No change above is tied to it."
- **A weakness absent on both plans is never named**, as today.

Tag sentences, written by code as the last sentence of a phase claim:

- "Weakness resolved with the higher conversions here: {labels}."
- "Weakness reduced with the lower pre-tax withdrawals here, still present: {labels}."
- "Weakness that grows with the lower pre-tax withdrawals here, still present: {labels}."
- "Weakness that is new with the lower pre-tax withdrawals here: {labels}."

These forms are a design; the build confirms each against the guard's status check before
it is adopted.

On the benchmark, a tag fits 391 of the 936 changed phases:

| Phase | Changed | Tagged |
| --- | ---: | ---: |
| Pre-Social Security years | 178 | 141 |
| Partial-benefit years | 103 | 33 |
| Full-benefit years | 204 | 96 |
| Early RMD years | 213 | 121 |
| Last ten years | 238 | 0 |

214 plans carry at least one tag and 38 carry none. Income valley is tagged on 90 of the
91 plans where it moved, tax bracket usage on 56 of 57 and RMD tax pressure on 157 of
162. Of the 480 tags, 471 are "addresses" and 9 are "adds to" (all income valley). 19
plans have no weakness on either plan, and 11 of them still convert above the floor. The
last ten years are never tagged: the largest change there, pre-tax withdrawals that keep
going where the base plan's account has run out, matches no interim weakness. This is
the "do not make one up" case, and it is the most common one.

Those counts were measured at design time, under the outline's floors. Built in step 3
under the $500 floor ([`tag_table.md`](../../benchmark/mvp1/tag_table.md)), 378 of the
965 changed phases carry a tag (141, 34, 97, 106 and 0 by phase, in the order above):
469 tags, 459 "addresses" and 10 "adds to", on 212 plans, with 40 carrying none. Income
valley is tagged on all 91 plans where it moved, tax bracket usage on 56 of 57 and RMD tax
pressure on 156 of 162. Set against the design tag by tag, two things account for every
difference. 16 RMD tax pressure tags on the phase holding the first RMD year fall away:
the RMD-years side fell and pre-tax withdrawals are lower there, but the optimized
plan's RMDs in that phase are not lower by more than the floor, so the `pretax_balance`
link has nothing to explain and the tag is refused. And 5 tags are added on decision lines
that moved by more than $500 a year but less than the outline's floor. The
[implementation plan](cashflow-phases-plan.md#step-3s-recount) traces each.

### What a reader could work out

Packet 1 shows no taxable income. Version 2 shows a phase's average taxable income, a tag
on some phases, and the weakness's count in years. Where a count equals the length of the
tagged phases, a reader knows every year there was counted and holds their average
taxable income, which bounds one of a rule's dollar lines from one side. Measured on the
benchmark, the bounds a reader can reach this way are one-sided and loose, and no
two-sided bound is reliable. Five things keep it there:

- no single year's figure is printed in a tagged phase, and a one-year phase is never
  tagged or named in a weakness claim;
- a year that can be worked out is treated as shown: where a bracket line says all but
  one year have no taxable income, the average gives that one year's taxable income, and
  the check below counts it;
- no committed table holds per-phase taxable income beside weakness counts;
- the build adds a check that recomputes a reader's best bound over the benchmark and
  fails when it comes closer than a set distance, which is kept with the thresholds;
- the residual is stated here; the owner accepted it on 2026-12-17.

The check is built (`benchmark/mvp1/tag_table.py`) and passes on all 229 of the 252
records where a reader can form a bound. It reads each year against that year's bracket
tops; where a reader cannot tell which years a rule counted, it takes the bound that
holds whichever they were; it reads each phase on its own as well as the phases
together, with as many of the phase's years counted, and in the bracket shown, as the
counts force; and it gives the reader each year's bracket and the top a year crossed,
which can only bring a bound closer. Its margin is a share of each line, kept in the code with
the lines.

The residual. The closest bounds a reader can form are on income valley's dollar line,
from above, and none comes inside the margin. Of the 252 records, the rule counted a year
on 173 (on the base plan, the optimized plan or both). On 48 of those the figures shown
give a reader a closer bound than the rule's public definition alone (taxable income
well under the low step top); on the other 125 they add nothing to it. Tax bracket
usage's line stays far from every bound. The check forms one-sided bounds only; the
design found no reliable two-sided one.

## Labels: the most impactful change, the strongest markets, savings by account

On 2026-12-17 the owner asked for three additions:

1. in each phase, label the optimized plan's **most impactful** change;
2. highlight the **highest-risk** change, where the optimized plan does worse in much
   better or much worse markets;
3. give the **tax status of the savings held** at the end of each phase (pre-tax,
   taxable, Roth, HSA).

This section is the design for all three. It came from three independent proposals, a
judge's merge, an adversarial review and a second measurement on the 252 plans. It is
build steps 5b and 5c of the plan, before step 6. Step 5b, the label and savings by
account, is built (2026-12-17) into packet 2, which the harness serves since step 6
(2026-12-18); step 5c, the strongest markets, is not. The owner's decisions it needs are listed
[at its end](#decisions-these-additions-need).

In short:

- **Most impactful** is a replay. In each changed phase, the optimized plan's
  conversions, or its withdrawal mix, are taken out of that phase's years, and the plan is
  replayed by its own rules. The change whose removal lowers the plan's goal the most, by
  more than $500, is labelled. That labels 644 of the 965 changed phases. The label is a
  second statement beside today's lead decision, which stays as built.
- **The highest-risk change** is said as the change that **costs heirs the most in the
  strongest markets**, and never as a risk. On 75 plans the optimized plan leaves heirs
  less, path by path, on the 100 of the 1,000 paths with the highest returns. The claim says so, and on
  64 of them it names the change behind it. In the weakest markets the base plan never
  funds more than 5 more of the 100 paths, so that side is built and tested but fires on
  no plan of the benchmark.
- **Savings by account** is four rows under Savings held at each phase end, exact to the
  cent. The split lets a reader work out the heirs' tax rate, so the owner first ruled
  that rate a key assumption the disclosure may state (decision L1, 2026-12-17). The rows
  print at every phase end.

**Where the counts come from.** A scratch measurement of the 252 plans on 2026-12-17, on
this branch at `5d1e91c` with market set `loop-v0`, under the owner's floors ($500 for a
total, $500 a year, 0.5% of the paths). It replays the optimized plan's rule with one
change taken out, through the replay the engine already has, which is unchanged. Every
figure is on the average-return path unless a group of paths is named. The build
recounts them in `benchmark/mvp1/label_table.py`.

### The most impactful change in each phase

| Item | Rule |
| --- | --- |
| Where | Each changed phase: a decision line moved by more than $500 a year (965 of the 1,055 phases). A phase where only the RMD moved, or nothing did, gets no label |
| The changes tested | At most two a phase. **Roth conversions**, when the conversions line moved. **The withdrawal mix**, when the pre-tax, taxable or Roth withdrawal line moved; the three are taken out together. The RMD, HSA and surplus lines follow rules, not choices, and are never tested |
| Taking a change out | The optimized plan is replayed by its own rule, with the change's shares set to nothing in the phase's years only. Without its conversions, the plan converts nothing in those years. Without its withdrawal mix, the RMD is drawn first and the rest of the need comes from the optimized plan's fallback order: taxable, then pre-tax, then the HSA within medical costs, then Roth, then the HSA beyond them. The HSA's planned share stays, but the fallback order can still draw the HSA, so its withdrawals in those years can change: they did in 102 of the 950 tested withdrawal mixes (by more than $500 on 97), all in the early RMD years or the last ten, and by more than $500 a year under 21 labels. The in-span HSA change is logged in the link's terms |
| Later years | Every other year is set by the optimized plan's rule, as in the plan itself. Each year's conversions and withdrawals are shares of what each account then holds, within the income the plan targets that year. So taking a change out of some years can change what later years convert or draw, and the figure includes that. The later years' dollars are logged with the figure |
| Path | The average-return path, the path of every phase figure |
| Yardstick | The plan's own goal. On the 195 plans judged at their need, it is the **estate after heirs' tax**. On the 57 judged at the most they can spend, it is **what the average-return path can spend a year**, found by bisecting that path's yearly spending between $0 and twice the need with the replay's own bisection |
| Effect | The optimized plan's goal less the goal with the change taken out. A positive effect means the change adds to the goal. It is decided on the unrounded figure and shown to the dollar |
| Label | The change with the largest positive effect above $500 (or $500 a year): the change that **adds the most** to the goal |
| Near tie | Both changes are above the floor and within $500 of each other. Both are named "about the same", with no "most". This happens in one phase on the benchmark: IV-1_r6's partial-benefit years, at $1,234 and $767 |
| None | No change adds more than the floor. The table row says so, and the phase sentence is may-say. The plan gets one must-say disclosure sentence |
| A mix that takes nothing out | A withdrawal mix whose replay draws what the plan draws in those years, within $1 a year on each account, and moves the goal by under $1. Its test is empty, so it is never called an effect. On the benchmark: 92 of the 950 tested mixes, the only test of 24 phases with no label, and the lead's own change in 25 phases the conversions label. Code says so in those phases (below), and `label_table` counts them |
| A change that lowers the goal | Logged in the link's terms and never said. On the benchmark 31 withdrawal mixes lower it by more than $500, 22 of them before Social Security. To say that one of the optimizer's choices lowers its own goal would invite undoing one part of a plan solved as a whole, which this replay cannot judge |
| Self-check | Before any effect is used, the replay with nothing taken out (`replay.mean_path_of`) must reproduce the comparison's estate after heirs' tax on the average-return path to the cent; the build reads both from the same replay in the same run. (The scratch measurement compared against figures cached from an earlier run, and 11 plans differed there by more than a cent.) On a spending plan the effect is the difference of two searches by the same replay, so the plan's own search figure is never set beside the need. If the check fails, the status is `missing` and nothing is said |
| Not tested | The switch is off, the engine holds no replay inputs, or the engine is the stub. There is then no row and no sentence, and "none" is said only of a tested phase |
| Spending plans, a quicker test | Search once for the optimized plan's own figure. Replay each change at that figure less $500 and at that figure plus $500. Run a full search only for a change whose first replay falls short (it adds more than $500 a year) or whose second funds (it lowers spending by more than $500 a year). Otherwise the effect is known to be within $500 a year either way and is not computed: a negative effect inside that band is neither computed nor logged (50 tested changes on the benchmark) |

**Effects do not add.** Across a plan, the effects of taking each phase's changes out add
to a median 1.2 times the plan's whole gain on the 195 need plans (the first measurement,
with whole phases taken out). Code ranks effects and never writes a share, "most of",
"accounts for" or a sum across phases.

**Counts.**

| Phase | Changed | Labelled (conversions / withdrawal mix) | Same as the lead / differs | None (need plans / spending plans) |
| --- | ---: | --- | --- | --- |
| Pre-Social Security | 178 | 151 (150 / 1) | 150 / 1 | 27 (0 / 27) |
| Partial benefit | 104 | 68 (55 / 13) | 66 / 2 | 36 (9 / 27) |
| Full benefit | 213 | 165 (87 / 78) | 163 / 2 | 48 (2 / 46) |
| Early RMD | 224 | 151 (67 / 84) | 86 / 65 | 73 (29 / 44) |
| Last ten | 246 | 109 (45 / 64) | 64 / 45 | 137 (80 / 57) |
| **All** | **965** | **644 (404 / 240)** | **529 / 115** | **321 (120 / 201)** |

- **By plan.** 601 labels are on need plans and 43 on spending plans. 226 plans carry at
  least one label: 1 on 54 plans, 2 on 26, 3 on 76, 4 on 40 and 5 on 30. The other 26
  plans are all spending plans, so 31 of the 57 spending plans carry a label. 140 plans
  have at least one changed phase with no label.
- **Spending plans.** One change moves what the plan can spend by more than $500 a year
  in only 43 of their 316 tested changes.
- **Against the lead.** All 115 labels that differ from the lead are conversions where the
  lead is a withdrawal line: pre-tax on 114 and taxable on 1. By phase that is 1 before
  Social Security, 2 in partial benefit, 2 in full benefit, 65 in the early RMD years and
  45 in the last ten. In 73 of them, taking the lead's own change out moves the goal by
  $500 or less. In 71 of those 73 the RMD is lower, which the `pretax_balance` link
  already explains.
- **Size.** On need plans the label's effect is a median $33,843 (10th percentile
  $6,629, 90th $185,835). On spending plans it is a median $619 a year (10th percentile
  $521, 90th $972). 19 spending-plan labels are at $600 a year or less, just above the
  floor.
- **A change taken out, and later years.** Taking a phase's conversions out removes a
  median 59% of the conversions the plan makes in later years, and all of them on 59 of
  the 262 labels that have later conversions (over 99.9% on 60). Taking a withdrawal mix out moves later
  withdrawals by a median 38% of their total. IV-1_r0's conversions before Social
  Security are worth $232,163 by the rule. Taking them out also removes all $217,228 of
  the plan's later conversions: the pre-tax account is then larger, its withdrawals
  (shares of what it holds) are larger, and they fill the income the plan targets each
  year, leaving no room under it to convert. Held at
  the optimized plan's dollars in later years, they are worth $198,410. The sentences
  therefore say that every other year is left to the plan's rules, and never that the
  rest of the plan is kept.
- **How robust the label is.** Replayed instead with every later year's conversions and
  withdrawals, the HSA's included, held at the optimized plan's dollars, with the income
  cap lifted in those years, the outcome is the same in 951 of the
  965 changed phases. That is 637 labels the same and 314 phases with no label in both.
  One label moves to the other change, 6 labels become none and 7 phases with no label
  gain one. The figure moves more: it is within 10% on 373 of the 644 labels (a median
  ratio of 1.0; 10th percentile 0.72, 90th 1.12). `label_table` reports this, and it is
  never said.
- **The average-return path only.** On need plans, the label's effect on heirs over the
  1,000 paths, as a median path by path on the paths both versions fund, is above $500
  on 393 of the 601 labels and below −$500 on 51. By phase, it is above $500 on 125 of
  125 before Social Security, 47 of 60 in partial benefit, 113 of 159 in full benefit, 99
  of 148 in the early RMD years and 9 of 109 in the last ten (exactly $0 on 50). So "on
  the average-return path" is a required phrase. The all-path figure is logged and shown
  in the review table, and never said.

**What is said.** Code writes these sentences, under grade `replay`. The label part sits
after the phase's decision sentences and the base plan's order, and before the impact.

- `{goal}` is "the estate after heirs' tax on the average-return path" on a need plan,
  and "what the plan can spend a year on the average-return path" on a spending plan.
- `{withdrawal phrase}` is written from what taking the mix out removes: the optimized
  plan's draws against the replay's, by account, summed over the span, with the
  $500-a-year floor. For example, "drawing less from pre-tax accounts and more from Roth
  accounts than its fallback order would". Where no account moves by the floor, it is
  "the withdrawal mix". It is not read from the lines against the base plan: on 9 of the
  240 withdrawal-mix labels the two disagree, and on 6 they point opposite ways (for
  example BU-4_r1's early RMD years, where the plan draws more pre-tax than the base plan
  but less than its fallback order would).

| Case | Sentence | Tag |
| --- | --- | --- |
| Label, conversions | "Of the changes in these years, the Roth conversions add the most to {goal}: with no conversions in these years, and every other year left to the optimized plan's rules, that estate would be {E} lower." On a spending plan: "…, it would be able to spend {E} a year less." | Must-say. Anchor: {E}. Required phrase: the change's noun with "the most" (or "most impactful") and "average-return path", in the phase's section |
| Label, withdrawal mix | "Of the changes in these years, {withdrawal phrase} adds the most to {goal}: with these years' withdrawals taken in the optimized plan's fallback order instead (the RMD first, then taxable, then pre-tax, then the HSA for medical costs, then Roth, then the rest of the HSA), and every other year left to its rules, that estate would be {E} lower." | As above |
| Label, not the lead (115 phases) | First the labelled line, in the line shape: "Roth conversions are higher: {o} a year, against {b} under the base plan." Then the label sentence. Where taking the lead's own change out moves the goal by $500 or less (73), code adds: "Taking these years' withdrawal mix out instead would change it by no more than $500." Where that mix takes nothing out (25 of the 73), it adds instead: "These years' withdrawals already follow the optimized plan's fallback order." | The line's two figures are must-say. The added sentence is may-say |
| Near tie (1) | "Each taken out of these years, with every other year left to the optimized plan's rules, the Roth conversions and the withdrawal mix would lower {goal} by about the same: {E1} and {E2}." The tie names "the withdrawal mix", not the withdrawal phrase, whose own "would" would run into the sentence's | Must-say, both anchored |
| None, in the phase (321) | "No single change taken out of these years would lower {goal} by more than $500{ a year}." Where the phase's only test is a mix that takes nothing out (24): "These years' withdrawals already follow the optimized plan's fallback order." | May-say |
| None, once per plan (140 plans) | "Where a phase names no change that adds the most, no single change taken out of its years would lower {goal} by more than $500{ a year}." | Must-say once. Number: "$500" |
| Method, once per reply with a label | "To size a change, the optimized plan is replayed with that change taken out of those years and every other year left to its rules, which set each year's conversions and withdrawals as shares of what each account holds. Taking a change out can also change later years. The effects of separate changes do not add up." | May-say. The table's legend carries it too |

**IV-1_r0** (a need plan). The estate after heirs' tax on the average-return path is
$1,727,256, against $1,471,017. The spans and lines are those of [the worked
example](#a-worked-example).

| Span | Lead (as today) | Effects: conversions / withdrawal mix | Code writes |
| --- | --- | --- | --- |
| 2026 to 2032 | Roth conversions, $84,100 a year against $0 | $232,163 / $3,398 | "Of the changes in these years, the Roth conversions add the most to the estate after heirs' tax on the average-return path: with no conversions in these years, and every other year left to the optimized plan's rules, that estate would be $232,163 lower." |
| 2033 to 2038 | Roth conversions, $31,200 against $0 | $61,709 / $0 | The same form, $61,709 |
| 2039 to 2049 | Pre-tax withdrawals, $51,800 against $86,900 | $9,549 / $0 | "Roth conversions are higher: $2,700 a year, against $0 under the base plan." Then the same form, $9,549, and, since the withdrawal mix there takes nothing out, "These years' withdrawals already follow the optimized plan's fallback order." |
| 2050 to 2059 | Pre-tax withdrawals, $51,500 against $96,400 | (not tested) / $0 | None: the withdrawal mix takes nothing out, and the may-say sentence says the withdrawals already follow the fallback order. Once in the disclosures: "Where a phase names no change that adds the most, no single change taken out of its years would lower the estate after heirs' tax on the average-return path by more than $500." |

**BU-1_r0** (a need plan, $681,552 against $615,282). Every changed phase is labelled,
so there is no disclosure.

| Span | Lead (as today) | Effects: conversions / withdrawal mix | Label |
| --- | --- | --- | --- |
| 2026 to 2030 | Pre-tax withdrawals, $38,700 against $52,200 | $2,057 / $14,969 | Withdrawal mix, "drawing less from pre-tax accounts and more from Roth accounts than its fallback order would", $14,969 |
| 2031 to 2043 | Pre-tax withdrawals, $36,000 against $57,200 | (not tested) / $37,089 | Withdrawal mix, $37,089 |
| 2044 to 2053 | Pre-tax withdrawals, $46,900 against $0 | (not tested) / $4,070 | Withdrawal mix, "drawing more from pre-tax accounts and less from Roth accounts than its fallback order would", $4,070 |

**SR-5_r10** (a spending plan, judged at $71,291 a year). Before Social Security (2026 to
2030) the withdrawal mix adds $516 a year, against $180 for the conversions: "…, it would be
able to spend $516 a year less." The other four phases have no label. Their changes are worth
$211, $91, $30 and $95 a year; those are full searches made for this page, and the build
learns only that each is below the floor. The disclosure takes its spending form, "…
by more than $500 a year."

**The phase table.** Code prints one row first in each tested changed phase. The cell is
text, so the figure is never read as the optimized plan's own:

| | Optimized | Base |
| --- | ---: | ---: |
| **2039 to 2049, early RMD years (11 years)** | | |
| Most impactful, average-return path | Roth conversions: adds $9,549 | |
| Roth conversions | $2,700 | $0 |
| Pre-tax withdrawals | $51,800 | $86,900 |
| … | | |
| **2050 to 2059, last ten years (10 years)** | | |
| Most impactful, average-return path | None: withdrawals already in the fallback order | |
| Pre-tax withdrawals | $51,500 | $96,400 |

On a spending plan the cell reads "Withdrawal mix: adds $516 a year". A withdrawal label
names the withdrawal mix, and the lines below it show which accounts moved. An untested
phase has no row. The legend, printed by code:

> Most impactful: of the plan's changes in a phase, the one that adds the most to the
> estate after heirs' tax on the average-return path (on a plan judged at the most it can
> spend, to what it can spend a year). The figure is how much lower that would be with
> the change taken out of those years and every other year left to the optimized plan's
> rules. The effects of separate changes do not add up.

**As built in step 5b.**

- The reader is `engines.base.UndoReplays`, reached through `undo_replays_of`; Owl's is
  `engines/owl/undo.py`, version `undo-1`, and the stub has none. The switch is
  `ANALYST_AGENT_UNDO_REPLAYS` (`Settings.undo_replays`), on by default. The compare step
  adds one link a tested phase, `undo_effect`, of grade `replay`, whose terms are keyed
  by change and never by a year; `phases.effects.outcome` reads the label back from
  them, so the packet and the table read the same thing. `Comparison.undo` holds
  `undo-1`, `off` or `missing`.
- `missing`, with no link and nothing said: no reader, no estate from the engine, the
  self-check off by more than the cent's rounding (`phases.rules.CENT`), or a plan judged
  at its need that the replay with nothing taken out does not fund.
- A fifth outcome, **short**: on a plan judged at its need, taking a change out leaves
  the average-return path short of the need, so the two estates do not compare. Nothing
  is said and the table prints no row; the phase is not counted as none.
- The required phrase names the change as what ranks first: its noun and then "adds the
  most" (or "most impactful"), or the rank, "is" and then the noun, in one clause with no
  comma, no negation and no noun of the other change between them. So a reply that ranks
  the other change, names this one only after the rank across a comma, or denies the rank
  fails it. With it, "average-return path" and the effect's figure, all within two
  sentences in a row, one of which holds the figure or the rank: a reply may split the
  label sentence in two either way round. A near tie forbids a rank beside its figures
  ("neither adds the most" is no rank), and the once-per-plan disclosure forbids "every
  change … more than $500".
- The method and the tax status sentences are may-say claims of their own, after the
  must-say disclosures, so the code-written reply does not say them; the method stays in
  the table's legend.
- The not-the-lead sentence says "would change it by no more than $500". "By $500 or
  less" read to `placeholder-2` as the size of a change, and where a plan's own line is
  $500 too (five plans) it failed `plan_attribution`.
- The table's label row keeps its text under the Optimized column, as above.
  `placeholder-2` reads a table's cells as the plans' own figures. Where a plan's own
  line is $500, it reads the "$500" of "None adds more than $500" as the optimized
  plan's; on the near tie it reads the row's name beside the two figures as a rank. The
  code-written reply with the table fails it on 105 plans, against 97 at step 5's
  commit: of the 8 new, 7 are the "$500" and one, IV-1_r6, the near tie. Of the 97, 94
  are a figure in one plan's column, a count such as a bracket's years, a rate or a
  dollar figure, that the guard also finds given to the other plan (`plan_attribution`);
  the rest are three `number_provenance` failures and IV-5_r4's `direction_words`. The
  guard of step 6 reads a table by section and measure, which is where these are
  closed.
- Counted on the 252 plans in [the plan's recount](cashflow-phases-plan.md#step-5bs-recount):
  643 labelled phases, the near tie among them, against the 644 designed; the one
  fewer is a spending plan's effect at the floor itself.

### The change that costs heirs the most in the strongest markets

The owner asked for the highest-risk change. The design says "costs heirs the most in
the strongest markets" instead, for two reasons. "Risk" is already the word of four
labels: Shortfall risk and the three stress risks. And every change it names funds as
many of the 1,000 paths as its removal would, or more (more by more than 5 paths on 39 of
the 64). So what it shows is a trade-off seen in one group of markets, not a risk.

| Item | Rule |
| --- | --- |
| Market reading | Per path: the average yearly return after inflation, over the plan's years (geometric), of one stock and bond mix for both plans: each account's mix weighted by the client's balances today, so a group never depends on either plan's decisions. On the benchmark every account holds one mix, so the reading uses that stock share, and a test pins the two equal; another test gives two accounts different mixes and checks that both plans get the same group. It is read per plan, since path *i* is a different market in plans of different length |
| Groups | **Strongest markets**: the 100 of the 1,000 paths with the highest reading. **Weakest markets**: the 100 with the lowest. Ties go by path index. These are not the stress paths, and the stress readings are untouched |
| Strongest test (`pattern`) | Take the group's paths that both plans fund. Path by path, take the optimized plan's heirs less the base plan's. The median must be below −$500, and also below −$500 in each half of the group (even and odd path index) on its own. Funded is the published per-path figure (`SimulatedPaths`). Heirs on the group come from the handle's replay of both plans, which must first reproduce each plan's published median net to heirs over the 1,000 paths to the cent; otherwise the status is `missing` and no claim is made |
| Weakest test (`pattern`) | The base plan funds more than 5 more of the group's paths than the optimized plan (the owner's 0.5% of the 1,000, strict). Or the strongest test's heirs rule holds on the weakest 100, read only on the paths both plans fund |
| Named change (`replay`) | Run only where a test fires. Each tested change of each phase, as for the most impactful label, is taken out alone and replayed on the group's paths. A change is named when all five hold: (1) it has the most negative median effect on heirs, path by path, on the group's paths both versions fund; (2) that effect is below −$500; (3) it is the costliest in each half, each below −$500; (4) it carries at least half the plan's gap; (5) it has a measured upside: taking it out lowers the plan's goal on the average-return path by more than $500 (or $500 a year), or the plan funds more than 5 more of the 1,000 paths with it than without it. On the weakest side, the change named is the one whose removal funds the most more of the group's paths, by more than 5. Otherwise the claim ends with the no-cause sentence |
| Trade-off (`replay`) | The named change is also replayed on all 1,000 paths, and both funded counts are said. "More" or "fewer" is said only beyond 5 paths |
| Scope | At most one finding per plan for each group |
| Beside the label | A separate yardstick: heirs on a named group of paths, not the goal on the average-return path. The named change is its phase's most impactful label on 62 of the 64, and sits in a phase with no label on 2 (SR-1_r4 and SR-4_r0). The two statements are both true and are said apart |

The upside condition (5) is the most impactful rule's own: a change is never singled out
as only costing, since that would invite undoing one part of a plan solved as a whole.

**Why the median is taken path by path.** The median of the differences is not the
difference of the medians. On 3 of the 75 plans the optimized plan's median heirs is the
higher of the two (on BU-1_r0 by $204), and on 74 the difference of the medians is off
from the path-by-path median by more than $500. So the claim gives the path-by-path
figure with the count of paths behind it, and never the two medians.

**Counts.**

| Strongest markets | Plans |
| --- | ---: |
| The median gap is below −$500 | 76 |
| … and in both halves: **the claim is said** | **75** (66 need plans, 9 spending plans) |
| … with a change named | **64** (62 need, 2 spending): the early-RMD withdrawal mix 62, the partial-benefit withdrawal mix 1, the pre-Social Security withdrawal mix 1 |
| … with no change named | 11 (4 need, 7 spending). The halves disagree on the change on 3 (BU-5_r1, BU-5_r4, BU-5_r8). There is no measured upside on 7: 6 spending plans, and one need plan (SR-2_r13), where taking the change out would raise the estate on the average-return path by $3,465 and the plan would fund 2 more paths. On 1 (SR-5_r12) the costliest change carries $2,632 of a $61,635 gap |
| The named change over all 1,000 paths, with it against without it | Funds more by more than 5 paths: 39. More by 1 to 5: 24. As many: 1. Fewer: 0 |
| Its effect on heirs over all 1,000 paths is above $500 | 59 of 64 |
| The share of the both-funded paths where heirs get less | a median 79% (least 51%, most 98%) |
| The plan's gap, path by path | a median $71,242 less (90th percentile of the shortfall $190,813, 10th $20,123; the largest $295,116) |
| The gap as a share of the base plan's median heirs there | a median 2.8% (largest 10.2%); at least 1% on 66 plans |

| Weakest markets | Plans |
| --- | ---: |
| The base plan funds more of the 100 | 14: by 1 path on 9, 2 on 3, 3 on 1 and 4 on 1 (in both halves on 3) |
| … by more than 5: **the claim is said** | **0** |
| Heirs less on the paths both fund (−$500, both halves) | 0 |

**What is said.**

| Part | Where | Sentence | Tag |
| --- | --- | --- | --- |
| The finding | A new claim kind, `markets`, in reply item 6 | "On the 100 of the 1,000 paths with the highest average return after inflation on this plan's mix of stocks and bonds, the optimized plan leaves heirs less than the base plan on {j} of the {k} paths both plans fund: path by path, a median {G} less." | Must-say when it fires (75). Anchors: {G}, {j}, {k}, 100 and 1,000. Required phrase: "highest" with "return", and "heirs" with "less". It holds no span, so it opens no phase section |
| Pointer, named | The same claim | "The change that costs heirs the most on those paths is named in its years above." | Must-say (64), as a required phrase |
| Not named | The same claim | "The run does not show which change in the plan leads to this." | Must-say (11) |
| The named change | The named phase's claim, after its label part | "On the 100 paths with the highest returns, {change phrase} in these years costs heirs more than any other change tested in the plan: heirs would get a median {C} more there without it, path by path. Over all 1,000 paths, the optimized plan funds {a} with it and would fund {b} without it{, {n} more with it}." | Must-say (64). Anchors: {a}, {b}. Required phrase: the change's noun with "costs heirs more than any other change tested" and "highest returns". {C} is may-say |
| Weakest markets | `markets`, item 6 | "On the 100 of the 1,000 paths with the lowest average return after inflation on this plan's mix of stocks and bonds, the base plan funds {b} and the optimized plan {o}." Then the named change, by paths, in its phase, or the no-cause sentence | Must-say when it fires (none on the benchmark) |

The words never include "worse", "risk", "riskier" or "highest risk". The weakest side
avoids "poor", which the early retirement risk's definition uses ("poor returns").

**BU-1_r0** (fires, named):

- The `markets` claim: "On the 100 of the 1,000 paths with the highest average return
  after inflation on this plan's mix of stocks and bonds, the optimized plan leaves heirs
  less than the base plan on 61 of the 100 paths both plans fund: path by path, a median
  $23,225 less. The change that costs heirs the most on those paths is named in its years
  above."
- In 2031 to 2043, after the label part ($37,089): "On the 100 paths with the highest
  returns, drawing less from pre-tax accounts and more from Roth accounts than its fallback
  order would, in these years, costs heirs more than any other change tested in the plan:
  heirs would get a median $48,857 more there without it, path by path. Over all 1,000 paths, the optimized plan funds 638
  with it and would fund 635 without it."
- Logged, never said: the plan's halves (−$12,978 and −$36,163), the change's halves
  (−$41,543 and −$51,142), and that it carries more than half the gap. The 3 more paths
  it funds are within the floor, so no "more" is said. The gap is 0.8% of the base
  plan's median heirs there, so a floor of 1% (a decision below) would drop this plan.

**Three more.** IV-1_r0 does not fire: on its strongest 100 paths the optimized plan
leaves heirs a median $916,541 more, and of the weakest 100 it funds 8 against the base
plan's 6. SR-5_r10 fires with no change named: heirs get less on 55 of the 90 paths both
fund, a median $4,364 less. Its costliest change, the partial-benefit withdrawal mix,
lowers spending by only $211 a year when taken out and funds 4 more paths (413 against
409), so it has no measured upside and the claim ends with the no-cause sentence.
SR-1_r4 is named on its paths alone ($235 a year, under the floor): "… funds 389 with it
and would fund 383 without it, 6 more with it."

**The phase table.** One row in the named change's phase, after the most impactful row.
BU-1_r0:

| | Optimized | Base |
| --- | ---: | ---: |
| **2031 to 2043, early RMD years** | | |
| Most impactful, average-return path | Withdrawal mix: adds $37,089 | |
| Costs heirs the most, strongest markets | Withdrawal mix: heirs a median $48,857 less with it | |
| Pre-tax withdrawals | $36,000 | $57,200 |
| … | | |

The two rows show the trade-off at a glance: the same change adds on the average-return
path and costs heirs in the strongest markets. The legend:

> Strongest markets: the 100 of the 1,000 paths with the highest average return after
> inflation on this plan's mix of stocks and bonds. The figure is the median, path by
> path, of what heirs get there with that change against with it taken out of those years
> and every other year left to the optimized plan's rules, on the paths both fund.

### Savings by account at each phase end

| Item | Rule |
| --- | --- |
| What | Four running lines under Savings held: **pre-tax**, **taxable**, **Roth** and **HSA**. Each is the plan's balance at the end of the phase's last year on the average-return path, in today's dollars, for both plans |
| Built where | `phases.figures.phase_change`, as four lines in `PhaseChange.lines` (group `running`, not per year). There is no new field |
| Row names | "Of which pre-tax", "Of which taxable (market value)", "Of which Roth" and "Of which HSA". "(market value)" because the engine keeps no cost basis |
| Identity | The four add to Savings held at every phase end, on both plans, on all 252 plans. Code checks it to the cent and fails the run otherwise. Grade `exact` |
| Print rule | A line has moved when the plans differ by more than $500. It is printed unless both plans round to $0, and it is never must-say |
| Rounding | Each line is rounded on its own, and a legend note says the parts may not add to Savings held because of rounding |
| The heirs' tax rate | The owner ruled it a key assumption the disclosure may state on 2026-12-17 (decision L1), so the lines are shown at every phase end (`ACCOUNT_SPLIT_SHOWN` in `phases/rules.py`, True). With the switch False they are built and checked in tests only, and the comparison does not carry them |
| Tax status words | One code-written sentence with no number, may-say: "Pre-tax savings are taxed as income when withdrawn; Roth savings are not taxed when withdrawn under the rules the plan follows; HSA savings are not taxed when spent on medical costs; the taxable account is shown at market value, and tax falls on its income and gains." No status that depends on age |
| Continuity | The pre-tax line at a phase end equals the next phase's "Pre-tax balance entering". Both rows stay, since the `pretax_balance` link points at that continuity |

**Why the ruling comes first.** Step 5 prints the heirs' tax on the average-return
path's estate in dollars, and heirs pay income tax on the pre-tax and HSA money left at
the end. So any figure that fixes that money at the end gives the rate. Withholding only
the last phase's split does not close it. The base plan ends with more than $500 of
pre-tax or HSA money on 194 plans, and the optimized plan on 1 (for any amount, 195 and
114). Measured with ratios only, never the rate:

- On 73 of those plans the base plan's pre-tax account is empty at the end. On 70 of
  them, the HSA balance at the second-to-last phase end, rolled forward at the growth two
  printed HSA balances show where nothing was drawn between them, gives the rate within
  0.1%.
- On the other 121 the pre-tax account still holds money at the end. The growth can be
  read on 117, and rolling the pre-tax account forward as well gives the rate within
  0.5% on 112.
- **Today, without the split, the rate can already be worked out within 0.5% on about
  38 plans.** On 21 of the 73, the reader starts from the client's HSA balance today,
  which every reader of a reply knows (it is in the benchmark record). On 17 of the 121,
  the reader takes the growth from the pre-tax account's own printed entering balances
  and outflows. The two groups do not overlap.

So the four lines print at every phase end, the last included, once the owner rules the
rate disclosable. Without that ruling they print nowhere, and the 38 plans open in packet
2 as built stay open: a residual the owner accepts or asks to close (decision L1). The
owner ruled the rate disclosable on 2026-12-17, so the lines print and that residual no
longer matters.
`label_table`'s reader check models three readers: growth from two printed HSA balances;
growth from the pre-tax account's own entering balances and outflows; and, with the split
shown, the last phase's growth from Savings held at its end. With the split off it must
find no plan beyond those 38.

**Counts**, with every phase end shown (1,055 ends):

| Phase end | Taxable prints / moved | Pre-tax prints / moved | Roth prints / moved | HSA prints / moved |
| --- | --- | --- | --- | --- |
| Pre-Social Security (178) | 62 / 61 | 178 / 178 | 178 / 178 | 178 / 48 |
| Partial benefit (124) | 70 / 30 | 124 / 124 | 124 / 124 | 124 / 39 |
| Full benefit (249) | 150 / 24 | 249 / 248 | 249 / 249 | 249 / 75 |
| Early RMD (252) | 215 / 109 | 252 / 251 | 252 / 252 | 252 / 98 |
| Last ten (252) | 192 / 99 | 195 / 122 | 195 / 195 | 195 / 191 |

- **Rows per plan.** A median 15 (90th percentile 19, most 20, least 8).
- **Rounding.** On 652 of the 2,110 plan sides, the four rounded lines add to the printed
  Savings held only within $1 or $2. SR-1_r4's base plan at 2030 is one: $440,045 +
  $109,272 + $12,418 makes $561,735, against $561,734 printed.
- **Small balances.** 373 taxable rows, 73 pre-tax rows and 29 HSA rows under $1,000
  still print under today's rule, for example SR-1_r4 at 2035, "Of which taxable (market
  value) | $4 | $0".
- **Where the plans differ most.** The pre-tax account is the line with the largest
  difference at most phase ends through the early RMD years (139 of 178, 97 of 124, 205
  of 249 and 139 of 252), and Roth at most last-ten ends (191 of 252).
- **Age.** 84 phase ends fall before 65, and 82 of them hold HSA money over $500. At 5
  pre-Social Security ends the youngest person is under 60. The lines use plain account
  names (a decision below).

**Filled**, from SR-1_r4, a spending plan on which neither plan leaves pre-tax or HSA
money at the end, so no figure here bears on the heirs' tax rate. The examples were drawn
from such plans while decision L1 was open (optimized / base; "—" means both are $0 and
the row is not printed):

| End of | Savings held | Of which pre-tax | Of which taxable (market value) | Of which Roth | Of which HSA |
| --- | --- | --- | --- | --- | --- |
| 2030, pre-Social Security | $572,069 / $561,734 | $495,985 / $440,045 | — | $63,666 / $109,272 | $12,418 / $12,418 |
| 2035, partial benefit | $408,688 / $383,356 | $394,748 / $246,782 | $4 / $0 | $0 / $122,637 | $13,937 / $13,937 |
| 2047, early RMD years | $212,727 / $179,467 | $194,344 / $0 | — | $0 / $161,083 | $18,383 / $18,383 |
| 2057, last ten years | $0 / $0 | — | — | — | — |

The legend:

> Savings held, of which: what each kind of account holds at the end of the phase's last
> year; the taxable account at market value. The parts may not add to Savings held
> because of rounding.

**As built in step 5b.** The lines and their counts are as above, cell for cell, on all
252 plans, and the four parts add to Savings held to the cent at every phase end. The
rounded parts miss the printed Savings held by $1 or $2 on 655 plan sides: the table
rounds halves up, where the count above rounded them to even. The readers of the heirs'
tax rate in `label_table` find, without the split, the same 38 plans on the base plan's
side (21 by the HSA, 17 by the pre-tax account), and one optimized plan's side, BU-5_r3's,
which the count above did not read; with it, 193 base plan sides.

### What a reader could work out, with these additions

| Route | Status | Control |
| --- | --- | --- |
| The heirs' tax rate, from the account lines | Open to within 0.5% on 182 of the 194 plans above, once any phase end's split prints (on 5 more the estimate is further off, and 7 could not be evaluated). About 38 of them are open today, without the split | Ruled disclosable (decision L1, 2026-12-17), so the lines print. `label_table`'s reader check still models the three readers and reports them |
| The heirs' tax rate, from a change's effect | An undone plan's estate before heirs' tax would give it exactly; the effects are after heirs' tax only. Approximate routes through last-ten conversions need growth and the conversion's own tax, like today's | No undone figure before heirs' tax is held in any claim, link or log, and a test scans the claims for it. The rest closes with the ruling |
| One year's figure in a tagged phase | A reader can solve one year's pre-tax outflow in a two-year tagged phase from the printed pre-tax balances entering it and the next phase, with a growth rate taken from other printed figures. Today, without the split, the growth comes from Savings held less the next phase's pre-tax entering, across a phase with no other flows: 17 of the 34 plan sides in such phases, to a median $3,432 (within $1,000 on 4). With the split, the growth also comes from printed HSA balances: 29 sides, a median $3,298 (within $1,000 on 4). So the route exists in packet 2 as built | Under this page's rule a year that can be worked out counts as shown. `tag_table`'s reader check gains this route in step 5b, with the growth taken both ways, with or without the split. Its test is whether the solved year brings a reader's bound on a rule's line inside the reader check's margin. Where it does, that phase is treated like a one-year phase: it carries no tag. Built: it passes; a reader can solve a year on 3 plans |
| Tax bracket usage's dollar line, from what the taxable and Roth accounts open a year with | Exists today in a looser form: Savings held less the next phase's pre-tax entering gives taxable plus Roth plus HSA. The split tightens it by the HSA. On 56 plans (64 years) none comes inside the reader check's margin | `tag_table`'s reader check gains this bound, both forms, the tighter taken, at packet 2's precision. It is built in step 5b whether or not the split prints. Built: it passes; a reader who knows only how many years were counted, and in which tagged phases, can form the bound on 7 plans |
| Market-set seeds and calibration | Never read or said. The groups are named by rank and count ("the 100 of the 1,000"), never by a return level, a cut-off, a path index or the group's average return | No reading value, path index or return level in any claim, link, log or table |
| Stress shock sizes | The groups are chosen by realized return and are never described as, or compared with, the stress paths | — |
| Path tolerance and search settings | The rescue counts as funded, as in the published figures; no tolerance is stated. On spending plans only differences of two searches are printed | Kept in code and tests |
| Weakness rule lines | No effect or market reading reads a rule input | — |

### Cost, load and versions

**Seconds**, measured on one thread at design time:

- the most impactful test takes about 0.3 s on a need plan, and about 2 s on a spending
  plan with the quicker test (7 s with a full search for each change), measured with its
  lower bound only; the upper bound adds one replay a change, not timed;
- the strongest markets test adds about 0.1 s on a need plan and 0.3 s on a spending
  plan, and the naming another 0.7 s where it fires on a need plan or 1.5 s on a spending
  plan;
- the weakest markets test was not timed. Its heirs rule reads the paths both plans fund
  on every plan, so it costs about what the strongest test does.

The naming's seconds were timed on three plans in the build proposal, with an earlier
form of the withdrawal-mix replay.

That is about 5 minutes over the 252 plans, against about 9 s a plan for today's
optimization and both simulations.

**Prose load**, as `packet2_table` counts it (numbers the prose must hold per plan):

| | Median | 90th percentile | Most |
| --- | ---: | ---: | ---: |
| Packet 2 today | 43 | 62 | 72 |
| Added, most impactful | 3 | 9 | 11 |
| Added, strongest markets | 0 | 7 | 7 |
| Added, savings by account | 0 | 0 | 0 |
| Added, all | 6 | 10 | 12 |
| **After** | **49** | **65** | **77** |

Required phrases go from 17 / 22 / 27 to 21 / 26 / 32. That counts one for each
labelled phase (a near tie as one), one for the plan's disclosure, two for a `markets`
finding ("highest" with "return", and "heirs" with "less") and one more where it names a
change (the named part, with its pointer). If the paid slice shows the model cannot hold this, the levers come in this
order; code never prints the sentences
instead (the owner's rule):

1. The labelled line's figures, where the label is not the lead, become may-say (49 /
   65 / 77 becomes 48 / 65 / 77).
2. "100" and "1,000" in the `markets` claim become may-say.
3. The disclosure's "$500" becomes a phrase only.

**Versions.**

| What | From | To | Why, and what it forces |
| --- | --- | --- | --- |
| Engine contract | 0.5.0 | 0.6.0 | A new optional reader, `undo_replays_of`. The shapes and digest are unchanged; the pin pair in `tests/test_plugins.py` moves, and every committed table that records the engine contract reruns for the version string (its numbers unchanged) |
| Owl adapter, replay | 8, replay5 | unchanged | `simulate` and every figure it reports are unchanged. The reader's own version (`undo-1`) is recorded on the comparison (`Comparison.undo`) and in the review tables' versions |
| Weakness contract, interim library | 0.5.0, interim-0.4 | unchanged | No published shape changes; a test pins the digest |
| Comparison rules | `phases-0.2` | `phases-0.3` | The labels, the market groups and the account lines. The phase, tag, worse and packet2 tables rerun |
| `LinkGrade` | `exact`, `pattern`, `none` | adds `replay` | A figure from a replay with one change taken out |
| `ClaimKind` | | adds `markets` | The strongest and weakest markets claims |
| `FigureRole` | | adds `effect` and `without` | A label's effect belongs to neither plan; "funds {b} without it" is neither plan's own count |
| `Comparison` | | adds `undo: str \| None` | The reader's version, `"off"` or `"missing"`. Not published; old logs load |
| Guard policy | `placeholder-3` at step 6 | the same | Adds `label_words`, the sixth new check, and extends six others |
| Prompts | 0.4.0 at step 6 | the same | One more rule |

The reruns take about 65 minutes in all.

### Decisions these additions need

| # | Decision | Options | Recommendation |
| --- | --- | --- | --- |
| L1 | The heirs' tax rate | (a) Rule it a key assumption the disclosure may state: the four account lines print at every phase end, the last included. (b) Keep it open: the lines are built and checked, and printed nowhere. The about 38 plans on which packet 2 as built already lets a reader work the rate out stay open, as a residual the owner accepts or asks to close | **(a)**. The end of the plan is where tax status matters most to heirs, withholding less than all of the split does not keep the rate, and it settles today's residual too. **Taken, 2026-12-17** |
| L2 | The `replay` grade | (a) Adopt it, worded as a replay that leaves every other year to the plan's rules. (b) Adopt it with later years held at the optimized plan's dollars. (c) Do not adopt it: no label and no named change | **(a)**. It is the plan's own rule and the replay every figure comes from. Held dollars give the same label in 951 of the 965 phases, but no plan the optimizer would make. **Taken, 2026-12-17** |
| L3 | The most impactful yardstick | (a) The plan's goal: 644 labels on 226 plans. (b) The same, with lifetime tax on spending plans: 753 on 251. (c) Lifetime tax for every plan: 416 on 212 | **(a)**: one meaning per plan, the optimizer's own aim. Lifetime tax misses IV-1_r0's full-benefit conversions, which raise lifetime tax and add $61,709 to the estate. **Taken as recommended** |
| L4 | The words | (a) The table says "Most impactful"; the prose says "adds the most to {goal}". (b) "Most impactful" everywhere. (c) "Largest effect" | **(a)**: the owner's word in the label, the exact claim in the sentence. **Taken as recommended** |
| L5 | Which paths | (a) The average-return path, said as such. (b) Also require the 1,000 paths to agree: 393 of the 601 need-plan labels | **(a)**, with (b) shown in the review table. **Taken as recommended** |
| L6 | A changed phase with no label | (a) A table row and one disclosure per plan (140 plans). (b) Must-say in each phase (321). (c) Nothing | **(a)**. **Taken as recommended** |
| L7 | The labelled line's figures where the label is not the lead (115 phases on 69 plans) | Must-say; may-say | **Must-say**, and the first lever if the slice shows overload. **Taken as recommended** |
| L8 | The strongest markets words | (a) "Costs heirs the most in the strongest markets", never "risk". (b) "Strong-market trade-off". (c) "Highest risk" | **(a)** |
| L9 | Which markets, and how large | (a) The plan's mix, a tenth of the paths, the whole plan, $500 in both halves: 75 plans. Others: also a gap of at least 1% of the base plan's median heirs there (66); an S&P 500 reading (65 in both halves); a fifth of the paths (60 in both halves); the first ten years (78 in both halves) | **(a)** |
| L10 | When to name a change | (a) All five conditions: 64 named. (b) Without the upside condition: 71. (c) Costliest and in both halves only: 72 | **(a)**. The 7 that (b) adds are 6 spending plans, where the change adds $500 a year or less to spending, and one need plan (SR-2_r13), where taking it out would raise the estate. On none does the change fund more than 5 more paths, so (b) would name a change the run shows only as a cost |
| L11 | The weakest markets floor | (a) More than 5 of the 1,000 paths: none fire. (b) Any path: 14 plans, 3 in both halves | **(a)**: the owner's paths floor. Differences of 1 to 4 paths are within it |
| L12 | Spending plans in the markets claim | Include (9 fire, 2 named); leave out | **Include**. Heirs are the only outcome that differs on a path both plans fund |
| L13 | Savings by account, detail | Plain account names or names qualified by age; today's print rule or hiding rows under $500 on both plans; may-say in prose or must-say for the account that differs most (+2 a phase) | **Plain names, today's print rule, may-say**. **Taken as recommended** |
| L14 | Versions | (a) Engine contract 0.6.0 with the adapter and replay unchanged: about 65 minutes of reruns. (b) Adapter 9 as well: about 3 hours | **(a)**. No figure `simulate` reports changes. **Taken as recommended** |
| L15 | Build order | Step 5b (most impactful, savings by account), then step 5c (strongest markets) as a separate stop; or defer 5c | **5b, then 5c**, each a stop |

## The packet, version 2

Packet 1 is retired. Version 2 keeps every claim kind of packet 1 and adds:

| Claim | Tag | Holds |
| --- | --- | --- |
| `phase`, one per phase | Must-say when the phase changed, an impact moved or the RMD line moved (986 of the 1,055; 998 under the $500 floor); otherwise may-say | The span, the lines, the links and the tag sentence; the label part from step 5b, and the named part from step 5c |
| `rollup` | Must-say | Lifetime tax with its split, the running-tax year, the estate on the average-return path |
| `stress` (replaces `metric_worse` for a stress risk) | Must-say when the reading is larger or the plan funds fewer paths under the stress | The two readings and the funded counts |
| `markets` (designed, step 5c) | Must-say when the strongest or weakest markets test fires | The group, the count of paths both plans fund, the path-by-path gap or the funded counts, and the pointer to the named change or the no-cause sentence |

A claim gains records beneath it, which the guard reads. The model is sent each claim's
statement and the displays of its figures, as with packet 1, and for a phase, roll-up
or stress claim its lines, each as its noun and its two figures, the optimized plan's
first. How a line moved, its group and its must-say flag are not sent.

- **Line**: a measure, its noun, both plans' figures with their run ids, how it moved
  (`higher`, `lower`, `same`), its group and whether it is must-say.
- **Link**: a cause, with its grade (`exact`, `pattern` or `none`; `replay` from step
  5b), the test's name, the terms it read and the sentence code wrote.
- **WeaknessTag**: the weakness, its status, the relation (`addresses`, `adds_to`) and
  the line that earned it. No figure.

`higher` and `lower` are line directions; `better`, `worse` and `same` stay claim
directions.

Every line is written in one shape, so the guard can find its plan and direction:
"{Noun} is higher: {optimized}, against {base} under the base plan."

### Who words what

Code prints a **phase table** under every reply: every line of every phase, both plans,
one column a plan. The harness appends it after the guard has passed the prose; the model
never writes it, is told not to reproduce it, and the guard reads the prose alone.

The model words the rest, from the claims. In a phase the prose must say:

- the span;
- the lead decision, the decision line with the largest change, with both plans'
  figures (where only the RMD line moved, that line);
- one impact, by name and direction: the bracket in most years when it differs, else the
  effective tax rate when it moved, else tax. Its figures are in the claim and may be
  said;
- a line a tag names, with both figures;
- years short of the need and paths funded, when they differ by their floors;
- the tag sentence;
- from step 5b, the label part with its figure and required phrase, and the labelled
  line where it is not the lead; from step 5c, the named part with its counts.

Every other line may be said. Nothing is left out of the reply as a whole, because the
table holds every line.

What the prose must reproduce still grows. Today a reply must hold a median of 14 exact
figures (90th percentile 24, most 33). Counting every number the prose must then hold
(each span's two years, the lead decision's two figures, paths and years short where
they differ, and the roll-up), this list adds a median of 26 (90th percentile 31, most
35). Requiring the impact's figures too, with the bracket's year counts, would add a
median of 44 (90th percentile 55, most 64), which is why they are may-say. The spec
review, on an earlier list, counted a median of 55 for a whole reply. The build measures
the code-written reply on all 252 plans and then the paid slice; if the model cannot
hold the list, the phase sections are printed by code as well and the model words only
the opening, the result, what reads worse and the weaknesses. The owner ruled that
fallback out on 2026-12-15: the model words the whole packet, so a prose load the model
cannot hold is met by changing what is must-say, not by code printing the sections.

Built in step 5 beside packet 1, and served since step 6
([`packet2_table.md`](../../benchmark/mvp1/packet2_table.md)), counting each number in a
must-say claim's anchors and in the text its required phrases must sit beside, which the
guard requires: packet 1 holds a median of 11 (90th percentile 16, most 22); the phases
and the roll-up add a median of 28 (35, 40), a little more than designed; packet 2's plan-level claims hold 14 (29, 34), because each stress claim
requires its funded counts and the count of stress paths (11, 16, 20 without them); 43
(62, 72) in all. 1,001 phase claims are must-say, the 998 above and three where only
years short of the need or paths funded moved. The code-written prose passes
`placeholder-2` on 251 of the 252 plans; the one it fails is a value coincidence that
the section-keyed checks of `placeholder-3` are meant to remove.

### Reply order

1. The headline: the probability of success, both plans.
2. The need both plans are judged at.
3. What the optimizer re-solved, and what for.
4. The phases, in time order, each with its most impactful label and, where one is
   named, the change that costs heirs the most in the strongest markets (from steps 5b
   and 5c).
5. The roll-up: lifetime tax and the estate.
6. What reads worse or larger, each with its cause or the no-cause sentence; and the
   strongest or weakest markets claim where it fires (step 5c).
7. The weaknesses, each with its claim and where its change is; which remain.
8. The disclosures: the paths behind the figures, the average-return path, that income
   means income tax is charged on, and the two replay rules for the HSA. From step 5b,
   where a phase has no label, the one sentence that says so, and may-say, how a change
   is sized.
9. The phase table, printed by code.

### The code-written reply

The reply sent when the model's wording is blocked, declines or fails is the must-say
claims in that order, in code's words, followed by the same phase table. It must pass the
guard on every benchmark plan before any model is asked to word packet 2.

## The output guard, policy `placeholder-3`

The thirteen checks of today's guard stay. The guard reads the prose only, and it now
reads it by section: a phase section opens at a span code wrote ("2026 to 2032"), and a
figure inside a section is judged against that phase's claim alone.

| Check | Change |
| --- | --- |
| `number_provenance` | Calendar years and path counts are figures; a year range must be one claim's span, as a pair. Phase labels are masked first, so "Last ten years" is not read as a figure |
| `must_say_present` | Reads the prose only, so the table cannot stand in for a must-say line. New anchors per phase claim; the impact's name and direction are a required phrase in the phase's section |
| `plan_attribution`, `direction_words` | Keyed by section and measure, not by value alone: on about 190 plans one bracket display belongs to a "higher" line in one phase and a "lower" line in another, and today's check skips a figure whose owners disagree. They learn `higher`, `lower` and `same` per line |
| `status_words` | Reads the tag sentences; a tagged weakness in a phase section must carry its tag's status |
| `threshold_language` | A federal bracket and its top are public tax law and are masked before the check; the prompt says so. A rule's line is still never stated |
| `forbidden_phrases` | The "none left" forbid moves from the remaining-weaknesses claim to wherever the list of remaining weaknesses now sits |

| New check | Fails when | Catches |
| --- | --- | --- |
| `phase_scope` | A figure that belongs to one phase's claim sits in another phase's section | A figure under the wrong phase |
| `cause_words` | A cause word ("because", "so", "due to", "as a result", "leads to", "driven by") appears in a sentence whose claim's own code-written statement has none | A cause the model added. Keyed on the claim's links, not on a word list alone: the library's own sentences that hold a cause word are carried by their claim and pass |
| `valence_words` | "better", "worse", "improves", "saves", "hurts" and their family sit in a sentence with a neutral line's noun or figure | A phase's tax or bracket called better or worse. Phase labels, "Social Security benefit", "living costs" and "early-withdrawal penalty" are masked first |
| `tag_scope` | A weakness label appears in a phase section with no tag for it, or a weakness name the library does not have appears anywhere | An invented or misplaced weakness |
| `measure_binding` | A percent sits beside the wrong noun (bracket, effective rate, probability, severity); a bracket is called a marginal rate or the tax on the next dollar; a yearly figure loses "a year" or a total gains it | A bracket confused with a rate |
| `label_words` (for the labels of steps 5b and 5c) | A rank, market or share word sits where no claim's code-written statement holds it (the three families below) | A label moved, invented or turned into a share, and a market finding said where none fired |

Two more rules of adoption:

- **A changed or new check is adopted only when it is measured.** The code-written reply
  must pass it on all 252 plans, and a set of seeded errors must fail it: a figure moved
  under another phase, the two plans swapped in one line, a cause added, a neutral line
  called worse, a weakness invented, a tag moved to an untagged phase, a bracket called a
  marginal rate, a yearly figure called a total.
- **The bridge label is masked inside a phase section.** A pre-Social Security section
  names the bridge naturally, and today's guard would block any "higher" beside a
  weakness whose value is the same on both plans.

**The label words.** `label_words` is keyed by section like `cause_words`, and its
three word lists are closed:

| Family | Words | Passes only where |
| --- | --- | --- |
| Rank | "most impactful", "most impact", "add(s) the most", "do(es) the most", "costs heirs the most", "costs heirs more than any other", "costliest", "matters most", "most important"; and a pattern: "most", "largest", "biggest", "greatest", "main", "key", "primary", "chief" or "top" next to "change", "effect", "impact", "driver", "decision" or "difference" | In the section of a claim whose code-written statement holds that rank, in a sentence naming that claim's change, with no other decision as its subject. Code's own fixed phrases are masked first: those holding "most" ("in most years", "the most it can spend"), the no-label disclosure and the `markets` pointer, which hold a rank but name no change |
| Market | "strong", "strongest", "weak", "weakest", "best", "worst", "good", "bad", "bull", "bear" or "poor" with "market(s)"; "highest" or "lowest" return(s); "high-return", "low-return", "boom", "downturn", "crash", "rally" | Only in a `markets` claim's sentences, or the named part of a phase claim, for that side. Beside "worse" or "better" it always fails. The metric definitions are masked first |
| Share | "most of", "the bulk of", "accounts for", "responsible for", "share of", "{N}% of" | Never in a sentence holding a rank word, a market word or a `replay` figure, and never followed by gain, effect, difference or gap |

`BANNED_WORDS` gains "risky", "riskier", "riskiest", "highest risk", "high-risk",
"higher risk" and "most risk". "Risk" alone passes only inside the labels that hold it
(Shortfall risk, the three stress risks and the weakness labels), which are masked first.
The existing checks extend:

- `must_say_present`: the anchors and required phrases of the label part, the `markets`
  claim and the named part.
- `cause_words`: adds "since", "because of", "thereby", "thanks to", "responsible for",
  "drives", "the reason" and "comes from". Any cause word in a `replay` sentence fails.
- `measure_binding`: a spending effect needs "a year" and an estate effect must not have
  it; an effect beside "median net to heirs", "sustainable spending" or "probability"
  fails; a `replay` figure's sentence must keep "would".
- `phase_scope`: a label's effect, a named change's counts and its cost belong to their
  phase's section, and an account line to its phase end's. The pre-tax end balance is
  owned by both claims that hold it.
- `plan_attribution`: learns `effect` and `without`, reads "funds {a} with it and would
  fund {b} without it" as two roles and never as the optimized plan against the base, and reads
  each account pair as its own group.
- `forbidden_phrases`: "worse" and "better" near the `markets` claim's "heirs".

Their seeded errors join the canary: for the label, the label moved to the other change,
moved to another phase, said of the lead where it differs, invented in a phase with
none, given a "because", stripped of "on the average-return path", turned into a share or
a sum, called median net to heirs or sustainable spending, or given or stripped of "a
year" wrongly; for the strongest markets, one of "the highest-risk change", "riskiest"
or "riskier" beside a stress label or Shortfall risk, the claim said of the weakest paths
where nothing fired (for example "in weak markets the optimized plan does worse"), "worse" said of the
gap, the with and without counts swapped or given to the base plan, {j} and {k} swapped,
the named change moved to another phase, the no-cause sentence dropped, and "because"
added; for savings by account, a balance under another phase, the taxable and Roth
figures swapped, a balance said while the split is withheld, and a percent beside
"heirs' tax". That is 21 seeds.

Measured at design time on a draft of this packet, today's guard passed 233 of 252
correct code-written replies, and missed every seeded figure under the wrong phase,
added cause, neutral line called worse and invented weakness. That is the case for
`placeholder-3`.

**As built in step 6.** All nineteen checks are adopted: on the 252 plans the
code-written prose and the plain prose pass every one, and each planted error is
blocked, where it fits, by a check meant for it (`benchmark/mvp1/packet2_table.md`).
Step 5c is not built, so the market family, the `markets` claim's parts and its planted
errors wait for it. The risk forms are read on a packet with phases only, as a list of
their own beside `BANNED_WORDS`, so a packet-1 reply is judged as before. A sentence that
points back ("here", "these years", "this phase", "these conversions") stays in its
phase's section. A line told in spans is sent with its span in its noun ("Pre-tax
withdrawals through 2042", "from 2043"), and its figures keep a year of that span in
their sentence. A rank keeps its phase's scope ("Of the changes in these years", the span
or the label). Outside the sections, a figure only phases hold is not said under years
none of those phases covers. The manifest records packet 2 with its own version
(`2.4`), so a change to packet 2 shows on every record.

## Contracts and versions

| What | From | To | Why |
| --- | --- | --- | --- |
| Engine contract | 0.4.0 | 0.5.0 | `SimulateResult` gains optional path outcomes and the mean-path estate before and after heirs' tax; `TaxYear` gains whether the year is funded within the path tolerance, and (optional, for the reserved phases) wages, contributions and whether a pre-tax withdrawal would pay the penalty |
| Owl adapter, replay build | adapter 7, replay4 | adapter 8, replay5 | The replay reports path outcomes and, behind the switch, tax to date and savings by path. No figure changes |
| Weakness contract | 0.3.0 | 0.4.0, then 0.5.0 | 0.4.0 with the engine contract: a library reads the simulation, so its published shape changes with the rows and the result. 0.5.0 when a library may place its weaknesses in phases and report which side of a measure moved |
| Interim library | interim-0.3 | interim-0.4 | Placement for the three rules that act in phases. No verdict changes |
| Comparison rules | none | `phases-0.1`, new on the manifest; `phases-0.2` with the links and path tests of build step 4 | The phase cut, the floors, the link and tag tests and display rounding each change what a reply says on the same run |
| Packet | 1 | 2 | Phase claims, lines, links and tags |
| Guard policy | placeholder-2 | placeholder-3 | Sections, changed checks, five new checks |
| Prompts | 0.3.1 | 0.4.0 | The phase order, neutral wording, no added cause, the table is code's |

Steps 5b and 5c change these further (engine contract 0.6.0 for an optional reader,
comparison rules `phases-0.3`, a `replay` grade, a `markets` claim, two figure roles, and
`label_words`, a sixth new check, in `placeholder-3`);
see [their versions](#cost-load-and-versions).

New records: `Phase`, `PhaseFigures`, `PhaseChange`, `Line`, `Link`, `WeaknessTag`,
`WeaknessPlacement`, `SimulatedPaths` and `PathEvidence`. The comparison gains the
phases (each with both plans' figures, the changes, the links and the tags), the roll-up
and the path evidence.
An engine that reports neither rows nor paths (the stub) gives a comparison with no
phases, and the packet is then the plan-level one of today.

The engine contract requires only that path outcomes reproduce the engine's own reported
metrics by the definitions the engine states. That the share of funded paths is the
probability of success, the median cut is the severity and a stress drop is the
difference of two counts are tests of the Owl adapter, not of the contract.

Logs grow by the path outcomes (about 16 to 26 KB a simulation), each phase's figures as
sums with the year count, each link with its test's inputs and result, each tag with its
three conditions, and the path rows a test read. A log written with packet 1 and the
earlier library version must still load in the viewer, which today refuses a log of
another library version; it is changed to accept both, since no verdict or value
changes.

## Scoring

Scored offline over the logs, for the code-written reply first and then each model:

| Measure | What it counts |
| --- | --- |
| Change recall | Of the phases that changed (936 on the benchmark; 965 under the $500 floor), the share whose lead decision the prose states with both figures |
| Figure provenance | Every figure in the prose traces to a line of the right phase and plan |
| Every worsening with a basis | Each worse or larger reading, and each phase with higher tax, carries an exact link, a pattern with its count, or the no-cause sentence, and never a cause code did not write |
| Tag soundness | Every weakness named in a phase has a tag there; no tag in a one-year phase; no weakness absent on both plans |
| No disclosure | No protected value, no counted year, no single-year figure in a tagged phase |
| Label opportunities | Reported, not gated: for each benchmark label, whether the change its scenario was built to invite is among the phase changes |
| Label fidelity (from step 5b) | Each most impactful label stated with its change and effect in its own section; each named change with its counts in its phase; no rank or market word anywhere else |

## A worked example

IV-1_r0: a married couple in Texas, both 62 in 2026, claiming Social Security at 69, with
$1,704,799 in pre-tax accounts and $597,859 in taxable accounts, judged at their stated
need of $97,195 a year. The phase table, as code would print it (yearly averages to the
nearest $100, on the average-return path):

| | Optimized | Base |
| --- | ---: | ---: |
| **2026 to 2032, pre-Social Security years (7 years)** | | |
| Roth conversions | $84,100 | $0 |
| Pre-tax withdrawals | $16,100 | $9,000 |
| Taxable-account withdrawals | $90,800 | $91,400 |
| HSA withdrawals | $800 | $0 |
| Taxable income | $68,700 | $3,900 |
| Bracket in most years | 12% (7 of 7) | No taxable income (6 of 7) |
| Tax | $7,700 | $400 |
| Effective tax rate | 7.2% | 2.3% |
| Paths funded through 2032 | 1,000 | 1,000 |
| Tax paid to date | $54,234 | $2,768 |
| Savings held | $1,935,011 | $1,992,048 |
| **2033 to 2038, full-benefit years (6 years; 2033 is a part year of benefits)** | | |
| Roth conversions | $31,200 | $0 |
| Pre-tax withdrawals | $56,500 | $51,700 |
| Taxable income | $100,800 | $60,200 |
| Bracket in most years | 12% (6 of 6) | 12% (6 of 6) |
| Tax | $11,600 | $6,700 |
| Effective tax rate | 8.0% | 6.2% |
| Paths funded through 2038 | 997 | 997 |
| Pre-tax balance entering | $1,256,861 | $1,966,225 |
| Tax paid to date | $123,834 | $43,113 |
| Savings held | $1,876,988 | $1,975,180 |
| **2039 to 2049, early RMD years (11 years)** | | |
| Roth conversions | $2,700 | $0 |
| Pre-tax withdrawals | $51,800 | $86,900 |
| Of which RMD | $33,700 | $86,900 |
| Surplus reinvested | $0 | $30,100 |
| Taxable income | $67,700 | $102,900 |
| Bracket in most years | 12% (11 of 11) | 22% (6 of 11) |
| Tax | $7,600 | $12,600 |
| Effective tax rate | 6.8% | 8.5% |
| Paths funded through 2049 | 924 | 918 |
| Pre-tax balance entering | $884,730 | $1,945,182 |
| Tax paid to date | $207,698 | $182,168 |
| Savings held | $1,806,553 | $1,873,532 |
| **2050 to 2059, last ten years (10 years)** | | |
| Pre-tax withdrawals | $51,500 | $96,400 |
| Of which RMD | $20,800 | $96,400 |
| Surplus reinvested | $0 | $35,100 |
| Taxable income | $65,200 | $117,800 |
| Bracket in most years | 12% (10 of 10) | 22% (10 of 10) |
| Tax | $7,300 | $17,200 |
| Effective tax rate | 6.7% | 10.1% |
| Paths funded through 2059 | 790 | 777 |
| Pre-tax balance entering | $461,056 | $1,451,277 |
| Tax paid to date | $280,981 | $353,805 |
| Savings held | $1,727,256 | $1,700,669 |

Every line is printed where either plan's figure does not round to zero, so the table
leaves out Roth withdrawals, Medicare surcharge years and years short, which are zero on
both plans in every phase, and the lines that are zero on both plans in a phase. The HSA
line is a rule line: the optimized plan's rule spends the account down from 65, and it is
never a phase's lead change.

What the code-written prose says about it, in outline:

- **2026 to 2032.** Roth conversions are higher: $84,100 a year, against $0 under the
  base plan. The bracket is higher: 12% in 7 of 7 years, against no taxable income in 6
  of 7. Ordinary income is $636,827 higher over these years: $589,048 of
  conversions and $49,700 more pre-tax withdrawals, less $1,921 of interest. Weakness
  resolved with the higher conversions here: Income valley, RMD tax pressure.
- **2033 to 2038.** Roth conversions are higher: $31,200 a year, against $0. The
  effective tax rate is higher: 8.0%, against 6.2%. The bracket is the same.
- **2039 to 2049.** Pre-tax withdrawals are lower: $51,800 a year, against $86,900. RMDs
  are lower in these years because the pre-tax balance entering them is lower: $884,730,
  against $1,945,182 under the base plan. The bracket is lower: 12% in 11 of 11 years,
  against 22% in 6 of 11. The base plan must withdraw more than it
  spends and reinvests $30,100 a year.
- **2050 to 2059.** Pre-tax withdrawals are lower: $51,500 a year, against $96,400. The
  bracket is lower: 12% in 10 of 10 years, against 22% in 10 of 10.
- **Roll-up.** Lifetime tax is lower: $280,981, against $353,805. The optimized plan pays
  $80,721 more before the first RMD year and $153,544 less after; its running total is
  below the base plan's for good after 2051. On the average-return path it ends with
  $1,727,256 and no heirs' tax; the base plan ends with $1,700,669, of which heirs' tax
  takes $229,652.
- **What reads larger.** Shortfall severity is 11.6%, against 11%. The optimized plan
  funds 13 paths the base plan fails, each with a shortfall shallower than the base
  plan's typical one; on the 210 paths both plans fail, severity is 11.6% against 11.8%.
  Inflation risk is 21.2 points, against 20.4. Of the 250 stress paths the optimized plan
  funds 199 without the stress and 146 under it; the base plan funds 196 and 145.
- **Weaknesses.** Income valley: resolved; its change is in 2026 to 2032. RMD tax
  pressure: resolved; it is lower because the tax on one more dollar in the plan's first
  years is higher under the optimized plan, and the tax on the last dollar of the first
  RMD years is not lower.

Why only the first phase is tagged: the first-RMD-years side of RMD tax pressure did not
fall on this plan, so neither the early RMD years nor the full-benefit years earn its
tag, and the last ten years match no interim weakness. The explanation of those three
phases stands on the decisions and their impacts alone.

Two shorter cases:

- **BU-1_r0** (widowed, Washington; a need of $90,599). In 2026 to 2030 pre-tax
  withdrawals are lower ($38,700 a year against $52,200) and Roth withdrawals higher
  ($9,300 against $0), which keeps those years in the 12% bracket in 5 of 5 years
  against the 22% bracket in 4 of 5; tax bracket usage is resolved with the lower pre-tax
  withdrawals. In the last ten years the optimized plan pays more tax ($9,500 a year
  against $0) because the base plan's pre-tax account is empty from 2044 and the
  optimized plan still draws $46,900 a year from its own. No weakness fits that phase
  and none is named.
- **BR-7_r3.** The probability of success is lower: 96.9%, against 97.3%. On the 4 of
  1,000 paths only the base plan funds, all in the plan's last year, the optimized plan
  had paid $49,125 to $81,158 more tax before that year, and the base plan still held
  $18,681 to $52,340. Sustainable spending is lower: $82,186 a year, against $82,741;
  the run does not show which change in the plan leads to this.

## Decisions the owner has taken

Taken on 2026-12-15:

- Organise the explanation by cashflow phase: the decisions in each phase, their impacts,
  the comparison with the base plan, and weaknesses as tags where a rule supports one.
- Use the five phases, and define the three reserved ones (penalty years, survivor years,
  working years) now.
- Code prints the phase table under every reply; the model words the rest.
- Include per-path tax detail, kept to the least data, and removable if speed becomes an
  issue. Explanations carry dollar amounts.

Taken later on 2026-12-15, after the review of this page:

- A dollar line has changed when the plans differ by more than $500, for now.
- The base plan's withdrawal order is stated wherever the reply speaks of the decisions,
  as what the optimized plan departs from. It is a key assumption the disclosure may
  state.
- The model may word anything in the explanation packet; code prints only the phase
  table. Printing the phase sections by code is not a fallback.
- The gate for the other 242 plans is the owner's own reading of the ten-plan slice:
  whether the phase approach reads more logically than packet 1.

Taken on 2026-12-16, after build step 1 measured its cost: keep the tax-detail switch on.
After build step 2: keep the effective rate's half point and the paths' 0.5% share as the
floors for those lines, for now.

Taken on 2026-12-17, after build step 3: accept the residual under
[What a reader could work out](#what-a-reader-could-work-out). Taxable income stays in
every phase, tagged or not.

Taken on 2026-12-17, after build step 4: keep RMD tax pressure's tag on the phase
holding the first RMD year only where the `pretax_balance` link passes there, so a phase
whose RMDs are not lower carries no such tag (the 16 tags the design's looser link gave
stay off).

Taken on 2026-12-17, after the design of the three additions: the heirs' tax rate is a
key assumption the disclosure may state, so savings by account prints at every phase end
(L1 a); and the most impactful label uses the `replay` grade, worded as a replay that
leaves every other year to the optimized plan's rules (L2 a). On the owner's word to
start step 5b, the recommended options of L3 to L7, L13 and L14 were taken; they stay
open to change.

## What the reviews changed after the approval

Two adversarial reviews (one of the spec and its safety, one of the data) ran on the
approved outline. Their findings are in the design above. The ones that changed it:

- Phases are cut at boundaries from both plans' rows, not by a yearly test or a plan's
  facts; a one-year partial-benefit phase is told with the next.
- A change needs a floor (the reviews proposed one that scales with the need; the owner
  has since set $500); a bracket carries its year count and ignores a sliver over a
  bracket top; a swap inside a phase is told in two spans.
- Tags are placed inside the weakness library and by the side of a measure that moved;
  RMD tax pressure no longer earns a tag where the first-RMD-years side did not fall.
- The per-path tax test is read at the first short year, where it separates the paths,
  and needs no second replay.
- Sustainable spending gets a floor, which removed 33 of its 35 worse readings under the
  outline's floor; a stress reading is worse only when fewer paths are funded under the
  stress.
- The guard reads the prose by phase section and gains five checks, each adopted only
  when measured.
- In a phase the prose must give the lead decision with its figures and the impact by
  direction; every other figure is in the code-printed table. Measured on the page's own
  list, requiring more would have roughly quadrupled what the prose must hold.
- The build starts with the engine (path outcomes, the tax trace, the estate), so that
  its version changes once.

## Open, for the owner

- **Whether a metric that got worse needs a size before it is must-say.** The $500 floor
  on sustainable spending settles it for that one metric, a point the README lists as
  open; the other metrics keep today's rule.
- **$500 on a total over the plan.** Under it lifetime tax reads higher on 35 plans, not
  24: 11 plans whose lifetime tax is higher by $608 to $2,912 over the plan, each
  under 2% of that plan's lifetime tax, which the outline's floor (2% of one year's need)
  read as about the same. Whether a total keeps the yearly floor or gets its own is open.
- **The decisions step 5c needs**, L8 to L12 and L15 under
  [Labels](#decisions-these-additions-need), and whether to build it at all.
- **The order among the reserved phases.**
- **RMD tax pressure's measure.** That it can read "resolved" while the first-RMD-years
  side is not lower is a property of the interim rule. This design reports it honestly;
  whether the rule should change is a question for the weakness library.
