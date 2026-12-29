#!/usr/bin/env python3
"""Comprehensive self-test suite for browser-rtl-hit-testing-22721."""
from __future__ import annotations

import copy
import math
import random
import sys
import unittest
from pathlib import Path

STARTER_DIR = Path(__file__).resolve().parent / "starter"
if str(STARTER_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_DIR))

import engine  # noqa: E402


class TestCanonicalScenario(unittest.TestCase):
    """Exact numerical verification of the canonical Bid #93461 scenario in task.md."""

    def _build_payload(self, queries):
        return {
            "viewport": {"width": 400, "height": 300},
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 300,
                "children": [
                    {
                        "id": "outer_rtl",
                        "x": 20,
                        "y": 20,
                        "width": 200,
                        "height": 160,
                        "direction": "rtl",
                        "overflow": "scroll",
                        "scroll_width": 500,
                        "scroll_height": 320,
                        "scroll_left": -100,
                        "scroll_top": 20,
                        "children": [
                            {
                                "id": "inner_scaled",
                                "x": 220,
                                "y": 40,
                                "width": 120,
                                "height": 80,
                                "direction": "ltr",
                                "overflow": "scroll",
                                "scroll_width": 240,
                                "scroll_height": 160,
                                "scroll_left": 40,
                                "scroll_top": 10,
                                "transform_origin": [0, 0],
                                "transform": [
                                    {"type": "translate", "tx": 10, "ty": 5},
                                    {"type": "scale", "sx": 1.5, "sy": 0.5},
                                ],
                                "children": [
                                    {
                                        "id": "target_btn",
                                        "x": 50,
                                        "y": 20,
                                        "width": 130,
                                        "height": 50,
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "id": "occluder",
                        "position": "relative",
                        "z_index": 5,
                        "x": 60,
                        "y": 40,
                        "width": 38,
                        "height": 60,
                    },
                ],
            },
            "queries": queries,
        }

    def test_all_five_canonical_queries(self) -> None:
        payload = self._build_payload(
            [
                {"id": "q1_hit", "x": 125.0, "y": 62.5},
                {"id": "q2_near_edge", "x": 219.5, "y": 62.5},
                {"id": "q3_clipped_edge", "x": 220.0, "y": 62.5},
                {"id": "q4_occluded", "x": 95.0, "y": 62.5},
                {"id": "q5_occluder_seam", "x": 98.0, "y": 62.5},
            ]
        )
        out = engine.run(payload)
        self.assertEqual(
            out["paint_order"],
            ["root", "outer_rtl", "inner_scaled", "target_btn", "occluder"],
        )
        res = {r["query_id"]: r for r in out["results"]}

        # Query 1: inside clip, not occluded
        self.assertEqual(res["q1_hit"]["hit_id"], "target_btn")
        self.assertAlmostEqual(res["q1_hit"]["local_x"], 40.0, places=4)
        self.assertAlmostEqual(res["q1_hit"]["local_y"], 25.0, places=4)
        self.assertEqual(
            res["q1_hit"]["hit_chain"],
            ["target_btn", "inner_scaled", "outer_rtl", "root"],
        )

        # Query 2: 0.5px inside outer_rtl right clip edge
        self.assertEqual(res["q2_near_edge"]["hit_id"], "target_btn")
        self.assertAlmostEqual(res["q2_near_edge"]["local_x"], 103.0, places=4)
        self.assertAlmostEqual(res["q2_near_edge"]["local_y"], 25.0, places=4)

        # Query 3: right on outer_rtl excluded right boundary
        self.assertEqual(res["q3_clipped_edge"]["hit_id"], "root")
        self.assertAlmostEqual(res["q3_clipped_edge"]["local_x"], 220.0, places=4)
        self.assertAlmostEqual(res["q3_clipped_edge"]["local_y"], 62.5, places=4)
        self.assertEqual(res["q3_clipped_edge"]["hit_chain"], ["root"])

        # Query 4: covered by occluder z=5
        self.assertEqual(res["q4_occluded"]["hit_id"], "occluder")
        self.assertAlmostEqual(res["q4_occluded"]["local_x"], 35.0, places=4)
        self.assertAlmostEqual(res["q4_occluded"]["local_y"], 22.5, places=4)
        self.assertEqual(
            res["q4_occluded"]["hit_chain"],
            ["occluder", "target_btn", "inner_scaled", "outer_rtl", "root"],
        )

        # Query 5: shared right boundary of occluder [60, 98)
        self.assertEqual(res["q5_occluder_seam"]["hit_id"], "target_btn")
        self.assertAlmostEqual(res["q5_occluder_seam"]["local_x"], 22.0, places=4)
        self.assertAlmostEqual(res["q5_occluder_seam"]["local_y"], 25.0, places=4)
        self.assertEqual(
            res["q5_occluder_seam"]["hit_chain"],
            ["target_btn", "inner_scaled", "outer_rtl", "root"],
        )


class TestRTLScrollAndGutters(unittest.TestCase):
    """RTL negative scroll_left, clamping, gutters, overflow modes, and inheritance."""

    def test_rtl_scroll_positions_and_clamping(self) -> None:
        # Container width=200, scroll_width=500 -> max_scroll_x=300
        # Items spanning [0, 100), [200, 300), [400, 500)
        def make(scroll_left: float):
            return {
                "root": {
                    "id": "root",
                    "width": 200,
                    "height": 100,
                    "direction": "rtl",
                    "overflow": "scroll",
                    "scroll_width": 500,
                    "scroll_height": 100,
                    "scroll_left": scroll_left,
                    "children": [
                        {"id": "left_item", "x": 0, "y": 0, "width": 100, "height": 100},
                        {"id": "mid_item", "x": 200, "y": 0, "width": 100, "height": 100},
                        {"id": "right_item", "x": 400, "y": 0, "width": 100, "height": 100},
                    ],
                },
                "queries": [
                    {"id": "q_left", "x": 50, "y": 50},
                    {"id": "q_right", "x": 150, "y": 50},
                ],
            }

        # scroll_left=0 -> scroll_origin_x=300 -> shows [300, 500) -> x=150 maps to 450 (right_item @ 50)
        out0 = engine.run(make(0.0))
        r0 = {r["query_id"]: r for r in out0["results"]}
        self.assertEqual(r0["q_right"]["hit_id"], "right_item")
        self.assertAlmostEqual(r0["q_right"]["local_x"], 50.0, places=4)
        self.assertEqual(r0["q_left"]["hit_id"], "root")  # content x=350 -> gap

        # Positive scroll_left=+80 in RTL clamps to 0 -> identical to scroll_left=0
        out_pos = engine.run(make(80.0))
        self.assertEqual(out_pos["results"], out0["results"])

        # scroll_left=-100 -> scroll_origin_x=200 -> shows [200, 400) -> x=50 maps to 250 (mid_item @ 50)
        out_mid = engine.run(make(-100.0))
        rm = {r["query_id"]: r for r in out_mid["results"]}
        self.assertEqual(rm["q_left"]["hit_id"], "mid_item")
        self.assertAlmostEqual(rm["q_left"]["local_x"], 50.0, places=4)

        # scroll_left=-300 -> scroll_origin_x=0 -> shows [0, 200) -> x=50 maps to 50 (left_item @ 50)
        out_min = engine.run(make(-300.0))
        rmin = {r["query_id"]: r for r in out_min["results"]}
        self.assertEqual(rmin["q_left"]["hit_id"], "left_item")
        self.assertAlmostEqual(rmin["q_left"]["local_x"], 50.0, places=4)

        # Under-clamped scroll_left=-999 -> clamps to -300
        out_under = engine.run(make(-999.0))
        self.assertEqual(out_under["results"], out_min["results"])

    def test_rtl_left_gutter_and_bottom_gutter(self) -> None:
        # RTL width=215, height=112, sb_w=15 (left [0, 15)), sb_h=12 (bottom [100, 112))
        # client_w=200, client_h=100, scroll_width=500, scroll_height=250
        # max_scroll_x=300, scroll_left=-100 -> scroll_origin_x=200; scroll_top=50 -> scroll_origin_y=50
        payload = {
            "root": {
                "id": "rtl_box",
                "x": 10,
                "y": 10,
                "width": 215,
                "height": 112,
                "direction": "rtl",
                "overflow": "scroll",
                "scrollbar_width": 15,
                "scrollbar_height": 12,
                "scroll_width": 500,
                "scroll_height": 250,
                "scroll_left": -100,
                "scroll_top": 50,
                "children": [
                    {"id": "child", "x": 200, "y": 50, "width": 200, "height": 100},
                ],
            },
            "queries": [
                {"id": "on_left_gutter", "x": 20, "y": 50},          # local (10, 40) -> in [0, 15) gutter
                {"id": "gutter_edge_client", "x": 25, "y": 50},      # local (15, 40) -> client_x0=15 -> cx=200 -> child lx=0
                {"id": "right_edge_in", "x": 224.5, "y": 50},        # local (214.5, 40) -> cx=399.5 -> child lx=199.5
                {"id": "on_bottom_gutter", "x": 50, "y": 110},       # local (40, 100) -> excluded client_y1=100 -> gutter
                {"id": "above_bottom_gutter", "x": 50, "y": 109.5},  # local (40, 99.5) -> cy=149.5 -> child ly=99.5
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}

        self.assertEqual(res["on_left_gutter"]["hit_id"], "rtl_box")
        self.assertEqual(res["on_left_gutter"]["hit_chain"], ["rtl_box"])
        self.assertAlmostEqual(res["on_left_gutter"]["local_x"], 10.0, places=4)

        self.assertEqual(res["gutter_edge_client"]["hit_id"], "child")
        self.assertAlmostEqual(res["gutter_edge_client"]["local_x"], 0.0, places=4)
        self.assertAlmostEqual(res["gutter_edge_client"]["local_y"], 40.0, places=4)

        self.assertEqual(res["right_edge_in"]["hit_id"], "child")
        self.assertAlmostEqual(res["right_edge_in"]["local_x"], 199.5, places=4)

        self.assertEqual(res["on_bottom_gutter"]["hit_id"], "rtl_box")
        self.assertEqual(res["on_bottom_gutter"]["hit_chain"], ["rtl_box"])

        self.assertEqual(res["above_bottom_gutter"]["hit_id"], "child")
        self.assertAlmostEqual(res["above_bottom_gutter"]["local_y"], 99.5, places=4)

    def test_ltr_right_gutter_and_oversized_scrollbar(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "ltr_box",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "direction": "ltr",
                        "overflow": "scroll",
                        "scrollbar_width": 15,
                        "scroll_width": 200,
                        "scroll_left": 20,
                        "children": [
                            {"id": "c1", "x": 0, "y": 0, "width": 200, "height": 100},
                        ],
                    },
                    {
                        "id": "squished",
                        "x": 150,
                        "y": 0,
                        "width": 10,
                        "height": 50,
                        "direction": "rtl",
                        "overflow": "scroll",
                        "scrollbar_width": 20,  # exceeds width -> client_w=0
                        "children": [
                            {"id": "never_hit", "x": 0, "y": 0, "width": 50, "height": 50},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "ltr_inside", "x": 84.5, "y": 10},
                {"id": "ltr_gutter_seam", "x": 85.0, "y": 10},
                {"id": "squished_self", "x": 155, "y": 10},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["ltr_inside"]["hit_id"], "c1")
        self.assertAlmostEqual(res["ltr_inside"]["local_x"], 104.5, places=4)
        self.assertEqual(res["ltr_gutter_seam"]["hit_id"], "ltr_box")
        self.assertEqual(res["ltr_gutter_seam"]["hit_chain"], ["ltr_box", "root"])
        self.assertEqual(res["squished_self"]["hit_id"], "squished")
        self.assertEqual(res["squished_self"]["hit_chain"], ["squished", "root"])

    def test_direction_inheritance_multi_level(self) -> None:
        # root (default ltr) -> rtl_wrap (rtl) -> inherited_rtl (None) -> ltr_reset (ltr) -> inherited_ltr (None)
        payload = {
            "root": {
                "id": "root",
                "width": 400,
                "height": 200,
                "children": [
                    {
                        "id": "rtl_wrap",
                        "x": 0,
                        "y": 0,
                        "width": 200,
                        "height": 200,
                        "direction": "rtl",
                        "children": [
                            {
                                "id": "inherited_rtl",
                                "x": 0,
                                "y": 0,
                                "width": 100,
                                "height": 100,
                                "overflow": "scroll",
                                "scrollbar_width": 10,
                                "scroll_width": 290,  # client_w=90 -> max_scroll_x=200
                                "scroll_left": 0,     # RTL -> scroll_origin_x=200
                                "children": [
                                    {"id": "rtl_leaf", "x": 200, "y": 0, "width": 90, "height": 100},
                                ],
                            },
                            {
                                "id": "ltr_reset",
                                "x": 100,
                                "y": 0,
                                "width": 100,
                                "height": 100,
                                "direction": "ltr",
                                "children": [
                                    {
                                        "id": "inherited_ltr",
                                        "x": 0,
                                        "y": 0,
                                        "width": 100,
                                        "height": 100,
                                        "overflow": "scroll",
                                        "scrollbar_width": 10,
                                        "scroll_width": 290,
                                        "scroll_left": 50,  # LTR -> scroll_origin_x=50
                                        "children": [
                                            {"id": "ltr_leaf", "x": 50, "y": 0, "width": 90, "height": 100},
                                        ],
                                    }
                                ],
                            },
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "rtl_gutter", "x": 5, "y": 10},       # left gutter of inherited_rtl
                {"id": "rtl_content", "x": 10, "y": 10},     # cx = (10-10)+200 = 200 -> rtl_leaf lx=0
                {"id": "ltr_content", "x": 110, "y": 10},    # lx=10 -> cx=10+50=60 -> ltr_leaf lx=10
                {"id": "ltr_gutter", "x": 195, "y": 10},     # lx=95 in right gutter [90, 100)
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["rtl_gutter"]["hit_id"], "inherited_rtl")
        self.assertEqual(res["rtl_content"]["hit_id"], "rtl_leaf")
        self.assertAlmostEqual(res["rtl_content"]["local_x"], 0.0, places=4)
        self.assertEqual(res["ltr_content"]["hit_id"], "ltr_leaf")
        self.assertAlmostEqual(res["ltr_content"]["local_x"], 10.0, places=4)
        self.assertEqual(res["ltr_gutter"]["hit_id"], "inherited_ltr")

    def test_overflow_clip_vs_hidden_and_per_axis(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 400,
                "height": 300,
                "children": [
                    {
                        "id": "clip_box",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "direction": "rtl",
                        "overflow": "clip",
                        "scroll_width": 300,
                        "scroll_left": -100,  # MUST be ignored for overflow: clip!
                        "children": [
                            {"id": "clip_child", "x": 10, "y": 10, "width": 150, "height": 50},
                        ],
                    },
                    {
                        "id": "hidden_box",
                        "x": 120,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "direction": "rtl",
                        "overflow": "hidden",
                        "scroll_width": 300,
                        "scroll_left": -50,  # max=200 -> scroll_origin_x=150 (programmatic scroll allowed!)
                        "children": [
                            {"id": "hidden_child", "x": 160, "y": 10, "width": 50, "height": 50},
                        ],
                    },
                    {
                        "id": "axis_box",
                        "x": 240,
                        "y": 0,
                        "width": 80,
                        "height": 60,
                        "overflow_x": "hidden",
                        "overflow_y": "visible",
                        "children": [
                            {"id": "axis_child", "x": 10, "y": 10, "width": 120, "height": 150},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "clip_in", "x": 25, "y": 25},         # lx=25, scroll_origin=0 -> child lx=15
                {"id": "clip_out", "x": 105, "y": 25},       # clipped by clip_box
                {"id": "hidden_scrolled", "x": 140, "y": 25},  # lx=20 -> cx=170 -> child lx=10
                {"id": "axis_y_overflow", "x": 260, "y": 100},  # lx=20 in [0,80), ly=100 unclipped -> hits axis_child!
                {"id": "axis_x_clipped", "x": 330, "y": 30},    # lx=90 clipped by overflow_x: hidden!
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["clip_in"]["hit_id"], "clip_child")
        self.assertAlmostEqual(res["clip_in"]["local_x"], 15.0, places=4)
        self.assertEqual(res["clip_out"]["hit_id"], "root")
        self.assertEqual(res["hidden_scrolled"]["hit_id"], "hidden_child")
        self.assertAlmostEqual(res["hidden_scrolled"]["local_x"], 10.0, places=4)
        self.assertEqual(res["axis_y_overflow"]["hit_id"], "axis_child")
        self.assertEqual(res["axis_y_overflow"]["hit_chain"], ["axis_child", "root"])
        self.assertEqual(res["axis_x_clipped"]["hit_id"], "root")


class TestContainingBlocksAndClipping(unittest.TestCase):
    """CSS containing blocks, escape/trap rules, and local-space rotated clipping."""

    def test_relative_zindex_remains_clipped_by_static_ancestor(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "static_clip",
                        "x": 10,
                        "y": 10,
                        "width": 80,
                        "height": 80,
                        "overflow": "hidden",
                        "children": [
                            {
                                "id": "rel_hi",
                                "position": "relative",
                                "z_index": 50,
                                "x": 0,
                                "y": 0,
                                "width": 200,
                                "height": 80,
                            }
                        ],
                    },
                    {
                        "id": "later_sibling",
                        "x": 10,
                        "y": 10,
                        "width": 200,
                        "height": 80,
                    },
                ],
            },
            "queries": [
                {"id": "inside_clip", "x": 50, "y": 50},
                {"id": "outside_clip", "x": 120, "y": 50},
            ],
        }
        out = engine.run(payload)
        self.assertEqual(out["paint_order"], ["root", "static_clip", "later_sibling", "rel_hi"])
        res = {r["query_id"]: r for r in out["results"]}
        # Inside clip: rel_hi paints above later_sibling
        self.assertEqual(res["inside_clip"]["hit_id"], "rel_hi")
        self.assertEqual(
            res["inside_clip"]["hit_chain"],
            ["rel_hi", "later_sibling", "static_clip", "root"],
        )
        # Outside clip: rel_hi is clipped out!
        self.assertEqual(res["outside_clip"]["hit_id"], "later_sibling")
        self.assertEqual(res["outside_clip"]["hit_chain"], ["later_sibling", "root"])

    def test_absolute_escapes_static_and_opacity_clips_but_trapped_by_pos_or_transform(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 400,
                "height": 300,
                "children": [
                    {
                        "id": "pos_cb",
                        "position": "relative",
                        "x": 20,
                        "y": 20,
                        "width": 200,
                        "height": 200,
                        "overflow": "hidden",
                        "children": [
                            {
                                "id": "static_opacity_clip",
                                "position": "static",
                                "opacity": 0.5,
                                "overflow": "hidden",
                                "x": 0,
                                "y": 0,
                                "width": 50,
                                "height": 50,
                                "children": [
                                    {
                                        "id": "abs_escaped",
                                        "position": "absolute",
                                        "x": 100,
                                        "y": 10,
                                        "width": 60,
                                        "height": 40,
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "id": "trans_clip",
                        "position": "static",
                        "overflow": "hidden",
                        "x": 250,
                        "y": 20,
                        "width": 50,
                        "height": 50,
                        "transform": [{"type": "translate", "tx": 0, "ty": 0}],
                        "children": [
                            {
                                "id": "abs_trapped",
                                "position": "absolute",
                                "x": 30,
                                "y": 10,
                                "width": 60,
                                "height": 30,
                            }
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "escaped_hit", "x": 130, "y": 40},    # in pos_cb: (110, 20) -> abs_escaped (10, 10)
                {"id": "trapped_in", "x": 290, "y": 40},     # in trans_clip: (40, 20) -> abs_trapped (10, 10)
                {"id": "trapped_out", "x": 310, "y": 40},    # outside trans_clip [250, 300) -> clipped!
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["escaped_hit"]["hit_id"], "abs_escaped")
        self.assertAlmostEqual(res["escaped_hit"]["local_x"], 10.0, places=4)
        self.assertAlmostEqual(res["escaped_hit"]["local_y"], 10.0, places=4)
        self.assertEqual(res["trapped_in"]["hit_id"], "abs_trapped")
        self.assertAlmostEqual(res["trapped_in"]["local_x"], 10.0, places=4)
        self.assertEqual(res["trapped_out"]["hit_id"], "root")

    def test_fixed_escapes_root_scroll_and_clip_unless_transformed_ancestor(self) -> None:
        payload = {
            "viewport": {"width": 400, "height": 300},
            "root": {
                "id": "root",
                "x": 10,
                "y": 10,
                "width": 100,
                "height": 100,
                "overflow": "scroll",
                "scroll_width": 500,
                "scroll_left": 120,
                "children": [
                    {
                        "id": "pos_clip",
                        "position": "relative",
                        "overflow": "hidden",
                        "x": 0,
                        "y": 0,
                        "width": 50,
                        "height": 50,
                        "children": [
                            {
                                "id": "fixed_free",
                                "position": "fixed",
                                "x": 250,
                                "y": 150,
                                "width": 60,
                                "height": 40,
                            }
                        ],
                    },
                    {
                        "id": "trans_trap",
                        "x": 130,  # in root content space -> visible at root local x=10 -> viewport x=20
                        "y": 10,
                        "width": 40,
                        "height": 40,
                        "overflow": "hidden",
                        "transform": [{"type": "translate", "tx": 5, "ty": 0}],
                        "children": [
                            {
                                "id": "fixed_trapped",
                                "position": "fixed",
                                "x": 10,
                                "y": 10,
                                "width": 50,
                                "height": 20,
                            }
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "hit_free", "x": 270, "y": 165},
                {"id": "trapped_in", "x": 45, "y": 35},    # root local (35,25)->content (155,25)->trans local (20,15)->fixed (10,5)
                {"id": "trapped_out", "x": 70, "y": 35},   # trans local x=45 >= 40 -> clipped!
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["hit_free"]["hit_id"], "fixed_free")
        self.assertAlmostEqual(res["hit_free"]["local_x"], 20.0, places=4)
        self.assertAlmostEqual(res["hit_free"]["local_y"], 15.0, places=4)
        self.assertEqual(res["hit_free"]["hit_chain"], ["fixed_free"])

        self.assertEqual(res["trapped_in"]["hit_id"], "fixed_trapped")
        self.assertAlmostEqual(res["trapped_in"]["local_x"], 10.0, places=4)
        self.assertAlmostEqual(res["trapped_in"]["local_y"], 5.0, places=4)

        self.assertEqual(res["trapped_out"]["hit_id"], "root")

    def test_rotated_ancestor_clip_in_local_space(self) -> None:
        # 100x100 square centered at (150, 150) rotated 45 deg -> diamond!
        # Corners of unrotated square map to (150, 150 +- 50*sqrt(2)) and (150 +- 50*sqrt(2), 150)
        # Point (195, 195) is inside axis-aligned AABB [79.3, 220.7]^2, but OUTSIDE rotated diamond!
        # Point (150, 215) is ~65px below center (< 50*sqrt(2)=70.71) -> INSIDE rotated diamond!
        payload = {
            "root": {
                "id": "root",
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "rot_clip",
                        "x": 100,
                        "y": 100,
                        "width": 100,
                        "height": 100,
                        "overflow": "hidden",
                        "transform": [{"type": "rotate", "deg": 45}],
                        "children": [
                            {"id": "big_child", "x": -50, "y": -50, "width": 200, "height": 200},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "diamond_tip", "x": 150, "y": 215},
                {"id": "aabb_corner_miss", "x": 195, "y": 195},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["diamond_tip"]["hit_id"], "big_child")
        self.assertEqual(res["diamond_tip"]["hit_chain"], ["big_child", "rot_clip", "root"])
        self.assertEqual(res["aabb_corner_miss"]["hit_id"], "root")


class TestTransformsAndSingularities(unittest.TestCase):
    """2D affine transforms, composition order, negative scale, and singular rejection."""

    def test_rotate_clockwise_90_and_default_origin(self) -> None:
        # Box x=100, y=100, width=80, height=40 -> default origin (40, 20) -> world center (140, 120)
        # Rotate 90 deg CW around (40, 20):
        # local (0, 0) = (-40, -20) rel origin -> (+20, -40) -> world (160, 80)
        # local (70, 10) = (+30, -10) rel origin -> (+10, +30) -> world (150, 150)
        payload = {
            "root": {
                "id": "root",
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "rot_box",
                        "x": 100,
                        "y": 100,
                        "width": 80,
                        "height": 40,
                        "transform": [{"type": "rotate", "deg": 90}],
                    }
                ],
            },
            "queries": [
                {"id": "mapped_pt", "x": 150, "y": 150},
                {"id": "center", "x": 140, "y": 120},
                {"id": "old_corner_miss", "x": 105, "y": 105},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["mapped_pt"]["hit_id"], "rot_box")
        self.assertAlmostEqual(res["mapped_pt"]["local_x"], 70.0, places=4)
        self.assertAlmostEqual(res["mapped_pt"]["local_y"], 10.0, places=4)
        self.assertEqual(res["center"]["hit_id"], "rot_box")
        self.assertAlmostEqual(res["center"]["local_x"], 40.0, places=4)
        self.assertAlmostEqual(res["center"]["local_y"], 20.0, places=4)
        self.assertEqual(res["old_corner_miss"]["hit_id"], "root")

    def test_negative_scale_reflection(self) -> None:
        # scale(-1, 1) around default center (50, 25) at x=10, y=20, width=100, height=50
        # local (20, 10) -> reflected x = 100 - 20 = 80 -> world (90, 30)
        payload = {
            "root": {
                "id": "root",
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "flipped",
                        "x": 10,
                        "y": 20,
                        "width": 100,
                        "height": 50,
                        "transform": [{"type": "scale", "sx": -1, "sy": 1}],
                        "children": [
                            {"id": "child_in_flip", "x": 15, "y": 5, "width": 20, "height": 20},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "hit_child", "x": 90, "y": 30},  # flipped local (20, 10) -> child (5, 5)
            ],
        }
        out = engine.run(payload)
        r = out["results"][0]
        self.assertEqual(r["hit_id"], "child_in_flip")
        self.assertAlmostEqual(r["local_x"], 5.0, places=4)
        self.assertAlmostEqual(r["local_y"], 5.0, places=4)

    def test_composition_order_skew_and_matrix(self) -> None:
        # [translate(10, 0), rotate(90), scale(2)] around origin (0, 0) at x=50, y=50
        # local (10, 20): scale(2,2)->(20, 40) -> rot90->(-40, 20) -> trans(10,0)->(-30, 20) -> +pos (20, 70)
        # Also test skew(45, 0): x' = x + y, y' = y -> local (10, 20) -> (30, 20)
        # Also test matrix([2, 0, 1, 3, 5, 7]): x' = 2x + y + 5, y' = 3y + 7 -> local (10, 20) -> (45, 67)
        payload = {
            "root": {
                "id": "root",
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "composed",
                        "x": 50,
                        "y": 50,
                        "width": 30,
                        "height": 30,
                        "transform_origin": [0, 0],
                        "transform": [
                            {"type": "translate", "tx": 10, "ty": 0},
                            {"type": "rotate", "deg": 90},
                            {"type": "scale", "sx": 2},
                        ],
                    },
                    {
                        "id": "skewed",
                        "x": 100,
                        "y": 0,
                        "width": 40,
                        "height": 40,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "skew", "ax": 45, "ay": 0}],
                    },
                    {
                        "id": "mat_box",
                        "x": 200,
                        "y": 100,
                        "width": 30,
                        "height": 30,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "matrix", "values": [2, 0, 1, 3, 5, 7]}],
                    },
                ],
            },
            "queries": [
                {"id": "q_comp", "x": 20, "y": 70},
                {"id": "q_skew", "x": 130, "y": 20},
                {"id": "q_mat", "x": 245, "y": 167},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["q_comp"]["hit_id"], "composed")
        self.assertAlmostEqual(res["q_comp"]["local_x"], 10.0, places=4)
        self.assertAlmostEqual(res["q_comp"]["local_y"], 20.0, places=4)

        self.assertEqual(res["q_skew"]["hit_id"], "skewed")
        self.assertAlmostEqual(res["q_skew"]["local_x"], 10.0, places=4)
        self.assertAlmostEqual(res["q_skew"]["local_y"], 20.0, places=4)

        self.assertEqual(res["q_mat"]["hit_id"], "mat_box")
        self.assertAlmostEqual(res["q_mat"]["local_x"], 10.0, places=4)
        self.assertAlmostEqual(res["q_mat"]["local_y"], 20.0, places=4)

    def test_singular_transforms_reject_self_and_all_descendants(self) -> None:
        singular_cases = [
            ("scale_zero_x", [{"type": "scale", "sx": 0, "sy": 1}]),
            ("scale_zero_y", [{"type": "scale", "sx": 1, "sy": 0}]),
            ("skew_90_x", [{"type": "skew", "ax": 90, "ay": 0}]),
            ("skew_neg90_y", [{"type": "skew", "ax": 0, "ay": -90}]),
            ("skew_270_x", [{"type": "skew", "ax": 270, "ay": 0}]),
            ("skew_45_45", [{"type": "skew", "ax": 45, "ay": 45}]),
            ("skew_60_30", [{"type": "skew", "ax": 60, "ay": 30}]),
            ("matrix_det0", [{"type": "matrix", "values": [1, 2, 2, 4, 0, 0]}]),
            ("matrix_tiny_det", [{"type": "matrix", "values": [1e-7, 0, 0, 1e-7, 0, 0]}]),
            ("matrix_inf", [{"type": "matrix", "values": [1, 0, 0, 1, float("inf"), 0]}]),
        ]
        children = []
        for name, ops in singular_cases:
            children.append(
                {
                    "id": name,
                    "x": 0,
                    "y": 0,
                    "width": 100,
                    "height": 100,
                    "transform": ops,
                    "children": [
                        {"id": f"{name}_static", "x": 0, "y": 0, "width": 100, "height": 100},
                        {
                            "id": f"{name}_fixed",
                            "position": "fixed",
                            "x": 0,
                            "y": 0,
                            "width": 100,
                            "height": 100,
                        },
                    ],
                }
            )
        payload = {
            "root": {"id": "root", "width": 100, "height": 100, "children": children},
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        out = engine.run(payload)
        # All singular nodes and their descendants still appear in paint_order...
        self.assertEqual(len(out["paint_order"]), 1 + 3 * len(singular_cases))
        # ...but none of them can be hit!
        self.assertEqual(out["results"][0]["hit_id"], "root")
        self.assertEqual(out["results"][0]["hit_chain"], ["root"])


class TestStackingContextsAndVisibility(unittest.TestCase):
    """CSS 2.1 Appendix E stacking contexts, pseudo-SCs, pointer_events, visibility, display."""

    def test_appendix_e_complex_tree_and_pseudo_stacking_contexts(self) -> None:
        # Tree matching CSS 2.1 Appendix E.2 Step 8 (pseudo-SC + escaping children):
        # root
        # ├── A (static)
        # │   ├── B (relative, z=None) [pseudo-SC]
        # │   │   ├── C (static)
        # │   │   │   ├── D (static)
        # │   │   │   ├── E (relative, z=-1)  [SC z=-1 -> root Layer 2]
        # │   │   │   ├── F (relative, z=5)   [SC z=5 -> root Layer 5]
        # │   │   │   ├── G (relative, z=None)[nested pseudo-SC -> root Layer 6 after B]
        # │   │   │   │   └── H (static)
        # │   │   │   └── I (static, opacity=0.5) [SC z=0 -> root Layer 6 after G]
        # │   │   └── J (static)
        # │   └── K (static)
        # └── L (static)
        def box(nid, **kw):
            d = {"id": nid, "x": 0, "y": 0, "width": 100, "height": 100}
            d.update(kw)
            return d

        payload = {
            "root": box(
                "root",
                children=[
                    box(
                        "A",
                        children=[
                            box(
                                "B",
                                position="relative",
                                children=[
                                    box(
                                        "C",
                                        children=[
                                            box("D"),
                                            box("E", position="relative", z_index=-1),
                                            box("F", position="relative", z_index=5),
                                            box("G", position="relative", children=[box("H")]),
                                            box("I", opacity=0.5),
                                        ],
                                    ),
                                    box("J"),
                                ],
                            ),
                            box("K"),
                        ],
                    ),
                    box("L"),
                ],
            ),
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        expected_paint = ["root", "E", "A", "K", "L", "B", "C", "D", "J", "G", "H", "I", "F"]
        out = engine.run(payload)
        self.assertEqual(out["paint_order"], expected_paint)
        self.assertEqual(out["results"][0]["hit_chain"], list(reversed(expected_paint)))
        self.assertEqual(out["results"][0]["hit_id"], "F")

    def test_static_zindex_ignored_and_all_five_sc_triggers(self) -> None:
        def box(nid, **kw):
            d = {"id": nid, "x": 0, "y": 0, "width": 100, "height": 100}
            d.update(kw)
            return d

        payload = {
            "root": box(
                "root",
                children=[
                    # Static with z_index=999 -> NOT an SC, z_index ignored -> Layer 3
                    box("static_z999", position="static", z_index=999),
                    # Static with z_index=999 AND opacity=0.0 -> SC (effective_z=0, still hittable!)
                    box("static_op0", position="static", z_index=999, opacity=0.0, children=[
                        box("trapped_neg", position="relative", z_index=-10),
                        box("trapped_pos", position="relative", z_index=999),
                    ]),
                    # Isolation: isolate -> SC (effective_z=0), traps z=-5 and z=50
                    box("iso", isolation="isolate", children=[
                        box("iso_neg", position="relative", z_index=-5),
                        box("iso_pos", position="relative", z_index=50),
                    ]),
                    # Transform non-empty identity -> SC (effective_z=0)
                    box("trans_id", transform=[{"type": "translate", "tx": 0, "ty": 0}]),
                    # Positioned z=0 -> SC (effective_z=0)
                    box("pos_z0", position="relative", z_index=0),
                    # Positioned z=1 -> Layer 5 (wins over trapped_pos z=999 and static_z999!)
                    box("pos_z1", position="relative", z_index=1),
                    # Positioned z=-2 and z=-1 -> Layer 2 sorted by (z, dom_order)
                    box("neg_a", position="relative", z_index=-1),
                    box("neg_b", position="relative", z_index=-2),
                    box("neg_c", position="relative", z_index=-2),
                    # Later static -> Layer 3, after static_z999
                    box("static_late"),
                ],
            ),
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        expected = [
            "root",
            "neg_b",
            "neg_c",
            "neg_a",
            "static_z999",
            "static_late",
            "static_op0",
            "trapped_neg",
            "trapped_pos",
            "iso",
            "iso_neg",
            "iso_pos",
            "trans_id",
            "pos_z0",
            "pos_z1",
        ]
        out = engine.run(payload)
        self.assertEqual(out["paint_order"], expected)
        self.assertEqual(out["results"][0]["hit_id"], "pos_z1")
        # Confirm opacity: 0.0 element IS in hit_chain!
        self.assertIn("static_op0", out["results"][0]["hit_chain"])

    def test_pointer_events_and_visibility_recovery_with_ancestor_clip_and_transform(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "ghost_parent",
                        "x": 20,
                        "y": 20,
                        "width": 100,
                        "height": 100,
                        "overflow": "hidden",
                        "pointer_events": "none",
                        "visibility": "hidden",
                        "transform_origin": [0, 0],
                        "transform": [{"type": "translate", "tx": 10, "ty": 0}],
                        "children": [
                            {
                                "id": "still_hidden",
                                "x": 0,
                                "y": 0,
                                "width": 80,
                                "height": 80,
                                "pointer_events": "auto",  # visibility still inherited hidden!
                            },
                            {
                                "id": "still_none",
                                "x": 0,
                                "y": 0,
                                "width": 80,
                                "height": 80,
                                "visibility": "visible",  # pointer_events still inherited none!
                            },
                            {
                                "id": "recovered",
                                "x": 10,
                                "y": 10,
                                "width": 150,  # overflows ghost_parent width=100
                                "height": 40,
                                "pointer_events": "auto",
                                "visibility": "visible",
                                "children": [
                                    {
                                        "id": "inherited_recovered",
                                        "x": 5,
                                        "y": 5,
                                        "width": 20,
                                        "height": 20,
                                    }
                                ],
                            },
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "hit_grandchild", "x": 50, "y": 40},  # ghost local (20,20)->rec (10,10)->grand (5,5)
                {"id": "hit_recovered_only", "x": 80, "y": 40},  # ghost local (50,20)->rec (40,10)
                {"id": "clipped_recovered", "x": 140, "y": 40},  # ghost local x=110 >= 100 -> clipped!
                {"id": "hit_ghost_area_only", "x": 35, "y": 35},  # ghost local (5,15) -> only ghost/still_* -> falls through to root
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}

        self.assertEqual(res["hit_grandchild"]["hit_id"], "inherited_recovered")
        self.assertAlmostEqual(res["hit_grandchild"]["local_x"], 5.0, places=4)
        self.assertAlmostEqual(res["hit_grandchild"]["local_y"], 5.0, places=4)
        self.assertEqual(
            res["hit_grandchild"]["hit_chain"],
            ["inherited_recovered", "recovered", "root"],
        )

        self.assertEqual(res["hit_recovered_only"]["hit_id"], "recovered")
        self.assertEqual(res["hit_recovered_only"]["hit_chain"], ["recovered", "root"])

        self.assertEqual(res["clipped_recovered"]["hit_id"], "root")
        self.assertEqual(res["hit_ghost_area_only"]["hit_id"], "root")

    def test_display_none_kills_fixed_and_visible_descendants_and_root(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "dead_branch",
                        "display": "none",
                        "width": 200,
                        "height": 200,
                        "children": [
                            {
                                "id": "dead_fixed",
                                "position": "fixed",
                                "visibility": "visible",
                                "pointer_events": "auto",
                                "width": 200,
                                "height": 200,
                            }
                        ],
                    }
                ],
            },
            "queries": [{"id": "q", "x": 10, "y": 10}],
        }
        out = engine.run(payload)
        self.assertEqual(out["paint_order"], ["root"])
        self.assertEqual(out["results"][0]["hit_id"], "root")

        root_none = {
            "root": {"id": "root", "display": "none", "width": 100, "height": 100},
            "queries": [{"id": "q", "x": 10, "y": 10}],
        }
        out2 = engine.run(root_none)
        self.assertEqual(out2["paint_order"], [])
        self.assertIsNone(out2["results"][0]["hit_id"])
        self.assertEqual(out2["results"][0]["hit_chain"], [])


class TestBoundariesErrorsAndInvariants(unittest.TestCase):
    """Boundary seams, zero-area wrappers, errors, immutability, determinism, and fuzzing."""

    def test_2x2_grid_shared_seams_and_zero_size_wrapper(self) -> None:
        payload = {
            "viewport": {"width": 100, "height": 100},
            "root": {
                "id": "root",
                "width": 100,
                "height": 100,
                "children": [
                    {"id": "tl", "x": 0, "y": 0, "width": 50, "height": 50},
                    {"id": "tr", "x": 50, "y": 0, "width": 50, "height": 50},
                    {"id": "bl", "x": 0, "y": 50, "width": 50, "height": 50},
                    {"id": "br", "x": 50, "y": 50, "width": 50, "height": 50},
                    {
                        "id": "zero_wrapper",
                        "x": 10,
                        "y": 10,
                        "width": 0,
                        "height": 0,
                        "overflow": "visible",
                        "children": [
                            {"id": "child_of_zero", "x": 5, "y": 5, "width": 10, "height": 10},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "center_seam", "x": 50, "y": 50},
                {"id": "vp_right", "x": 100, "y": 50},
                {"id": "vp_bottom", "x": 50, "y": 100},
                {"id": "through_zero", "x": 20, "y": 20},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["center_seam"]["hit_id"], "br")
        self.assertEqual(res["center_seam"]["hit_chain"], ["br", "root"])
        self.assertIsNone(res["vp_right"]["hit_id"])
        self.assertIsNone(res["vp_bottom"]["hit_id"])
        self.assertEqual(res["through_zero"]["hit_id"], "child_of_zero")
        self.assertNotIn("zero_wrapper", res["through_zero"]["hit_chain"])

    def test_zero_viewport_and_negative_zero_normalization(self) -> None:
        out_vp = engine.run(
            {
                "viewport": {"width": 0, "height": 100},
                "root": {"id": "root", "width": 100, "height": 100},
                "queries": [{"x": 10, "y": 10}],
            }
        )
        self.assertEqual(out_vp["results"][0]["query_id"], "q0")
        self.assertIsNone(out_vp["results"][0]["hit_id"])

        # Negative zero check under tiny float noise from rotation
        out_nz = engine.run(
            {
                "root": {
                    "id": "root",
                    "width": 100,
                    "height": 100,
                    "transform_origin": [0, 0],
                    "transform": [{"type": "rotate", "deg": 90}],
                },
                "queries": [{"id": "nz", "x": -25.0, "y": 0.0}],
            }
        )
        r = out_nz["results"][0]
        self.assertEqual(r["hit_id"], "root")
        self.assertEqual(math.copysign(1.0, r["local_x"]), 1.0)
        self.assertEqual(r["local_x"], 0.0)

    def test_validation_errors(self) -> None:
        bad_payloads = [
            "not_a_dict",
            {},
            {"root": "not_a_dict"},
            {"root": {"width": 10}},  # missing id
            {"viewport": "bad", "root": {"id": "r"}},
            {"root": {"id": "r", "transform": [{"type": "perspective", "d": 100}]}},
            {"root": {"id": "r", "transform": [{"type": "matrix", "values": [1, 2, 3]}]}},
            {"root": {"id": "r", "transform": [{"type": "matrix", "values": "abcdef"}]}},
            {"root": {"id": "r", "transform": [{"type": "matrix", "values": [1, 0, 0, 1, True, 0]}]}},
            {"root": {"id": "r", "transform": [{"type": "scale"}]}},
            {"root": {"id": "r", "transform": [{"type": "rotate"}]}},
            {"root": {"id": "r", "transform_origin": [1, 2, 3]}},
            {"root": {"id": "r", "direction": "ttb"}},
            {"root": {"id": "r", "position": "floating"}},
            {"root": {"id": "r", "z_index": 3.5}},
            {"root": {"id": "r"}, "queries": "not_a_list"},
            {"root": {"id": "r"}, "queries": [{"x": 1}]},
        ]
        for bad in bad_payloads:
            with self.assertRaises(engine.HitTestError, msg=f"failed to reject {bad!r}"):
                engine.run(bad)  # type: ignore[arg-type]

    def test_immutability_and_determinism(self) -> None:
        payload = {
            "viewport": {"width": 300, "height": 200},
            "root": {
                "id": "root",
                "width": 300,
                "height": 200,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 600,
                "scroll_left": -120,
                "scrollbar_width": 15,
                "children": [
                    {
                        "id": "child",
                        "x": 200,
                        "y": 20,
                        "width": 120,
                        "height": 80,
                        "transform": [
                            {"type": "matrix", "values": [1, 0, 0, 1, 5, 10]},
                            {"type": "rotate", "deg": 30},
                        ],
                    }
                ],
            },
            "queries": [{"id": "q1", "x": 100, "y": 50}],
        }
        snapshot = copy.deepcopy(payload)
        out1 = engine.run(payload)
        out2 = engine.run(payload)
        self.assertEqual(payload, snapshot)
        self.assertEqual(out1, out2)

    def test_randomized_nested_rtl_transform_roundtrip(self) -> None:
        """Property test: forward-mapped target points invert back to exact local coords."""
        rng = random.Random(22721)

        def forward_node(node_dict, lx: float, ly: float):
            # Forward map local -> CB content space
            x = node_dict["x"]
            y = node_dict["y"]
            w = node_dict["width"]
            h = node_dict["height"]
            ox, oy = node_dict.get("transform_origin") or (w / 2.0, h / 2.0)
            m = engine.IDENTITY_MATRIX
            for op in node_dict.get("transform", []):
                om, sing = engine._op_to_matrix(op)
                self.assertFalse(sing)
                m = engine._mat_mul(m, om)
            full = engine._mat_mul(
                engine._mat_mul((1.0, 0.0, 0.0, 1.0, x + ox, y + oy), m),
                (1.0, 0.0, 0.0, 1.0, -ox, -oy),
            )
            return engine._mat_apply(full, lx, ly)

        executed = 0
        trial = 0
        while executed < 100:
            trial += 1
            # Outer RTL/LTR scroll container with gutter
            outer_dir = rng.choice(["rtl", "ltr"])
            outer_sb_w = rng.choice([0.0, 12.0, 16.0])
            outer_sb_h = rng.choice([0.0, 10.0])
            outer_w = 240.0
            outer_h = 180.0
            outer_cw = outer_w - outer_sb_w
            outer_ch = outer_h - outer_sb_h
            outer_sw = outer_cw + 300.0
            outer_sh = outer_ch + 200.0
            outer_sl = -rng.uniform(0.0, 300.0) if outer_dir == "rtl" else rng.uniform(0.0, 300.0)
            outer_st = rng.uniform(0.0, 200.0)
            outer_cx0 = outer_sb_w if outer_dir == "rtl" else 0.0
            outer_ox = (300.0 + outer_sl) if outer_dir == "rtl" else outer_sl

            # Inner transformed container
            inner_dir = rng.choice(["rtl", "ltr"])
            inner_sb_w = rng.choice([0.0, 8.0])
            inner_w = 120.0
            inner_h = 90.0
            inner_cw = inner_w - inner_sb_w
            inner_sw = inner_cw + 160.0
            inner_sl = -rng.uniform(0.0, 160.0) if inner_dir == "rtl" else rng.uniform(0.0, 160.0)
            inner_cx0 = inner_sb_w if inner_dir == "rtl" else 0.0
            inner_ox = (160.0 + inner_sl) if inner_dir == "rtl" else inner_sl

            sx = rng.choice([-1.5, -0.8, 0.75, 1.25])
            sy = rng.choice([-1.2, 0.6, 1.4])
            deg = rng.uniform(-60.0, 60.0)
            ax = rng.uniform(-25.0, 25.0)

            target = {
                "id": "target",
                "x": inner_ox + 10.0,
                "y": 15.0,
                "width": 60.0,
                "height": 40.0,
                "transform": [{"type": "rotate", "deg": rng.uniform(-45.0, 45.0)}],
            }
            inner = {
                "id": "inner",
                "x": outer_ox + 30.0,
                "y": outer_st + 25.0,
                "width": inner_w,
                "height": inner_h,
                "direction": inner_dir,
                "overflow": "scroll",
                "scrollbar_width": inner_sb_w,
                "scroll_width": inner_sw,
                "scroll_height": inner_h,
                "scroll_left": inner_sl,
                "scroll_top": 0.0,
                "transform": [
                    {"type": "translate", "tx": rng.uniform(-5.0, 5.0), "ty": rng.uniform(-5.0, 5.0)},
                    {"type": "rotate", "deg": deg},
                    {"type": "skew", "ax": ax, "ay": 0.0},
                    {"type": "scale", "sx": sx, "sy": sy},
                ],
                "children": [target],
            }
            outer = {
                "id": "outer",
                "x": 20.0,
                "y": 30.0,
                "width": outer_w,
                "height": outer_h,
                "direction": outer_dir,
                "overflow": "scroll",
                "scrollbar_width": outer_sb_w,
                "scrollbar_height": outer_sb_h,
                "scroll_width": outer_sw,
                "scroll_height": outer_sh,
                "scroll_left": outer_sl,
                "scroll_top": outer_st,
                "children": [inner],
            }

            # Pick a point inside target well away from edges
            tlx = rng.uniform(5.0, 55.0)
            tly = rng.uniform(5.0, 35.0)

            # Map forward: target local -> inner content -> inner local
            icx, icy = forward_node(target, tlx, tly)
            ilx = (icx - inner_ox) + inner_cx0
            ily = icy
            if not (inner_cx0 + 1.0 < ilx < inner_w - 1.0 and 1.0 < ily < inner_h - 1.0):
                continue

            # Map forward: inner local -> outer content -> outer local
            ocx, ocy = forward_node(inner, ilx, ily)
            olx = (ocx - outer_ox) + outer_cx0
            oly = ocy - outer_st
            if not (outer_cx0 + 1.0 < olx < outer_w - 1.0 and 1.0 < oly < outer_ch - 1.0):
                continue

            # Map forward: outer local -> root/viewport
            qx, qy = forward_node(outer, olx, oly)

            payload = {
                "root": {"id": "root", "width": 1000, "height": 1000, "children": [outer]},
                "queries": [{"id": f"t{trial}", "x": qx, "y": qy}],
            }
            out = engine.run(payload)
            r = out["results"][0]
            self.assertEqual(r["hit_id"], "target", msg=f"trial {trial}")
            self.assertAlmostEqual(r["local_x"], round(tlx, 4), places=3, msg=f"trial {trial}")
            self.assertAlmostEqual(r["local_y"], round(tly, 4), places=3, msg=f"trial {trial}")
            self.assertEqual(r["hit_chain"], ["target", "inner", "outer", "root"])
            executed += 1

        self.assertEqual(executed, 100)

    def test_deep_tree_performance_and_stability(self) -> None:
        # 400 nested static containers (tests iterative traversal & O(N) per-query performance)
        cur = {"id": "leaf", "x": 1, "y": 1, "width": 50, "height": 50}
        for i in range(399, -1, -1):
            cur = {
                "id": f"n{i}",
                "x": 1,
                "y": 0,
                "width": 500,
                "height": 100,
                "children": [cur],
            }
        payload = {
            "root": cur,
            "queries": [{"id": f"q{j}", "x": 410 + j * 0.5, "y": 10} for j in range(50)],
        }
        out = engine.run(payload)
        self.assertEqual(len(out["paint_order"]), 401)
        self.assertEqual(out["results"][0]["hit_id"], "leaf")
        self.assertAlmostEqual(out["results"][0]["local_x"], 9.0, places=4)
        self.assertAlmostEqual(out["results"][0]["local_y"], 9.0, places=4)

    def test_root_transform_traps_fixed_and_abs_falls_back_to_root(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "overflow": "scroll",
                "scroll_width": 300,
                "scroll_left": 50,
                "transform_origin": [0, 0],
                "transform": [{"type": "translate", "tx": 20, "ty": 0}],
                "children": [
                    {
                        "id": "static_clip",
                        "x": 0,
                        "y": 0,
                        "width": 30,
                        "height": 30,
                        "overflow": "hidden",
                        "children": [
                            {
                                "id": "abs_to_root",
                                "position": "absolute",
                                "x": 80,
                                "y": 10,
                                "width": 40,
                                "height": 40,
                            },
                            {
                                "id": "fixed_to_root",
                                "position": "fixed",
                                "x": 130,
                                "y": 10,
                                "width": 40,
                                "height": 40,
                            },
                        ],
                    }
                ],
            },
            "queries": [
                # root transformed by +20 -> x=60 maps to root local 40 -> content 90 -> abs_to_root local 10
                {"id": "hit_abs", "x": 60, "y": 20},
                # x=110 maps to root local 90 -> content 140 -> fixed_to_root local 10
                {"id": "hit_fixed_in_root", "x": 110, "y": 20},
                # x=125 maps to root local 105 >= 100 -> clipped by transformed root!
                {"id": "clipped_fixed_by_root", "x": 125, "y": 20},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["hit_abs"]["hit_id"], "abs_to_root")
        self.assertAlmostEqual(res["hit_abs"]["local_x"], 10.0, places=4)
        self.assertEqual(res["hit_fixed_in_root"]["hit_id"], "fixed_to_root")
        self.assertAlmostEqual(res["hit_fixed_in_root"]["local_x"], 10.0, places=4)
        self.assertIsNone(res["clipped_fixed_by_root"]["hit_id"])

    def test_fixed_inside_sc_escapes_clip_stays_in_sc_and_abs_inside_fixed(self) -> None:
        payload = {
            "viewport": {"width": 400, "height": 300},
            "root": {
                "id": "root",
                "width": 400,
                "height": 300,
                "children": [
                    {
                        "id": "sc_z10",
                        "position": "relative",
                        "z_index": 10,
                        "overflow": "hidden",
                        "x": 0,
                        "y": 0,
                        "width": 50,
                        "height": 50,
                        "children": [
                            {
                                "id": "fixed_in_sc",
                                "position": "fixed",
                                "x": 150,
                                "y": 50,
                                "width": 60,
                                "height": 60,
                                "children": [
                                    {
                                        "id": "abs_in_fixed",
                                        "position": "absolute",
                                        "x": 10,
                                        "y": 10,
                                        "width": 30,
                                        "height": 30,
                                    }
                                ],
                            }
                        ],
                    },
                    {"id": "sib_z5", "position": "relative", "z_index": 5, "x": 150, "y": 50, "width": 60, "height": 60},
                    {"id": "sib_z20", "position": "relative", "z_index": 20, "x": 150, "y": 50, "width": 60, "height": 60},
                ],
            },
            "queries": [{"id": "q", "x": 170, "y": 70}],
        }
        out = engine.run(payload)
        self.assertEqual(
            out["paint_order"],
            ["root", "sib_z5", "sc_z10", "fixed_in_sc", "abs_in_fixed", "sib_z20"],
        )
        r = out["results"][0]
        self.assertEqual(r["hit_id"], "sib_z20")
        # sc_z10 is [0,50) so missed, while fixed_in_sc & abs_in_fixed escaped sc_z10's clip
        # yet remain stacked between sib_z20 and sib_z5!
        self.assertEqual(r["hit_chain"], ["sib_z20", "abs_in_fixed", "fixed_in_sc", "sib_z5", "root"])

    def test_relative_auto_vs_relative_z0_stacking_trap(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "width": 100,
                "height": 100,
                "children": [
                    {
                        "id": "p_auto",
                        "position": "relative",
                        "z_index": None,
                        "width": 100,
                        "height": 100,
                        "children": [
                            {"id": "c_hi_escaped", "position": "relative", "z_index": 10, "width": 100, "height": 100},
                        ],
                    },
                    {
                        "id": "p_zero",
                        "position": "relative",
                        "z_index": 0,
                        "width": 100,
                        "height": 100,
                        "children": [
                            {"id": "c_huge_trapped", "position": "relative", "z_index": 100, "width": 100, "height": 100},
                        ],
                    },
                ],
            },
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        out = engine.run(payload)
        self.assertEqual(
            out["paint_order"],
            ["root", "p_auto", "p_zero", "c_huge_trapped", "c_hi_escaped"],
        )
        self.assertEqual(out["results"][0]["hit_id"], "c_hi_escaped")

    def test_singular_before_invalid_op_and_direct_api_helpers(self) -> None:
        # Singular op followed by invalid op MUST still raise HitTestError
        with self.assertRaises(engine.HitTestError):
            engine.run(
                {
                    "root": {
                        "id": "r",
                        "width": 100,
                        "height": 100,
                        "transform": [
                            {"type": "skew", "ax": 90, "ay": 0},
                            {"type": "not_real"},
                        ],
                    }
                }
            )

        # Direct ElementNode construction + collect_paint_order / hit_test_query helpers
        child = engine.ElementNode(id="c", x=10, y=10, width=20, height=20, position="relative", z_index=-1)
        sib = engine.ElementNode(id="s", x=0, y=0, width=50, height=50)
        root = engine.ElementNode(id="root", x=0, y=0, width=100, height=100, children=[sib, child])
        self.assertEqual(engine.collect_paint_order(root), ["root", "c", "s"])
        hit = engine.hit_test_query(root, {"width": 100, "height": 100}, "direct", 15, 15)
        self.assertEqual(hit["hit_id"], "s")
        self.assertEqual(hit["hit_chain"], ["s", "c", "root"])


if __name__ == "__main__":
    unittest.main()
