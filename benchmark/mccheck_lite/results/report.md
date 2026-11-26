# Light checker report

78 specs, up to 25 accepted draws each. One median path per record, a 400-path Monte Carlo for success probability, and rough signature tests (see `signatures.py`). This screens for broken ranges; it does not replace mccheck.

| Verdict | Specs |
| --- | --- |
| ok | 59 |
| fails | 8 |
| too clear | 7 |
| weak | 3 |
| no draws | 1 |

| Spec | Primary | Verdict | Pass constraints | Notes |
| --- | --- | --- | --- | --- |
| BR-1 | ss_bridge | ok | 71% | fires 100%; unexpected: rmd_pressure 80% |
| BR-2 | ss_bridge | ok | 66% | marginal fires 36%; unexpected: rmd_pressure 76% |
| BR-3 | ss_bridge | ok | 68% | near miss fires 0%; unexpected: rmd_pressure 80% |
| BR-4 | ss_bridge | ok | 45% | fires 100%; unexpected: rmd_pressure 88% |
| BR-5 | ss_bridge | ok | 68% | fires 100%; unexpected: rmd_pressure 76%, tax_torpedo 52% |
| BR-7 | ss_bridge + income_valley | ok | 89% | fires 100%; unexpected: rmd_pressure 100%, tax_torpedo 80% |
| BR-8 | ss_bridge | ok | 69% | hidden household fires 100% |
| BU-1 | bracket_usage | weak | 26% | fires 68% |
| BU-2 | bracket_usage | fails | 8% | marginal fires 0%; unexpected: rmd_pressure 44%; narrow: 8% of draws pass the constraints |
| BU-3 | bracket_usage | ok | 40% | near miss fires 0% |
| BU-4 | bracket_usage | fails | 4% | fires 4%; unexpected: rmd_pressure 36%; narrow: 4% of draws pass the constraints |
| BU-5 | bracket_usage | ok | 21% | fires 92% |
| BU-7 | bracket_usage + inherited_10yr | fails | 5% | fires 0%; unexpected: tax_torpedo 96%; narrow: 5% of draws pass the constraints |
| BU-8 | bracket_usage | ok | 21% | hidden household fires 52% |
| CC-1 | capacity_overflow | ok | 68% | fires 100%; unexpected: rmd_pressure 100%, tax_torpedo 84% |
| CC-2 | capacity_overflow | too clear | 58% | marginal fires 96%; unexpected: rmd_pressure 52%, tax_torpedo 52% |
| CC-3 | capacity_overflow | ok | 56% | near miss fires 0%; unexpected: rmd_pressure 40%, tax_torpedo 32% |
| CC-4 | capacity_overflow | ok | 69% | fires 100%; unexpected: rmd_pressure 100%, tax_torpedo 100% |
| CC-5 | capacity_overflow | ok | 69% | fires 100%; unexpected: rmd_pressure 100%, tax_torpedo 100% |
| CC-7 | capacity_overflow + roth_phaseout | no draws | 0% | fires 0%; narrow: 0% of draws pass the constraints; only 0 of 25 draws passed in 4000 attempts |
| CC-8 | capacity_overflow | ok | 69% | hidden household fires 100%; unexpected: rmd_pressure 100%, tax_torpedo 72%, niit 36% |
| CU-1 | catch_up_gap | ok | 60% | fires 100%; unexpected: tax_torpedo 56% |
| CU-2 | catch_up_gap | too clear | 81% | marginal fires 100%; unexpected: tax_torpedo 52% |
| CU-3 | catch_up_gap | ok | 78% | near miss fires 0%; unexpected: tax_torpedo 52% |
| CU-4 | catch_up_gap | ok | 37% | fires 100%; unexpected: tax_torpedo 52% |
| CU-5 | catch_up_gap | ok | 60% | fires 100%; unexpected: tax_torpedo 84% |
| CU-7 | catch_up_gap + roth_phaseout | ok | 22% | fires 100%; unexpected: tax_torpedo 36% |
| CU-8 | catch_up_gap | ok | 56% | hidden household fires 100%; unexpected: tax_torpedo 56% |
| EA-1 | early_access | ok | 81% | fires 100%; unexpected: rmd_pressure 72%, tax_torpedo 72% |
| EA-2 | early_access | too clear | 21% | marginal fires 100%; unexpected: income_valley 100%, rmd_pressure 96%, tax_torpedo 48% |
| EA-3 | early_access | ok | 30% | near miss fires 0%; unexpected: rmd_pressure 100%, tax_torpedo 44% |
| EA-4 | early_access | ok | 81% | fires 100%; unexpected: rmd_pressure 76%, tax_torpedo 84% |
| EA-5 | early_access | ok | 69% | fires 100%; unexpected: rmd_pressure 36%, tax_torpedo 60% |
| EA-7 | early_access + income_valley | ok | 81% | fires 100%; unexpected: tax_torpedo 56% |
| EA-8 | early_access | ok | 83% | hidden household fires 100%; unexpected: rmd_pressure 48%, tax_torpedo 68% |
| IN-1 | inherited_10yr | weak | 52% | fires 52%; unexpected: rmd_pressure 56%, tax_torpedo 100% |
| IN-2 | inherited_10yr | fails | 49% | marginal fires 0%; unexpected: rmd_pressure 40% |
| IN-3 | inherited_10yr | ok | 38% | near miss fires 0%; unexpected: rmd_pressure 52%, tax_torpedo 68% |
| IN-4 | inherited_10yr | fails | 42% | fires 44%; unexpected: rmd_pressure 64%, tax_torpedo 96% |
| IN-5 | inherited_10yr | fails | 48% | fires 12%; unexpected: tax_torpedo 100% |
| IN-7 | inherited_10yr + income_valley | fails | 86% | fires 44% |
| IN-8 | inherited_10yr | ok | 54% | hidden household fires 48%; hidden household rarely carries the claim; unexpected: rmd_pressure 40%, tax_torpedo 100% |
| IV-1 | income_valley | ok | 81% | fires 100% |
| IV-2 | income_valley | too clear | 68% | marginal fires 100% |
| IV-3 | income_valley | ok | 96% | near miss fires 0% |
| IV-4 | income_valley | ok | 24% | fires 100% |
| IV-5 | income_valley | ok | 78% | fires 100% |
| IV-7 | income_valley + rmd_pressure | ok | 93% | fires 100% |
| IV-8 | income_valley | ok | 78% | hidden household fires 100% |
| RM-1 | rmd_pressure | ok | 42% | fires 100%; unexpected: tax_torpedo 40% |
| RM-2 | rmd_pressure | too clear | 9% | marginal fires 100%; unexpected: tax_torpedo 32%; narrow: 9% of draws pass the constraints |
| RM-3 | rmd_pressure | ok | 66% | near miss fires 0% |
| RM-4 | rmd_pressure | ok | 56% | fires 100%; unexpected: roth_phaseout 52%, tax_torpedo 48% |
| RM-5 | rmd_pressure | ok | 48% | fires 100% |
| RM-7 | rmd_pressure + capacity_overflow | weak | 13% | fires 72%; narrow: 13% of draws pass the constraints |
| RM-8 | rmd_pressure | ok | 49% | hidden household fires 100%; unexpected: tax_torpedo 44%, irmaa_cross 32% |
| RP-1 | roth_phaseout | ok | 93% | fires 100%; unexpected: rmd_pressure 88%, tax_torpedo 92% |
| RP-2 | roth_phaseout | too clear | 18% | marginal fires 100%; unexpected: rmd_pressure 92%, tax_torpedo 84%; narrow: 18% of draws pass the constraints |
| RP-3 | roth_phaseout | ok | 29% | near miss fires 0%; unexpected: rmd_pressure 84%, tax_torpedo 92% |
| RP-4 | roth_phaseout | ok | 21% | fires 100% |
| RP-5 | roth_phaseout | ok | 96% | fires 100%; unexpected: rmd_pressure 84%, tax_torpedo 88%, niit 36% |
| RP-6 | roth_phaseout | ok | 20% | fires 100%; unexpected: rmd_pressure 88%, tax_torpedo 96% |
| RP-7 | roth_phaseout + capacity_room | ok | 76% | fires 96%; unexpected: rmd_pressure 68%, tax_torpedo 92% |
| RP-8 | roth_phaseout | ok | 78% | hidden household fires 100%; unexpected: rmd_pressure 80%, tax_torpedo 84% |
| SR-1 | shortfall_risk | ok | 100% | fires 100%; unexpected: rmd_pressure 36% |
| SR-2 | shortfall_risk | too clear | 8% | marginal fires 96%; unexpected: rmd_pressure 96%, tax_torpedo 72%; narrow: 8% of draws pass the constraints |
| SR-3 | shortfall_risk | ok | 7% | near miss fires 12%; unexpected: rmd_pressure 92%, tax_torpedo 68%; narrow: 7% of draws pass the constraints |
| SR-4 | shortfall_risk | ok | 96% | fires 100%; unexpected: rmd_pressure 40% |
| SR-5 | shortfall_risk | ok | 89% | fires 100% |
| SR-7 | shortfall_risk + ss_bridge | ok | 83% | fires 84%; unexpected: rmd_pressure 48% |
| SR-8 | shortfall_risk | ok | 100% | hidden household fires 100% |
| TC-1 | capacity_room | ok | 100% | fires 88%; unexpected: rmd_pressure 64%, tax_torpedo 80% |
| TC-2 | capacity_room | ok | 100% | marginal fires 52%; unexpected: rmd_pressure 72%, tax_torpedo 84% |
| TC-3 | capacity_room | ok | 100% | near miss fires 0%; unexpected: rmd_pressure 68%, tax_torpedo 60% |
| TC-4 | capacity_room | fails | 62% | fires 36%; unexpected: rmd_pressure 52%, tax_torpedo 32% |
| TC-5 | capacity_room | ok | 100% | fires 100%; unexpected: rmd_pressure 60%, tax_torpedo 92% |
| TC-7 | capacity_room + catch_up_gap | ok | 89% | fires 84%; unexpected: rmd_pressure 40%, tax_torpedo 92% |
| TC-8 | capacity_room | ok | 100% | hidden household fires 84%; unexpected: rmd_pressure 80%, tax_torpedo 68% |
