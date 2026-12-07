## Terms

- **Rule, V0.** Shares with guardrails, as above. All guardrail counts are from V0's main replay. Rule revision 2026-12-06b (`rules/replay_report.md`, "Changes after verification").
- **Variants.** Each changes one part of V0, except V5 (`rules/replay_report.md`, `rules/rules.py` `VARIANTS`):
  - V1: no income cap.
  - V2: Roth before HSA in the top-up.
  - V3: no HSA cap.
  - V4: no conversions. Optimized plan only.
  - V5: the plan's fixed real-dollar amounts instead of shares, and no income cap. It changes two things at once.
  - V6 (side check only, not in the main grid): pre-tax last in the top-up (taxable, HSA, Roth, pre-tax). Main replay only, so it has success and lifetime tax but none of the seven figures (`rerun/topup_order_check.py`).
- **Owl yardstick.** Owl re-solved on each path with that path's whole future known (`raw/truth/*owl-F03.json`, `rules/truth_cell.py`). Two pins apply. On the optimized plan, the first year's conversion is pinned at the plan's value on every path; later years are free. On the base plan, conversions are pinned at zero in every year, as the base plan defines them. It uses the "F03" speed settings. Section E checks these settings against Owl as committed, on the base scenario only.
- **Need.** The case's yearly spending target in today's dollars.
- **Fail.** The rule fails a path when, in some year, it pays less than the need x (1 - 0.00002) (`rules/rules.py` `Settings`). Owl fails a path when its best constant spending is below the need.
- **Classes of failure** (band 0.1% of the need; section B shows wider bands).
  - Market failure: the rule fails, and Owl also fails by more than 0.1% of the need.
  - Tie: the rule fails, and either Owl is within 0.1% of the need or the rule is within 0.1% below it.
  - Rule failure: the rule fails by more than 0.1%, and Owl funds the path by more than 0.1%.
