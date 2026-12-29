# Isolated Blind Model Trial — Order #22721 / Bid #93461

- **Model / Runner**: Antigravity Isolated Blind Subagent (Gemini series, `TypeName=self`, `Model=inherit`)
- **Subagent Session ID**: `42703787487451efa066012b367abb21`
- **Isolation Boundary**: Executed exclusively inside `/tmp/blind_trial_22721` containing ONLY `instruction.md`, `task.md`, and `starter/*` (zero access to `solution/`, `answer/`, `tests/`, `verify/`, `RUBRIC.md`, or `verify.py`).
- **Scoring Integrity**: Unedited candidate `trial/engine.py` evaluated verbatim via offline `--network=none` Docker image `b6-22721:latest` and host verifier.

---

# Engineering Notes — `browser-rtl-hit-testing-22721`

## Summary of Fixes in `starter/engine.py`

1. **RTL Horizontal Scroll Mapping & Scrollbar Gutters**
   - Inherited `direction` (`"ltr"` default at `root`, `"rtl"` when set) down the DOM tree independently of containing blocks.
   - Clamped `scrollbar_width` to `[0, max(0, width)]` and `scrollbar_height` to `[0, max(0, height)]`, placing vertical gutters on the **left** `[0, sb_w)` in RTL (`client_x = [sb_w, width)`) and on the **right** `[width - sb_w, width)` in LTR (`client_x = [0, width - sb_w)`), with horizontal gutters on the bottom `[height - sb_h, height)`.
   - Separated clipping (`overflow_x`/`overflow_y` in `{"hidden", "scroll", "auto", "clip"}`) from scrollability (`{"hidden", "scroll", "auto"}`), ensuring `"clip"` clips without scrolling and `"hidden"` honors programmatic scroll offsets.
   - Clamped LTR `scroll_left` to `[0, max_scroll_x]` (`scroll_origin_x = clamped_sl`) and RTL `scroll_left` to `[-max_scroll_x, 0]` (`scroll_origin_x = max_scroll_x + clamped_sl`), mapping local points to content space via `cx = (lx - client_x0) + scroll_origin_x`, `cy = (ly - client_y0) + scroll_origin_y`.
   - Clicking a scrollbar gutter hits the container itself while clipping descendants.

2. **Nested Overflow Clipping & CSS Containing Blocks**
   - Resolved containing blocks in a single iterative DOM pre-order pass (`static`/`relative` -> DOM parent; `absolute` -> nearest positioned or transformed strict ancestor, else `root`; `fixed` -> nearest transformed strict ancestor, else `None`/viewport).
   - Exploited the invariant that every containing block is either `None` or a strict DOM ancestor, so DOM pre-order is a topological order of the containing-block DAG. Each hit-test query evaluates all local and post-clip content coordinates in a single `O(N)` iterative pass without recursion, clipping in each ancestor's **local** coordinate space (preserving rotated/skewed/scaled clip regions and exact escape/trap behavior for `relative`, `absolute`, and `fixed` elements).

3. **2D Affine CSS Transforms & Exact Matrix Inversion**
   - Composed `translate`, `scale` (with `sy` defaulting to `sx`), clockwise screen-space `rotate`, `skew`, and `matrix` right-to-left (`M_T = M_1 * ... * M_k`) around `transform_origin` (defaulting to `[width / 2, height / 2]`), forming `M_local_to_cb = T(x, y) * T(ox, oy) * M_T * T(-ox, -oy)`.
   - Analytically inverted non-singular matrices (including reflections with negative determinant like `scale(-1, 1)`), while treating non-finite matrices, `|det| <= 1e-12`, and `skew` angles with `|cos(angle)| <= 1e-12` as singular (unhittable for self and CB descendants, while remaining in `paint_order`).
   - Validated all transform operations and payload fields strictly, raising `HitTestError` on malformed inputs and never mutating caller input.

4. **CSS 2.1 Appendix E Stacking Contexts, `pointer_events`, and `visibility`**
   - Implemented exact bottom-to-top stacking-context painting (`root`, positioned `z_index != None`, `opacity < 1.0`, `len(transform) > 0`, `isolation == "isolate"`), ignoring `z_index` on `position: "static"`, sorting `z < 0` and `z > 0` child SCs by `(z, dom_order)`, painting Layer 6 (`z == 0` SCs and positioned non-SC pseudo-stacking contexts whose positioned/SC descendants still participate in the parent SC's layers).
   - Hit-tested in exact reverse `paint_order` (`elementsFromPoint` semantics), respecting inherited `pointer_events` and `visibility` with descendant recovery (`"auto"` / `"visible"`), `opacity == 0.0` hittability, `display == "none"` subtree pruning, zero-area rejection, `-0.0` normalization, and half-open `[lo, hi)` boundary ownership with `EPS = 1e-9`.

## Verification
- `python3 -m unittest test_base.py -v` inside `/tmp/blind_trial_22721/starter`: **8/8 PASS**.
- `python3 -m unittest /tmp/blind_trial_22721/test_self.py -v`: **28/28 PASS** (including all 5 canonical Bid #93461 queries, RTL gutters/clamping/inheritance, per-axis overflow & `clip`, rotated local clipping, CB escape/trap rules, negative-scale & singular transforms, CSS 2.1 Appendix E pseudo-stacking contexts, `pointer_events`/`visibility` recovery, validation errors, immutability, determinism, 100 active randomized nested RTL+transform round-trip checks, and a 401-node deep-tree test).
- `python3 engine.py sample.json`: verified clean JSON CLI output.
