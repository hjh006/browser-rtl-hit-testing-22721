# 修复 RTL 嵌套元素命中测试坐标：滚动、裁剪、变换与堆叠（Order #22721 / Bid #93461）

## Overview

You are given a deterministic Python 3.12 browser-engine hit-testing module (`starter/engine.py`) that passes all 8 baseline LTR smoke tests (`starter/test_base.py`), but fails when hit testing involves:
1. RTL horizontal scroll containers (`direction: "rtl"` with CSSOM negative `scroll_left` and left-side vertical scrollbar gutters),
2. Nested ancestor `overflow` / `overflow_x` / `overflow_y` clipping in ancestor local coordinates and CSS containing-block rules,
3. 2D affine CSS transforms (`translate`, `scale`, `rotate`, `skew`, `matrix`, `transform_origin`) requiring exact matrix inversion and singular-matrix rejection, and
4. CSS 2.1 Appendix E stacking contexts, reverse paint-order hit testing, `pointer_events` / `visibility` descendant recovery, zero-area rejection, and shared boundary ownership.

Fix all defects in **`engine.py`** using **Python 3.12 standard library only** while preserving `ElementNode`, `HitTestError`, `parse_node`, `run(payload: dict) -> dict`, the CLI entrypoint, and all 8 baseline tests.

---

## Input / Output Contract

### Input `payload: dict`
- `viewport` (optional `dict | None`): `{"width": float, "height": float}`. If provided, any query point `(qx, qy)` outside `[0, width) × [0, height)` (or when `width <= 0` or `height <= 0`) hits nothing (`hit_id = None`, `local_x = None`, `local_y = None`, `hit_chain = []`).
- `root` (required `dict`): root DOM element box; missing or non-dict raises `HitTestError`.
- `queries` (`list[dict]`): list of `{"id": str?, "x": float, "y": float}` (default `id = f"q{index}"`).

### Element Node Schema
Each node dict in the `root` tree has:
- `id`: unique string identifier.
- `x`, `y`: floats (default `0.0`) — border-box origin in the containing block's **content coordinate space** (or viewport space if containing block is `None`).
- `width`, `height`: floats (default `0.0`) — local border-box dimensions. Zero-area boxes (`width <= 0` or `height <= 0`) are never hittable.
- `direction`: `"ltr"` | `"rtl"` | omitted/`null` (inherits from DOM parent; defaults to `"ltr"` at `root`).
- `overflow`: `"visible"` (default) | `"hidden"` | `"scroll"` | `"auto"` | `"clip"`.
- `overflow_x`, `overflow_y`: optional per-axis overrides (default to `overflow`).
- `scroll_width`, `scroll_height`: optional floats (default to `client_w`, `client_h`; clamped below by `max(client_w, scroll_width)` and `max(client_h, scroll_height)`).
- `scroll_left`, `scroll_top`: floats (default `0.0`).
- `scrollbar_width`, `scrollbar_height`: non-negative floats (default `0.0`) — layout-resolved vertical and horizontal scrollbar gutter sizes, clamped to `[0, width]` and `[0, height]`.
- `position`: `"static"` (default) | `"relative"` | `"absolute"` | `"fixed"`.
- `z_index`: `int | None` (default `None`). **Only takes effect when `position != "static"`**.
- `opacity`: float (default `1.0`). Note: `opacity == 0.0` still receives pointer events and still creates a stacking context.
- `isolation`: `"auto"` (default) | `"isolate"`.
- `transform`: optional list of transform operation dicts (default `[]`). An empty list `[]` or `null` means `transform: none` (does NOT establish a stacking context or containing block); any non-empty list establishes BOTH a stacking context and a containing block for all descendants.
  - `{"type": "translate", "tx": float, "ty": float}`
  - `{"type": "scale", "sx": float, "sy": float?}` (`sy` defaults to `sx`)
  - `{"type": "rotate", "deg": float}` (clockwise degrees in +X right / +Y down screen space)
  - `{"type": "skew", "ax": float, "ay": float}` (degrees; `cos(angle) == 0` is singular)
  - `{"type": "matrix", "values": [a, b, c, d, e, f]}`
  - Unsupported `type` or malformed `values` raises `HitTestError`.
- `transform_origin`: optional `[ox, oy]` local pixel coordinates; defaults to `[width / 2.0, height / 2.0]` (CSS `50% 50%`).
- `pointer_events`: `"auto"` | `"none"` | omitted/`null` (inherits from DOM parent; defaults to `"auto"` at `root`).
- `visibility`: `"visible"` | `"hidden"` | omitted/`null` (inherits from DOM parent; defaults to `"visible"` at `root`).
- `display`: `"block"` (default) | `"none"`. `display: "none"` removes the element and its **entire DOM subtree** from `paint_order` and hit testing regardless of descendant properties.
- `children`: optional list of child node dicts.

### Output `dict`
```json
{
  "status": "ok",
  "paint_order": ["root", "..."],
  "results": [
    {
      "query_id": "q1",
      "x": 125.0,
      "y": 62.5,
      "hit_id": "target_btn",
      "local_x": 40.0,
      "local_y": 25.0,
      "hit_chain": ["target_btn", "inner_scaled", "outer_rtl", "root"]
    }
  ]
}
```
- `paint_order`: all non-`display: "none"` element IDs in exact bottom-to-top CSS 2.1 Appendix E paint order.
- `hit_chain`: all hit-testable elements matching `(x, y)` in **top-to-bottom reverse paint order** (`elementsFromPoint` semantics).
- `hit_id`: `hit_chain[0]` if non-empty, else `null`.
- `local_x`, `local_y`: hit coordinates in `hit_id`'s local border-box space rounded to 4 decimal places (`-0.0` normalized to `0.0`), or `null` when `hit_id` is `null`.
- `run(payload)` MUST NOT mutate the caller's `payload` and MUST be 100% deterministic.

---

## Exact Mathematical Specification

### 1. Half-Open Box & Shared Boundary Ownership
Every hit box and clip interval is **half-open** `[lo, hi)` (with `EPS = 1e-9` tolerance against floating-point noise):
- An interval `[lo, hi)` contains `v` iff `(hi - lo) > EPS` and `(lo - EPS) <= v < (hi - EPS)`.
- Adjacent boxes `[0, 50)` and `[50, 100)` share boundary `x = 50.0`: `50.0` belongs **exclusively** to `[50, 100)` (never both, never neither).
- Zero-area boxes (`width <= 0` or `height <= 0`) and zero-width/height client clip boxes never contain any point.

### 2. Client Box, Scrollbar Gutter & RTL Horizontal Scroll Mapping
For element `E` with resolved `effective_direction` (`"ltr"` or `"rtl"`), `sb_w = min(max(0, width), max(0, scrollbar_width))`, `sb_h = min(max(0, height), max(0, scrollbar_height))`:
- **Vertical scrollbar gutter placement**:
  - **LTR**: right side `[width - sb_w, width)` -> client X range is `[client_x0, client_x1) = [0.0, width - sb_w)`.
  - **RTL**: **left side** `[0.0, sb_w)` -> client X range is `[client_x0, client_x1) = [sb_w, width)`.
- **Horizontal scrollbar gutter**: bottom `[height - sb_h, height)` -> client Y range is `[client_y0, client_y1) = [0.0, height - sb_h)`.
- `client_w = max(0.0, client_x1 - client_x0)`, `client_h = max(0.0, client_y1 - client_y0)`.
- **Clipping vs Scrollability**:
  - `clips_x = eff_overflow_x in {"hidden", "scroll", "auto", "clip"}` (analogously `clips_y`).
  - `scrolls_x = eff_overflow_x in {"hidden", "scroll", "auto"}` (note: `"visible"` and `"clip"` are **NOT** scrollable!).
- **Scroll origin**:
  - If `scrolls_x`:
    - `eff_sw = max(client_w, scroll_width)` (default `client_w`)
    - `max_scroll_x = max(0.0, eff_sw - client_w)`
    - **LTR**: `clamped_sl = clamp(scroll_left, 0.0, max_scroll_x)`, `scroll_origin_x = clamped_sl`
    - **RTL** (CSSOM View negative `scroll_left` from right edge):
      `clamped_sl = clamp(scroll_left, -max_scroll_x, 0.0)`
      **`scroll_origin_x = max_scroll_x + clamped_sl`**
      *(At `scroll_left = 0`, the right content edge `eff_sw` aligns with `client_x1`, showing `[max_scroll_x, eff_sw)`. At `scroll_left = -max_scroll_x`, showing `[0, client_w)`.)*
  - Else (`visible` / `clip`): `scroll_origin_x = 0.0`.
  - If `scrolls_y`: `eff_sh = max(client_h, scroll_height)`, `max_scroll_y = max(0.0, eff_sh - client_h)`, `scroll_origin_y = clamp(scroll_top, 0.0, max_scroll_y)`. Else `0.0`.
- **Mapping `E`'s local hit point `(lx, ly)` into `E`'s content coordinate space**:
  - **`cx = (lx - client_x0) + scroll_origin_x`**
  - **`cy = (ly - client_y0) + scroll_origin_y`**
  - Note: Clicking on a scrollbar gutter (inside `[0, width) × [0, height)` but outside `[client_x0, client_x1) × [client_y0, client_y1)`) hits `E` itself while clipping out `E`'s descendants!

### 3. Containing Blocks & Nested Ancestor Overflow Clipping
For any rendered node `E`:
- `CB(root) = None` (viewport).
- `position in {"static", "relative"}`: `CB(E) = dom_parent(E)`.
- `position == "absolute"`: `CB(E)` = nearest strict DOM ancestor `A` with `A.position != "static"` or `len(A.transform) > 0`; if none, `root`.
- `position == "fixed"`: `CB(E)` = nearest strict DOM ancestor `A` with `len(A.transform) > 0`; if none, `None` (viewport).

Walk `E`'s containing-block chain `[A_0, ..., A_{k-1}, E]` from outermost down to `E`:
- At each ancestor `A_i`: map `(px, py)` through `inv(M_{A_i})` into `A_i`'s local coordinates `(alx, aly)`, verify `A_i`'s `clips_x` (`[client_x0, client_x1)`) and `clips_y` (`[client_y0, client_y1)`) in `A_i`'s **local** coordinate space, then advance `(px, py)` via `A_i`'s scroll mapping.
- Consequently:
  - A `position: "relative"; z_index: 50` child inside a static `overflow: "hidden"` container **IS STILL CLIPPED** by that container (even though it paints in an outer stacking context!).
  - A `position: "absolute"` child whose CB is outside an intermediate static `overflow: "hidden"` container **escapes** that static clip.
  - A `position: "fixed"` child escapes `root` scroll & clip **unless** an ancestor has a non-empty `transform` (which traps its CB!).

### 4. 2D Affine Transforms & Exact Matrix Inversion
A 2D affine matrix `[a, b, c, d, e, f]` maps `(x, y)` to `(a*x + c*y + e, b*x + d*y + f)`:
- Transform list `[T_1, T_2, ..., T_k]` composes as `M_T = M_{T_1} * M_{T_2} * ... * M_{T_k}` (CSS right-to-left point application).
- With `transform_origin = (ox, oy)` (default `(width / 2, height / 2)`):
  `M_local_to_cb = T(x, y) * T(ox, oy) * M_T * T(-ox, -oy)`.
- Exact determinant `det = a*d - b*c`. If `not isfinite(det)` or `abs(det) <= 1e-12` (or `skew` angle has `abs(cos) <= 1e-12`): the matrix is **singular** — `E` and all descendants whose CB chain passes through `E` cannot be hit!
- Negative determinant (e.g., `scale(-1, 1)`, `det = -1`) IS invertible and MUST invert accurately.
- Exact inverse:
  `M^{-1} = (d/det, -b/det, -c/det, a/det, (c*f - d*e)/det, (b*e - a*f)/det)`.

### 5. CSS 2.1 Appendix E Stacking Contexts, `pointer_events`, and `visibility`
An element `E` establishes a stacking context iff ANY of these 5 triggers hold:
1. `E` is `root`,
2. `E.position != "static"` AND `E.z_index is not None`,
3. `E.opacity < 1.0`,
4. `len(E.transform) > 0`,
5. `E.isolation == "isolate"`.

Bottom-to-top paint order inside stacking context root `S`:
1. `S` itself.
2. Child stacking contexts with `z < 0`, sorted by `(z, dom_order)` (each painted atomically).
3. In-flow non-positioned (`position == "static"`), non-SC descendants of `S` in DOM pre-order.
4. Layer 6 (in DOM pre-order):
   - Child stacking contexts with effective `z == 0` (including `opacity < 1`, `transform`, `isolation: "isolate"`, or `position != "static"; z_index: 0`), painted atomically; and
   - Positioned non-SC descendants (`position != "static"; z_index is None`), each painting itself followed by its own in-flow non-positioned non-SC descendants (pseudo-stacking context), while its positioned and SC descendants still participate directly in `S`'s own layers!
5. Child stacking contexts with `z > 0`, sorted by `(z, dom_order)` (each painted atomically).

Hit testing evaluates elements in **exact reverse `paint_order`**:
- Skip an element (without skipping its descendants!) if its effective `visibility == "hidden"` or effective `pointer_events == "none"`.
- Descendants explicitly setting `visibility: "visible"` or `pointer_events: "auto"` recover hittability (and pass that value down to their own children), while ancestor clips, scrolls, transforms, and stacking contexts still apply!

---

## Worked Numerical Example (Canonical Bid #93461 Scenario)

Consider `target_btn` nested inside TWO scroll containers with an occluding overlay:
- `outer_rtl`: `x=20, y=20, width=200, height=160, direction="rtl", overflow="scroll", scroll_width=500, scroll_height=320, scroll_left=-100, scroll_top=20`.
  - `max_scroll_x = 500 - 200 = 300`, `clamped_sl = -100`, **`scroll_origin_x = 300 + (-100) = 200`**, `scroll_origin_y = 20`.
- `inner_scaled` (child of `outer_rtl`): `x=220, y=40, width=120, height=80, direction="ltr", overflow="scroll", scroll_width=240, scroll_height=160, scroll_left=40, scroll_top=10, transform_origin=[0, 0], transform=[translate(10, 5), scale(1.5, 0.5)]`.
  - `M_inner_to_outer_content`: `(lx, ly) -> (230 + 1.5*lx, 45 + 0.5*ly)`.
- `target_btn` (child of `inner_scaled`): `x=50, y=20, width=130, height=50`.
- `occluder` (child of `root`): `position="relative", z_index=5, x=60, y=40, width=38, height=60`.

Trace query points:
1. **`(125.0, 62.5)`** (inside clip, not occluded):
   - `outer_rtl` local: `(105.0, 42.5)` ∈ `[0, 200) × [0, 160)` -> content: `(105 + 200, 42.5 + 20) = (305.0, 62.5)`.
   - `inner_scaled` local: `((305 - 230) / 1.5, (62.5 - 45) / 0.5) = (50.0, 35.0)` ∈ `[0, 120) × [0, 80)` -> content: `(90.0, 45.0)`.
   - `target_btn` local: `(90 - 50, 45 - 20) = (40.0, 25.0)` ∈ `[0, 130) × [0, 50)`!
   - Result: `hit_id = "target_btn"`, `local_x = 40.0`, `local_y = 25.0`, `hit_chain = ["target_btn", "inner_scaled", "outer_rtl", "root"]`.
2. **`(219.5, 62.5)`** (0.5px inside `outer_rtl` right clip edge):
   - `outer_rtl` local `(199.5, 42.5)` -> `target_btn` local `(103.0, 25.0)` -> `hit_id = "target_btn"`.
3. **`(220.0, 62.5)`** (right on `outer_rtl`'s excluded right boundary `lx = 200.0`):
   - Clipped by `outer_rtl` -> `hit_id = "root"`, `local_x = 220.0`, `local_y = 62.5`.
4. **`(95.0, 62.5)`** (covered by `occluder` at `z_index = 5`):
   - `hit_id = "occluder"`, `local_x = 35.0`, `local_y = 22.5`, `hit_chain = ["occluder", "target_btn", "inner_scaled", "outer_rtl", "root"]`.
5. **`(98.0, 62.5)`** (shared right boundary of `occluder` `[60, 98)`):
   - Excluded from `occluder` -> hits `target_btn` at exact `(22.0, 25.0)`!

---

## Constraints
- Python 3.12 standard library only (`network = false`).
- Edit only `engine.py`; preserve `ElementNode`, `HitTestError`, `parse_node`, and `run(payload)`.
- 100% deterministic and zero input mutation.
