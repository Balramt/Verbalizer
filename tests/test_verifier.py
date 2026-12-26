"""Unit tests for Module 3 (FaithfulnessVerifier)."""

from owlapy.class_expression import (
    OWLClass,
    OWLObjectAllValuesFrom,
    OWLObjectComplementOf,
    OWLObjectIntersectionOf,
    OWLObjectMinCardinality,
    OWLObjectSomeValuesFrom,
)
from owlapy.iri import IRI
from owlapy.owl_property import OWLObjectProperty

from owl2nl.analyzer import ExpressionAnalyzer
from owl2nl.saddg_v2 import SADDGGraphConverterV2
from owl2nl.verifier import FaithfulnessVerifier


def test_verifier_passes_valid_symbolic_verbalization():
    person = OWLClass(IRI.create("http://ex.org#Person"))
    paper = OWLClass(IRI.create("http://ex.org#Paper"))
    dept = OWLClass(IRI.create("http://ex.org#Department"))
    authored = OWLObjectProperty(IRI.create("http://ex.org#authored"))
    works_in = OWLObjectProperty(IRI.create("http://ex.org#worksIn"))

    expr = OWLObjectIntersectionOf(
        [
            person,
            OWLObjectMinCardinality(2, authored, paper),
            OWLObjectAllValuesFrom(works_in, dept),
        ]
    )

    _, contract, _ = ExpressionAnalyzer().analyze(expr)
    text = SADDGGraphConverterV2().verbalize(expr)
    report = FaithfulnessVerifier().verify(text, contract)

    assert report.passed is True
    assert report.reasons == []


def test_verifier_catches_dropped_cardinality_and_lazy_phrase():
    person = OWLClass(IRI.create("http://ex.org#Person"))
    paper = OWLClass(IRI.create("http://ex.org#Paper"))
    authored = OWLObjectProperty(IRI.create("http://ex.org#authored"))

    expr = OWLObjectIntersectionOf(
        [
            person,
            OWLObjectMinCardinality(3, authored, paper),
        ]
    )

    _, contract, _ = ExpressionAnalyzer().analyze(expr)
    bad_text = "A person who authored paper, etc."
    report = FaithfulnessVerifier().verify(bad_text, contract)

    assert report.passed is False
    assert len(report.cardinality_mismatches) == 1
    assert "etc." in report.lazy_phrases_found


def test_verifier_catches_missing_negation():
    rejected = OWLClass(IRI.create("http://ex.org#RejectedPaper"))
    reviews = OWLObjectProperty(IRI.create("http://ex.org#reviews"))
    expr = OWLObjectSomeValuesFrom(reviews, OWLObjectComplementOf(rejected))

    _, contract, _ = ExpressionAnalyzer().analyze(expr)
    flipped_text = "Something that reviews rejected paper"
    report = FaithfulnessVerifier().verify(flipped_text, contract)

    assert report.passed is False
    assert len(report.missing_negations) == 1