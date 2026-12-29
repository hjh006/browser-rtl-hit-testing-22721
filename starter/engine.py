#!/usr/bin/env python3
"""Starter browser-engine hit-testing module (Order #22721 / Bid #93461).

Handles basic LTR un-transformed hit testing and passes baseline smoke tests,
but contains known defects in RTL horizontal scroll mapping, nested overflow
clipping & containing blocks, 2D affine transform inversion, CSS 2.1 Appendix E
stacking contexts, and pointer-events/visibility descendant recovery.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EPS = 1e-9


class HitTestError(ValueError):
    """Raised when an input layout payload or transform definition is malformed."""


@dataclass
class ElementNode:
    """Normalized DOM layout box node for hit testing."""

    id: str
    x: float
    y: float
    width: float
    height: float
    direction: Optional[str] = None
    overflow: str = "visible"
    overflow_x: Optional[str] = None
    overflow_y: Optional[str] = None
    scroll_width: Optional[float] = None
    scroll_height: Optional[float] = None
    scroll_left: float = 0.0
    scroll_top: float = 0.0
    scrollbar_width: float = 0.0
    scrollbar_height: float = 0.0
    position: str = "static"
    z_index: Optional[int] = None
    opacity: float = 1.0
    isolation: str = "auto"
    transform: List[Dict[str, Any]] = field(default_factory=list)
    transform_origin: Optional[Tuple[float, float]] = None
    pointer_events: Optional[str] = None
    visibility: Optional[str] = None
    display: str = "block"
    children: List[ElementNode] = field(default_factory=list)


def _round4(value: float) -> float:
    rounded = round(float(value), 4)
    return 0.0 if rounded == 0.0 else rounded


def _in_rect(x: float, y: float, x0: float, y0: float, x1: float, y1: float) -> bool:
    if (x1 - x0) <= EPS or (y1 - y0) <= EPS:
        return False
    return (x0 - EPS <= x < x1 - EPS) and (y0 - EPS <= y < y1 - EPS)


def parse_node(raw: Dict[str, Any]) -> ElementNode:
    """Parse a raw JSON element dictionary into an ElementNode tree."""
    origin_raw = raw.get("transform_origin")
    origin: Optional[Tuple[float, float]] = None
    if isinstance(origin_raw, (list, tuple)) and len(origin_raw) == 2:
        origin = (float(origin_raw[0]), float(origin_raw[1]))

    z_raw = raw.get("z_index")
    z_val = None if z_raw is None else int(z_raw)

    sw_raw = raw.get("scroll_width")
    sh_raw = raw.get("scroll_height")
    transforms = raw.get("transform") or []

    node = ElementNode(
        id=str(raw["id"]),
        x=float(raw.get("x", 0.0)),
        y=float(raw.get("y", 0.0)),
        width=float(raw.get("width", 0.0)),
        height=float(raw.get("height", 0.0)),
        direction=raw.get("direction"),
        overflow=str(raw.get("overflow", "visible")).lower(),
        overflow_x=None if raw.get("overflow_x") is None else str(raw["overflow_x"]).lower(),
        overflow_y=None if raw.get("overflow_y") is None else str(raw["overflow_y"]).lower(),
        scroll_width=None if sw_raw is None else float(sw_raw),
        scroll_height=None if sh_raw is None else float(sh_raw),
        scroll_left=float(raw.get("scroll_left", 0.0)),
        scroll_top=float(raw.get("scroll_top", 0.0)),
        scrollbar_width=float(raw.get("scrollbar_width", 0.0)),
        scrollbar_height=float(raw.get("scrollbar_height", 0.0)),
        position=str(raw.get("position", "static")).lower(),
        z_index=z_val,
        opacity=float(raw.get("opacity", 1.0)),
        isolation=str(raw.get("isolation", "auto")).lower(),
        transform=[dict(t) for t in transforms],
        transform_origin=origin,
        pointer_events=None if raw.get("pointer_events") is None else str(raw["pointer_events"]).lower(),
        visibility=None if raw.get("visibility") is None else str(raw["visibility"]).lower(),
        display=str(raw.get("display", "block")).lower(),
        children=[parse_node(c) for c in (raw.get("children") or [])],
    )
    return node


def collect_paint_order(root: ElementNode) -> List[str]:
    """Naive DOM pre-order traversal (BUG: ignores CSS 2.1 Appendix E stacking contexts)."""
    order: List[str] = []

    def _walk(node: ElementNode) -> None:
        if node.display == "none":
            return
        order.append(node.id)
        for child in node.children:
            _walk(child)

    _walk(root)
    return order


def _scroll_offset_naive(node: ElementNode) -> Tuple[float, float]:
    """BUG: ignores direction='rtl', scrollbar gutters, and overflow='clip'."""
    if node.overflow not in ("hidden", "scroll", "auto"):
        return 0.0, 0.0
    eff_sw = max(node.width, node.scroll_width if node.scroll_width is not None else node.width)
    eff_sh = max(node.height, node.scroll_height if node.scroll_height is not None else node.height)
    max_sx = max(0.0, eff_sw - node.width)
    max_sy = max(0.0, eff_sh - node.height)
    sx = max(0.0, min(max_sx, node.scroll_left))
    sy = max(0.0, min(max_sy, node.scroll_top))
    return sx, sy


def _hit_dfs_naive(
    node: ElementNode,
    px: float,
    py: float,
    hits: List[Tuple[str, float, float]],
) -> None:
    """Naive recursive hit test (BUG: ignores transforms, RTL, CB escape, stacking, inheritance)."""
    if node.display == "none":
        return
    if node.visibility == "hidden" or node.pointer_events == "none":
        return

    lx = px - node.x
    ly = py - node.y
    inside_self = _in_rect(lx, ly, 0.0, 0.0, node.width, node.height)

    clips = node.overflow in ("hidden", "scroll", "auto")
    if (not clips) or inside_self:
        sx, sy = _scroll_offset_naive(node)
        cx = lx + sx
        cy = ly + sy
        for child in reversed(node.children):
            _hit_dfs_naive(child, cx, cy, hits)

    if inside_self:
        hits.append((node.id, lx, ly))


def hit_test_query(
    root: ElementNode,
    viewport: Optional[Dict[str, Any]],
    qid: str,
    qx: float,
    qy: float,
) -> Dict[str, Any]:
    """Run a single hit-test query against the layout tree."""
    if viewport is not None:
        vw = float(viewport.get("width", 0.0))
        vh = float(viewport.get("height", 0.0))
        if not _in_rect(qx, qy, 0.0, 0.0, vw, vh):
            return {
                "query_id": qid,
                "x": _round4(qx),
                "y": _round4(qy),
                "hit_id": None,
                "local_x": None,
                "local_y": None,
                "hit_chain": [],
            }

    hits: List[Tuple[str, float, float]] = []
    _hit_dfs_naive(root, qx, qy, hits)
    if not hits:
        return {
            "query_id": qid,
            "x": _round4(qx),
            "y": _round4(qy),
            "hit_id": None,
            "local_x": None,
            "local_y": None,
            "hit_chain": [],
        }

    top_id, top_lx, top_ly = hits[0]
    return {
        "query_id": qid,
        "x": _round4(qx),
        "y": _round4(qy),
        "hit_id": top_id,
        "local_x": _round4(top_lx),
        "local_y": _round4(top_ly),
        "hit_chain": [h[0] for h in hits],
    }


def run(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Public entrypoint: execute hit-test queries over a browser layout tree."""
    if not isinstance(payload, dict) or not isinstance(payload.get("root"), dict):
        raise HitTestError("payload must be a dict containing a 'root' node dict")
    root = parse_node(payload["root"])
    viewport = payload.get("viewport")
    queries = payload.get("queries") or []

    paint_order = collect_paint_order(root)
    results: List[Dict[str, Any]] = []
    for idx, q in enumerate(queries):
        qid = str(q.get("id", f"q{idx}"))
        qx = float(q["x"])
        qy = float(q["y"])
        results.append(hit_test_query(root, viewport, qid, qx, qy))

    return {
        "status": "ok",
        "paint_order": paint_order,
        "results": results,
    }


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        sys.stderr.write("Usage: python3 engine.py <payload.json>\n")
        return 2
    payload = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(run(payload), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
