# Reference Fix Notes — Order #22721 / Bid #93461 (`browser-rtl-hit-testing-22721`)

## Root Causes Fixed

1. **RTL Horizontal Scroll Mapping & Scrollbar Gutters**:
   - Resolved inherited `direction` (`"ltr"` / `"rtl"`), per-axis `overflow_x` / `overflow_y`, and `scrollbar_width` / `scrollbar_height` gutters (`client_x0 = scrollbar_width` on the left in RTL vs right in LTR).
   - Distinguished clipping (`hidden`, `scroll`, `auto`, `clip`) from scrollability (`hidden`, `scroll`, `auto`).
   - Implemented CSSOM View RTL negative `scroll_left` clamping in `[-max_scroll_x, 0.0]` and right-aligned content origin `scroll_origin_x = max_scroll_x + clamped_scroll_left`.
2. **Nested Overflow Clipping & Containing Block Chains**:
   - Resolved CSS 2.1 + CSS Transforms Level 1 containing-block chains (`static`/`relative` -> DOM parent; `absolute` -> nearest positioned or transformed ancestor or `root`; `fixed` -> nearest transformed ancestor or viewport).
   - Evaluated every containing-block ancestor's `overflow` clip in that ancestor's own transformed local coordinate frame, ensuring `z_index`-promoted `relative` children stay clipped while `absolute`/`fixed` children properly escape non-containing-block static overflow ancestors (unless trapped by a transformed ancestor).
3. **2D Affine CSS Transforms & Exact Matrix Inversion**:
   - Implemented right-to-left CSS matrix composition (`M_1 * M_2 * ... * M_k`) for `translate`, `scale`, `rotate`, `skew`, and general 6-element `matrix` around `transform_origin` (default `(width / 2, height / 2)`).
   - Computed exact analytic 2D affine inverses and rejected singular / non-finite matrices (`|det| <= 1e-12`, including `scale(0, ...)`, `skew(45, 45)`, `skew(90, 0)`, and rank-deficient matrices) for the node and its containing-block descendants.
4. **CSS 2.1 Appendix E Stacking Contexts, `pointer_events`, and `visibility`**:
   - Replaced naive DOM pre-order traversal with full CSS 2.1 Appendix E paint order: stacking contexts created by `root`, positioned `z_index != None`, `opacity < 1.0`, non-empty `transform`, and `isolation == "isolate"`; 7-layer ordering with negative/positive `z_index` buckets, Layer 6 positioned pseudo-stacking contexts, static `z_index` non-applicability, and DOM-order tie breaking.
   - Tested all rendered elements in exact reverse paint order so `hit_chain` matches `elementsFromPoint` semantics, while inheriting `pointer_events` and `visibility` cleanly so `"auto"` / `"visible"` descendants remain hittable beneath `"none"` / `"hidden"` ancestors.
