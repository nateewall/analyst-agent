# Light checker report

165 specs, up to 50 accepted draws each. One median path per record, a 400-path Monte Carlo for success probability, and rough signature tests (see `signatures.py`). This screens for broken ranges; it does not replace mccheck.

| Verdict | Specs |
| --- | --- |
| ok | 158 |
| too clear | 6 |
| weak | 1 |

| Spec | Primary | Verdict | Pass constraints | Notes |
| --- | --- | --- | --- | --- |
| BR-1 | ss_bridge | ok | 68% | fires 100% |
| BR-2 | ss_bridge | ok | 70% | marginal fires 34% |
| BR-3 | ss_bridge | ok | 61% | near miss fires 0% |
| BR-4 | ss_bridge | ok | 57% | fires 100% |
| BR-5 | ss_bridge | ok | 52% | fires 100%; unexpected: rmd_pressure 66%, tax_torpedo 66% |
| BR-7 | ss_bridge + income_valley | ok | 85% | fires 100% |
| BR-8 | ss_bridge | ok | 60% | hidden household fires 100% |
| BU-1 | bracket_usage | ok | 32% | fires 90% |
| BU-2 | bracket_usage | ok | 20% | marginal fires 46% |
| BU-3 | bracket_usage | ok | 33% | near miss fires 0%; unexpected: rmd_pressure 44% |
| BU-4 | bracket_usage | ok | 34% | fires 80% |
| BU-5 | bracket_usage | ok | 36% | fires 96%; unexpected: rmd_pressure 36%, income_floor_gap 36% |
| BU-8 | bracket_usage | ok | 32% | hidden household fires 96% |
| CC-1 | capacity_overflow | ok | 75% | fires 100%; unexpected: niit 30% |
| CC-2 | capacity_overflow | too clear | 82% | marginal fires 100%; unexpected: rmd_pressure 44% |
| CC-3 | capacity_overflow | ok | 71% | near miss fires 0%; unexpected: rmd_pressure 34%, tax_torpedo 44% |
| CC-4 | capacity_overflow | ok | 61% | fires 100% |
| CC-5 | capacity_overflow | ok | 72% | fires 100% |
| CC-7 | capacity_overflow + roth_phaseout | ok | 39% | fires 100% |
| CC-8 | capacity_overflow | ok | 65% | hidden household fires 100%; unexpected: niit 40% |
| CU-1 | catch_up_gap | ok | 62% | fires 100%; unexpected: tax_torpedo 60% |
| CU-2 | catch_up_gap | too clear | 70% | marginal fires 100%; unexpected: tax_torpedo 54% |
| CU-3 | catch_up_gap | ok | 74% | near miss fires 0%; unexpected: tax_torpedo 56% |
| CU-4 | catch_up_gap | ok | 57% | fires 100%; unexpected: tax_torpedo 58% |
| CU-5 | catch_up_gap | ok | 60% | fires 100% |
| CU-7 | catch_up_gap + roth_phaseout | ok | 22% | fires 100%; unexpected: tax_torpedo 34% |
| CU-8 | catch_up_gap | ok | 76% | hidden household fires 100%; unexpected: tax_torpedo 66% |
| EA-1 | early_access | ok | 88% | fires 100%; unexpected: rmd_pressure 68%, tax_torpedo 54% |
| EA-2 | early_access | too clear | 20% | marginal fires 100%; unexpected: tax_torpedo 52% |
| EA-3 | early_access | ok | 24% | near miss fires 0%; unexpected: tax_torpedo 60% |
| EA-4 | early_access | ok | 86% | fires 100% |
| EA-5 | early_access | ok | 86% | fires 100%; unexpected: rmd_pressure 38% |
| EA-7 | early_access + income_valley | ok | 76% | fires 100%; unexpected: tax_torpedo 64% |
| EA-8 | early_access | ok | 83% | hidden household fires 100%; unexpected: rmd_pressure 64%, tax_torpedo 60% |
| ES-1-PM | elevated_spending | ok | 82% | fires 100%; unexpected: rmd_pressure 50% |
| ES-1-PM-H | elevated_spending | ok | 26% | fires 100% |
| ES-1-PS | elevated_spending | ok | 78% | fires 100% |
| ES-1-PS-H | elevated_spending | ok | 32% | fires 100%; unexpected: rmd_pressure 48% |
| ES-1-WM | elevated_spending | ok | 67% | fires 94%; unexpected: rmd_pressure 42%, niit 38% |
| ES-1-WS | elevated_spending | ok | 88% | fires 92%; unexpected: rmd_pressure 68% |
| ES-2-PM | elevated_spending | ok | 77% | marginal fires 58% |
| ES-2-PM-H | elevated_spending | ok | 78% | marginal fires 66%; unexpected: income_floor_gap 30%, tax_torpedo 32% |
| ES-2-PS | elevated_spending | ok | 75% | marginal fires 84%; unexpected: rmd_pressure 44%, tax_torpedo 30% |
| ES-2-PS-H | elevated_spending | ok | 75% | marginal fires 72%; unexpected: rmd_pressure 32%, tax_torpedo 44% |
| ES-2-WM | elevated_spending | ok | 91% | marginal fires 40%; unexpected: niit 34% |
| ES-2-WS | elevated_spending | ok | 98% | marginal fires 52%; unexpected: rmd_pressure 38% |
| ES-3-PM | elevated_spending | ok | 77% | near miss fires 0%; unexpected: tax_torpedo 44% |
| ES-3-PM-H | elevated_spending | ok | 68% | near miss fires 0%; unexpected: tax_torpedo 52% |
| ES-3-PS | elevated_spending | ok | 83% | near miss fires 0%; unexpected: tax_torpedo 44% |
| ES-3-PS-H | elevated_spending | ok | 69% | near miss fires 0% |
| ES-3-WM | elevated_spending | ok | 100% | near miss fires 0%; unexpected: tax_torpedo 30% |
| ES-3-WS | elevated_spending | ok | 100% | near miss fires 0%; unexpected: tax_torpedo 36% |
| ES-5-WS | elevated_spending | ok | 86% | fires 92%; unexpected: niit 32% |
| ES-7-PS | elevated_spending + underfunded_bridge | ok | 86% | fires 100% |
| ES-8-PM | elevated_spending | ok | 70% | hidden household fires 100% |
| ES-8-PM-H | elevated_spending | ok | 27% | hidden household fires 100% |
| ES-8-PS | elevated_spending | ok | 71% | hidden household fires 100% |
| ES-8-PS-H | elevated_spending | ok | 40% | hidden household fires 100%; unexpected: rmd_pressure 48% |
| ES-8-WM | elevated_spending | ok | 68% | hidden household fires 94%; unexpected: niit 34% |
| ES-8-WS | elevated_spending | ok | 82% | hidden household fires 84% |
| GI-1 | income_floor_gap | ok | 21% | fires 84%; unexpected: shortfall_risk 44% |
| GI-2 | income_floor_gap | ok | 9% | marginal fires 46%; narrow: 9% of draws pass the constraints |
| GI-3 | income_floor_gap | ok | 10% | near miss fires 0%; narrow: 9% of draws pass the constraints |
| GI-4 | income_floor_gap | ok | 20% | marginal fires 40%; narrow: 20% of draws pass the constraints |
| GI-5 | income_floor_gap | ok | 22% | fires 94%; unexpected: bracket_usage 54% |
| GI-6 | income_floor_gap | weak | 6% | fires 72%; unexpected: shortfall_risk 30%; narrow: 6% of draws pass the constraints |
| GI-7 | income_floor_gap + ss_bridge | ok | 13% | fires 100%; unexpected: shortfall_risk 44%; narrow: 13% of draws pass the constraints |
| GI-8 | income_floor_gap | ok | 20% | hidden household fires 88%; narrow: 20% of draws pass the constraints |
| IN-1 | inherited_10yr | ok | 46% | fires 100% |
| IN-2 | inherited_10yr | ok | 44% | marginal fires 44% |
| IN-3 | inherited_10yr | ok | 44% | near miss fires 0%; unexpected: tax_torpedo 42% |
| IN-4 | inherited_10yr | ok | 48% | fires 96% |
| IN-5 | inherited_10yr | ok | 53% | fires 80% |
| IN-7 | inherited_10yr + income_valley | ok | 79% | fires 96%; unexpected: tax_torpedo 62% |
| IN-8 | inherited_10yr | ok | 42% | hidden household fires 94% |
| IV-1 | income_valley | ok | 77% | fires 100% |
| IV-2 | income_valley | ok | 93% | marginal fires 48%; label lists tax_torpedo, which fires 8% |
| IV-3 | income_valley | ok | 91% | near miss fires 0%; label lists tax_torpedo, which fires 26% |
| IV-4 | income_valley | ok | 18% | fires 100%; narrow: 18% of draws pass the constraints |
| IV-5 | income_valley | ok | 75% | fires 100% |
| IV-7 | income_valley + rmd_pressure | ok | 96% | fires 100% |
| IV-8 | income_valley | ok | 83% | hidden household fires 100% |
| LB-1-PM | low_balance | ok | 20% | fires 100%; unexpected: tax_torpedo 54% |
| LB-1-PS | low_balance | ok | 22% | fires 88% |
| LB-1-WM | low_balance | ok | 20% | fires 98% |
| LB-1-WS | low_balance | ok | 21% | fires 90% |
| LB-2-PM | low_balance | ok | 34% | marginal fires 72%; unexpected: tax_torpedo 62% |
| LB-2-PS | low_balance | ok | 38% | marginal fires 58% |
| LB-2-WM | low_balance | ok | 19% | marginal fires 56%; narrow: 19% of draws pass the constraints |
| LB-2-WS | low_balance | ok | 20% | marginal fires 44% |
| LB-3-PM | low_balance | ok | 65% | near miss fires 0%; unexpected: shortfall_risk 34%, tax_torpedo 48% |
| LB-3-PS | low_balance | ok | 56% | near miss fires 0%; unexpected: shortfall_risk 30% |
| LB-3-WM | low_balance | ok | 75% | near miss fires 0%; unexpected: shortfall_risk 40% |
| LB-3-WS | low_balance | ok | 65% | near miss fires 0%; unexpected: shortfall_risk 34% |
| LB-5-WS | low_balance | ok | 31% | fires 100% |
| LB-8-PM | low_balance | ok | 18% | hidden household fires 96%; unexpected: tax_torpedo 68%; narrow: 18% of draws pass the constraints |
| LB-8-PS | low_balance | ok | 18% | hidden household fires 98%; narrow: 18% of draws pass the constraints |
| LB-8-WM | low_balance | ok | 42% | hidden household fires 98% |
| LB-8-WS | low_balance | ok | 21% | hidden household fires 92% |
| LS-1-PM | low_savings_rate | ok | 28% | fires 92%; unexpected: tax_torpedo 48% |
| LS-1-PS | low_savings_rate | ok | 22% | fires 96% |
| LS-1-WM | low_savings_rate | ok | 23% | fires 100% |
| LS-1-WS | low_savings_rate | ok | 21% | fires 100% |
| LS-2-PM | low_savings_rate | ok | 36% | marginal fires 46%; unexpected: tax_torpedo 42% |
| LS-2-PS | low_savings_rate | ok | 23% | marginal fires 54%; unexpected: tax_torpedo 66% |
| LS-2-WM | low_savings_rate | ok | 19% | marginal fires 58%; unexpected: bracket_usage 54%; narrow: 19% of draws pass the constraints |
| LS-2-WS | low_savings_rate | ok | 23% | marginal fires 54%; unexpected: bracket_usage 50%, rmd_pressure 40%, income_floor_gap 32% |
| LS-3-PM | low_savings_rate | ok | 20% | near miss fires 0%; unexpected: tax_torpedo 36% |
| LS-3-PS | low_savings_rate | ok | 32% | near miss fires 0%; unexpected: tax_torpedo 40% |
| LS-3-WM | low_savings_rate | ok | 100% | near miss fires 0%; unexpected: shortfall_risk 42% |
| LS-3-WS | low_savings_rate | ok | 100% | near miss fires 0%; unexpected: shortfall_risk 44% |
| LS-5-WS | low_savings_rate | ok | 18% | fires 100%; narrow: 19% of draws pass the constraints |
| LS-7-WS | low_savings_rate + low_balance | ok | 17% | fires 98%; narrow: 17% of draws pass the constraints |
| LS-8-PM | low_savings_rate | ok | 36% | hidden household fires 100%; unexpected: tax_torpedo 58% |
| LS-8-PS | low_savings_rate | ok | 19% | hidden household fires 94%; narrow: 19% of draws pass the constraints |
| LS-8-WM | low_savings_rate | ok | 21% | hidden household fires 98% |
| LS-8-WS | low_savings_rate | ok | 22% | hidden household fires 100% |
| RM-1 | rmd_pressure | ok | 48% | fires 100% |
| RM-2 | rmd_pressure | too clear | 7% | marginal fires 100%; unexpected: tax_torpedo 38%; narrow: 7% of draws pass the constraints |
| RM-3 | rmd_pressure | ok | 54% | near miss fires 0%; unexpected: tax_torpedo 30% |
| RM-4 | rmd_pressure | ok | 48% | fires 100%; unexpected: roth_phaseout 44% |
| RM-5 | rmd_pressure | ok | 56% | fires 100%; unexpected: tax_torpedo 30% |
| RM-7 | rmd_pressure + capacity_overflow | ok | 15% | fires 80%; narrow: 15% of draws pass the constraints |
| RM-8 | rmd_pressure | ok | 40% | hidden household fires 100% |
| RP-1 | roth_phaseout | ok | 72% | fires 100% |
| RP-2 | roth_phaseout | too clear | 23% | marginal fires 100% |
| RP-3 | roth_phaseout | ok | 41% | near miss fires 0% |
| RP-4 | roth_phaseout | ok | 22% | fires 100%; unexpected: tax_torpedo 30% |
| RP-5 | roth_phaseout | ok | 78% | fires 100% |
| RP-6 | roth_phaseout | ok | 22% | fires 100% |
| RP-7 | roth_phaseout + capacity_room | ok | 71% | fires 100% |
| RP-8 | roth_phaseout | ok | 76% | hidden household fires 100% |
| SR-1 | shortfall_risk | ok | 98% | fires 100%; unexpected: rmd_pressure 32% |
| SR-2 | shortfall_risk | ok | 6% | marginal fires 50%; unexpected: income_valley 32%; narrow: 6% of draws pass the constraints |
| SR-3 | shortfall_risk | ok | 7% | near miss fires 0%; unexpected: tax_torpedo 62%; narrow: 7% of draws pass the constraints |
| SR-4 | shortfall_risk | ok | 100% | fires 100%; unexpected: rmd_pressure 46% |
| SR-5 | shortfall_risk | ok | 100% | fires 100% |
| SR-7 | shortfall_risk + ss_bridge | ok | 83% | fires 84% |
| SR-8 | shortfall_risk | ok | 98% | hidden household fires 100% |
| TC-1 | capacity_room | ok | 100% | fires 100%; unexpected: rmd_pressure 62% |
| TC-2 | capacity_room | too clear | 96% | marginal fires 100%; unexpected: rmd_pressure 68%, tax_torpedo 68% |
| TC-3 | capacity_room | ok | 98% | near miss fires 0%; unexpected: tax_torpedo 64% |
| TC-4 | capacity_room | ok | 79% | fires 100%; unexpected: rmd_pressure 66%, tax_torpedo 34% |
| TC-5 | capacity_room | ok | 100% | fires 100%; unexpected: rmd_pressure 64% |
| TC-7 | capacity_room + catch_up_gap | ok | 91% | fires 100% |
| TC-8 | capacity_room | ok | 100% | hidden household fires 100%; unexpected: rmd_pressure 68% |
| UB-1-PM | underfunded_bridge | ok | 22% | fires 100% |
| UB-1-PS | underfunded_bridge | ok | 22% | fires 100% |
| UB-2-PM | underfunded_bridge | ok | 19% | marginal fires 76%; narrow: 19% of draws pass the constraints |
| UB-2-PS | underfunded_bridge | ok | 19% | marginal fires 74%; narrow: 19% of draws pass the constraints |
| UB-3-PM | underfunded_bridge | ok | 24% | near miss fires 0% |
| UB-3-PS | underfunded_bridge | ok | 22% | near miss fires 0% |
| UB-5-PS | underfunded_bridge | ok | 18% | fires 98%; narrow: 18% of draws pass the constraints |
| UB-8-PM | underfunded_bridge | ok | 24% | hidden household fires 100% |
| UB-8-PS | underfunded_bridge | ok | 26% | hidden household fires 100% |
| UE-1-WM | underfunded_early_retirement | ok | 74% | fires 100%; unexpected: tax_torpedo 66% |
| UE-1-WS | underfunded_early_retirement | ok | 70% | fires 100% |
| UE-2-WM | underfunded_early_retirement | ok | 69% | marginal fires 46% |
| UE-2-WS | underfunded_early_retirement | ok | 54% | marginal fires 42% |
| UE-3-WM | underfunded_early_retirement | ok | 78% | near miss fires 0%; unexpected: shortfall_risk 56% |
| UE-3-WS | underfunded_early_retirement | ok | 81% | near miss fires 0%; unexpected: shortfall_risk 62% |
| UE-5-WS | underfunded_early_retirement | ok | 77% | fires 100%; unexpected: bracket_usage 32%, tax_torpedo 62% |
| UE-7-WS | underfunded_early_retirement + low_savings_rate | ok | 21% | fires 100% |
| UE-8-WM | underfunded_early_retirement | ok | 83% | hidden household fires 100% |
| UE-8-WS | underfunded_early_retirement | ok | 67% | hidden household fires 100%; unexpected: tax_torpedo 68% |
