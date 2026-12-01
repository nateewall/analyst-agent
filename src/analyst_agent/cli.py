"""A small command line for the scaffold: `analyst-agent demo`, `run`, `doctor`."""

import argparse
import dataclasses
import json
import os
import sys
from pathlib import Path

from .analyst import Analyst
from .bootstrap import build_deps
from .config import Settings
from .contracts import PlanDocument, PlanResponse, RunEnvelope
from .fixtures import job_loss_at_58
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
    comparison = response.comparison
    if comparison is not None:
        primary = comparison.metric(comparison.primary_metric)
        print(f"{primary.label:12} {primary.base:.1%} -> {primary.optimized:.1%}")
        for change in comparison.weaknesses:
            if change.status != "absent":
                print(f"weakness     {change.status:9} {change.label}")
    if response.standard_reply_used:
        print("wording      the model's wording failed the guard; code-written reply sent")
    if response.text:
        print(f"\n{response.text}")
    if args.log:
        print("\nlog")
        for record in log.records:
            print(f"  {record.kind:20} {json.dumps(record.body, default=str)[:100]}")


def _run_plan(args: argparse.Namespace, plan: PlanDocument) -> int:
    log = MemoryLog()
    deps = build_deps(_settings(args), log=log)
    response = Analyst(deps).run(plan)
    _print(response, args, log)
    return 0 if response.status == "answered" else 1


def _demo(args: argparse.Namespace) -> int:
    return _run_plan(args, job_loss_at_58())


def _run(args: argparse.Namespace) -> int:
    plan = PlanDocument.model_validate_json(Path(args.plan).read_text("utf-8"))
    return _run_plan(args, plan)


def _envelope(args: argparse.Namespace) -> int:
    """Print a run envelope, as the entry point would hand it to the graph."""
    analyst = Analyst(build_deps(_settings(args)))
    envelope = RunEnvelope(
        request_id="req-studio",
        manifest=analyst.manifest,
        plan=job_loss_at_58(),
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


def _contracts(args: argparse.Namespace) -> int:
    """Print the shapes the supplied components must return, as JSON schema."""
    from .contracts import OptimizeResult, SimulateResult, WeaknessMeasure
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

    envelope = commands.add_parser("envelope", help="print a sample graph input for Studio")
    envelope.set_defaults(run=_envelope)

    doctor = commands.add_parser("doctor", help="show and build the configured components")
    doctor.add_argument("--live", action="store_true", help="check the model-backed policy")
    doctor.set_defaults(run=_doctor)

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
