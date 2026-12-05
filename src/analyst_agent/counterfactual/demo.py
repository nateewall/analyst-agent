"""Print the worked example on the toy engines.

uv run python -m analyst_agent.counterfactual.demo
"""

from .card import counterfactual_card
from .regret import regret_matrix
from .toy import conversion, toy_workbench
from .workbench import get_sensitivities


def main() -> None:
    bench = toy_workbench()
    scenarios = ("base", "lower_later_rate", "higher_later_rate")
    extra = (
        conversion(0.0, "Current plan: no conversion", "current"),
        conversion(500_000.0, "Convert everything", "other"),
    )
    report = regret_matrix(bench, scenarios, extra)

    print(
        f"Regret matrix, optimizer layer ($ thousands, after tax, today; "
        f"form {report.optimizer.carry})\n"
    )
    print(report.optimizer.to_markdown(scale=1_000))
    print(f"\nLowest maximum regret: {report.optimizer.lowest_max_regret()}")

    layer = report.simulated["probability_of_success"]
    print(
        f"\nRegret matrix, simulated layer: probability of success (points; form {layer.carry})\n"
    )
    print(layer.to_markdown(scale=0.01))
    for flag in layer.flags:
        print(f"Flag: {flag}")

    card = counterfactual_card(bench, "higher_later_rate")
    o = card.optimizer
    print(f"\nCounterfactual card: {card.scenario_id} (hypothetical)\n")
    print("Damage is harm and recovered is gain, each in the measure's own direction.\n")
    print("| Measure | Form | Recommended | Exposed | Adapted | Damage | Recovered |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    print(
        f"| objective ($) | {o.carry} | {o.recommended:,.0f} | {o.exposed:,.0f} "
        f"| {o.adapted:,.0f} | {o.damage:,.0f} | {o.recovered:,.0f} |"
    )
    for row in card.simulated:
        print(
            f"| {row.name} | {row.carry} | {row.recommended:,.3f} | {row.exposed:,.3f} "
            f"| {row.adapted:,.3f} | {row.damage:,.3f} | {row.recovered:,.3f} |"
        )
    c = card.success_comparison
    print(
        f"\nAdapted against exposed, same draws: {c.only_a} paths succeed only when adapted, "
        f"{c.only_b} only when exposed (p = {c.flip_p_value:.3g})."
    )
    print(f"Change to the decision made now: {card.first_year_change}")

    (row,) = get_sensitivities(bench, "base")[0]
    print(
        f"\nSensitivity at base: one more unit of {row.assumption} is worth "
        f"{row.marginal_value:,.0f}, valid on the current segment "
        f"({row.valid_low:.2f} to {row.valid_high:.2f})."
    )
    print(f"\nRuns: {bench.store.misses} computed, {bench.store.hits} reused from the cache.")


if __name__ == "__main__":
    main()
