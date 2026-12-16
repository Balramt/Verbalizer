"""Unit tests for Module 2B (SADDGGraphConverterV2)."""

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

from owl2nl.saddg_v2 import SADDGGraphConverterV2


def test_verbalize_intersection_and_restrictions():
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

    converter = SADDGGraphConverterV2()
    text = converter.verbalize(expr)

    assert "person" in text
    assert "at least 2 authored" in text
    assert "paper" in text
    assert "only works in" in text
    assert "department" in text


def test_negation_preserves_filler():
    rejected = OWLClass(IRI.create("http://ex.org#RejectedPaper"))
    reviews = OWLObjectProperty(IRI.create("http://ex.org#reviews"))
    expr = OWLObjectSomeValuesFrom(reviews, OWLObjectComplementOf(rejected))

    converter = SADDGGraphConverterV2()
    text = converter.verbalize(expr)

    assert "reviews" in text
    assert "rejected paper" in text