"""Skill contracts: eleven skills, eight required things each, and the tool mapping."""

from analyst_agent.skills import INPUT_MODELS, load_skills, validate_skills
from analyst_agent.tools import TOOLS

# The skill-to-tool mapping from the spec's Skills table.
TOOLS_BY_SKILL = {
    "data_gap_report": ("get_scope", "get_data_gaps"),
    "plan_evaluator": ("evaluate_plan",),
    "explain_engine_result": ("get_version", "build_report"),
    "preset_what_ifs": ("get_scope", "edit_model"),
    "compare_two_strategies": ("get_version", "build_report"),
    "comparable_strategies": ("get_sensitivities", "edit_model"),
    "rule_of_thumb_check": ("get_rules", "edit_model"),
    "least_sacrifice_change": ("rank_levers", "get_sensitivities", "edit_model"),
    "deliver_a_result": (),
    "respond_to_a_challenge": (),
    "handle_a_preference": ("get_scope", "edit_model", "get_version"),
}


def test_there_are_eleven_skills_eight_for_analysis_and_three_for_delivery():
    skills = load_skills()
    assert set(skills) == set(TOOLS_BY_SKILL)
    delivery = {n for n, s in skills.items() if s.kind in ("delivery", "return_path")}
    assert len(delivery) == 3 and len(skills) - len(delivery) == 8


def test_each_skill_sees_only_the_tools_the_spec_lists():
    skills = load_skills()
    assert {name: skill.tools for name, skill in skills.items()} == TOOLS_BY_SKILL
    validate_skills(skills, set(TOOLS))


def test_no_skill_sees_a_harness_tool():
    harness_only = {n for n, s in TOOLS.items() if s.caller == "harness"}
    for skill in load_skills().values():
        assert not harness_only & set(skill.tools)


def test_every_skill_file_states_the_eight_things():
    for skill in load_skills().values():
        assert skill.purpose and skill.steps  # 1
        assert skill.profiles  # 2
        assert skill.inputs in INPUT_MODELS  # 3
        assert skill.returns  # 4
        assert isinstance(skill.tools, tuple)  # 5
        assert skill.must and skill.never and skill.failure_replies  # 6
        assert skill.tests  # 7
        assert skill.version and skill.owner  # 8


def test_the_return_path_skills_are_planned_not_built():
    skills = load_skills()
    planned = {n for n, s in skills.items() if s.build == "planned"}
    assert planned == {"respond_to_a_challenge", "handle_a_preference"}
