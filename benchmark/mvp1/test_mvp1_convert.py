"""The MVP1 converter: every record must become the Owl case the replay study built
from it, so the study's results carry over. The records themselves are checked in
test_mvp1_records.py, which needs no Owl."""

import copy
import importlib
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pytest

from benchmark.mvp1 import records

pytest.importorskip("owlplanner")

from analyst_agent.contracts import PlanDocument  # noqa: E402
from analyst_agent.engines import CannotRepresent  # noqa: E402
from analyst_agent.engines.owl import clock  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from benchmark.mvp1.convert import (  # noqa: E402
    CONVERTER_VERSION,
    ConvertRefused,
    record_to_plan,
)

STUDY = Path(__file__).resolve().parent.parent / "owl_replay"
DRAWS = 8  # the study ran r0 to r7 of each spec


@contextmanager
def _study_converters():
    """The study's two converters, imported from their folder as the study ran them
    (they import each other by bare module name)."""
    folder = str(STUDY / "married" / "cases")
    saved = {name: sys.modules.pop(name, None) for name in ("convert", "convert_married")}
    sys.path.insert(0, folder)
    try:
        yield importlib.import_module("convert"), importlib.import_module("convert_married")
    finally:
        sys.path.remove(folder)
        for name, module in saved.items():
            sys.modules.pop(name, None)
            if module is not None:
                sys.modules[name] = module


# the converter -----------------------------------------------------------------------


def _case_only(plan: PlanDocument) -> dict:
    case = copy.deepcopy(dict(plan.body["case"]))
    case.pop("case_name"), case.pop("description")
    return case


def test_the_converter_builds_the_study_case_for_every_record():
    with _study_converters() as (single, married):
        for rid in records.record_ids(DRAWS):
            rec = records.record(rid)
            ours = record_to_plan(rec, rid, spec=records.split_id(rid)[0]).plan
            if rec["filing_status"] == "married":
                theirs, _ = married.record_to_doc_married(rec, rid)
            else:
                theirs, _ = single.record_to_doc(rec, rid)
            assert _case_only(ours) == _case_only(theirs), rid


def test_the_plan_carries_its_source_and_the_need_in_the_records_terms():
    rec = records.record("IV-1_r3")
    converted = record_to_plan(rec, "IV-1_r3", spec="IV-1")
    source = converted.plan.body["source"]
    assert source == {
        "kind": "benchmark_record",
        "record_id": "IV-1_r3",
        "spec": "IV-1",
        "filing_status": "married",
        "mapping": "M1",
        "converter": CONVERTER_VERSION,
        "as_of_year": 2026,
        "need_record": round(rec["expenses"] + rec["health_expenses"], 2),
        "need_medicare_offset": round(2 * converted.mapping["medicare_base_annual"], 2),
    }
    need_k = converted.plan.body["case"]["solver_options"]["netSpending"]
    assert need_k * 1000 == pytest.approx(source["need_record"] - source["need_medicare_offset"])
    with clock.pinned(date(2026, 12, 6)):  # the date the records are as of
        OwlCase.from_document(converted.plan)  # the adapter accepts it


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"balance_pre": None}, "data gap"),
        ({"retirement_year": 2026}, "still working"),
        ({"contribution_roth": 6000}, "contributions"),
        ({"inherited_ira_balance": 1}, "inherited IRA"),
        ({"basis_balance": 1}, "basis"),
        ({"ss_age": 61.5}, "claiming age"),
        ({"target_asset_mix": 8}, "target_asset_mix"),
        ({"state": "XX"}, "unknown to Owl"),
        ({"planning_year": 2026}, "planning_year"),
        ({"balance_roth": -1}, "negative"),
        ({"spouse_birth_year": None}, "married with no spouse_birth_year"),
        ({"spouse_salary_share": 1.5}, "spouse_salary_share"),
        ({"filing_status": "single"}, "with a spouse"),
        ({"expenses": 1000, "health_expenses": 0}, "not positive"),
    ],
)
def test_records_outside_the_plan_are_refused_with_the_reason(change, reason):
    rec = records.record("IV-1_r0") | change
    with pytest.raises(ConvertRefused, match=reason):
        record_to_plan(rec, "IV-1_r0")


def test_the_adapter_refuses_a_record_whose_money_is_from_another_year():
    plan = record_to_plan(records.record("BU-1_r0"), "BU-1_r0").plan
    with clock.pinned(date(2027, 3, 1)):
        with pytest.raises(CannotRepresent, match="as of 2026"):
            OwlCase.from_document(plan)
    body = dict(plan.body) | {"source": {"as_of_year": "2026"}}
    with pytest.raises(CannotRepresent, match="as_of_year"):
        OwlCase.from_document(plan.model_copy(update={"body": body}))
    body = dict(plan.body) | {"notes": {}}
    with pytest.raises(CannotRepresent, match="the body holds"):
        OwlCase.from_document(plan.model_copy(update={"body": body}))
