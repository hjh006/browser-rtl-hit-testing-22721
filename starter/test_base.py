#!/usr/bin/env python3
"""8 baseline smoke unit tests for browser-rtl-hit-testing-22721 (PASS on starter & solution)."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

import engine


class TestBaselineHitTesting(unittest.TestCase):
    """Baseline LTR hit-testing tests that must continue passing after fixes."""

    def test_01_cli_sample_invocation(self) -> None:
        here = Path(__file__).resolve().parent
        proc = subprocess.run(
            [sys.executable, str(here / "engine.py"), str(here / "sample.json")],
            capture_output=True,
            text=True,
            check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["paint_order"], ["root", "panel", "button_ok"])
        by_id = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(by_id["hit_button"]["hit_id"], "button_ok")
        self.assertAlmostEqual(by_id["hit_button"]["local_x"], 25.0, places=4)
        self.assertAlmostEqual(by_id["hit_button"]["local_y"], 15.0, places=4)
        self.assertEqual(by_id["hit_button"]["hit_chain"], ["button_ok", "panel", "root"])
        self.assertEqual(by_id["hit_panel"]["hit_id"], "panel")
        self.assertIsNone(by_id["miss_viewport"]["hit_id"])

    def test_02_single_root_hit_and_miss(self) -> None:
        payload = {
            "root": {"id": "root", "x": 10, "y": 20, "width": 100, "height": 50},
            "queries": [
                {"id": "inside", "x": 60, "y": 45},
                {"id": "outside_left", "x": 5, "y": 45},
                {"id": "outside_bottom", "x": 60, "y": 75},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["inside"]["hit_id"], "root")
        self.assertAlmostEqual(res["inside"]["local_x"], 50.0, places=4)
        self.assertAlmostEqual(res["inside"]["local_y"], 25.0, places=4)
        self.assertIsNone(res["outside_left"]["hit_id"])
        self.assertEqual(res["outside_left"]["hit_chain"], [])
        self.assertIsNone(res["outside_bottom"]["hit_id"])

    def test_03_nested_ltr_child_wins_over_parent(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "outer",
                        "x": 10,
                        "y": 10,
                        "width": 200,
                        "height": 150,
                        "children": [
                            {"id": "inner", "x": 40, "y": 30, "width": 80, "height": 60},
                        ],
                    }
                ],
            },
            "queries": [{"id": "q", "x": 70, "y": 55}],
        }
        out = engine.run(payload)
        r = out["results"][0]
        self.assertEqual(r["hit_id"], "inner")
        self.assertAlmostEqual(r["local_x"], 20.0, places=4)
        self.assertAlmostEqual(r["local_y"], 15.0, places=4)
        self.assertEqual(r["hit_chain"], ["inner", "outer", "root"])

    def test_04_overlapping_static_siblings_later_dom_wins(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "first", "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "second", "x": 50, "y": 50, "width": 100, "height": 100},
                ],
            },
            "queries": [
                {"id": "overlap", "x": 80, "y": 80},
                {"id": "first_only", "x": 20, "y": 20},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["overlap"]["hit_id"], "second")
        self.assertEqual(res["overlap"]["hit_chain"], ["second", "first", "root"])
        self.assertEqual(res["first_only"]["hit_id"], "first")
        self.assertEqual(res["first_only"]["hit_chain"], ["first", "root"])

    def test_05_half_open_boundaries_and_adjacent_seam(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 40,
                "children": [
                    {"id": "left", "x": 0, "y": 0, "width": 50, "height": 40},
                    {"id": "right", "x": 50, "y": 0, "width": 50, "height": 40},
                ],
            },
            "queries": [
                {"id": "origin", "x": 0, "y": 0},
                {"id": "seam", "x": 50, "y": 20},
                {"id": "right_edge_exclusive", "x": 100, "y": 20},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["origin"]["hit_id"], "left")
        self.assertEqual(res["seam"]["hit_id"], "right")
        self.assertAlmostEqual(res["seam"]["local_x"], 0.0, places=4)
        self.assertEqual(res["seam"]["hit_chain"], ["right", "root"])
        self.assertIsNone(res["right_edge_exclusive"]["hit_id"])

    def test_06_simple_ltr_scroll_container(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "direction": "ltr",
                "overflow": "scroll",
                "scroll_width": 500,
                "scroll_height": 300,
                "scroll_left": 100,
                "scroll_top": 50,
                "children": [
                    {"id": "item", "x": 120, "y": 60, "width": 60, "height": 40},
                ],
            },
            "queries": [
                {"id": "hit_scrolled", "x": 45, "y": 25},
                {"id": "clipped_out", "x": 210, "y": 25},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        # content = (45 + 100, 25 + 50) = (145, 75) -> item local = (25, 15)
        self.assertEqual(res["hit_scrolled"]["hit_id"], "item")
        self.assertAlmostEqual(res["hit_scrolled"]["local_x"], 25.0, places=4)
        self.assertAlmostEqual(res["hit_scrolled"]["local_y"], 15.0, places=4)
        self.assertIsNone(res["clipped_out"]["hit_id"])

    def test_07_viewport_bounds_reject_outside_queries(self) -> None:
        payload = {
            "viewport": {"width": 100, "height": 80},
            "root": {"id": "root", "x": 0, "y": 0, "width": 200, "height": 200},
            "queries": [
                {"id": "in_vp", "x": 99.5, "y": 79.5},
                {"id": "out_vp", "x": 120, "y": 40},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["in_vp"]["hit_id"], "root")
        self.assertIsNone(res["out_vp"]["hit_id"])

    def test_08_display_none_and_zero_size_skipped(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "gone", "x": 0, "y": 0, "width": 200, "height": 200, "display": "none"},
                    {"id": "empty", "x": 10, "y": 10, "width": 0, "height": 50},
                ],
            },
            "queries": [{"id": "q", "x": 10, "y": 20}],
        }
        out = engine.run(payload)
        self.assertEqual(out["paint_order"], ["root", "empty"])
        self.assertEqual(out["results"][0]["hit_id"], "root")
        self.assertEqual(out["results"][0]["hit_chain"], ["root"])


if __name__ == "__main__":
    unittest.main()
