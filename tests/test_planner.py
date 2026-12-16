"""Unit tests for Module 2C (VerbalizationPlanner)."""

from owl2nl.dsyntg import DSyntNode
from owl2nl.planner import VerbalizationPlanner


def test_planner_cleans_all_filler_relation_and_measures_depth():
    head = DSyntNode(label="person", pos="noun", relation="root")
    all_node = DSyntNode(label="works in", pos="verb", relation="all")
    filler = DSyntNode(label="department", pos="noun", relation="all")
    all_node.set_filler(filler)
    head.add_modifier(all_node)

    planner = VerbalizationPlanner()
    plan = planner.plan(head)

    assert plan.root.modifiers[0].filler is not None
    assert plan.root.modifiers[0].filler.relation == "root"
    assert plan.max_modifier_depth == 2
    assert plan.has_disjunction is False
    assert plan.has_negation is False


def test_planner_detects_negation_and_disjunction():
    disj = DSyntNode(label="or", pos="clause", relation="disjunction")
    left = DSyntNode(label="accepted paper", pos="noun", relation="disjunction")
    right = DSyntNode(label="rejected paper", pos="noun", relation="disjunction", is_negated=True)
    disj.add_modifier(left)
    disj.add_modifier(right)

    planner = VerbalizationPlanner()
    plan = planner.plan(disj)

    assert plan.has_disjunction is True
    assert plan.has_negation is True