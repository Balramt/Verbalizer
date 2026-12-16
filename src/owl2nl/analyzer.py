"""Module 1 (Part B): AST Contract & Complexity Analyzer for OWL 2 Class Expressions."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Optional

import owlapy.class_expression as ce
from owlapy.owl_individual import OWLNamedIndividual

from owl2nl.simplifier import ExpressionSimplifier


def default_label_extractor(entity: Any) -> str:
    """Extract a readable label from an OWLAPY entity or IRI fallback."""
    if hasattr(entity, "iri") and hasattr(entity.iri, "as_str"):
        raw = entity.iri.as_str()
        fragment = raw.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
        spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", fragment)
        spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
        return spaced.replace("_", " ").strip()
    return str(entity).strip()


@dataclass
class VerifierContract:
    """Symbolic constraints extracted from an OWL 2 AST for faithfulness checks."""

    required_entities: set[str] = field(default_factory=set)
    required_properties: set[str] = field(default_factory=set)
    universals: list[dict[str, str]] = field(default_factory=list)
    cardinalities: list[dict[str, Any]] = field(default_factory=list)
    negations: list[dict[str, str]] = field(default_factory=list)
    banned_laziness: list[str] = field(
        default_factory=lambda: ["etc.", "etc", "and others", "and more", "and so on"]
    )


@dataclass
class ComplexityMetrics:
    """Structural complexity features used for routing and depth stratification."""

    max_depth: int = 0
    clause_count: int = 0
    quantifier_alternations: int = 0
    has_irregular_labels: bool = False


class ExpressionAnalyzer:
    """Extracts a simplified AST, VerifierContract, and ComplexityMetrics."""

    def __init__(
        self,
        simplifier: Optional[ExpressionSimplifier] = None,
        label_fn: Callable[[Any], str] = default_label_extractor,
    ) -> None:
        self.simplifier = simplifier or ExpressionSimplifier()
        self.label_fn = label_fn

    def _prop_label(self, rest: Any) -> str:
        prop = rest.get_property() if hasattr(rest, "get_property") else rest.property
        return self.label_fn(prop).lower().strip()

    def _filler(self, rest: Any) -> Any:
        for attr in ("get_filler", "get_value", "filler", "value"):
            if hasattr(rest, attr):
                val = getattr(rest, attr)
                return val() if callable(val) else val
        return None

    def analyze(
        self, expr: ce.OWLClassExpression
    ) -> tuple[ce.OWLClassExpression, VerifierContract, ComplexityMetrics]:
        """Simplify `expr` and extract its verification contract and complexity metrics."""
        c_simp = self.simplifier.simplify(expr)
        contract = VerifierContract()
        metrics = ComplexityMetrics()

        def _walk(node: Any, depth: int, last_quant: Optional[str]) -> None:
            metrics.max_depth = max(metrics.max_depth, depth)

            if isinstance(node, ce.OWLClass):
                if node == ce.OWLThing or node == ce.OWLNothing:
                    return
                lbl = self.label_fn(node).lower().strip()
                if lbl:
                    contract.required_entities.add(lbl)
                    if "_" in lbl or len(lbl.split()) > 6:
                        metrics.has_irregular_labels = True
                return

            if isinstance(node, OWLNamedIndividual):
                lbl = self.label_fn(node).lower().strip()
                if lbl:
                    contract.required_entities.add(lbl)
                return

            if isinstance(node, ce.OWLObjectOneOf):
                for ind in node.individuals():
                    lbl = self.label_fn(ind).lower().strip()
                    if lbl:
                        contract.required_entities.add(lbl)
                return

            if isinstance(node, (ce.OWLObjectIntersectionOf, ce.OWLObjectUnionOf)):
                ops = list(node.operands())
                metrics.clause_count += len(ops)
                for op in ops:
                    _walk(op, depth, last_quant)
                return

            if isinstance(node, ce.OWLObjectComplementOf):
                inner = node.get_operand()
                if hasattr(inner, "get_property") or hasattr(inner, "property"):
                    target = self._prop_label(inner)
                elif isinstance(inner, ce.OWLClass):
                    target = self.label_fn(inner).lower().strip()
                else:
                    target = "complex_clause"
                contract.negations.append({"target": target, "depth": str(depth)})
                _walk(inner, depth, last_quant)
                return

            if isinstance(node, (ce.OWLObjectSomeValuesFrom, ce.OWLObjectHasValue)):
                prop = self._prop_label(node)
                if prop:
                    contract.required_properties.add(prop)
                if last_quant == "ALL":
                    metrics.quantifier_alternations += 1
                _walk(self._filler(node), depth + 1, "EXISTS")
                return

            if isinstance(node, ce.OWLObjectAllValuesFrom):
                prop = self._prop_label(node)
                if prop:
                    contract.required_properties.add(prop)
                contract.universals.append({"prop": prop, "depth": str(depth)})
                if last_quant == "EXISTS":
                    metrics.quantifier_alternations += 1
                _walk(self._filler(node), depth + 1, "ALL")
                return

            if isinstance(
                node,
                (
                    ce.OWLObjectMinCardinality,
                    ce.OWLObjectMaxCardinality,
                    ce.OWLObjectExactCardinality,
                ),
            ):
                prop = self._prop_label(node)
                if prop:
                    contract.required_properties.add(prop)
                card = (
                    node.get_cardinality()
                    if hasattr(node, "get_cardinality")
                    else node.cardinality
                )
                op = (
                    ">="
                    if isinstance(node, ce.OWLObjectMinCardinality)
                    else "<="
                    if isinstance(node, ce.OWLObjectMaxCardinality)
                    else "="
                )
                contract.cardinalities.append({"prop": prop, "op": op, "n": card})
                _walk(self._filler(node), depth + 1, "CARD")
                return

        _walk(c_simp, depth=0, last_quant=None)
        return c_simp, contract, metrics