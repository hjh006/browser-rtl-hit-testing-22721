#!/usr/bin/env python3
"""45 hidden evaluation scenarios for browser-rtl-hit-testing-22721 (Order #22721 / Bid #93461).

Categories:
- core (20 cases, weight 55%): Bid #93461 canonical scenario, RTL scroll mapping &
  left scrollbar gutters, nested clips & containing-block rules, 2D affine transforms &
  inversion, singular matrix rejection, CSS 2.1 Appendix E stacking contexts, and
  pointer_events / visibility descendant recovery.
- edge (19 cases, weight 35%): negative scale, zero-area elements, shared boundary
  ownership, exact dyadic rationals, skew(90), overflow:clip non-scrollability,
  per-axis overflow, static z_index non-applicability, opacity:0 hittability,
  z_index ties, display:none override immunity, and a 25-node RTL app shell stress test.
- legacy (6 cases, weight 10%): baseline LTR regression protection.
"""
from __future__ import annotations

from typing import Any, Dict, List

CASES: List[Dict[str, Any]] = [
    # =========================================================================
    # CORE (20 cases)
    # =========================================================================
    {
        "id": "core_01_bid93461_canonical_nested_rtl_scroll_translate_scale_occluder",
        "category": "core",
        "bug_class": "rtl_scroll",
        "payload": {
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
            "queries": [
                {"id": "hit_target_center", "x": 125.0, "y": 62.5},
                {"id": "just_inside_outer_clip", "x": 219.5, "y": 62.5},
                {"id": "just_outside_outer_clip", "x": 220.0, "y": 62.5},
                {"id": "occluded_left_slice", "x": 95.0, "y": 62.5},
                {"id": "occluder_right_seam", "x": 98.0, "y": 62.5},
                {"id": "outside_inner_bottom_clip", "x": 125.0, "y": 75.0},
            ],
        },
    },
    {
        "id": "core_02_rtl_initial_scroll_zero_right_aligned",
        "category": "core",
        "bug_class": "rtl_scroll",
        "payload": {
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
                "children": [
                    {"id": "left_item", "x": 20, "y": 10, "width": 80, "height": 40},
                    {"id": "right_item", "x": 380, "y": 10, "width": 100, "height": 40},
                ],
            },
            "queries": [
                {"id": "hit_right_item", "x": 110, "y": 25},
                {"id": "miss_left_item", "x": 30, "y": 25},
                {"id": "right_edge_content", "x": 179.5, "y": 25},
            ],
        },
    },
    {
        "id": "core_03_rtl_negative_scroll_left_and_clamping",
        "category": "core",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 450,
                "height": 120,
                "children": [
                    {
                        "id": "rtl_overscrolled_left",
                        "x": 0,
                        "y": 0,
                        "width": 200,
                        "height": 100,
                        "direction": "rtl",
                        "overflow": "scroll",
                        "scroll_width": 500,
                        "scroll_left": -999,
                        "children": [
                            {"id": "far_left", "x": 10, "y": 10, "width": 60, "height": 40},
                        ],
                    },
                    {
                        "id": "rtl_positive_clamped_zero",
                        "x": 220,
                        "y": 0,
                        "width": 200,
                        "height": 100,
                        "direction": "rtl",
                        "overflow": "scroll",
                        "scroll_width": 500,
                        "scroll_left": 150,
                        "children": [
                            {"id": "far_right", "x": 420, "y": 10, "width": 60, "height": 40},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "hit_far_left", "x": 25, "y": 20},
                {"id": "hit_far_right", "x": 350, "y": 20},
            ],
        },
    },
    {
        "id": "core_04_rtl_nested_double_rtl_inherited_direction",
        "category": "core",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 600,
                "scroll_height": 200,
                "scroll_left": -50,
                "children": [
                    {
                        "id": "inner_rtl_inherited",
                        "x": 300,
                        "y": 20,
                        "width": 200,
                        "height": 120,
                        "overflow": "auto",
                        "scroll_width": 500,
                        "scroll_height": 240,
                        "scroll_left": -120,
                        "scroll_top": 40,
                        "children": [
                            {"id": "leaf", "x": 200, "y": 80, "width": 60, "height": 40},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "hit_leaf", "x": 100, "y": 80},
                {"id": "hit_inner_only", "x": 60, "y": 40},
                {"id": "miss_outer", "x": 310, "y": 80},
            ],
        },
    },
    {
        "id": "core_05_rtl_left_scrollbar_gutter_vs_ltr_right_gutter",
        "category": "core",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 500,
                "height": 150,
                "children": [
                    {
                        "id": "rtl_box",
                        "x": 0,
                        "y": 0,
                        "width": 216,
                        "height": 100,
                        "direction": "rtl",
                        "overflow": "scroll",
                        "scrollbar_width": 16,
                        "scroll_width": 500,
                        "scroll_left": -100,
                        "children": [
                            {"id": "rtl_child", "x": 200, "y": 0, "width": 100, "height": 80},
                        ],
                    },
                    {
                        "id": "ltr_box",
                        "x": 250,
                        "y": 0,
                        "width": 216,
                        "height": 100,
                        "direction": "ltr",
                        "overflow": "scroll",
                        "scrollbar_width": 16,
                        "scroll_width": 500,
                        "scroll_left": 100,
                        "children": [
                            {"id": "ltr_child", "x": 200, "y": 0, "width": 120, "height": 80},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "rtl_on_left_scrollbar", "x": 10, "y": 40},
                {"id": "rtl_client_left_edge", "x": 16, "y": 40},
                {"id": "rtl_child_mid", "x": 56, "y": 40},
                {"id": "ltr_on_right_scrollbar", "x": 455, "y": 40},
                {"id": "ltr_client_inside", "x": 400, "y": 40},
            ],
        },
    },
    {
        "id": "core_06_nested_triple_overflow_clip_intersection",
        "category": "core",
        "bug_class": "clip_cb",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "clip1",
                        "x": 20,
                        "y": 20,
                        "width": 180,
                        "height": 180,
                        "overflow": "hidden",
                        "children": [
                            {
                                "id": "clip2",
                                "x": 40,
                                "y": 40,
                                "width": 120,
                                "height": 120,
                                "overflow": "clip",
                                "children": [
                                    {
                                        "id": "clip3",
                                        "x": 20,
                                        "y": 20,
                                        "width": 150,
                                        "height": 150,
                                        "overflow": "scroll",
                                        "children": [
                                            {"id": "deep_item", "x": -20, "y": -20, "width": 200, "height": 200},
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "inside_all_three", "x": 150, "y": 150},
                {"id": "outside_clip2_right", "x": 185, "y": 120},
                {"id": "outside_clip3_left", "x": 75, "y": 150},
            ],
        },
    },
    {
        "id": "core_07_static_overflow_still_clips_z_index_promoted_relative_child",
        "category": "core",
        "bug_class": "clip_cb",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "clip_box",
                        "x": 20,
                        "y": 20,
                        "width": 100,
                        "height": 100,
                        "overflow": "hidden",
                        "children": [
                            {
                                "id": "promoted_rel",
                                "position": "relative",
                                "z_index": 50,
                                "x": 50,
                                "y": 10,
                                "width": 120,
                                "height": 80,
                            }
                        ],
                    },
                    {
                        "id": "later_sibling",
                        "x": 40,
                        "y": 20,
                        "width": 160,
                        "height": 100,
                    },
                ],
            },
            "queries": [
                {"id": "inside_clip_promoted_wins", "x": 90, "y": 60},
                {"id": "outside_clip_promoted_clipped", "x": 140, "y": 60},
            ],
        },
    },
    {
        "id": "core_08_absolute_escapes_static_clip_but_not_positioned_clip",
        "category": "core",
        "bug_class": "clip_cb",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 200,
                "children": [
                    {
                        "id": "rel_outer",
                        "position": "relative",
                        "x": 10,
                        "y": 10,
                        "width": 180,
                        "height": 180,
                        "children": [
                            {
                                "id": "static_clip",
                                "position": "static",
                                "overflow": "hidden",
                                "x": 10,
                                "y": 10,
                                "width": 60,
                                "height": 60,
                                "children": [
                                    {
                                        "id": "abs_escaped",
                                        "position": "absolute",
                                        "x": 100,
                                        "y": 20,
                                        "width": 50,
                                        "height": 50,
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "id": "rel_clip",
                        "position": "relative",
                        "overflow": "hidden",
                        "x": 220,
                        "y": 10,
                        "width": 60,
                        "height": 60,
                        "children": [
                            {
                                "id": "abs_trapped",
                                "position": "absolute",
                                "x": 40,
                                "y": 10,
                                "width": 80,
                                "height": 40,
                            }
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "hit_abs_escaped", "x": 130, "y": 45},
                {"id": "hit_abs_trapped_inside", "x": 270, "y": 30},
                {"id": "miss_abs_trapped_outside", "x": 295, "y": 30},
            ],
        },
    },
    {
        "id": "core_09_fixed_escapes_scroll_clip_unless_transformed_ancestor",
        "category": "core",
        "bug_class": "clip_cb",
        "payload": {
            "viewport": {"width": 400, "height": 300},
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 600,
                "scroll_left": -150,
                "children": [
                    {
                        "id": "fixed_free",
                        "position": "fixed",
                        "x": 320,
                        "y": 10,
                        "width": 50,
                        "height": 50,
                    },
                    {
                        "id": "tf_box",
                        "x": 200,
                        "y": 20,
                        "width": 100,
                        "height": 100,
                        "overflow": "hidden",
                        "transform_origin": [0, 0],
                        "transform": [{"type": "translate", "tx": 10, "ty": 0}],
                        "children": [
                            {
                                "id": "fixed_trapped",
                                "position": "fixed",
                                "x": 50,
                                "y": 20,
                                "width": 80,
                                "height": 40,
                            }
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "hit_fixed_free_outside_root", "x": 340, "y": 30},
                {"id": "hit_fixed_trapped_inside", "x": 140, "y": 50},
                {"id": "miss_fixed_trapped_clipped", "x": 175, "y": 50},
            ],
        },
    },
    {
        "id": "core_10_transform_rotate_90_default_center_origin",
        "category": "core",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "rot90",
                        "x": 100,
                        "y": 100,
                        "width": 80,
                        "height": 40,
                        "transform": [{"type": "rotate", "deg": 90}],
                    }
                ],
            },
            "queries": [
                # Center is (140, 120); rotated 90deg CW covers [120, 160) x [80, 160)
                {"id": "hit_top_tip", "x": 150, "y": 90},
                {"id": "hit_bottom_tip", "x": 130, "y": 150},
                {"id": "miss_old_left", "x": 110, "y": 120},
            ],
        },
    },
    {
        "id": "core_11_transform_scale_default_vs_custom_origin",
        "category": "core",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 200,
                "children": [
                    {
                        "id": "scaled_zero_origin",
                        "x": 20,
                        "y": 20,
                        "width": 60,
                        "height": 40,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "scale", "sx": 2.0, "sy": 0.5}],
                    },
                    {
                        "id": "scaled_center_origin",
                        "x": 220,
                        "y": 40,
                        "width": 60,
                        "height": 40,
                        "transform": [{"type": "scale", "sx": 2.0, "sy": 2.0}],
                    },
                ],
            },
            "queries": [
                {"id": "hit_zero_origin", "x": 110, "y": 30},
                {"id": "miss_zero_origin_below", "x": 50, "y": 45},
                {"id": "hit_center_origin_expanded_left", "x": 200, "y": 30},
            ],
        },
    },
    {
        "id": "core_12_transform_skew_and_general_affine_matrix",
        "category": "core",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 300,
                "children": [
                    {
                        "id": "skewed",
                        "x": 40,
                        "y": 40,
                        "width": 80,
                        "height": 60,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "skew", "ax": 45, "ay": 0}],
                    },
                    {
                        "id": "mat_box",
                        "x": 200,
                        "y": 100,
                        "width": 80,
                        "height": 60,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "matrix", "values": [1.5, 0.5, -0.5, 1.5, 10, -5]}],
                    },
                ],
            },
            "queries": [
                # Skew(45,0): (lx, ly) -> (40 + lx + ly, 40 + ly); local (20, 40) -> (100, 80)
                {"id": "hit_skewed", "x": 100, "y": 80},
                {"id": "miss_skewed_left", "x": 55, "y": 80},
                # Matrix on local (20, 20): x'=200+10+30-10=230, y'=100-5+10+30=135
                {"id": "hit_matrix", "x": 230, "y": 135},
            ],
        },
    },
    {
        "id": "core_13_chained_transforms_and_rotated_overflow_clip_ancestor",
        "category": "core",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 400,
                "children": [
                    {
                        "id": "rot_clip_parent",
                        "x": 100,
                        "y": 100,
                        "width": 100,
                        "height": 100,
                        "overflow": "hidden",
                        "transform": [
                            {"type": "translate", "tx": 20, "ty": 0},
                            {"type": "rotate", "deg": 45},
                        ],
                        "children": [
                            {
                                "id": "child_scaled",
                                "x": 10,
                                "y": 10,
                                "width": 150,
                                "height": 80,
                                "transform_origin": [0, 0],
                                "transform": [
                                    {"type": "translate", "tx": 10, "ty": 5},
                                    {"type": "scale", "sx": 0.5, "sy": 1.0},
                                ],
                            }
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "hit_rotated_center", "x": 170, "y": 150},
                {"id": "miss_outside_rotated_diamond", "x": 120, "y": 100},
                {"id": "hit_inside_diamond_corner", "x": 170, "y": 110},
            ],
        },
    },
    {
        "id": "core_14_singular_transforms_rejected_fallthrough_to_underlying",
        "category": "core",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {"id": "backdrop", "x": 0, "y": 0, "width": 300, "height": 200},
                    {
                        "id": "zero_scale_x",
                        "x": 10,
                        "y": 10,
                        "width": 60,
                        "height": 60,
                        "transform": [{"type": "scale", "sx": 0, "sy": 1}],
                    },
                    {
                        "id": "singular_matrix",
                        "x": 90,
                        "y": 10,
                        "width": 60,
                        "height": 60,
                        "transform": [{"type": "matrix", "values": [1, 2, 2, 4, 0, 0]}],
                    },
                    {
                        "id": "singular_skew45",
                        "x": 170,
                        "y": 10,
                        "width": 60,
                        "height": 60,
                        "transform": [{"type": "skew", "ax": 45, "ay": 45}],
                    },
                ],
            },
            "queries": [
                {"id": "over_zero_scale", "x": 40, "y": 40},
                {"id": "over_singular_mat", "x": 120, "y": 40},
                {"id": "over_singular_skew", "x": 200, "y": 40},
            ],
        },
    },
    {
        "id": "core_15_stacking_context_appendix_e_full_7_layers",
        "category": "core",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "pos_z10", "position": "relative", "z_index": 10, "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "pos_z1", "position": "relative", "z_index": 1, "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "pos_auto", "position": "relative", "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "sc_z0", "position": "relative", "z_index": 0, "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "static_normal", "position": "static", "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "neg_z2", "position": "relative", "z_index": -2, "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "neg_z10", "position": "relative", "z_index": -10, "x": 10, "y": 10, "width": 100, "height": 100},
                ],
            },
            "queries": [
                {"id": "center_stack", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "core_16_stacking_context_trapping_opacity_transform_isolation",
        "category": "core",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "winner_z1",
                        "position": "relative",
                        "z_index": 1,
                        "x": 0,
                        "y": 0,
                        "width": 300,
                        "height": 100,
                    },
                    {
                        "id": "opacity_sc",
                        "x": 0,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "opacity": 0.75,
                        "children": [
                            {"id": "op_high", "position": "relative", "z_index": 999, "x": 10, "y": 10, "width": 80, "height": 80},
                        ],
                    },
                    {
                        "id": "tf_sc",
                        "x": 100,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "transform": [{"type": "translate", "tx": 0, "ty": 0}],
                        "children": [
                            {"id": "tf_high", "position": "relative", "z_index": 999, "x": 10, "y": 10, "width": 80, "height": 80},
                        ],
                    },
                    {
                        "id": "iso_sc",
                        "x": 200,
                        "y": 0,
                        "width": 100,
                        "height": 100,
                        "isolation": "isolate",
                        "children": [
                            {"id": "iso_high", "position": "relative", "z_index": 999, "x": 10, "y": 10, "width": 80, "height": 80},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "over_opacity_sc", "x": 50, "y": 50},
                {"id": "over_tf_sc", "x": 150, "y": 50},
                {"id": "over_iso_sc", "x": 250, "y": 50},
            ],
        },
    },
    {
        "id": "core_17_positioned_z_auto_pseudo_sc_allows_child_sc_escape",
        "category": "core",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "wrapper_pos_auto",
                        "position": "relative",
                        "x": 0,
                        "y": 0,
                        "width": 150,
                        "height": 150,
                        "children": [
                            {"id": "escaped_neg", "position": "relative", "z_index": -1, "x": 10, "y": 10, "width": 100, "height": 100},
                            {"id": "inflow_static", "position": "static", "x": 10, "y": 10, "width": 100, "height": 100},
                            {"id": "escaped_pos", "position": "relative", "z_index": 5, "x": 10, "y": 10, "width": 100, "height": 100},
                        ],
                    },
                    {"id": "later_static", "position": "static", "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "sibling_z2", "position": "relative", "z_index": 2, "x": 10, "y": 10, "width": 100, "height": 100},
                ],
            },
            "queries": [
                {"id": "full_stack", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "core_18_pointer_events_none_with_auto_descendant_and_clip",
        "category": "core",
        "bug_class": "pointer_vis",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {"id": "under_btn", "x": 10, "y": 10, "width": 200, "height": 120},
                    {
                        "id": "overlay_none",
                        "position": "relative",
                        "z_index": 10,
                        "pointer_events": "none",
                        "overflow": "hidden",
                        "x": 20,
                        "y": 20,
                        "width": 100,
                        "height": 80,
                        "children": [
                            {
                                "id": "modal_auto",
                                "pointer_events": "auto",
                                "x": 40,
                                "y": 20,
                                "width": 100,
                                "height": 40,
                                "children": [
                                    {"id": "modal_inner_inherited_auto", "x": 10, "y": 10, "width": 30, "height": 20},
                                ],
                            }
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "pass_through_none_to_under", "x": 30, "y": 30},
                {"id": "hit_auto_child_and_inherited_grandchild", "x": 80, "y": 55},
                {"id": "auto_child_still_clipped_by_none_parent", "x": 130, "y": 55},
            ],
        },
    },
    {
        "id": "core_19_visibility_hidden_with_visible_descendant",
        "category": "core",
        "bug_class": "pointer_vis",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "bg", "x": 0, "y": 0, "width": 200, "height": 200},
                    {
                        "id": "hidden_panel",
                        "position": "relative",
                        "z_index": 3,
                        "visibility": "hidden",
                        "x": 10,
                        "y": 10,
                        "width": 150,
                        "height": 150,
                        "children": [
                            {
                                "id": "still_hidden_child",
                                "x": 10,
                                "y": 10,
                                "width": 40,
                                "height": 40,
                            },
                            {
                                "id": "visible_badge",
                                "visibility": "visible",
                                "x": 60,
                                "y": 60,
                                "width": 50,
                                "height": 50,
                                "children": [
                                    {"id": "badge_icon", "x": 10, "y": 10, "width": 20, "height": 20},
                                ],
                            },
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "through_hidden_to_bg", "x": 30, "y": 30},
                {"id": "hit_visible_badge_icon", "x": 85, "y": 85},
            ],
        },
    },
    {
        "id": "core_20_grand_combined_rtl_scrollbar_clip_transform_stacking_pe",
        "category": "core",
        "bug_class": "rtl_scroll",
        "payload": {
            "viewport": {"width": 400, "height": 300},
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 300,
                "direction": "rtl",
                "children": [
                    {
                        "id": "rtl_scroller",
                        "x": 20,
                        "y": 20,
                        "width": 216,
                        "height": 160,
                        "overflow": "scroll",
                        "scrollbar_width": 16,
                        "scroll_width": 500,
                        "scroll_left": -100,
                        "children": [
                            {
                                "id": "rot_card",
                                "x": 240,
                                "y": 20,
                                "width": 80,
                                "height": 80,
                                "overflow": "hidden",
                                "transform": [{"type": "rotate", "deg": 90}],
                                "children": [
                                    {"id": "card_btn", "x": 10, "y": 10, "width": 40, "height": 30},
                                ],
                            }
                        ],
                    },
                    {
                        "id": "glass_none",
                        "position": "relative",
                        "z_index": 20,
                        "pointer_events": "none",
                        "x": 0,
                        "y": 0,
                        "width": 400,
                        "height": 300,
                    },
                ],
            },
            "queries": [
                # rtl_scroller client_x0=16, client_w=200, max_scroll_x=300, scroll_origin_x=200
                # screen x=28 -> local lx=8 (in left scrollbar [0,16)) -> hits rtl_scroller only
                {"id": "hit_rtl_left_scrollbar", "x": 28, "y": 80},
                # card_btn local (20, 15) in rot_card local -> (30, 25);
                # rot_card center=(40,40), rot90CW: (x,y)->(40-(y-40), 40+(x-40))=(55, 30)
                # outer_cx = 240 + 55 = 295, outer_cy = 20 + 30 = 50
                # outer_lx = (295 - 200) + 16 = 111, screen_x = 131, screen_y = 70
                {"id": "hit_rotated_card_btn_through_glass", "x": 131, "y": 70},
            ],
        },
    },

    # =========================================================================
    # EDGE (19 cases)
    # =========================================================================
    {
        "id": "edge_01_negative_scale_reflection_and_winding",
        "category": "edge",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 400,
                "height": 200,
                "children": [
                    {
                        "id": "mirror_x",
                        "x": 20,
                        "y": 20,
                        "width": 100,
                        "height": 60,
                        "overflow": "hidden",
                        "transform": [{"type": "scale", "sx": -1, "sy": 1}],
                        "children": [
                            {"id": "icon_left", "x": 10, "y": 10, "width": 30, "height": 20},
                        ],
                    },
                    {
                        "id": "flip_both_dyadic",
                        "x": 200,
                        "y": 40,
                        "width": 80,
                        "height": 40,
                        "transform_origin": [40, 20],
                        "transform": [{"type": "scale", "sx": -0.5, "sy": -2.0}],
                    },
                ],
            },
            "queries": [
                # mirror_x center=(50,30); icon_left local [10,40) mirrors to mirror_x screen [80, 110)
                {"id": "hit_mirrored_icon", "x": 95, "y": 40},
                {"id": "miss_unmirrored_side", "x": 40, "y": 40},
                # flip_both_dyadic: origin (40,20) in box at (200,40) -> center (240, 60)
                # screen (235, 50) -> rel (-5,-10) -> /(-0.5,-2.0)=(+10,+5) -> local (50, 25)
                {"id": "hit_flip_both", "x": 235, "y": 50},
            ],
        },
    },
    {
        "id": "edge_02_zero_area_elements_never_hittable",
        "category": "edge",
        "bug_class": "clip_cb",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "zero_w", "x": 50, "y": 50, "width": 0, "height": 80},
                    {"id": "zero_h", "x": 50, "y": 50, "width": 80, "height": 0},
                    {"id": "zero_both", "x": 50, "y": 50, "width": 0, "height": 0},
                    {
                        "id": "zero_clip_parent",
                        "x": 100,
                        "y": 100,
                        "width": 0,
                        "height": 50,
                        "overflow": "hidden",
                        "children": [
                            {"id": "trapped_in_zero_clip", "x": 0, "y": 0, "width": 50, "height": 50},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "at_zero_origin", "x": 50, "y": 50},
                {"id": "at_zero_clip_child", "x": 110, "y": 110},
            ],
        },
    },
    {
        "id": "edge_03_shared_boundary_ownership_exact_dyadic_rationals",
        "category": "edge",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "children": [
                    {
                        "id": "dyadic_parent",
                        "x": 12.5,
                        "y": 6.25,
                        "width": 100.0,
                        "height": 50.0,
                        "transform_origin": [0, 0],
                        "transform": [{"type": "scale", "sx": 0.5, "sy": 0.5}],
                        "children": [
                            {"id": "tile_a", "x": 0.0, "y": 0.0, "width": 50.0, "height": 50.0},
                            {"id": "tile_b", "x": 50.0, "y": 0.0, "width": 50.0, "height": 50.0},
                        ],
                    }
                ],
            },
            "queries": [
                # Seam in local space is x=50.0 -> screen x = 12.5 + 0.5*50.0 = 37.5
                {"id": "left_of_seam", "x": 37.25, "y": 18.75},
                {"id": "exact_seam_belongs_to_tile_b", "x": 37.5, "y": 18.75},
                {"id": "right_outer_edge_excluded", "x": 62.5, "y": 18.75},
            ],
        },
    },
    {
        "id": "edge_04_rtl_overflow_clip_clips_but_never_scrolls",
        "category": "edge",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 100,
                "direction": "rtl",
                "overflow": "clip",
                "scroll_width": 500,
                "scroll_left": -150,
                "children": [
                    {"id": "at_zero", "x": 10, "y": 10, "width": 50, "height": 40},
                    {"id": "at_overflow", "x": 220, "y": 10, "width": 50, "height": 40},
                ],
            },
            "queries": [
                {"id": "hit_unscrolled_at_zero", "x": 30, "y": 25},
                {"id": "miss_clipped_at_overflow", "x": 230, "y": 25},
            ],
        },
    },
    {
        "id": "edge_05_rtl_overflow_visible_ignores_scroll_and_allows_overflow",
        "category": "edge",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
                "direction": "rtl",
                "overflow": "visible",
                "scroll_width": 400,
                "scroll_left": -100,
                "children": [
                    {"id": "overflow_child", "x": 150, "y": 10, "width": 60, "height": 40},
                ],
            },
            "queries": [
                {"id": "hit_overflow_child_outside_root", "x": 170, "y": 25},
            ],
        },
    },
    {
        "id": "edge_06_per_axis_overflow_x_hidden_overflow_y_visible",
        "category": "edge",
        "bug_class": "clip_cb",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 300,
                "children": [
                    {
                        "id": "clip_x_only",
                        "x": 20,
                        "y": 20,
                        "width": 80,
                        "height": 60,
                        "overflow_x": "hidden",
                        "overflow_y": "visible",
                        "children": [
                            {"id": "tall_wide", "x": 0, "y": 0, "width": 150, "height": 150},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "hit_overflow_y_allowed", "x": 50, "y": 120},
                {"id": "miss_overflow_x_clipped", "x": 130, "y": 50},
            ],
        },
    },
    {
        "id": "edge_07_static_z_index_ignored",
        "category": "edge",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "static_z100", "position": "static", "z_index": 100, "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "later_static", "position": "static", "x": 10, "y": 10, "width": 100, "height": 100},
                ],
            },
            "queries": [
                {"id": "later_static_beats_static_z100", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "edge_08_static_opacity_with_z_index_uses_layer6_not_z_index",
        "category": "edge",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "rel_z1",
                        "position": "relative",
                        "z_index": 1,
                        "x": 10,
                        "y": 10,
                        "width": 100,
                        "height": 100,
                    },
                    {
                        "id": "static_op_z50",
                        "position": "static",
                        "opacity": 0.5,
                        "z_index": 50,
                        "x": 10,
                        "y": 10,
                        "width": 100,
                        "height": 100,
                    },
                ],
            },
            "queries": [
                {"id": "rel_z1_beats_static_op_z50", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "edge_09_opacity_zero_still_hittable_and_creates_sc",
        "category": "edge",
        "bug_class": "pointer_vis",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "rel_z1", "position": "relative", "z_index": 1, "x": 50, "y": 50, "width": 80, "height": 80},
                    {
                        "id": "op_zero",
                        "x": 10,
                        "y": 10,
                        "width": 100,
                        "height": 100,
                        "opacity": 0.0,
                        "children": [
                            {"id": "trapped_z99", "position": "relative", "z_index": 99, "x": 10, "y": 10, "width": 50, "height": 50},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "hit_op_zero_directly", "x": 15, "y": 15},
                {"id": "rel_z1_beats_trapped_in_op_zero", "x": 60, "y": 60},
            ],
        },
    },
    {
        "id": "edge_10_negative_z_inside_isolated_sc_above_sc_background",
        "category": "edge",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "iso_card",
                        "x": 20,
                        "y": 20,
                        "width": 120,
                        "height": 120,
                        "isolation": "isolate",
                        "children": [
                            {"id": "card_text", "x": 40, "y": 40, "width": 40, "height": 40},
                            {"id": "card_neg_bg", "position": "relative", "z_index": -5, "x": 0, "y": 0, "width": 120, "height": 120},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "center_text_top", "x": 80, "y": 80},
                {"id": "edge_neg_above_card_bg", "x": 30, "y": 30},
            ],
        },
    },
    {
        "id": "edge_11_singular_parent_blocks_static_and_fixed_children",
        "category": "edge",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "collapsed_parent",
                        "x": 10,
                        "y": 10,
                        "width": 100,
                        "height": 100,
                        "transform": [{"type": "scale", "sx": 0, "sy": 1}],
                        "children": [
                            {"id": "static_child", "x": 0, "y": 0, "width": 80, "height": 80},
                            {"id": "fixed_child", "position": "fixed", "x": 0, "y": 0, "width": 80, "height": 80},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "over_collapsed", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "edge_12_skew_90_singular_rejected_without_crash",
        "category": "edge",
        "bug_class": "transform",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "bad_skew",
                        "x": 20,
                        "y": 20,
                        "width": 80,
                        "height": 80,
                        "transform": [{"type": "skew", "ax": 90, "ay": 0}],
                    }
                ],
            },
            "queries": [
                {"id": "over_bad_skew", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "edge_13_empty_transform_list_is_not_sc_or_cb",
        "category": "edge",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "overflow": "scroll",
                "scroll_width": 400,
                "scroll_left": 50,
                "children": [
                    {
                        "id": "empty_tf",
                        "x": 60,
                        "y": 10,
                        "width": 80,
                        "height": 80,
                        "transform": [],
                        "children": [
                            {"id": "high_z_escaped", "position": "relative", "z_index": 20, "x": 0, "y": 0, "width": 80, "height": 80},
                            {"id": "fixed_not_trapped", "position": "fixed", "x": 150, "y": 150, "width": 40, "height": 40},
                        ],
                    },
                    {"id": "sib_z5", "position": "relative", "z_index": 5, "x": 60, "y": 10, "width": 80, "height": 80},
                ],
            },
            "queries": [
                {"id": "high_z_beats_sib_z5", "x": 40, "y": 40},
                {"id": "fixed_stays_viewport", "x": 165, "y": 165},
            ],
        },
    },
    {
        "id": "edge_14_z_index_ties_dom_order_positive_and_negative",
        "category": "edge",
        "bug_class": "stacking",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "p1", "position": "relative", "z_index": 3, "x": 10, "y": 10, "width": 80, "height": 80},
                    {"id": "p2", "position": "relative", "z_index": 3, "x": 10, "y": 10, "width": 80, "height": 80},
                    {"id": "n1", "position": "relative", "z_index": -3, "x": 10, "y": 10, "width": 80, "height": 80},
                    {"id": "n2", "position": "relative", "z_index": -3, "x": 10, "y": 10, "width": 80, "height": 80},
                ],
            },
            "queries": [
                {"id": "ties", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "edge_15_mixed_direction_rtl_ltr_rtl_inheritance",
        "category": "edge",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 150,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 300,
                "scroll_left": 0,
                "children": [
                    {
                        "id": "mid_ltr",
                        "x": 100,
                        "y": 10,
                        "width": 160,
                        "height": 120,
                        "direction": "ltr",
                        "overflow": "scroll",
                        "scroll_width": 360,
                        "scroll_left": 50,
                        "children": [
                            {
                                "id": "deep_rtl",
                                "x": 60,
                                "y": 10,
                                "width": 100,
                                "height": 80,
                                "direction": "rtl",
                                "overflow": "scroll",
                                "scroll_width": 250,
                                "scroll_left": -30,
                                "children": [
                                    {"id": "target", "x": 130, "y": 10, "width": 40, "height": 40},
                                ],
                            }
                        ],
                    }
                ],
            },
            "queries": [
                # root scroll_origin_x=100; mid_ltr starts at screen x=0 (cx=100)
                # mid_ltr scroll_origin_x=50; deep_rtl starts at mid_ltr lx=10 -> screen x=10
                # deep_rtl max_scroll_x=150, scroll_left=-30 -> scroll_origin_x=120
                # target x=130 -> deep_rtl lx=10 -> screen x=20..60
                {"id": "hit_deep_rtl_target", "x": 35, "y": 40},
            ],
        },
    },
    {
        "id": "edge_16_rtl_scroll_width_smaller_than_client_and_both_scrollbars",
        "category": "edge",
        "bug_class": "rtl_scroll",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 220,
                "height": 120,
                "direction": "rtl",
                "overflow": "scroll",
                "scrollbar_width": 20,
                "scrollbar_height": 20,
                "scroll_width": 120,
                "scroll_height": 200,
                "scroll_left": -80,
                "scroll_top": 30,
                "children": [
                    {"id": "item", "x": 10, "y": 40, "width": 80, "height": 50},
                ],
            },
            "queries": [
                {"id": "hit_left_scrollbar", "x": 10, "y": 50},
                {"id": "hit_bottom_scrollbar", "x": 80, "y": 110},
                {"id": "hit_bottom_left_corner", "x": 10, "y": 110},
                {"id": "hit_item_unshifted_x_scrolled_y", "x": 45, "y": 30},
            ],
        },
    },
    {
        "id": "edge_17_display_none_eliminates_visible_auto_fixed_descendants",
        "category": "edge",
        "bug_class": "pointer_vis",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "gone_parent",
                        "display": "none",
                        "x": 0,
                        "y": 0,
                        "width": 200,
                        "height": 200,
                        "children": [
                            {
                                "id": "zombie_fixed",
                                "display": "block",
                                "visibility": "visible",
                                "pointer_events": "auto",
                                "position": "fixed",
                                "z_index": 999,
                                "x": 10,
                                "y": 10,
                                "width": 100,
                                "height": 100,
                            }
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "zombie_must_not_hit", "x": 50, "y": 50},
            ],
        },
    },
    {
        "id": "edge_18_three_level_pointer_events_and_visibility_toggles",
        "category": "edge",
        "bug_class": "pointer_vis",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {
                        "id": "l1_none_hid",
                        "pointer_events": "none",
                        "visibility": "hidden",
                        "x": 0,
                        "y": 0,
                        "width": 200,
                        "height": 200,
                        "children": [
                            {
                                "id": "l2_auto_vis",
                                "pointer_events": "auto",
                                "visibility": "visible",
                                "x": 10,
                                "y": 10,
                                "width": 180,
                                "height": 180,
                                "children": [
                                    {
                                        "id": "l3_none_only",
                                        "pointer_events": "none",
                                        "x": 10,
                                        "y": 10,
                                        "width": 160,
                                        "height": 160,
                                        "children": [
                                            {
                                                "id": "l4_auto_vis",
                                                "pointer_events": "auto",
                                                "x": 10,
                                                "y": 10,
                                                "width": 100,
                                                "height": 100,
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "deep_toggle", "x": 60, "y": 60},
            ],
        },
    },
    {
        "id": "edge_19_complex_rtl_app_shell_25_nodes_stress",
        "category": "edge",
        "bug_class": "rtl_scroll",
        "payload": {
            "viewport": {"width": 600, "height": 400},
            "root": {
                "id": "app_root",
                "x": 0,
                "y": 0,
                "width": 600,
                "height": 400,
                "direction": "rtl",
                "overflow": "scroll",
                "scroll_width": 900,
                "scroll_height": 600,
                "scroll_left": -100,
                "scroll_top": 40,
                "children": [
                    {
                        "id": "fixed_topbar",
                        "position": "fixed",
                        "z_index": 10,
                        "x": 0,
                        "y": 0,
                        "width": 600,
                        "height": 40,
                        "children": [
                            {"id": "nav_logo", "x": 520, "y": 5, "width": 60, "height": 30},
                            {"id": "nav_search", "x": 200, "y": 5, "width": 180, "height": 30},
                        ],
                    },
                    {
                        "id": "rtl_sidebar",
                        "x": 620,
                        "y": 60,
                        "width": 160,
                        "height": 300,
                        "overflow": "scroll",
                        "scrollbar_width": 12,
                        "scroll_width": 248,
                        "scroll_height": 500,
                        "scroll_left": -50,
                        "scroll_top": 20,
                        "children": [
                            {"id": "side_item_1", "x": 60, "y": 30, "width": 100, "height": 40},
                            {"id": "side_item_2", "x": 60, "y": 90, "width": 100, "height": 40},
                        ],
                    },
                    {
                        "id": "carousel_viewport",
                        "x": 240,
                        "y": 80,
                        "width": 320,
                        "height": 220,
                        "overflow": "hidden",
                        "children": [
                            {
                                "id": "carousel_track",
                                "x": 20,
                                "y": 20,
                                "width": 280,
                                "height": 180,
                                "transform_origin": [0, 0],
                                "transform": [
                                    {"type": "translate", "tx": 10, "ty": 0},
                                    {"type": "scale", "sx": 1.25, "sy": 1.0},
                                ],
                                "children": [
                                    {
                                        "id": "card_iso",
                                        "x": 10,
                                        "y": 10,
                                        "width": 120,
                                        "height": 100,
                                        "isolation": "isolate",
                                        "children": [
                                            {"id": "card_bg_neg", "position": "relative", "z_index": -1, "x": 0, "y": 0, "width": 120, "height": 100},
                                            {"id": "card_cta", "x": 20, "y": 30, "width": 60, "height": 40},
                                            {"id": "card_z99", "position": "relative", "z_index": 99, "x": 70, "y": 30, "width": 40, "height": 40},
                                        ],
                                    },
                                    {
                                        "id": "card_flipped",
                                        "x": 140,
                                        "y": 10,
                                        "width": 80,
                                        "height": 80,
                                        "transform": [{"type": "scale", "sx": -1, "sy": 1}],
                                        "children": [
                                            {"id": "flipped_chip", "x": 10, "y": 10, "width": 20, "height": 20},
                                        ],
                                    },
                                    {
                                        "id": "card_singular",
                                        "x": 0,
                                        "y": 120,
                                        "width": 100,
                                        "height": 40,
                                        "transform": [{"type": "scale", "sx": 0, "sy": 1}],
                                    },
                                ],
                            },
                            {
                                "id": "badge_rel_clipped",
                                "position": "relative",
                                "z_index": 30,
                                "x": 280,
                                "y": 10,
                                "width": 80,
                                "height": 40,
                            },
                        ],
                    },
                    {
                        "id": "modal_layer",
                        "position": "fixed",
                        "z_index": 20,
                        "pointer_events": "none",
                        "x": 0,
                        "y": 0,
                        "width": 600,
                        "height": 400,
                        "children": [
                            {
                                "id": "modal_dialog",
                                "pointer_events": "auto",
                                "x": 200,
                                "y": 150,
                                "width": 120,
                                "height": 80,
                                "children": [
                                    {"id": "modal_ok", "x": 20, "y": 40, "width": 40, "height": 20},
                                    {"id": "modal_ghost", "visibility": "hidden", "x": 70, "y": 40, "width": 40, "height": 20},
                                ],
                            }
                        ],
                    },
                    {
                        "id": "hidden_debug_drawer",
                        "display": "none",
                        "x": 0,
                        "y": 0,
                        "width": 600,
                        "height": 400,
                        "children": [
                            {"id": "debug_btn", "position": "fixed", "z_index": 999, "x": 0, "y": 0, "width": 600, "height": 400},
                        ],
                    },
                ],
            },
            "queries": [
                {"id": "q_topbar_logo", "x": 550, "y": 20},
                {"id": "q_sidebar_left_gutter", "x": 425, "y": 100},
                {"id": "q_sidebar_item1", "x": 460, "y": 60},
                {"id": "q_carousel_card_cta", "x": 120, "y": 115},
                {"id": "q_modal_ok_beats_carousel", "x": 230, "y": 200},
                {"id": "q_modal_ghost_falls_to_dialog", "x": 280, "y": 200},
                {"id": "q_badge_inside_clip", "x": 350, "y": 70},
                {"id": "q_badge_outside_clip", "x": 380, "y": 70},
                {"id": "q_flipped_chip", "x": 325, "y": 90},
                {"id": "q_over_singular", "x": 100, "y": 200},
                {"id": "q_outside_viewport", "x": 610, "y": 10},
            ],
        },
    },

    # =========================================================================
    # LEGACY (6 cases)
    # =========================================================================
    {
        "id": "legacy_01_single_root_hit_and_miss",
        "category": "legacy",
        "bug_class": "general",
        "payload": {
            "root": {"id": "root", "x": 5, "y": 10, "width": 100, "height": 80},
            "queries": [
                {"id": "hit", "x": 55, "y": 50},
                {"id": "miss", "x": 120, "y": 50},
            ],
        },
    },
    {
        "id": "legacy_02_nested_ltr_static_boxes",
        "category": "legacy",
        "bug_class": "general",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 300,
                "height": 200,
                "children": [
                    {
                        "id": "box_a",
                        "x": 20,
                        "y": 20,
                        "width": 180,
                        "height": 120,
                        "children": [
                            {"id": "box_b", "x": 30, "y": 30, "width": 60, "height": 40},
                        ],
                    }
                ],
            },
            "queries": [
                {"id": "deep", "x": 70, "y": 65},
                {"id": "mid", "x": 30, "y": 30},
            ],
        },
    },
    {
        "id": "legacy_03_overlapping_static_siblings_dom_order",
        "category": "legacy",
        "bug_class": "general",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 200,
                "children": [
                    {"id": "s1", "x": 10, "y": 10, "width": 100, "height": 100},
                    {"id": "s2", "x": 30, "y": 30, "width": 100, "height": 100},
                    {"id": "s3", "x": 50, "y": 50, "width": 100, "height": 100},
                ],
            },
            "queries": [
                {"id": "triple_overlap", "x": 75, "y": 75},
                {"id": "s1_only", "x": 15, "y": 15},
            ],
        },
    },
    {
        "id": "legacy_04_half_open_boundaries_and_seam",
        "category": "legacy",
        "bug_class": "general",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 50,
                "children": [
                    {"id": "left", "x": 0, "y": 0, "width": 50, "height": 50},
                    {"id": "right", "x": 50, "y": 0, "width": 50, "height": 50},
                ],
            },
            "queries": [
                {"id": "seam", "x": 50, "y": 25},
                {"id": "top_left", "x": 0, "y": 0},
                {"id": "bottom_excl", "x": 25, "y": 50},
            ],
        },
    },
    {
        "id": "legacy_05_simple_ltr_scroll_both_axes",
        "category": "legacy",
        "bug_class": "general",
        "payload": {
            "root": {
                "id": "root",
                "x": 0,
                "y": 0,
                "width": 200,
                "height": 120,
                "direction": "ltr",
                "overflow": "scroll",
                "scroll_width": 400,
                "scroll_height": 300,
                "scroll_left": 80,
                "scroll_top": 60,
                "children": [
                    {"id": "cell", "x": 100, "y": 80, "width": 70, "height": 50},
                ],
            },
            "queries": [
                {"id": "hit_cell", "x": 50, "y": 40},
                {"id": "outside_scroll_box", "x": 220, "y": 40},
            ],
        },
    },
    {
        "id": "legacy_06_viewport_clip_and_empty_queries",
        "category": "legacy",
        "bug_class": "general",
        "payload": {
            "viewport": {"width": 100, "height": 100},
            "root": {"id": "root", "x": 0, "y": 0, "width": 200, "height": 200},
            "queries": [
                {"id": "in_vp", "x": 90, "y": 90},
                {"id": "out_vp", "x": 150, "y": 50},
            ],
        },
    },
]
