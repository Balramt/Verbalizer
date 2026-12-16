from owlapy.class_expression import (
    OWLClass,
    OWLObjectAllValuesFrom,
    OWLObjectIntersectionOf,
    OWLObjectMinCardinality,
    OWLObjectSomeValuesFrom,
)
from owlapy.iri import IRI
from owlapy.owl_property import OWLObjectProperty

from owl2nl.analyzer import ExpressionAnalyzer


def test_contract_and_metrics_extraction():
    person = OWLClass(IRI.create("http://ex.org#Person"))
    paper = OWLClass(IRI.create("http://ex.org#Paper"))
    dept = OWLClass(IRI.create("http://ex.org#CSDepartment"))
    topic = OWLClass(IRI.create("http://ex.org#Topic"))

    authored = OWLObjectProperty(IRI.create("http://ex.org#authored"))
    works_in = OWLObjectProperty(IRI.create("http://ex.org#worksIn"))
    researches = OWLObjectProperty(IRI.create("http://ex.org#researches"))

    expr = OWLObjectIntersectionOf(
        [
            person,
            OWLObjectMinCardinality(2, authored, paper),
            OWLObjectAllValuesFrom(works_in, dept),
            OWLObjectSomeValuesFrom(researches, topic),
        ]
    )

    analyzer = ExpressionAnalyzer()
    _, contract, metrics = analyzer.analyze(expr)

    assert {"person", "paper", "cs department", "topic"}.issubset(contract.required_entities)
    assert {"authored", "works in", "researches"}.issubset(contract.required_properties)
    assert len(contract.cardinalities) == 1
    assert contract.cardinalities[0]["n"] == 2
    assert len(contract.universals) == 1
    assert metrics.max_depth == 1