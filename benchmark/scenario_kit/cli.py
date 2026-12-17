"""Command line for the typed tools: ``python3 -B -m benchmark.scenario_kit <tool> [args]``.

Each tool in ``tools.TOOLS`` is a subcommand (``lint_definition`` may also be written
``lint-definition``). Arguments without a default are positional, in the function's order;
the others are options: ``--draws 40``, ``--work DIR``, a flag for a boolean that defaults to
false (``--overwrite``), ``--no-<name>`` for one that defaults to true (``--no-write``), and a
repeatable option for a list (``--drop LB:WS --drop LB:PM``, or ``--drop LB:WS,LB:PM``). An
option with an underscore may be written with a hyphen too (``--max-rounds 4``).
The result is printed as JSON; the exit status is 1 when its ``ok`` is false.

    python3 -B -m benchmark.scenario_kit lint_definition LB
    python3 -B -m benchmark.scenario_kit unpack LB
    python3 -B -m benchmark.scenario_kit measure LB/WS_P1.yaml --draws 40
    python3 -B -m benchmark.scenario_kit derive LB WS P3
    python3 -B -m benchmark.scenario_kit autotune EX WS --slots P2,P3 --max-rounds 8
    python3 -B -m benchmark.scenario_kit assemble LB --no-write
    python3 -B -m benchmark.scenario_kit assemble LB --drop LB:WS
"""

from __future__ import annotations

import argparse
import inspect
import json
import sys

from . import tools


def _summary(fn) -> str:
    doc = inspect.getdoc(fn) or ""
    return doc.split("\n\n")[0].replace("\n", " ")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python3 -B -m benchmark.scenario_kit",
        description="Typed scenario_kit tools; each prints its result as JSON.",
    )
    sub = ap.add_subparsers(dest="tool", required=True, metavar="TOOL")
    for name, fn in tools.TOOLS.items():
        aliases = [name.replace("_", "-")] if "_" in name else []
        p = sub.add_parser(name, aliases=aliases, help=_summary(fn), description=_summary(fn))
        p.set_defaults(fn=fn)
        for param in inspect.signature(fn).parameters.values():
            default = param.default
            if default is inspect.Parameter.empty:
                p.add_argument(param.name)
                continue
            names = [param.name] + ([param.name.replace("_", "-")] if "_" in param.name else [])
            if isinstance(default, bool):
                flags = [f"--{n}" if not default else f"--no-{n}" for n in names]
                action = "store_true" if not default else "store_false"
                p.add_argument(*flags, dest=param.name, action=action)
                continue
            flags = [f"--{n}" for n in names]
            if isinstance(default, int):
                p.add_argument(*flags, dest=param.name, type=int, default=default)
            elif "list" in str(param.annotation):
                # repeat it or separate with commas: --drop LB:WS --drop LB:PM, --drop LB:WS,LB:PM
                p.add_argument(*flags, dest=param.name, action="append", default=default)
            else:
                p.add_argument(*flags, dest=param.name, default=default)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = vars(parser().parse_args(argv))
    fn = args.pop("fn")
    args.pop("tool")
    result = fn(**args)
    print(json.dumps(result, indent=1))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
