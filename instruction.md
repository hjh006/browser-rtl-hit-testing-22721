# Instruction — `browser-rtl-hit-testing-22721`

Fix all browser-engine RTL nested hit-testing defects in `/workspace/engine.py` per `task.md`, preserving `ElementNode`, `HitTestError`, `parse_node`, `run(payload) -> dict`, the CLI interface, and all 8 baseline tests:

1. **RTL Horizontal Scroll Mapping & Scrollbar Gutters**:
   - Inherit `direction` (`"ltr"` default, `"rtl"` when set) down the DOM tree.
   - Reserve `scrollbar_width` on the **left** `[0, sb_w)` in RTL (`client_x0 = sb_w, client_x1 = width`) and on the **right** `[width - sb_w, width)` in LTR (`client_x0 = 0, client_x1 = width - sb_w`), and `scrollbar_height` at the bottom `[height - sb_h, height)`.
   - For scrollable axes (`overflow_x`/`overflow_y` in `{"hidden", "scroll", "auto"}`, excluding `"visible"` and `"clip"`): clamp LTR `scroll_left` to `[0, max_scroll_x]` with `scroll_origin_x = clamped_sl`, and clamp RTL `scroll_left` to `[-max_scroll_x, 0]` with right-aligned origin **`scroll_origin_x = max_scroll_x + clamped_sl`**. Map local `(lx, ly)` to content space via `cx = (lx - client_x0) + scroll_origin_x`, `cy = (ly - client_y0) + scroll_origin_y`.
2. **Nested Overflow Clipping & CSS Containing Blocks**:
   - Clip descendants in each clipping containing-block ancestor's **local** coordinate space when `overflow_x`/`overflow_y` is in `{"hidden", "scroll", "auto", "clip"}`.
   - Resolve containing blocks per CSS 2.1 + CSS Transforms Level 1 (`static`/`relative` -> DOM parent; `absolute` -> nearest positioned or transformed ancestor or `root`; `fixed` -> nearest transformed ancestor or viewport). `relative` elements with `z_index` remain clipped by ancestor overflow; `absolute`/`fixed` escape intermediate non-CB static clips unless trapped by a transformed ancestor.
3. **2D Affine CSS Transforms & Exact Matrix Inversion**:
   - Compose `transform` operations (`translate`, `scale`, `rotate`, `skew`, `matrix`) right-to-left (`M = M_1 * M_2 * ... * M_k`) around `transform_origin` (default `[width / 2, height / 2]`), invert analytically, handle negative scale (`scale(-1, 1)`), and reject singular / non-finite matrices (`|det| <= 1e-12`, `skew(90, ...)`).
   - Correctly solve the canonical nested scenario: clickable target inside an outer RTL scroll container and an inner translated + scaled scroll container with an occluding layer, returning both target node (`hit_id` / `hit_chain`) and exact `(local_x, local_y)`.
4. **CSS 2.1 Appendix E Stacking Contexts, `pointer_events`, and `visibility`**:
   - Build exact CSS 2.1 Appendix E bottom-to-top `paint_order` (stacking contexts from `root`, positioned `z_index != None`, `opacity < 1.0`, non-empty `transform`, `isolation == "isolate"`; ignore `z_index` on `position: "static"`; support Layer 6 positioned pseudo-stacking contexts).
   - Hit-test in exact reverse `paint_order` to produce `hit_chain` (`elementsFromPoint` order), honoring inherited `pointer_events` (`"none"` skipped, `"auto"` descendants hittable), `visibility` (`"hidden"` skipped, `"visible"` descendants hittable), `opacity: 0.0` hittability, `display: "none"` subtree removal, zero-area rejection, and half-open `[lo, hi)` shared boundary ownership.

Verify via `python3 -m unittest test_base.py -v` and `python3 engine.py sample.json`. Use Python 3.12 standard library only and modify only `engine.py`.
