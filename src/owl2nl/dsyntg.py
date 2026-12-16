"""Module 2 (Part A): Deep-Syntactic Node (DSyntNode) Representation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional


RelationType = Literal[
    "root",
    "conjunction",
    "disjunction",
    "negation",
    "some",
    "all",
    "has_value",
    "min_card",
    "max_card",
    "exact_card",
    "one_of",
    "self",
]


@dataclass
class DSyntNode:
    """Deep-syntactic node separating head/subject modifiers from restriction fillers.

    Attributes:
        label: Normalized lexical head or property label.
        pos: Coarse syntactic category (e.g., 'noun', 'verb', 'adj', 'clause').
        relation: Logical or syntactic role connecting this node to its parent.
        modifiers: Modifiers attached to this node (such as relative clauses) that
            must not leak into nested restriction fillers.
        filler: Target expression or entity node for property restrictions.
        cardinality: Optional numeric bound for min/max/exact cardinalities.
        is_plural: Whether this node itself is realized in plural form.
        is_negated: Whether this node is directly negated.
        is_human: Optional semantic flag scoped strictly to this node.
    """

    label: str
    pos: str = "noun"
    relation: RelationType = "root"
    modifiers: list[DSyntNode] = field(default_factory=list)
    filler: Optional[DSyntNode] = None
    cardinality: Optional[int] = None
    is_plural: bool = False
    is_negated: bool = False
    is_human: Optional[bool] = None

    def add_modifier(self, node: DSyntNode) -> None:
        """Attach a modifier to this node without mutating its filler."""
        self.modifiers.append(node)

    def set_filler(self, node: DSyntNode) -> None:
        """Set the restriction filler without overwriting existing modifiers."""
        self.filler = node

    def propagate_plurality_to_modifiers(self, plural: bool = True) -> None:
        """Propagate plural agreement to this node and its modifiers only."""
        self.is_plural = plural
        for mod in self.modifiers:
            mod.is_plural = plural

    def propagate_negation(self) -> None:
        """Toggle direct negation on this node while preserving filler scope."""
        self.is_negated = not self.is_negated