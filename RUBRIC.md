# Scoring Rubric — `browser-rtl-hit-testing-22721` (Order #22721 / Bid #93461)

100% executable via `tests/runner.py`, `tests/weights.json`, and `verify.py`, covering **Code Quality (25%)**, **Test Quality (35%)**, **Modification Scope (20%)**, and **Code Style (20%)** plus 9 hard blocking criteria (`BLOCKING.md`).

| Dimension | Weight | Executable Check | Pass Threshold |
| :--- | ---: | :--- | :--- |
| **1. Code Quality** | **25%** | AST audit (`evaluate_code_quality`): stdlib-only imports, zero bare `except:`, zero cheat literals, modular transform-composition & clip decomposition (`>= 7` functions), zero stray debug prints | `>= 0.80` (reference: `1.00`) |
| **2. Test Quality & Functional Correctness** | **35%** | 8/8 baseline smoke + **45/45** hidden hit-testing scenarios (`core` 20 [55%], `edge` 19 [35%], `legacy` 6 [10%]) audited by independent forward screen-space polygon & exact-rational oracle (`tests/oracle.py`) + **10/10** fault-control mutants (`tests/mutation.json`, covering `scroll_sign_flip`, `double_scaling`, `wrong_occlusion`, plus 7 more) + determinism & input immutability | 45/45 PASS, 8/8 baseline PASS, 0 blockers, 10/10 mutants killed |
| **3. Modification Scope** | **20%** | Unified diff & workspace scope check (`evaluate_modification_scope`): single target `engine.py`, zero judge/harness tampering, non-empty patch vs `starter/engine.py`, bounded line count (`<= 1200`), preserved `ElementNode`, `HitTestError`, `parse_node`, and `run(payload)` interface | `1.00` required |
| **4. Code Style & Standards** | **20%** | AST + lexical PEP 8 audit (`evaluate_code_style`): zero tabs, zero trailing whitespace, max line length `<= 140`, module docstring, zero unused imports, `from __future__ import annotations` | `>= 0.80` (reference: `1.00`) |

```bash
python3 verify.py --all --report-out evidence/report.json
bash tests/test.sh solution
```
