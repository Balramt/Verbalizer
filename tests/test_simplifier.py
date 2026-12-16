from owlapy.class_expression import OWLClass, OWLObjectIntersectionOf
from owlapy.iri import IRI
from owl2nl.simplifier import ExpressionSimplifier


def test_duplicate_intersection_simplified():
    pizza = OWLClass(IRI.create("http://example.org/pizza#Pizza"))
    expr = OWLObjectIntersectionOf([pizza, pizza])

    simplifier = ExpressionSimplifier()
    result = simplifier.simplify(expr)

    assert isinstance(result, OWLClass)
    assert result == pizza