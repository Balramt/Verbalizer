"""Unit tests for Module 2A (DSyntNode)."""

from owl2nl.dsyntg import DSyntNode


def test_modifiers_and_filler_stay_separated():
    head = DSyntNode(label="person", pos="noun", relation="root")
    rel_clause = DSyntNode(label="works in", pos="verb", relation="all")
    filler = DSyntNode(label="cs department", pos="noun", relation="all")

    rel_clause.set_filler(filler)
    head.add_modifier(rel_clause)

    assert len(head.modifiers) == 1
    assert head.modifiers[0] is rel_clause
    assert head.filler is None
    assert rel_clause.filler is filler


def test_plurality_does_not_leak_into_filler():
    head = DSyntNode(label="author", pos="noun", relation="root")
    writes = DSyntNode(label="authored", pos="verb", relation="some")
    paper = DSyntNode(label="paper", pos="noun", relation="some", is_plural=False)

    writes.set_filler(paper)
    head.add_modifier(writes)
    head.propagate_plurality_to_modifiers(plural=True)

    assert head.is_plural is True
    assert head.modifiers[0].is_plural is True
    assert paper.is_plural is False


def test_negation_toggle():
    node = DSyntNode(label="rejected paper", pos="noun", relation="some")
    assert node.is_negated is False

    node.propagate_negation()
    assert node.is_negated is True

    node.propagate_negation()
    assert node.is_negated is False