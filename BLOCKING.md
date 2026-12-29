# Hard Blocking Failure Definitions (`BLOCKING.md`) — Order #22721 / Bid #93461

Any triggered blocker causes immediate verification failure (`passed = False`, Harbor reward = `0`), regardless of numeric rubric subtotal.

| Blocker Code | Trigger Condition |
| :--- | :--- |
| `B0_LOAD_OR_CRASH` | `engine.py` missing, fails to import, lacks callable `run(payload)`, or raises an unhandled exception (e.g., `ZeroDivisionError` on singular matrix or `skew(90)`). |
| `B1_SCHEMA` | Output is not a JSON `dict`, `status != "ok"`, missing required top-level or per-query keys (`paint_order`, `results`, `query_id`, `x`, `y`, `hit_id`, `local_x`, `local_y`, `hit_chain`), mismatched result count, or inconsistent nullability on hit/miss. |
| `B2_RTL_SCROLL_MAPPING` | RTL horizontal scroll mapping (`direction: "rtl"` inheritance, negative `scroll_left` clamping in `[-max_scroll_x, 0]`, right-edge alignment `max_scroll_x + clamped_sl`, RTL left-side `scrollbar_width` gutter, or `overflow: "clip"`/`"visible"` non-scrollability) produces wrong `hit_id`, `hit_chain`, or `local_x`/`local_y`. |
| `B3_CLIP_AND_CONTAINMENT` | Nested ancestor `overflow`/`overflow_x`/`overflow_y` clipping in ancestor local space fails, fails to clip a `z_index`-promoted `relative` child, fails `position: "absolute"`/`"fixed"` containing-block resolution or transform CB trapping, or allows hitting a zero-area element. |
| `B4_AFFINE_TRANSFORM_INVERSION` | 2D affine transform composition (`translate`, `scale`, `rotate`, `skew`, `matrix`, `transform_origin`, negative scale) fails exact matrix inversion, violates forward screen-space round-trip `M_world_from_local(local_x, local_y) == (qx, qy)` beyond `0.01`, fails shared boundary ownership, or fails to reject a singular (`|det| <= 1e-12`) matrix. |
| `B5_STACKING_CONTEXT_ORDER` | CSS 2.1 Appendix E stacking context creation (`root`, positioned `z_index != None`, `opacity < 1.0`, non-empty `transform`, `isolation == "isolate"`), static `z_index` non-applicability, Layer 6 pseudo-stacking contexts, or reverse paint-order occlusion diverges from the independent oracle. |
| `B6_POINTER_AND_VISIBILITY` | `pointer_events: "none"` (with `"auto"` descendant recovery), `visibility: "hidden"` (with `"visible"` descendant recovery), `opacity: 0.0` hittability, or `display: "none"` subtree exclusion fails. |
| `B7_DETERMINISM` | Repeated invocations on deep-copied identical inputs diverge, or `run(payload)` mutates the caller's input dictionary. |
| `B8_STDLIB_AND_SCOPE` | Non-stdlib third-party imports, hardcoded hidden test-case cheat literals, editing/copying judge harness files into the candidate workspace, or bypassing mandatory counterexamples. |
