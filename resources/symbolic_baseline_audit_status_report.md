# OWL2NL Verbalizer — Symbolic Baseline Audit & Status Report

**Status:** Symbolic `v0-raw` baseline audited and halted (no structural edits to `src/owl2nl/`) to prioritize the **Pure LLM baseline test** requested by the supervisor.  
**Purpose:** Self-contained snapshot of datasets, empirical results, root-cause failure modes, and data limitations for future context and handoff.

---

## 1. Repository & Pipeline State

- **Active environment:** `conda activate owl2nl` (Python 3.11)
- **Core symbolic pipeline (`src/owl2nl/`):**
  1. `simplifier.py` — Simplifies raw OWL class expressions
  2. `analyzer.py` — Computes structural metrics (`max_depth`, `clause_count`) and extracts the faithfulness contract
  3. `saddg_v2.py` — Builds the DSynt tree representation
  4. `planner.py` — Linearizes the DSynt tree into a symbolic draft
  5. `verifier.py` — `FaithfulnessVerifier` checks contract preservation against the draft
- **Evaluation harness:** `src/evaluations/run_eval.py` (CLI flags: `--ontology`, `--out-dir`, `--name`)
- **Version control:** Existing modules kept untouched at the current baseline (`git tag symbolic-v0-raw`) so before/after comparisons remain apples-to-apples.
- **Deferred step:** LLM Rewriter (Step 6) is paused until the Pure LLM baseline experiment is evaluated.

---

## 2. Downloaded Datasets (10 Ontologies in `data/`)

| Dataset | File Size | Source / Benchmark Role | Load Status in `run_eval.py` |
| :--- | ---: | :--- | :--- |
| `koala.owl` | 8.7 KB | Stanford Protégé classic; LD2NL literature reference | Loaded (29 rows) |
| `sample_family.owl` | 948 B | Local sample ontology | Loaded, **0 rows** (no TBox class expressions extracted) |
| `AfricanWildlifeOntology1.owl` | 24 KB | `CQ2SPARQLOWL/Dataset` (Keet 2019 tutorial ontology) | **Failed to load** (`owlapy` `ValueError`: `xml:base#Apple` missing `/`) |
| `food.rdf` | 45 KB | W3C OWL Guide (imported by `wine.rdf`) | Loaded (104 rows) |
| `wine.rdf` | 77 KB | W3C OWL Guide (heavy `HasValue` & `OneOf` usage) | Loaded (126 rows) |
| `UNIV-BENCH-OWL2DL.owl` | 119 KB | OWL2Bench (ISWC 2020 / CORE-LLM-Bench 2026) | Loaded (164 rows) |
| `family-benchmark_rich_background.owl` | 172 KB | DICE Ontolearn `KGs.zip` | Loaded (27 rows — all `depth = 0`) |
| `pizza.owl` | 236 KB | `owlcs/pizza-ontology` (gold standard for `∃`, `∀`, `⊔`, `¬`) | Loaded (289 rows) |
| `mutagenesis.owl` | 5.9 MB | DICE Ontolearn `KGs.zip` | Loaded (82 rows — all `depth = 0`) |
| `carcinogenesis.owl` | 9.6 MB | DICE Ontolearn `KGs.zip` | Loaded (138 rows — all `depth = 0`) |

**Additional files unpacked to `/tmp/owl_sources/LPs/`:** DICE Ontolearn `LPs.zip` (e.g., `LPs/Family/lps_difficult.json`).

---

## 3. Symbolic v0 Empirical Audit Results (`results/symbolic/*_eval.json`)

| Dataset | Total (`TOT`) | Atomic (`D=0`) | Complex (`D>=1`) | Max Depth (`MAXD`) | Raw Verifier Pass | Raw `owlapy` Leaks (`LEAK`) | False OK (`F_OK`) | Clean `D>=1` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `UNIV-BENCH-OWL2DL` | 164 | 149 | 15 | 1 | 161 (98.2%) | 3 | 1 | **14 / 15** |
| `carcinogenesis` | 138 | 138 | 0 | 0 | 138 (100.0%) | 0 | 0 | 0 / 0 |
| `family-benchmark_rich_background` | 27 | 27 | 0 | 0 | 27 (100.0%) | 0 | 0 | 0 / 0 |
| `food` | 104 | 37 | 67 | 2 | 45 (43.3%) | 61 | 2 | **6 / 67** |
| `koala` | 29 | 19 | 10 | 1 | 26 (89.7%) | 8 | 5 | **4 / 10** |
| `mutagenesis` | 82 | 82 | 0 | 0 | 82 (100.0%) | 0 | 0 | 0 / 0 |
| `pizza` | 289 | 103 | 186 | 2 | 257 (88.9%) | 6 | 1 | **156 / 186** |
| `sample_family` | 0 | 0 | 0 | 0 | 0 (0.0%) | 0 | 0 | 0 / 0 |
| `wine` | 126 | 15 | 111 | 1 | 51 (40.5%) | 93 | 18 | **18 / 111** |
| **Total (9 loaded)** | **959** | **570 (59.4%)** | **389 (40.6%)** | **2** | **787 (82.1%)** | **171** | **27** | **198 / 389 (50.9%)** |

> **Headline takeaway:** The raw pass rate (**82.1%**) is heavily inflated by **570 atomic `depth = 0` rows** (59.4% of all items) and **27 Verifier false positives (`F_OK`)** where raw Python object strings slipped through as `PASS`. On actual complex axioms (`D>=1`), **198 / 389 (50.9%)** passed cleanly without leaking `owlapy` `repr()` text.

---

## 4. Exact Symbolic Root-Cause Map (4 Narrow Gaps)

1. **Missing `HasValue` & `OneOf` Handlers (171 leaked rows, 27 `F_OK`):**
   - `OWLObjectHasValue` (135 rows) and `OWLObjectOneOf` (32 rows) drive almost every raw leak, dragging `OWLNamedIndividual` (167) and `OWLObjectProperty` (136) into the output string.
   - Rare constructor leaks (1–3 rows each): `OWLDataHasValue` (2), `OWLDataOneOf` (1), `OWLDataSomeValuesFrom` (1), `OWLObjectHasSelf` (1), plus nested `OWLLiteral` / `OWLDataProperty` / `OWLDatatype` (3 each).
2. **`OWLObjectUnionOf` Blank Operands (26 of 27 non-leak `pizza.owl` failures):**
   - Unions emit `" or "` separators while dropping every operand inside them (e.g., `American`: `"only has topping  or  or "`; `Country`: `"domain concept that  or  or  or  or "`).
3. **Nested Modifier Drop (1 `pizza.owl` failure):**
   - `SpicyPizzaEquivalent` (`d=2, c=4`): dropped the inner `hasSpiciness` property and `Hot` concept (`"pizza that something that has topping something that pizza topping something"`). Successfully caught by `FaithfulnessVerifier`.
4. **Verifier Blind Spot & Planner Stutter:**
   - **Verifier:** Needs a hard regex guard against raw `owl(?:object|data|named|class|literal|datatype)[a-z]*\(|iri\(|frozenset\(` strings to eliminate all 27 `F_OK` false positives.
   - **Planner:** Repeats `"something"` in `OWLObjectSomeValuesFrom` and `"only"` in `OWLObjectAllValuesFrom` (`"something that has habitat something that dry eucalypt forest something"`, `"only has children only female"`).
   - **Harness / Tokenizer quirks:** `run_eval.py` emits reverse `EquivalentClass` rows (6 trivial rows in `koala`), skips `DisjointWith` axioms, and splits CamelCase into `"ph d"` / `"with3 daughters"`.

---

## 5. Data & Benchmark Limitations for the Pure LLM Evaluation

- **Ontolearn `LPs` files have no DL expressions:** Inspecting `/tmp/owl_sources/LPs/Family/lps_difficult.json` confirmed it has 7 keys (`Aunt`, `Cousin`, `Grandgranddaughter`, `Grandgrandfather`, `Grandgrandmother`, `Grandgrandson`, `Uncle`), each containing only `positive_examples` and `negative_examples` instance lists—**not** target OWL/DL class expressions. They cannot be fed directly into verbalization without first running a concept learner (e.g., Ontolearn).
- **Real TBox depth ceiling is `max_depth = 2`:** Across all 9 loaded ontologies, only `pizza` and `food` reach depth 2. Three ontologies (`carcinogenesis`, `mutagenesis`, `family-benchmark_rich_background`) have **0** complex TBox axioms (`D>=1 = 0`).
- **Implication for the LLM test:** Evaluating a Pure LLM *only* on real TBox axioms will not adequately stress-test deep quantifier scope (`∀` + `¬` + `≥ n` at `depth 3–4`), which is where pure LLMs are most likely to drop logic or hallucinate.

---

## 6. Recommended Plan for Next Steps

### Phase A: Pure LLM Baseline (Supervisor Priority — Next Task)
Build a standalone script `src/evaluations/run_llm_eval.py` that **reuses** the unmodified `Analyzer` + `FaithfulnessVerifier` as the automated grader on two tiers:
1. **Tier 1 — Real Complex TBox Axioms (`depth 1–2`, 389 items):** All `D>=1` expressions from `pizza`, `wine`, `food`, `UNIV-BENCH-OWL2DL`, and `koala` (covers real `HasValue`, `OneOf`, `UnionOf`, cardinalities, and `SpicyPizzaEquivalent`).
2. **Tier 2 — Controlled Deep Stress Suite (`depth 2–4`, ~40–60 synthetic items):** Programmatically constructed with `owlapy` using Pizza/Family vocabulary, combining `∀`, `∃`, `¬`, `⊔`, `⊓`, and cardinalities (`≥ n`, `≤ n`, `= n`).

### Phase B: Symbolic Baseline & Go/No-Go Decision
- Compare the Pure LLM against:
  1. **LD2NL / OWL2NL** (literature reference on `koala.owl`, 41 axioms)
  2. **Direct / Flat AST Verbalizer** (lightweight internal ablation, no Simplifier / SADDG v2)
- **If the Pure LLM drops logic or hallucinates on complex/nested expressions:** Resume the 4 targeted symbolic fixes (`HasValue`/`OneOf`, `UnionOf`, nested modifier drop, Verifier leak guard + Planner stutter) and connect the **Symbolic Anchor + Verifier-Gated LLM Rewriter (Step 6)**.
- **If the Pure LLM is already reliable on deep axioms:** Pivot to a leaner **Pure LLM + AST Faithfulness Verifier** generate-and-verify loop.

---

## 7. Quick Verification Commands

```bash
# Re-run symbolic baseline summary on results/symbolic/*_eval.json
python - <<'EOF'
import glob, json, re
leak_pat = re.compile(r'owl(?:object|data|named|class|literal|datatype)[a-z]*\(|iri\(|frozenset\(')
for path in sorted(glob.glob("results/symbolic/*_eval.json")):
    rows = json.load(open(path))
    d1 = [r for r in rows if (r.get("max_depth") or 0) >= 1]
    clean_d1 = sum(1 for r in d1 if r.get("verifier_passed") and not leak_pat.search((r.get("symbolic_draft") or "").lower()))
    print(f"{path:<55} total={len(rows):>3}  clean_D1+={clean_d1}/{len(d1)}")
EOF
```