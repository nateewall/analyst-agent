"""The prototype's benchmark set: specs whose records are all retired, on Owl."""

import pytest

from benchmark.ranges.retirees import retiree_specs, scope

# Fewer draws than the default keep the test quick; each spec's draws are seeded.
DRAWS = 40

RETIREE_SPECS = [
    "BR-7",
    *(f"BU-{n}" for n in (1, 2, 3, 4, 5)),
    *(f"IV-{n}" for n in (1, 2, 3, 4, 5, 7)),
    *(f"SR-{n}" for n in (1, 2, 3, 4, 5, 7)),
]


def test_the_retiree_specs_are_income_valley_shortfall_and_bracket_usage():
    assert retiree_specs(DRAWS) == RETIREE_SPECS


@pytest.mark.parametrize("spec", ["IV-8", "BU-8", "SR-8"])
def test_a_data_gap_spec_is_out(spec):
    assert "data gap" in scope(spec, DRAWS).reason


@pytest.mark.parametrize("spec", ["CU-1", "TC-1", "CC-2", "RP-1", "RM-1", "EA-1", "BR-1"])
def test_a_spec_with_working_years_is_out(spec):
    assert "still working" in scope(spec, DRAWS).reason


def test_a_retired_spec_with_an_inherited_ira_is_out_on_owl():
    assert "inherited IRA" in scope("IN-7", DRAWS).reason
