"""The replay study's settings, for the tests that compare the engine with figures made
under them.

The replay study (``benchmark/owl_replay``, rules revision 2026-12-06b) and MVP1 steps 1
to 3 ran Owl with the 2025 tax law ending in 2032 (scenario library 0) and held the
optimized plan's ordinary income to what Owl's last linear program charged (its
G_n + e_n). MVP1 steps 2 and 3 replayed the base plan by the study's B0 and a strategy
by V0h with MVP1 step 2b's HSA floor, the whole balance over the years left (rules
revision 2026-12-08). Since 2026-12-09 the engine assumes the law never expires
(library 1), holds the income to the exact ordinary income of the plan's own flows
(``income_target`` in `analyst_agent.engines.owl.replay.params.plan_inputs`), replays
the base plan by B0h and spends V0h's HSA down only beyond what later years' medical
costs will use (`analyst_agent.engines.owl.replay.variant_for`); since 2026-12-10 V0h's
top-up draws the HSA beyond the year's medical costs only after Roth. A test that compares
with a figure made the old way runs under `apply`, which restores all three for that
test only, so its figures stay the study's bit for bit. Nothing in the engine reads
this module.
"""

import dataclasses

from analyst_agent.counterfactual import Change, Scenario, ScenarioLibrary
from analyst_agent.engines.owl import market, replay
from analyst_agent.engines.owl.core import OwlCore
from analyst_agent.engines.owl.replay import rule

# Bound at import, before any test patches market.owl_library: `library` builds on it.
_engine_library = market.owl_library

LIBRARY_VERSION = "owl-placeholder-0"
OBBBA_EXPIRATION_YEAR = 2032.0
INCOME_TARGET = "owl"
# The rules revision MVP1 steps 2 and 3 replayed by: B0 for the base plan, and V0h with
# MVP1 step 2b's HSA floor for a strategy.
RULE_REVISION = "2026-12-08"
V0H_EVEN = dataclasses.replace(
    rule.V0H,
    name="V0h-even",
    label="V0h as of rules revision 2026-12-08: the HSA floor from 65 is its whole "
    "balance over the plan years left, and the top-up draws all of the HSA before Roth",
    hsa_spend_down="even",
    hsa_beyond_medical_after_roth=False,
)
# Library 0's tax scenario, which library 1 replaced with tax_cuts_expire.
_TAX_SCENARIO = Scenario(
    "tax_cuts_expire_early",
    "v0",
    "The 2025 tax law's lower rates end in 2028 instead of 2032",
    (Change("obbba_expiration_year", 2028.0),),
)


def library() -> ScenarioLibrary:
    """Scenario library 0, as the study ran it: the engine's library with the base law
    ending in 2032, and the tax scenario it had then (the lower rates ending in 2028)."""
    engine = _engine_library()
    assumptions = tuple(
        dataclasses.replace(a, base=OBBBA_EXPIRATION_YEAR)
        if a.name == "obbba_expiration_year"
        else a
        for a in engine.assumptions
    )
    scenarios = tuple(
        _TAX_SCENARIO if s.scenario_id == "tax_cuts_expire" else s for s in engine.scenarios
    )
    return ScenarioLibrary(
        version=LIBRARY_VERSION,
        assumptions=assumptions,
        scenarios=scenarios,
        base_draw_mode=engine.base_draw_mode,
        base_probability=engine.base_probability,
    )


def variant_for(plan):
    """The rule a plan was replayed by under rules revision 2026-12-08: B0 for the plan as
    it stands (``plan=None``), V0h with MVP1 step 2b's floor for a strategy."""
    return rule.B0 if plan is None else V0H_EVEN


def apply(monkeypatch) -> None:
    """Run the rest of a test under the study's settings, with pytest's ``monkeypatch``:
    every Owl case is built from library 0, every plan the engine solves is capped at
    Owl's charged ordinary income, and the replay picks a plan's rule as it did under
    rules revision 2026-12-08 (`variant_for`). A test that calls `replay.plan_inputs`
    itself passes ``income_target=OwlCore.income_target``, and one that names a plan's
    rule reads it from `replay.variant_for`."""
    monkeypatch.setattr(market, "owl_library", library)
    monkeypatch.setattr(OwlCore, "income_target", INCOME_TARGET)
    monkeypatch.setattr(replay, "variant_for", variant_for)


def settings_key() -> tuple[str, str, str]:
    """The settings in force: the library's version, the income target and the rules
    revision. A test's cache of solved plans, or of rows replayed from them, is keyed by
    it, so study and engine results never mix."""
    rules = RULE_REVISION if replay.variant_for is variant_for else replay.RULE_REVISION
    return market.owl_library().version, OwlCore.income_target, rules
