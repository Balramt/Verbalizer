"""Module 2 (Part B): OWL 2 Class Expression -> DSyntNode / English Realizer."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import owlapy.class_expression as ce

from owl2nl.analyzer import default_label_extractor
from owl2nl.dsyntg import DSyntNode


class SADDGGraphConverterV2:
    """Converts OWLAPY class expressions into DSyntNode trees and symbolic text."""

    def __init__(self, label_fn: Callable[[Any], str] = default_label_extractor) -> None:
        self.label_fn = label_fn

    def _clean_label(self, entity: Any) -> str:
        return self.label_fn(entity).lower().strip()

    def _prop_label(self, rest: Any) -> str:
        prop = rest.get_property() if hasattr(rest, "get_property") else rest.property
        return self._clean_label(prop)

    def _filler_expr(self, rest: Any) -> Any:
        for attr in ("get_filler", "get_value", "filler", "value", "owl_class_expression"):
            if hasattr(rest, attr):
                val = getattr(rest, attr)
                res = val() if callable(val) else val
                if res is not None:
                    return res
        return None

    def _cardinality_value(self, rest: Any) -> int:
        val = rest.get_cardinality() if hasattr(rest, "get_cardinality") else rest.cardinality
        return int(val() if callable(val) else val)

    def build_dsynt(self, expr: Any, relation: str = "root") -> DSyntNode:
        """Build a DSyntNode tree from an OWL 2 class expression."""
        if expr == ce.OWLThing:
            return DSyntNode(label="entity", pos="noun", relation=relation)  # type: ignore[arg-type]

        if expr == ce.OWLNothing:
            return DSyntNode(label="nothing", pos="noun", relation=relation, is_negated=True)  # type: ignore[arg-type]

        if isinstance(expr, ce.OWLClass):
            return DSyntNode(
                label=self._clean_label(expr),
                pos="noun",
                relation=relation,  # type: ignore[arg-type]
            )

        if isinstance(expr, ce.OWLObjectComplementOf):
            operand = expr.get_operand() if hasattr(expr, "get_operand") else expr.operand
            inner = self.build_dsynt(operand, relation=relation)
            inner.propagate_negation()
            return inner

        if isinstance(expr, ce.OWLObjectSomeValuesFrom):
            prop_node = DSyntNode(
                label=self._prop_label(expr),
                pos="verb",
                relation="some",
            )
            filler = self._filler_expr(expr)
            if filler is not None:
                prop_node.set_filler(self.build_dsynt(filler, relation="some"))
            return prop_node

        if isinstance(expr, ce.OWLObjectAllValuesFrom):
            prop_node = DSyntNode(
                label=self._prop_label(expr),
                pos="verb",
                relation="all",
            )
            filler = self._filler_expr(expr)
            if filler is not None:
                prop_node.set_filler(self.build_dsynt(filler, relation="all"))
            return prop_node

        if isinstance(
            expr,
            (
                ce.OWLObjectMinCardinality,
                ce.OWLObjectMaxCardinality,
                ce.OWLObjectExactCardinality,
            ),
        ):
            rel = (
                "min_card"
                if isinstance(expr, ce.OWLObjectMinCardinality)
                else "max_card"
                if isinstance(expr, ce.OWLObjectMaxCardinality)
                else "exact_card"
            )
            card_node = DSyntNode(
                label=self._prop_label(expr),
                pos="verb",
                relation=rel,  # type: ignore[arg-type]
                cardinality=self._cardinality_value(expr),
            )
            filler = self._filler_expr(expr)
            if filler is not None and filler != ce.OWLThing:
                card_node.set_filler(self.build_dsynt(filler, relation=rel))
            return card_node

        if isinstance(expr, ce.OWLObjectIntersectionOf):
            ops = list(expr.operands())
            classes = [op for op in ops if isinstance(op, ce.OWLClass)]
            others = [op for op in ops if not isinstance(op, ce.OWLClass)]

            head = (
                self.build_dsynt(classes[0], relation=relation)
                if classes
                else DSyntNode(label="entity", pos="noun", relation=relation)  # type: ignore[arg-type]
            )
            for extra_cls in classes[1:]:
                mod = DSyntNode(label=self._clean_label(extra_cls), pos="noun", relation="conjunction")
                head.add_modifier(mod)

            for other in others:
                head.add_modifier(self.build_dsynt(other, relation="conjunction"))

            if len(others) > 0:
                head.propagate_plurality_to_modifiers(plural=True)
            return head

        if isinstance(expr, ce.OWLObjectUnionOf):
            ops = [self.build_dsynt(op, relation="disjunction") for op in expr.operands()]
            node = DSyntNode(label="or", pos="clause", relation="disjunction")
            for op_node in ops:
                node.add_modifier(op_node)
            return node

        return DSyntNode(label=self._clean_label(expr), pos="noun", relation=relation)  # type: ignore[arg-type]

    def realize_node(self, node: DSyntNode) -> str:
        """Render a DSyntNode tree into a deterministic symbolic English phrase."""
        if node.relation == "disjunction":
            parts = [self.realize_node(m) for m in node.modifiers]
            text = " or ".join(parts)
            return f"not ({text})" if node.is_negated else text

        if node.relation == "some":
            filler_txt = self.realize_node(node.filler) if node.filler else "something"
            phrase = f"something that {node.label} {filler_txt}".strip()
            return f"not ({phrase})" if node.is_negated else phrase

        if node.relation == "all":
            filler_txt = f" {self.realize_node(node.filler)}" if node.filler else ""
            phrase = f"only {node.label}{filler_txt}".strip()
            return f"not ({phrase})" if node.is_negated else phrase

        if node.relation in {"min_card", "max_card", "exact_card"}:
            n = node.cardinality if node.cardinality is not None else 1
            bound_txt = (
                f"at least {n}"
                if node.relation == "min_card"
                else f"at most {n}"
                if node.relation == "max_card"
                else f"exactly {n}"
            )
            filler_txt = f" {self.realize_node(node.filler)}" if node.filler else ""
            phrase = f"{bound_txt} {node.label}{filler_txt}".strip()
            return f"not ({phrase})" if node.is_negated else phrase

        noun = node.label
        if node.is_negated and noun != "nothing":
            noun = f"non-{noun}"

        mod_clauses = [self.realize_node(m) for m in node.modifiers]
        if mod_clauses:
            return f"{noun} that {' and '.join(mod_clauses)}"
        return noun

    def verbalize(self, expr: Any) -> str:
        """Convert an OWL 2 class expression directly into a symbolic English phrase."""
        return self.realize_node(self.build_dsynt(expr))