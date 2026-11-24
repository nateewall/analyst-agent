"""A small command line for trying the scaffold: `analyst-agent demo`."""

import argparse
import json
import sys

from .agent import LLMPolicy, ScriptedPolicy
from .fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, job_loss_at_58
from .gateway import Gateway, SkillRequest
from .skills import load_skills


def _demo(args: argparse.Namespace) -> int:
    deps = job_loss_at_58(policy=LLMPolicy() if args.live else ScriptedPolicy())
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
        manifest=Gateway(job_loss_at_58()).manifest,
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="analyst-agent", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    demo = commands.add_parser("demo", help="run a skill on the job-loss example")
    demo.add_argument("--skill", default="least_sacrifice_change")
    demo.add_argument("--inputs", default="{}", help="typed skill inputs as JSON")
    demo.add_argument(
        "--live", action="store_true", help="use the chat model (needs ANTHROPIC_API_KEY)"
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

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
