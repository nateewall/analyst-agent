"""The MVP1 benchmark set: the records must be the ones the replay study ran. Needs no
Owl, so it runs in a default install."""

import json
from pathlib import Path

import pytest

from benchmark.mvp1 import records

STUDY = Path(__file__).resolve().parent.parent / "owl_replay"
DRAWS = 8  # the study ran r0 to r7 of each spec


def _study_records() -> dict[str, dict]:
    single = json.loads((STUDY / "broad" / "cases" / "manifest.json").read_text())
    married = json.loads((STUDY / "married" / "map" / "married_draws.json").read_text())
    found = {c["id"]: c["record"] for c in single["cases"] if c["source_kind"] == "record"}
    found.update({r["id"]: r["record"] for r in married["records"]})
    return found


# the records -------------------------------------------------------------------------


def test_the_set_is_the_18_retiree_specs_six_single_and_twelve_married():
    assert len(records.SPECS) == 18
    assert len(records.SINGLE_SPECS) == 6 and len(records.MARRIED_SPECS) == 12
    for spec in records.SINGLE_SPECS:
        assert records.record(f"{spec}_r0")["filing_status"] in ("single", "widowed")
    for spec in records.MARRIED_SPECS:
        assert records.record(f"{spec}_r0")["filing_status"] == "married"


def test_records_are_the_ones_the_study_ran():
    study = _study_records()
    ours = records.record_ids(DRAWS)
    assert len(ours) == 144 and set(ours) <= set(study)
    for rid in ours:
        assert records.record(rid) == study[rid], rid


def test_a_record_is_the_same_however_many_are_drawn():
    assert records.draw("IV-1", 3) == records.draw("IV-1", 40)[:3]
    with pytest.raises(KeyError, match="not one of the MVP1 specs"):
        records.draw("IV-6", 1)
    with pytest.raises(KeyError, match="record id"):
        records.record("IV-1")
