"""Generic OWL evaluation runner: simplifier -> analyzer -> saddg_v2 -> planner -> verifier."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from owlapy.owl_axiom import OWLEquivalentClassesAxiom, OWLSubClassOfAxiom
from owlapy.owl_ontology import RDFLibOntology

from owl2nl.analyzer import ExpressionAnalyzer
from owl2nl.planner import VerbalizationPlanner
from owl2nl.saddg_v2 import SADDGGraphConverterV2
from owl2nl.simplifier import ExpressionSimplifier
from owl2nl.verifier import FaithfulnessVerifier


def _load_rdf_ontology(owl_path: Path) -> RDFLibOntology:
    """Load an OWL file into RDFLibOntology using its filesystem path."""
    resolved = str(owl_path.resolve())
    return RDFLibOntology(resolved)


def _iter_tbox_axioms(ontology: RDFLibOntology) -> list[Any]:
    """Collect TBox axioms across minor owlapy versions."""
    if hasattr(ontology, "get_tbox_axioms"):
        return list(ontology.get_tbox_axioms())
    axioms: list[Any] = []
    if hasattr(ontology, "get_axioms"):
        for ax_type in (OWLSubClassOfAxiom, OWLEquivalentClassesAxiom):
            try:
                axioms.extend(ontology.get_axioms(ax_type))
            except TypeError:
                pass
    return axioms


def load_ontology_expressions(owl_path: Path) -> list[tuple[str, str, Any]]:
    """Extract (source_class, axiom_kind, class_expression) tuples from an OWL file."""
    ontology = _load_rdf_ontology(owl_path)
    items: list[tuple[str, str, Any]] = []

    for ax in _iter_tbox_axioms(ontology):
        if isinstance(ax, OWLSubClassOfAxiom):
            sub_expr = ax.get_sub_class()
            super_expr = ax.get_super_class()
            sub_name = getattr(sub_expr, "remainder", None) or str(sub_expr)
            if super_expr is not None:
                items.append((sub_name, "SubClassOf", super_expr))
        elif isinstance(ax, OWLEquivalentClassesAxiom):
            exprs = list(ax.class_expressions())
            for i, expr in enumerate(exprs):
                expr_name = getattr(expr, "remainder", None) or str(expr)
                for other in exprs:
                    if other != expr:
                        items.append((expr_name, "EquivalentClass", other))
                if i == 0 and len(exprs) == 1:
                    items.append((expr_name, "EquivalentClass", expr))

    return items


def run_evaluation(owl_path: Path, out_dir: Path, stem: str | None = None) -> list[dict[str, Any]]:
    """Evaluate the symbolic front-end + verifier on any OWL ontology."""
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset_stem = stem or owl_path.stem

    simplifier = ExpressionSimplifier()
    analyzer = ExpressionAnalyzer()
    converter = SADDGGraphConverterV2()
    planner = VerbalizationPlanner()
    verifier = FaithfulnessVerifier()

    rows: list[dict[str, Any]] = []
    for source_class, kind, raw_expr in load_ontology_expressions(owl_path):
        simplified = simplifier.simplify(raw_expr)
        _, contract, metrics = analyzer.analyze(simplified)

        dsynt_root = converter.build_dsynt(simplified)
        plan = planner.plan(dsynt_root)
        draft_text = converter.verbalize(simplified)
        report = verifier.verify(draft_text, contract)

        rows.append(
            {
                "dataset": dataset_stem,
                "source_class": source_class,
                "axiom_kind": kind,
                "expr_str": str(simplified),
                "symbolic_draft": draft_text,
                "verifier_passed": report.passed,
                "failure_reasons": " | ".join(report.reasons),
                "max_depth": metrics.max_depth,
                "clause_count": metrics.clause_count,
                "plan_max_modifier_depth": plan.max_modifier_depth,
                "plan_has_disjunction": plan.has_disjunction,
                "plan_has_negation": plan.has_negation,
                "contract_cardinalities": len(contract.cardinalities),
                "contract_universals": len(contract.universals),
                "contract_negations": len(contract.negations),
            }
        )

    json_path = out_dir / f"{dataset_stem}_eval.json"
    csv_path = out_dir / f"{dataset_stem}_eval.csv"

    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    if rows:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    total = len(rows)
    passed = sum(1 for r in rows if r["verifier_passed"])
    pass_rate = (passed / total * 100) if total else 0.0
    print(f"[{dataset_stem}] items={total} | pass={passed}/{total} ({pass_rate:.1f}%)")
    print(f"Saved: {json_path} and {csv_path}")
    return rows


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Evaluate OWL2NL symbolic pipeline on an OWL file.")
    parser.add_argument(
        "--ontology",
        type=Path,
        default=repo_root / "data" / "koala.owl",
        help="Path to input OWL ontology (default: data/koala.owl)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=repo_root / "results" / "symbolic",
        help="Directory for JSON/CSV outputs (default: results/symbolic/)",
    )
    parser.add_argument(
        "--name",
        type=str,
        default=None,
        help="Optional output prefix (defaults to input filename stem)",
    )
    args = parser.parse_args()
    run_evaluation(args.ontology, args.out_dir, stem=args.name)


if __name__ == "__main__":
    main()