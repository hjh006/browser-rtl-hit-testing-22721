#!/usr/bin/env python3
"""20 author self-tests verifying solution/engine.py for Order #22721 (Bid #93461)."""
from __future__ import annotations

import copy
import math
import unittest

import engine


class TestReferenceRTLHitTesting(unittest.TestCase):
    """Comprehensive self-tests covering RTL scroll, clipping, transforms, and stacking."""

    def test_01_bid93461_canonical_nested_rtl_translate_scale_occluder(self) -> None:
        payload = {
            "viewport": {"width": 500, "height": 400},
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 500,
                "height": 400,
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
                                    {"id": "target_btn", "x": 50, "y": 20, "width": 130, "height": 50},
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
            "queries": [
                {"id": "center", "x": 125.0, "y": 62.5},
                {"id": "inside_clip", "x": 219.5, "y": 62.5},
                {"id": "outside_clip", "x": 220.0, "y": 62.5},
                {"id": "occluded", "x": 95.0, "y": 62.5},
                {"id": "occluder_seam", "x": 98.0, "y": 62.5},
            ],
        }
        out = engine.run(payload)
        res = {r["query_id"]: r for r in out["results"]}
        self.assertEqual(res["center"]["hit_id"], "target_btn")
        self.assertEqual((res["center"]["local_x"], res["center"]["local_y"]), (40.0, 25.0))
        self.assertEqual(res["inside_clip"]["hit_id"], "target_btn")
        self.assertEqual((res["inside_clip"]["local_x"], res["inside_clip"]["local_y"]), (103.0, 25.0))
        self.assertEqual(res["outside_clip"]["hit_id"], "root")
        self.assertEqual(res["occluded"]["hit_id"], "occluder")
        self.assertEqual(res["occluded"]["hit_chain"], ["occluder", "target_btn", "inner_scaled", "outer_rtl", "root"])
        self.assertEqual(res["occluder_seam"]["hit_id"], "target_btn")
        self.assertEqual((res["occluder_seam"]["local_x"], res["occluder_seam"]["local_y"]), (22.0, 25.0))

    def test_02_rtl_initial_zero_aligns_right_edge(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 500,
                "scroll_left": 0,
                "children": [{"id": "right_end", "x": 400, "y": 0, "width": 100, "height": 100}],
            },
            "queries": [{"id": "q", "x": 150, "y": 50}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "right_end")
        self.assertEqual(r["local_x"], 50.0)

    def test_03_rtl_scroll_left_clamping_both_bounds(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 500,
                "scroll_left": -999,
                "children": [{"id": "start", "x": 0, "y": 0, "width": 50, "height": 50}],
            },
            "queries": [{"id": "q", "x": 25, "y": 25}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "start")
        self.assertEqual(r["local_x"], 25.0)

    def test_04_rtl_left_scrollbar_gutter_blocks_children(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 216,
                "height": 100,
                "direction": "rtl",
                "overflow": "scroll",
                "scrollbar_width": 16,
                "scroll_width": 500,
                "scroll_left": -100,
                "children": [{"id": "item", "x": 200, "y": 0, "width": 100, "height": 80}],
            },
            "queries": [
                {"id": "gutter", "x": 10, "y": 40},
                {"id": "client", "x": 26, "y": 40},
            ],
        }
        res = {r["query_id"]: r for r in engine.run(payload)["results"]}
        self.assertEqual(res["gutter"]["hit_id"], "root")
        self.assertEqual(res["client"]["hit_id"], "item")
        self.assertEqual(res["client"]["local_x"], 10.0)

    def test_05_overflow_clip_clips_without_scrolling(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "direction": "rtl",
                "overflow": "clip",
                "scroll_width": 400,
                "scroll_left": -100,
                "children": [{"id": "c", "x": 10, "y": 10, "width": 40, "height": 40}],
            },
            "queries": [{"id": "q", "x": 25, "y": 25}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "c")
        self.assertEqual(r["local_x"], 15.0)

    def test_06_per_axis_overflow_clipping(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "box",
                        "x": 10,
                        "y": 10,
                        "width": 50,
                        "height": 50,
                        "overflow_x": "hidden",
                        "overflow_y": "visible",
                        "children": [{"id": "c", "x": 0, "y": 0, "width": 100, "height": 100}],
                    }
                ],
            },
            "queries": [
                {"id": "over_y", "x": 30, "y": 80},
                {"id": "over_x", "x": 80, "y": 30},
            ],
        }
        res = {r["query_id"]: r for r in engine.run(payload)["results"]}
        self.assertEqual(res["over_y"]["hit_id"], "c")
        self.assertEqual(res["over_x"]["hit_id"], "root")

    def test_07_z_index_promoted_relative_still_clipped_by_static_overflow(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "clip",
                        "x": 0,
                        "y": 0,
                        "width": 50,
                        "height": 50,
                        "overflow": "hidden",
                        "children": [
                            {"id": "rel", "position": "relative", "z_index": 20, "x": 20, "y": 0, "width": 80, "height": 50},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "in", "x": 40, "y": 25},
                {"id": "out", "x": 70, "y": 25},
            ],
        }
        res = {r["query_id"]: r for r in engine.run(payload)["results"]}
        self.assertEqual(res["in"]["hit_id"], "rel")
        self.assertEqual(res["out"]["hit_id"], "root")

    def test_08_absolute_escapes_static_clip_but_not_transformed_clip(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "static_clip",
                        "overflow": "hidden",
                        "x": 0,
                        "y": 0,
                        "width": 50,
                        "height": 50,
                        "children": [{"id": "abs_free", "position": "absolute", "x": 80, "y": 10, "width": 40, "height": 40}],
                    },
                    {
                        "id": "tf_clip",
                        "overflow": "hidden",
                        "x": 150,
                        "y": 0,
                        "width": 50,
                        "height": 50,
                        "transform": [{"type": "translate", "tx": 0, "ty": 0}],
                        "children": [{"id": "abs_trapped", "position": "absolute", "x": 30, "y": 10, "width": 60, "height": 40}],
                    },
                ],
            },
            "queries": [
                {"id": "free", "x": 95, "y": 25},
                {"id": "trapped_out", "x": 215, "y": 25},
            ],
        }
        res = {r["query_id"]: r for r in engine.run(payload)["results"]}
        self.assertEqual(res["free"]["hit_id"], "abs_free")
        self.assertEqual(res["trapped_out"]["hit_id"], "root")

    def test_09_fixed_escapes_root_scroll_unless_transformed_ancestor(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "overflow": "scroll",
                "scroll_width": 300,
                "scroll_left": 100,
                "children": [
                    {"id": "fx", "position": "fixed", "x": 150, "y": 10, "width": 40, "height": 40},
                ],
            },
            "queries": [{"id": "q", "x": 160, "y": 20}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "fx")
        self.assertEqual((r["local_x"], r["local_y"]), (10.0, 10.0))

    def test_10_negative_scale_reflection(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "children": [
                    {
                        "id": "mirrored",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 40,
                        "transform": [{"type": "scale", "sx": -1, "sy": 1}],
                    }
                ],
            },
            "queries": [{"id": "q", "x": 90, "y": 10}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "mirrored")
        self.assertEqual((r["local_x"], r["local_y"]), (10.0, 10.0))

    def test_11_rotate_45_and_skew_exact_inversion(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "rot45",
                        "x": 100,
                        "y": 100,
                        "width": 100,
                        "height": 100,
                        "transform": [{"type": "rotate", "deg": 45}],
                    }
                ],
            },
            "queries": [{"id": "q", "x": 150 + 20 * math.sqrt(2), "y": 150}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "rot45")
        self.assertAlmostEqual(r["local_x"], 70.0, places=3)
        self.assertAlmostEqual(r["local_y"], 30.0, places=3)

    def test_12_singular_matrices_and_skew90_rejected(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "s1", "x": 0, "y": 0, "width": 100, "height": 100, "transform": [{"type": "scale", "sx": 0, "sy": 1}]},
                    {"id": "s2", "x": 0, "y": 0, "width": 100, "height": 100, "transform": [{"type": "matrix", "values": [1, 2, 2, 4, 0, 0]}]},
                    {"id": "s3", "x": 0, "y": 0, "width": 100, "height": 100, "transform": [{"type": "skew", "ax": 90, "ay": 0}]},
                ],
            },
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "root")
        self.assertEqual(r["hit_chain"], ["root"])

    def test_13_zero_area_elements_rejected(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "children": [
                    {"id": "zw", "x": 10, "y": 10, "width": 0, "height": 50},
                    {"id": "zh", "x": 10, "y": 10, "width": 50, "height": 0},
                ],
            },
            "queries": [{"id": "q", "x": 10, "y": 10}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "root")

    def test_14_shared_boundary_ownership_under_dyadic_scale(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "children": [
                    {
                        "id": "p",
                        "x": 12.5,
                        "y": 6.25,
                        "width": 100,
                        "height": 50,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "scale", "sx": 0.5, "sy": 0.5}],
                        "children": [
                            {"id": "a", "x": 0, "y": 0, "width": 50, "height": 50},
                            {"id": "b", "x": 50, "y": 0, "width": 50, "height": 50},
                        ],
                    }
                ],
            },
            "queries": [{"id": "seam", "x": 37.5, "y": 18.75}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "b")
        self.assertEqual(r["hit_chain"], ["b", "p", "root"])
        self.assertEqual(r["local_x"], 0.0)

    def test_15_appendix_e_stacking_context_isolation_vs_pseudo_sc(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "z1", "position": "relative", "z_index": 1, "x": 0, "y": 0, "width": 100, "height": 100},
                    {
                        "id": "iso",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "isolation": "isolate",
                        "children": [
                            {"id": "trapped_z99", "position": "relative", "z_index": 99, "x": 0, "y": 0, "width": 100, "height": 100},
                        ],
                    },
                    {
                        "id": "pseudo",
                        "position": "relative",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "children": [
                            {"id": "escaped_z2", "position": "relative", "z_index": 2, "x": 0, "y": 0, "width": 100, "height": 100},
                        ],
                    },
                ],
            },
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "escaped_z2")
        self.assertEqual(r["hit_chain"], ["escaped_z2", "z1", "pseudo", "trapped_z99", "iso", "root"])

    def test_16_static_z_index_ignored(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "children": [
                    {"id": "a", "position": "static", "z_index": 99, "x": 0, "y": 0, "width": 100, "height": 100},
                    {"id": "b", "position": "static", "x": 0, "y": 0, "width": 100, "height": 100},
                ],
            },
            "queries": [{"id": "q", "x": 50, "y": 50}],
        }
        self.assertEqual(engine.run(payload)["results"][0]["hit_id"], "b")

    def test_17_pointer_events_none_descendant_auto_recovery(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "children": [
                    {
                        "id": "none_wrap",
                        "pointer_events": "none",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "children": [{"id": "auto_btn", "pointer_events": "auto", "x": 20, "y": 20, "width": 40, "height": 40}],
                    }
                ],
            },
            "queries": [
                {"id": "hit_auto", "x": 30, "y": 30},
                {"id": "pass_through", "x": 5, "y": 5},
            ],
        }
        res = {r["query_id"]: r for r in engine.run(payload)["results"]}
        self.assertEqual(res["hit_auto"]["hit_id"], "auto_btn")
        self.assertEqual(res["hit_auto"]["hit_chain"], ["auto_btn", "root"])
        self.assertEqual(res["pass_through"]["hit_id"], "root")

    def test_18_visibility_hidden_descendant_visible_recovery(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "children": [
                    {
                        "id": "hid",
                        "visibility": "hidden",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "children": [{"id": "vis", "visibility": "visible", "x": 20, "y": 20, "width": 40, "height": 40}],
                    }
                ],
            },
            "queries": [{"id": "q", "x": 30, "y": 30}],
        }
        r = engine.run(payload)["results"][0]
        self.assertEqual(r["hit_id"], "vis")
        self.assertEqual(r["hit_chain"], ["vis", "root"])

    def test_19_opacity_zero_still_hittable(self) -> None:
        payload = {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "children": [{"id": "invisible_hit", "opacity": 0.0, "x": 10, "y": 10, "width": 50, "height": 50}],
            },
            "queries": [{"id": "q", "x": 20, "y": 20}],
        }
        self.assertEqual(engine.run(payload)["results"][0]["hit_id"], "invisible_hit")

    def test_20_input_immutability_and_error_interface(self) -> None:
        payload = {"root": {"id": "root", "x": 0, "y": 0, "width": 10, "height": 10}, "queries": [{"id": "q", "x": 5, "y": 5}]}
        snap = copy.deepcopy(payload)
        engine.run(payload)
        self.assertEqual(payload, snap)
        with self.assertRaises(engine.HitTestError):
            engine.run({})
        with self.assertRaises(engine.HitTestError):
            engine.run({
                "root": {"id": "r", "x": 0, "y": 0, "width": 10, "height": 10, "transform": [{"type": "bogus"}]},
                "queries": [],
            })


if __name__ == "__main__":
    unittest.main()
