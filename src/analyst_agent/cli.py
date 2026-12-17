"""A small command line for the scaffold: `analyst-agent demo`, `run`, `doctor`, `spend`."""

import argparse
import dataclasses
import json
import os
import sys
from datetime import date
from pathlib import Path

from .analyst import Analyst
from .bootstrap import build_deps
from .config import Settings
from .contracts import PlanDocument, PlanResponse, RunEnvelope
from .engines import CannotRepresent
from .fixtures import job_loss_at_58, job_loss_at_58_owl
from .logs import MemoryLog


def _settings(args: argparse.Namespace) -> Settings:
    settings = Settings.from_env()
    if getattr(args, "live", False):
        settings = dataclasses.replace(settings, policy="llm")
    return settings


def _print(response: PlanResponse, args: argparse.Namespace, log: MemoryLog) -> None:
    if args.json:
        print(response.model_dump_json(indent=2))
        return
    print(f"status       {response.status}")
    if response.reason_code:
        print(f"reason       {response.reason_code}")
    if response.note:
        print(f"note         {response.note}")
    comparison = response.comparison
    if comparison is not None:
        primary = comparison.metric(comparison.primary_metric)
        print(f"{primary.label:12} {primary.base:.1%} -> {primary.optimized:.1%}")
        for change in comparison.weaknesses:
            if change.status != "absent":
                print(f"weakness     {change.status:9} {change.label}")
    if response.standard_reply_used:
        print(f"wording      {_why_code_written(log)}; code-written reply sent")
    if response.text:
        print(f"\n{response.text}")
    if args.log:
        print("\nlog")
        for record in log.records:
            print(f"  {record.kind:20} {json.dumps(record.body, default=str)[:100]}")


def _attempt(log: MemoryLog) -> dict:
    attempts = log.of("reply_attempt")
    return attempts[-1].body if attempts else {}


def _why_code_written(log: MemoryLog) -> str:
    """Why the code-written reply was sent, from the run's last wording."""
    attempt = _attempt(log)
    because = attempt.get("code_written_because")
    if because == "call_failed":
        return f"the model call failed ({attempt.get('error')})"
    if because == "declined":
        return "the model declined to word the claims"
    failed = ", ".join(attempt.get("guard", {}).get("failed", ()))
    return "the model's wording failed the guard" + (f" ({failed})" if failed else "")


def _run_plan(args: argparse.Namespace, plan: PlanDocument) -> int:
    log = MemoryLog()
    deps = build_deps(_settings(args), log=log)
    response = Analyst(deps).run(plan)
    _print(response, args, log)
    if _attempt(log).get("code_written_because") == "call_failed":
        return 1  # the answer was sent, but the model could not be reached: say so
    return 0 if response.status == "answered" else 1


def _demo_plan(settings: Settings) -> PlanDocument:
    """The demo household, in the schema the configured engines read."""
    if settings.engines != "owl":
        return job_loss_at_58()
    return job_loss_at_58_owl(planning_year=(settings.planning_day or date.today()).year)


def _demo(args: argparse.Namespace) -> int:
    return _run_plan(args, _demo_plan(_settings(args)))


def _counterfactual(args: argparse.Namespace) -> int:
    """Run the plan, then show a counterfactual card (and the regret matrix) for it."""
    from .counterfactual import (
        NoCounterfactualEngines,
        RegretInvariantError,
        SolveFailed,
        strategy_from_optimize,
        workbench_for,
    )
    from .placeholders import MARKET_SETS

    settings = _settings(args)
    plan = (
        PlanDocument.model_validate_json(Path(args.plan).read_text("utf-8"))
        if args.plan
        else _demo_plan(settings)
    )
    deps = build_deps(settings, log=MemoryLog())
    market_set = MARKET_SETS[settings.market_set]
    try:
        solution = deps.engines.optimizer.optimize(plan, "s1")
    except CannotRepresent as error:
        print(f"handed to the advisor ({error.reason_code}): {error}")
        return 1
    try:
        bench = workbench_for(deps.engines, plan, market_set)
    except NoCounterfactualEngines as error:
        print(f"{error}. Use ANALYST_AGENT_ENGINES=owl, or the toy example:")
        print("  uv run python -m analyst_agent.counterfactual.demo")
        return 1
    library = bench.library
    unknown = [s for s in (args.scenario, *(args.matrix or ())) if s not in library.ids()]
    if unknown:
        print(f"unknown scenario {unknown[0]!r}; the library has: {', '.join(library.ids())}")
        return 1
    recommended = strategy_from_optimize(solution)
    try:
        return _show_counterfactual(args, deps, bench, market_set, recommended)
    except (RegretInvariantError, SolveFailed, CannotRepresent) as error:
        # An exact optimizer beaten by a strategy, or a strategy that could not be
        # evaluated: the figures would be wrong, so none are shown.
        print(f"the counterfactual tools stopped ({type(error).__name__}): {error}")
        return 1


def _show_counterfactual(args, deps, bench, market_set, recommended) -> int:
    from .counterfactual import counterfactual_card, regret_matrix

    library = bench.library
    card = counterfactual_card(bench, args.scenario, recommended=recommended)
    print(f"Counterfactual card: {library.get(args.scenario).label} (hypothetical)")
    print(
        f"engines {deps.engines.version}, market set {market_set.name} ({market_set.paths} paths)"
    )
    print("Damage is harm and recovered is gain, each in the measure's own direction.\n")
    print("| Measure | Form | Recommended | Exposed | Adapted | Damage | Recovered |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for row in (card.optimizer, *card.simulated):
        print(
            f"| {row.name} | {row.carry} | {row.recommended:,.3f} | {row.exposed:,.3f} "
            f"| {row.adapted:,.3f} | {row.damage:,.3f} | {row.recovered:,.3f} |"
        )
    within = " (inside the solver gap)" if card.regret_within_gap else ""
    print(f"\nRegret of the recommended strategy: {card.regret:,.0f}{within}")
    for flag in card.flags:
        print(f"Flag: {flag}")
    if args.matrix:
        columns = ("base", *(s for s in dict.fromkeys(args.matrix) if s != "base"))
        report = regret_matrix(bench, columns, recommended=recommended)
        print(f"\nRegret matrix, optimizer layer (form {report.optimizer.carry})\n")
        print(report.optimizer.to_markdown(digits=0))
        for flag in report.flags + report.optimizer.flags:
            print(f"Flag: {flag}")
    print(f"\nRuns: {bench.store.misses} computed, {bench.store.hits} reused.")
    return 0


def _run(args: argparse.Namespace) -> int:
    plan = PlanDocument.model_validate_json(Path(args.plan).read_text("utf-8"))
    return _run_plan(args, plan)


def _envelope(args: argparse.Namespace) -> int:
    """Print a run envelope, as the entry point would hand it to the graph."""
    analyst = Analyst(build_deps(_settings(args)))
    envelope = RunEnvelope(
        request_id="req-studio",
        manifest=analyst.manifest,
        plan=_demo_plan(_settings(args)),
        market_set=analyst.deps.market_set,
    )
    print(json.dumps({"envelope": envelope.model_dump(mode="json")}, indent=2))
    return 0


def _doctor(args: argparse.Namespace) -> int:
    """Show what each plug-in point resolves to, and build each component once."""
    settings = _settings(args)
    print("settings (no secrets are read or shown)")
    for item in dataclasses.fields(settings):
        if item.name != "extra":
            print(f"  {item.name:22} {getattr(settings, item.name)}")
    print("keys present in the environment")
    for name in ("ANTHROPIC_API_KEY", "ANALYST_AGENT_LLM_GATEWAY_API_KEY"):
        print(f"  {name:34} {'set' if os.environ.get(name) else 'not set'}")
    print("spend")
    print(f"  {_spend_line(settings)}")
    try:
        analyst = Analyst(build_deps(settings, log=MemoryLog()))
    except Exception as error:  # report, do not hide, a plug-in that fails to load
        print(f"\nFAILED to build the harness: {type(error).__name__}: {error}")
        return 1
    print("manifest")
    for key, value in analyst.manifest.model_dump().items():
        print(f"  {key:22} {value}")
    print("\nok: every component built. Run `analyst-agent demo` to run the example plan.")
    return 0


def _spend_line(settings: Settings) -> str:
    from .agent.llm import is_metered
    from .agent.spend import SpendLedger, cap_text

    if settings.spend_cap_usd is None:
        return "the spend cap is off (ANALYST_AGENT_SPEND_CAP_USD=off)"
    if not is_metered(settings):
        return (
            f"provider {settings.llm_provider!r} is not metered, so the "
            f"${cap_text(settings.spend_cap_usd)} cap does not apply to it: set "
            "ANALYST_AGENT_PRICE_INPUT_PER_MTOK and ANALYST_AGENT_PRICE_OUTPUT_PER_MTOK to cap it"
        )
    try:
        ledger = SpendLedger.from_settings(settings)
    except Exception as error:  # an unpriced model: say so, do not hide it
        return f"cannot meter {settings.model!r}: {error}"
    try:
        settled, held = ledger.spent()
    except Exception as error:  # a ledger it cannot read: report it, do not crash
        return f"cannot read the spend ledger {ledger.path}: {error}"
    left = ledger.cap_usd - settled - held
    return (
        f"${settled:,.4f} spent, ${held:,.4f} held, ${left:,.4f} left of the "
        f"${cap_text(ledger.cap_usd)} cap (ledger {ledger.path})"
    )


def _spend(args: argparse.Namespace) -> int:
    """Show what the model-backed policy has spent against the cap."""
    print(_spend_line(Settings.from_env()))
    return 0


def _contracts(args: argparse.Namespace) -> int:
    """Print the shapes the supplied components must return, as JSON schema."""
    from .contracts import (
        OptimizeResult,
        Phase,
        PhaseChange,
        SimulateResult,
        WeaknessMeasure,
        WeaknessPlacement,
    )
    from .engines import ENGINE_CONTRACT_VERSION
    from .llm_gateway import GATEWAY_CONTRACT_VERSION, GatewayRequest, GatewayResponse
    from .placeholders import METRICS
    from .weaknesses import WEAKNESS_CONTRACT_VERSION, PlanSubject

    schemas = {
        "plan": PlanDocument.model_json_schema(),
        "engines": {
            "contract_version": ENGINE_CONTRACT_VERSION,
            "required_metrics": {
                name: {"unit": m.unit, "better": m.better, "definition": m.definition}
                for name, m in METRICS.items()
            },
            "optimize_result": OptimizeResult.model_json_schema(),
            "simulate_result": SimulateResult.model_json_schema(),
        },
        "weaknesses": {
            "contract_version": WEAKNESS_CONTRACT_VERSION,
            "subject": PlanSubject.model_json_schema(),
            "measure": WeaknessMeasure.model_json_schema(),
            # Optional: place(base subject, optimized subject, phases, phase changes)
            # returns a placement per weakness the library places.
            "place": {
                "phase": Phase.model_json_schema(),
                "phase_change": PhaseChange.model_json_schema(),
                "placement": WeaknessPlacement.model_json_schema(),
            },
        },
        "llm_gateway": {
            "contract_version": GATEWAY_CONTRACT_VERSION,
            "request": GatewayRequest.model_json_schema(),
            "response": GatewayResponse.model_json_schema(),
        },
    }
    chosen = schemas if args.which == "all" else {args.which: schemas[args.which]}
    print(json.dumps(chosen, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="analyst-agent", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def outputs(command: argparse.ArgumentParser) -> None:
        command.add_argument(
            "--live", action="store_true", help="word the claims with the chat model"
        )
        command.add_argument("--json", action="store_true", help="print the response")
        command.add_argument("--log", action="store_true", help="print the log records")

    demo = commands.add_parser("demo", help="run the job-loss-at-58 example plan")
    outputs(demo)
    demo.set_defaults(run=_demo)

    run = commands.add_parser("run", help="run one base plan from a JSON file")
    run.add_argument("plan", help="a PlanDocument as JSON: plan_id, schema_version, body")
    outputs(run)
    run.set_defaults(run=_run)

    counterfactual = commands.add_parser(
        "counterfactual",
        help="show the counterfactual card for one scenario (needs engines with scenarios: owl)",
    )
    counterfactual.add_argument("plan", nargs="?", help="a PlanDocument JSON file (default: demo)")
    counterfactual.add_argument("--scenario", default="lower_returns")
    counterfactual.add_argument(
        "--matrix", nargs="*", metavar="SCENARIO", help="also print the regret matrix"
    )
    counterfactual.set_defaults(run=_counterfactual, live=False)

    envelope = commands.add_parser("envelope", help="print a sample graph input for Studio")
    envelope.set_defaults(run=_envelope)

    doctor = commands.add_parser("doctor", help="show and build the configured components")
    doctor.add_argument("--live", action="store_true", help="check the model-backed policy")
    doctor.set_defaults(run=_doctor)

    spend = commands.add_parser("spend", help="show the model spend so far against the cap")
    spend.set_defaults(run=_spend)

    contracts = commands.add_parser(
        "contracts", help="print what the supplied components must return, as JSON schema"
    )
    contracts.add_argument(
        "which",
        nargs="?",
        default="all",
        choices=["all", "plan", "engines", "weaknesses", "llm_gateway"],
    )
    contracts.set_defaults(run=_contracts)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
