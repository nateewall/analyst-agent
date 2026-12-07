"""Run replay cells of the married pilot grid (grid_married.py sets) in a pool of worker processes, holding the
CPU lock for the whole run, through replay_phase.work (run_cell.cell writes every cell; cases.date pinned to
2026-12-06 in each worker; every setup must come from the cache). Resumable: a cell whose JSON exists is
skipped, except (pilot run) a VM4 cell whose threshold rule id differs from rules/run_cell.IRMAA_GUARD_RULE (or
whose status is not a finished one): it is moved aside to <name>.stale.json and re-run. No rule here calls
Owl or any optimizer.

usage: replay_married.py <set>[,<set>...] [--workers 4] [--cases a,b] [--banks mc100,s1001x1000]
                         [--variants V0,VM1] [--log PATH] [--no-lock]
  sets: m1, single_version, side_e1, side_vm, s2, s2_dir, s2_60, s1, xmax167 (grid_married.REPLAY_SETS)
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402
import grid_married as gm  # noqa: E402
import replay_phase  # noqa: E402

FINISHED = ("ok", "owl_failed", "excluded", "unsupported", "skipped")


def vm4_rule():
    """(pilot run) The current VM4 threshold rule id (rules/run_cell.IRMAA_GUARD_RULE, a string literal), read
    from the source so the driver process does not import Owl before forking."""
    import ast

    with open(os.path.join(grid.RULES, "run_cell.py")) as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "IRMAA_GUARD_RULE" for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError("IRMAA_GUARD_RULE not found in run_cell.py")


def stale(path, variant, rule):
    """(pilot run) Whether an existing VM4 cell must be re-run: another (or no) threshold rule id, an unreadable
    file, or a status that is not a finished one. The caller moves it aside to <path>.stale.json."""
    try:
        with open(path) as f:
            c = json.load(f)
    except (OSError, ValueError):
        return True
    if c.get("status") not in FINISHED:
        return True
    return variant == "VM4" and c.get("status") == "ok" and c.get("irmaa_guard_rule") != rule


def _arg(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv else None


def jobs_for_sets(sets, cases_=None, banks=None, variants=None):
    rule = vm4_rule()
    cells = []
    for s in sets:
        cells += gm.replay_cells(s)
    groups = {}
    for c in cells:
        case, p, sc, b, v = c
        if cases_ and case not in cases_:
            continue
        if banks and b not in banks:
            continue
        if variants and v not in variants:
            continue
        path = grid.replay_path(*c)
        if os.path.exists(path):
            if v != "VM4" or not stale(path, v, rule):  # only VM4 cells are read (the others: the file exists)
                continue
            os.replace(path, path[:-5] + ".stale.json")
            grid.log(f"married replay: {os.path.relpath(path, grid.REPLAY_OUT)} is stale (VM4 rule id or status); "
                     f"moved aside, re-run")
        g = groups.setdefault((case, sc, b), [])
        if (p, v) not in g:
            g.append((p, v))
    jobs = [(case, sc, b, pv) for (case, sc, b), pv in groups.items()]
    # big bank first (longest jobs), then by scenario order, cases interleaved
    jobs.sort(key=lambda j: (j[2] != grid.BANK_BIG, grid.SCENARIOS.index(j[1])))
    return jobs


def main(argv):
    sets = argv[0].split(",")
    for s in sets:
        assert s in gm.REPLAY_SETS, f"unknown set {s!r}; one of {list(gm.REPLAY_SETS)}"
    if _arg(argv, "--log"):
        grid.LOG = _arg(argv, "--log")
    cases_ = set(_arg(argv, "--cases").split(",")) if _arg(argv, "--cases") else None
    banks = set(_arg(argv, "--banks").split(",")) if _arg(argv, "--banks") else None
    variants = set(_arg(argv, "--variants").split(",")) if _arg(argv, "--variants") else None
    jobs = jobs_for_sets(sets, cases_, banks, variants)
    replay_phase.jobs_for = lambda phase, c, b: jobs
    rest = [a for a in argv[1:] if a in ("--no-lock",)]
    if "--workers" in argv:
        rest += ["--workers", _arg(argv, "--workers")]
    grid.log(f"married replay: sets {','.join(sets)}; {sum(len(j[3]) for j in jobs)} cells missing in {len(jobs)} jobs")
    return replay_phase.main([f"sets:{','.join(sets)}"] + rest + ["--cases", "-", "--banks", "-"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
