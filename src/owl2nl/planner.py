"""Module 2 (Part C): Deep-Syntactic Tree Planner & Normalizer."""

from __future__ import annotations

from dataclasses import dataclass

from owl2nl.dsyntg import DSyntNode


@dataclass
class VerbalizationPlan:
    """Planned DSyntNode root along with nesting/clause metadata."""

    root: DSyntNode
    max_modifier_depth: int
    has_disjunction: bool
    has_negation: bool


class VerbalizationPlanner:
    """Normalizes DSyntNode trees so fillers keep clean roles and deep clauses stay structured."""

    def plan(self, node: DSyntNode) -> VerbalizationPlan:
        """Normalize a DSyntNode tree in-place/cloned-safe and return a plan."""
        planned_root = self._normalize_node(node, parent_plural=node.is_plural)
        max_depth = self._measure_depth(planned_root)
        has_disj = self._has_relation(planned_root, "disjunction")
        has_neg = self._has_negation(planned_root)
        return VerbalizationPlan(
            root=planned_root,
            max_modifier_depth=max_depth,
            has_disjunction=has_disj,
            has_negation=has_neg,
        )

    def _normalize_node(self, node: DSyntNode, parent_plural: bool) -> DSyntNode:
        """Normalize node attributes so restriction fillers never inherit outer 'all' or parent plurality."""
        is_restriction = node.relation in {"some", "all", "min_card", "max_card", "exact_card"}
        effective_plural = node.is_plural if is_restriction else (node.is_plural or parent_plural)

        normalized_mods = [
            self._normalize_node(mod, parent_plural=effective_plural)
            for mod in node.modifiers
        ]

        normalized_filler = None
        if node.filler is not None:
            filler_rel = "root" if node.filler.relation == "all" else node.filler.relation
            filler_copy = DSyntNode(
                label=node.filler.label,
                pos=node.filler.pos,
                relation=filler_rel,  # type: ignore[arg-type]
                modifiers=list(node.filler.modifiers),
                filler=node.filler.filler,
                cardinality=node.filler.cardinality,
                is_plural=node.filler.is_plural,
                is_negated=node.filler.is_negated,
                is_human=node.filler.is_human,
            )
            normalized_filler = self._normalize_node(filler_copy, parent_plural=filler_copy.is_plural)

        return DSyntNode(
            label=node.label,
            pos=node.pos,
            relation=node.relation,
            modifiers=normalized_mods,
            filler=normalized_filler,
            cardinality=node.cardinality,
            is_plural=effective_plural,
            is_negated=node.is_negated,
            is_human=node.is_human,
        )

    def _measure_depth(self, node: DSyntNode, current: int = 0) -> int:
        depths = [current]
        for mod in node.modifiers:
            depths.append(self._measure_depth(mod, current + 1))
        if node.filler is not None:
            depths.append(self._measure_depth(node.filler, current + 1))
        return max(depths)

    def _has_relation(self, node: DSyntNode, target_rel: str) -> bool:
        if node.relation == target_rel:
            return True
        if any(self._has_relation(m, target_rel) for m in node.modifiers):
            return True
        if node.filler is not None and self._has_relation(node.filler, target_rel):
            return True
        return False

    def _has_negation(self, node: DSyntNode) -> bool:
        if node.is_negated:
            return True
        if any(self._has_negation(m) for m in node.modifiers):
            return True
        if node.filler is not None and self._has_negation(node.filler):
            return True
        return False