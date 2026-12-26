"""Module 3: Programmatic Faithfulness Verifier Against VerifierContract."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import ClassVar

from owl2nl.analyzer import VerifierContract


@dataclass
class VerificationReport:
    """Result of checking a candidate NL string against a VerifierContract."""

    passed: bool
    missing_entities: list[str] = field(default_factory=list)
    missing_properties: list[str] = field(default_factory=list)
    cardinality_mismatches: list[str] = field(default_factory=list)
    missing_universals: list[str] = field(default_factory=list)
    missing_negations: list[str] = field(default_factory=list)
    lazy_phrases_found: list[str] = field(default_factory=list)

    @property
    def reasons(self) -> list[str]:
        """Collect human-readable failure reasons."""
        out: list[str] = []
        if self.missing_entities:
            out.append(f"missing entities: {', '.join(self.missing_entities)}")
        if self.missing_properties:
            out.append(f"missing properties: {', '.join(self.missing_properties)}")
        if self.cardinality_mismatches:
            out.append(f"cardinality mismatch: {', '.join(self.cardinality_mismatches)}")
        if self.missing_universals:
            out.append(f"missing universal markers for: {', '.join(self.missing_universals)}")
        if self.missing_negations:
            out.append(f"missing negation markers for: {', '.join(self.missing_negations)}")
        if self.lazy_phrases_found:
            out.append(f"banned lazy phrases: {', '.join(self.lazy_phrases_found)}")
        return out


class FaithfulnessVerifier:
    """Checks whether a verbalization satisfies every constraint in VerifierContract."""

    _OP_PHRASES: ClassVar[MappingProxyType[str, tuple[str, ...]]] = MappingProxyType(
        {
            ">=": ("at least", "minimum", "or more", ">="),
            "<=": ("at most", "maximum", "or fewer", "or less", "<="),
            "=": ("exactly", "equal to", "="),
        }
    )
    _UNIVERSAL_MARKERS: ClassVar[tuple[str, ...]] = ("only", "every", "all", "each")
    _NEGATION_MARKERS: ClassVar[tuple[str, ...]] = (
        "not ",
        "no ",
        "non-",
        "without ",
        "never ",
    )

    def verify(self, text: str, contract: VerifierContract) -> VerificationReport:
        """Verify `text` against `contract` and return a structured `VerificationReport`."""
        norm = " ".join(text.lower().split())

        missing_entities = sorted(
            ent for ent in contract.required_entities if ent.lower() not in norm
        )
        missing_properties = sorted(
            prop for prop in contract.required_properties if prop.lower() not in norm
        )

        cardinality_mismatches: list[str] = []
        for card in contract.cardinalities:
            prop = str(card.get("prop", ""))
            op = str(card.get("op", ">="))
            n = card.get("n")
            n_str = str(n)
            has_num = bool(re.search(rf"\b{re.escape(n_str)}\b", norm))
            phrases = self._OP_PHRASES.get(op, ())
            has_op = any(p in norm for p in phrases)
            if not (has_num and has_op):
                cardinality_mismatches.append(f"{prop} {op} {n}")

        missing_universals: list[str] = []
        if contract.universals and not any(m in norm for m in self._UNIVERSAL_MARKERS):
            for uni in contract.universals:
                missing_universals.append(str(uni.get("prop", "universal")))

        missing_negations: list[str] = []
        if contract.negations and not any(m in norm for m in self._NEGATION_MARKERS):
            for neg in contract.negations:
                missing_negations.append(str(neg.get("target", "negation")))

        lazy_found = [
            phrase for phrase in contract.banned_laziness if phrase.lower() in norm
        ]

        passed = not (
            missing_entities
            or missing_properties
            or cardinality_mismatches
            or missing_universals
            or missing_negations
            or lazy_found
        )

        return VerificationReport(
            passed=passed,
            missing_entities=missing_entities,
            missing_properties=missing_properties,
            cardinality_mismatches=cardinality_mismatches,
            missing_universals=missing_universals,
            missing_negations=missing_negations,
            lazy_phrases_found=lazy_found,
        )