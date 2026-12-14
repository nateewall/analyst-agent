# Light checker report

85 specs, up to 50 accepted draws each. One median path per record, a 400-path Monte Carlo for success probability, and rough signature tests (see `signatures.py`). This screens for broken ranges; it does not replace mccheck.

| Verdict | Specs |
| --- | --- |
| ok | 78 |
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
| CC-3 | capacity_overflow | ok | 71% | near miss fires 0%; unexpected: rmd_pressure 34%, tax_torpedo 40% |
| CC-4 | capacity_overflow | ok | 61% | fires 100% |
| CC-5 | capacity_overflow | ok | 72% | fires 100% |
| CC-7 | capacity_overflow + roth_phaseout | ok | 39% | fires 100% |
| CC-8 | capacity_overflow | ok | 65% | hidden household fires 100%; unexpected: niit 40% |
| CU-1 | catch_up_gap | ok | 62% | fires 100%; unexpected: tax_torpedo 58% |
| CU-2 | catch_up_gap | too clear | 70% | marginal fires 100%; unexpected: tax_torpedo 54% |
| CU-3 | catch_up_gap | ok | 74% | near miss fires 0%; unexpected: tax_torpedo 60% |
| CU-4 | catch_up_gap | ok | 57% | fires 100%; unexpected: tax_torpedo 62% |
| CU-5 | catch_up_gap | ok | 60% | fires 100% |
| CU-7 | catch_up_gap + roth_phaseout | ok | 22% | fires 100%; unexpected: tax_torpedo 38% |
| CU-8 | catch_up_gap | ok | 76% | hidden household fires 100%; unexpected: tax_torpedo 64% |
| EA-1 | early_access | ok | 88% | fires 100%; unexpected: rmd_pressure 68%, tax_torpedo 54% |
| EA-2 | early_access | too clear | 20% | marginal fires 100%; unexpected: tax_torpedo 52% |
| EA-3 | early_access | ok | 24% | near miss fires 0%; unexpected: tax_torpedo 60% |
| EA-4 | early_access | ok | 86% | fires 100% |
| EA-5 | early_access | ok | 86% | fires 100%; unexpected: rmd_pressure 38% |
| EA-7 | early_access + income_valley | ok | 76% | fires 100%; unexpected: tax_torpedo 64% |
| EA-8 | early_access | ok | 83% | hidden household fires 100%; unexpected: rmd_pressure 64%, tax_torpedo 60% |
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
| IV-2 | income_valley | ok | 93% | marginal fires 48% |
| IV-3 | income_valley | ok | 91% | near miss fires 0% |
| IV-4 | income_valley | ok | 18% | fires 100%; narrow: 18% of draws pass the constraints |
| IV-5 | income_valley | ok | 75% | fires 100% |
| IV-7 | income_valley + rmd_pressure | ok | 96% | fires 100% |
| IV-8 | income_valley | ok | 83% | hidden household fires 100% |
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
| TC-3 | capacity_room | ok | 98% | near miss fires 0%; unexpected: tax_torpedo 60% |
| TC-4 | capacity_room | ok | 79% | fires 100%; unexpected: rmd_pressure 64%, tax_torpedo 34% |
| TC-5 | capacity_room | ok | 100% | fires 100%; unexpected: rmd_pressure 64% |
| TC-7 | capacity_room + catch_up_gap | ok | 91% | fires 100% |
| TC-8 | capacity_room | ok | 100% | hidden household fires 100%; unexpected: rmd_pressure 68% |
