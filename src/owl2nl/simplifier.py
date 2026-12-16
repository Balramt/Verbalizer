"""Module 1 (Part A): Algebraic & Optional TBox Pre-Simplifier for OWL 2 Class Expressions."""

import logging
from typing import Optional

import owlapy.class_expression as ce
from owlapy.utils import simplify_class_expression

logger = logging.getLogger(__name__)


class ExpressionSimplifier:
    """Domain-independent pre-verbalization simplifier.

    Applies algebraic reduction on the OWLAPY AST and optional TBox-aware
    superclass pruning when an ontology is provided.
    """

    def __init__(self, ontology: Optional[object] = None) -> None:
        self.ontology = ontology

    def _prune_subsumed_conjuncts(
        self, operands: list[ce.OWLClassExpression]
    ) -> list[ce.OWLClassExpression]:
        """Remove atomic superclasses when a narrower subclass is present in the conjunction."""
        if self.ontology is None or not hasattr(self.ontology, "sub_classes"):
            return operands

        atomic_classes = [op for op in operands if isinstance(op, ce.OWLClass)]
        if len(atomic_classes) < 2:
            return operands

        redundant_ids: set[int] = set()
        for super_cls in atomic_classes:
            try:
                sub_exprs = list(self.ontology.sub_classes(super_cls, direct=False))
            except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
                logger.debug("Skipping subclass lookup for %s: %s", super_cls, exc)
                continue
            for other_cls in atomic_classes:
                if other_cls != super_cls and other_cls in sub_exprs:
                    redundant_ids.add(id(super_cls))

        if not redundant_ids:
            return operands

        kept = [op for op in operands if id(op) not in redundant_ids]
        return kept if kept else operands

    def simplify(self, expr: ce.OWLClassExpression) -> ce.OWLClassExpression:
        """Simplify an OWL 2 class expression deterministically without altering semantics."""
        simplified = simplify_class_expression(expr)

        if isinstance(simplified, ce.OWLObjectIntersectionOf):
            ops = list(simplified.operands())
            pruned = self._prune_subsumed_conjuncts(ops)
            if len(pruned) != len(ops):
                if len(pruned) == 1:
                    return simplify_class_expression(pruned[0])
                return simplify_class_expression(ce.OWLObjectIntersectionOf(pruned))

        return simplified