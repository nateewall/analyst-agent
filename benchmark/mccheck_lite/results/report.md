# Light checker report

77 specs, up to 50 accepted draws each. One median path per record, a 400-path Monte Carlo for success probability, and rough signature tests (see `signatures.py`). This screens for broken ranges; it does not replace mccheck.

| Verdict | Specs |
| --- | --- |
| ok | 68 |
| too clear | 6 |
| weak | 3 |

| Spec | Primary | Verdict | Pass constraints | Notes |
| --- | --- | --- | --- | --- |
| BR-1 | ss_bridge | ok | 65% | fires 100% |
| BR-2 | ss_bridge | ok | 68% | marginal fires 32% |
| BR-3 | ss_bridge | ok | 71% | near miss fires 0% |
| BR-4 | ss_bridge | ok | 48% | fires 100% |
| BR-5 | ss_bridge | ok | 63% | fires 100%; unexpected: tax_torpedo 58% |
| BR-7 | ss_bridge + income_valley | ok | 91% | fires 100% |
| BR-8 | ss_bridge | ok | 64% | hidden household fires 100% |
| BU-1 | bracket_usage | ok | 37% | fires 88% |
| BU-2 | bracket_usage | ok | 17% | marginal fires 46%; narrow: 17% of draws pass the constraints |
| BU-3 | bracket_usage | ok | 33% | near miss fires 0% |
| BU-4 | bracket_usage | weak | 29% | fires 70% |
| BU-5 | bracket_usage | ok | 29% | fires 100% |
| BU-8 | bracket_usage | ok | 34% | hidden household fires 82% |
| CC-1 | capacity_overflow | ok | 62% | fires 100%; unexpected: niit 40% |
| CC-2 | capacity_overflow | too clear | 68% | marginal fires 98%; unexpected: rmd_pressure 50%, tax_torpedo 44% |
| CC-3 | capacity_overflow | ok | 62% | near miss fires 0%; unexpected: rmd_pressure 38%, tax_torpedo 32% |
| CC-4 | capacity_overflow | ok | 68% | fires 100% |
| CC-5 | capacity_overflow | ok | 66% | fires 100% |
| CC-7 | capacity_overflow + roth_phaseout | ok | 41% | fires 100%; unexpected: irmaa_cross 30% |
| CC-8 | capacity_overflow | ok | 68% | hidden household fires 100%; unexpected: niit 32% |
| CU-1 | catch_up_gap | ok | 64% | fires 100%; unexpected: tax_torpedo 48% |
| CU-2 | catch_up_gap | too clear | 79% | marginal fires 100%; unexpected: tax_torpedo 54% |
| CU-3 | catch_up_gap | ok | 68% | near miss fires 0%; unexpected: tax_torpedo 54% |
| CU-4 | catch_up_gap | ok | 36% | fires 100%; unexpected: tax_torpedo 52% |
| CU-5 | catch_up_gap | ok | 63% | fires 100% |
| CU-7 | catch_up_gap + roth_phaseout | ok | 24% | fires 100%; unexpected: tax_torpedo 46% |
| CU-8 | catch_up_gap | ok | 60% | hidden household fires 100%; unexpected: tax_torpedo 60% |
| EA-1 | early_access | ok | 83% | fires 100%; unexpected: rmd_pressure 68% |
| EA-2 | early_access | too clear | 22% | marginal fires 100%; unexpected: tax_torpedo 52% |
| EA-3 | early_access | ok | 29% | near miss fires 0%; unexpected: tax_torpedo 52% |
| EA-4 | early_access | ok | 81% | fires 100% |
| EA-5 | early_access | ok | 78% | fires 100%; unexpected: rmd_pressure 46% |
| EA-7 | early_access + income_valley | ok | 76% | fires 100%; unexpected: tax_torpedo 56% |
| EA-8 | early_access | ok | 82% | hidden household fires 100%; unexpected: rmd_pressure 56%, tax_torpedo 66% |
| IN-1 | inherited_10yr | ok | 47% | fires 98% |
| IN-2 | inherited_10yr | ok | 48% | marginal fires 54% |
| IN-3 | inherited_10yr | ok | 45% | near miss fires 0%; unexpected: tax_torpedo 48% |
| IN-4 | inherited_10yr | ok | 43% | fires 98% |
| IN-5 | inherited_10yr | weak | 46% | fires 76% |
| IN-7 | inherited_10yr + income_valley | ok | 78% | fires 94%; unexpected: tax_torpedo 50% |
| IN-8 | inherited_10yr | ok | 53% | hidden household fires 98% |
| IV-1 | income_valley | ok | 78% | fires 100% |
| IV-2 | income_valley | ok | 86% | marginal fires 48% |
| IV-3 | income_valley | ok | 89% | near miss fires 0% |
| IV-4 | income_valley | ok | 22% | fires 100% |
| IV-5 | income_valley | ok | 85% | fires 100% |
| IV-7 | income_valley + rmd_pressure | ok | 94% | fires 100% |
| IV-8 | income_valley | ok | 77% | hidden household fires 100% |
| RM-1 | rmd_pressure | ok | 40% | fires 100%; unexpected: tax_torpedo 32% |
| RM-2 | rmd_pressure | too clear | 7% | marginal fires 100%; unexpected: tax_torpedo 44%; narrow: 7% of draws pass the constraints |
| RM-3 | rmd_pressure | ok | 62% | near miss fires 0% |
| RM-4 | rmd_pressure | ok | 53% | fires 100%; unexpected: roth_phaseout 48%, tax_torpedo 38% |
| RM-5 | rmd_pressure | ok | 46% | fires 100%; unexpected: tax_torpedo 32% |
| RM-7 | rmd_pressure + capacity_overflow | weak | 13% | fires 76%; narrow: 13% of draws pass the constraints |
| RM-8 | rmd_pressure | ok | 48% | hidden household fires 100%; unexpected: tax_torpedo 38% |
| RP-1 | roth_phaseout | ok | 85% | fires 100% |
| RP-2 | roth_phaseout | too clear | 20% | marginal fires 100% |
| RP-3 | roth_phaseout | ok | 31% | near miss fires 0% |
| RP-4 | roth_phaseout | ok | 18% | fires 100%; narrow: 18% of draws pass the constraints |
| RP-5 | roth_phaseout | ok | 86% | fires 100%; unexpected: niit 30% |
| RP-6 | roth_phaseout | ok | 25% | fires 100% |
| RP-7 | roth_phaseout + capacity_room | ok | 78% | fires 100% |
| RP-8 | roth_phaseout | ok | 81% | hidden household fires 100% |
| SR-1 | shortfall_risk | ok | 100% | fires 100%; unexpected: rmd_pressure 48% |
| SR-2 | shortfall_risk | ok | 7% | marginal fires 44%; narrow: 7% of draws pass the constraints |
| SR-3 | shortfall_risk | ok | 8% | near miss fires 4%; unexpected: income_valley 34%; narrow: 8% of draws pass the constraints |
| SR-4 | shortfall_risk | ok | 98% | fires 100%; unexpected: rmd_pressure 36% |
| SR-5 | shortfall_risk | ok | 94% | fires 100%; unexpected: rmd_pressure 30% |
| SR-7 | shortfall_risk + ss_bridge | ok | 83% | fires 86%; unexpected: rmd_pressure 48% |
| SR-8 | shortfall_risk | ok | 98% | hidden household fires 100% |
| TC-1 | capacity_room | ok | 100% | fires 100%; unexpected: rmd_pressure 64% |
| TC-2 | capacity_room | too clear | 100% | marginal fires 100% |
| TC-3 | capacity_room | ok | 98% | near miss fires 0%; unexpected: tax_torpedo 64% |
| TC-4 | capacity_room | ok | 66% | fires 100%; unexpected: rmd_pressure 54%, tax_torpedo 42% |
| TC-5 | capacity_room | ok | 100% | fires 100%; unexpected: rmd_pressure 68% |
| TC-7 | capacity_room + catch_up_gap | ok | 88% | fires 100%; unexpected: rmd_pressure 36% |
| TC-8 | capacity_room | ok | 98% | hidden household fires 100% |
