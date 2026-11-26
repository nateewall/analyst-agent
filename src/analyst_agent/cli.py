"""A small command line for trying the scaffold: `analyst-agent demo`."""

import argparse
import dataclasses
import json
import sys

from . import tracing
from .bootstrap import build_demo_deps
from .config import Settings
from .fixtures import EXPERIENCE_AGENT, WORKSPACE_ID
from .gateway import Gateway, SkillRequest
from .skills import load_skills


def _settings(args: argparse.Namespace) -> Settings:
    settings = Settings.from_env()
    if getattr(args, "live", False):
        settings = dataclasses.replace(settings, policy="llm")
    return settings


def _demo(args: argparse.Namespace) -> int:
    try:
        return _run_demo(args)
    finally:
        tracing.flush()


def _run_demo(args: argparse.Namespace) -> int:
    # The demo prints its own log, so it always keeps one in memory.
    from .logs import MemoryLog

    deps = build_demo_deps(_settings(args), log=MemoryLog())
    gateway = Gateway(deps)
    inputs = json.loads(args.inputs)
    response = gateway.handle(
        EXPERIENCE_AGENT, SkillRequest(workspace_id=WORKSPACE_ID, skill=args.skill, inputs=inputs)
    )
    if args.json:
        print(response.model_dump_json(indent=2))
        return 0
    print(f"status       {response.status}")
    if response.reason_code:
        print(f"reason       {response.reason_code}")
    if response.stop_reason:
        print(f"stop reason  {response.stop_reason}")
    if response.gap is not None:
        print(f"gap          {response.gap:.2%}")
    if response.ask:
        print(f"ask          {response.ask.document} for {response.ask.field}")
    for version in response.versions:
        print(
            f"version      {version.version_id} ({version.source}), "
            f"runs {', '.join(version.run_ids)}"
        )
    for finding in response.findings:
        print(f"finding      {finding.status or 'open'}: {finding.label}")
    if response.text:
        print(f"\n{response.text}")
    if args.log:
        print("\nlog")
        for record in deps.log.records:
            print(f"  {record.kind:17} {json.dumps(record.body, default=str)[:110]}")
    return 0


def _envelope(args: argparse.Namespace) -> int:
    """Print a request envelope, as the gateway would hand it to the graph."""
    from .contracts import Caller, RequestEnvelope

    envelope = RequestEnvelope(
        request_id="req-studio",
        manifest=Gateway(build_demo_deps(_settings(args))).manifest,
        caller=Caller(
            caller_type=EXPERIENCE_AGENT.caller_type,
            tier=EXPERIENCE_AGENT.tier,
            role=EXPERIENCE_AGENT.role,
            household_key=EXPERIENCE_AGENT.household_key,
        ),
        profile="internal",
        workspace_id=WORKSPACE_ID,
        skill=args.skill,
        inputs=json.loads(args.inputs),
    )
    print(json.dumps({"request": envelope.model_dump(mode="json")}, indent=2))
    return 0


def _skills(_: argparse.Namespace) -> int:
    for skill in load_skills().values():
        print(
            f"{skill.name:24} {skill.kind:11} {skill.build:8} "
            f"{', '.join(skill.tools) or '(reads the claims)'}"
        )
    return 0


def _doctor(args: argparse.Namespace) -> int:
    """Show what each plug-in point resolves to, and build each component once."""
    import os

    settings = _settings(args)
    print("settings (no secrets are read or shown)")
    for item in dataclasses.fields(settings):
        if item.name != "extra":
            print(f"  {item.name:22} {getattr(settings, item.name)}")
    print("keys present in the environment")
    for name in (
        "ANTHROPIC_API_KEY",
        "ANALYST_AGENT_LLM_GATEWAY_API_KEY",
        "LANGSMITH_API_KEY",
        "LANGSMITH_ENDPOINT",
    ):
        print(f"  {name:34} {'set' if os.environ.get(name) else 'not set'}")
    print(f"  tracing enabled                    {tracing.tracing_enabled()}")
    try:
        deps = build_demo_deps(settings)
        manifest = Gateway(deps).manifest
    except Exception as error:  # report, do not hide, a plug-in that fails to load
        print(f"\nFAILED to build the harness: {type(error).__name__}: {error}")
        return 1
    print("manifest")
    for key, value in manifest.model_dump().items():
        if not isinstance(value, dict):
            print(f"  {key:22} {value}")
    print("\nok: every component built. Run `analyst-agent demo` to send one request.")
    return 0


def _contracts(args: argparse.Namespace) -> int:
    """Print the draft wire contracts as JSON schema, to hand to the owning teams."""
    from .contracts import OptimizeResult, SimulateResult
    from .engines import ENGINE_CONTRACT_VERSION, OptimizeRequest, SimulateRequest
    from .llm_gateway import GATEWAY_CONTRACT_VERSION, GatewayRequest, GatewayResponse

    schemas = {
        "engines": {
            "contract_version": ENGINE_CONTRACT_VERSION,
            "optimize_request": OptimizeRequest.model_json_schema(),
            "optimize_response": OptimizeResult.model_json_schema(),
            "simulate_request": SimulateRequest.model_json_schema(),
            "simulate_response": SimulateResult.model_json_schema(),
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

    demo = commands.add_parser("demo", help="run a skill on the job-loss example")
    demo.add_argument("--skill", default="least_sacrifice_change")
    demo.add_argument("--inputs", default="{}", help="typed skill inputs as JSON")
    demo.add_argument(
        "--live",
        action="store_true",
        help="use the chat model (same as ANALYST_AGENT_POLICY=llm)",
    )
    demo.add_argument("--json", action="store_true", help="print the response envelope")
    demo.add_argument("--log", action="store_true", help="print the log records")
    demo.set_defaults(run=_demo)

    envelope = commands.add_parser(
        "envelope", help="print a sample graph input for LangGraph Studio"
    )
    envelope.add_argument("--skill", default="least_sacrifice_change")
    envelope.add_argument("--inputs", default="{}", help="typed skill inputs as JSON")
    envelope.set_defaults(run=_envelope)

    skills = commands.add_parser("skills", help="list the skills and the tools each one sees")
    skills.set_defaults(run=_skills)

    doctor = commands.add_parser(
        "doctor", help="show the configured model, engines, log and tracing, and build them"
    )
    doctor.add_argument("--live", action="store_true", help="check the model-backed policy")
    doctor.set_defaults(run=_doctor)

    contracts = commands.add_parser(
        "contracts", help="print the engine and LLM gateway wire contracts as JSON schema"
    )
    contracts.add_argument(
        "which", nargs="?", default="all", choices=["all", "engines", "llm_gateway"]
    )
    contracts.set_defaults(run=_contracts)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
