#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""polyline_area 的断言型测试：含 bulge 圆弧的面积必须与手算值相等。

为什么值得单独测：鞋带公式对圆弧是错的——圆角、圆形构件、弧形墙会被算成内接多边形，
面积系统性偏小，且偏小多少取决于弧有多弯，看结果看不出来。这里每个期望值都能手算复核。
"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from cad_common import polyline_area  # noqa: E402

RECT = [(0.0, 0.0), (3000.0, 0.0), (3000.0, 2000.0), (0.0, 2000.0)]
RECT_AREA = 3000.0 * 2000.0
R = 1000.0


class PolylineAreaTest(unittest.TestCase):
    def assertArea(self, got, want, msg=""):
        self.assertIsNotNone(got, msg)
        self.assertAlmostEqual(got, want, places=6, msg=msg)

    def test_plain_rectangle(self):
        self.assertArea(polyline_area(RECT), RECT_AREA)

    def test_explicit_closing_point_not_double_counted(self):
        # 首尾同点是常见写法（DXF 里 close=True 的另一种表达），不能多算一条零长边
        self.assertArea(polyline_area(RECT + [RECT[0]]), RECT_AREA)

    def test_circle_from_two_bulges(self):
        # 直径 2000 的圆 = 两段半圆；鞋带项为 0，面积全部来自弓形
        self.assertArea(polyline_area([(0, 0), (0, 2000)], [1, 1]), math.pi * R * R)

    def test_circle_direction_does_not_change_area(self):
        self.assertArea(polyline_area([(0, 0), (0, 2000)], [-1, -1]), math.pi * R * R)

    def test_outward_bulge_adds_segment_area(self):
        # 逆时针矩形上，最后一条边 (0,2000)->(0,0) 用 bulge=-1 向外凸出半圆
        got = polyline_area(RECT, [0, 0, 0, -1])
        self.assertArea(got, RECT_AREA + math.pi * R * R / 2)

    def test_inward_bulge_subtracts_segment_area(self):
        # 同一条边 bulge=+1 向多边形内部凹进
        got = polyline_area(RECT, [0, 0, 0, 1])
        self.assertArea(got, RECT_AREA - math.pi * R * R / 2)

    def test_quarter_round_corner(self):
        # 1000×1000 方形，最后一条边换成弦长 1000、圆心角 90° 的外凸圆弧：
        # r = 1000 / (2·sin45°)，弓形面积 = r²(π/2 − 1)/2
        pts = [(0.0, 0.0), (1000.0, 0.0), (1000.0, 1000.0), (0.0, 1000.0)]
        b = math.tan(math.pi / 8)          # 90° 弧的 bulge
        r = 1000.0 / (2 * math.sin(math.pi / 4))
        segment = r * r * (math.pi / 2 - math.sin(math.pi / 2)) / 2
        self.assertArea(polyline_area(pts, [0, 0, 0, -b]), 1_000_000.0 + segment)
        self.assertArea(polyline_area(pts, [0, 0, 0, b]), 1_000_000.0 - segment)

    def test_degenerate_inputs_return_none(self):
        self.assertIsNone(polyline_area([]))
        self.assertIsNone(polyline_area([(0, 0), (1, 1)]))
        self.assertIsNone(polyline_area([(0, 0), ("a", 1), (1, 1)]))


if __name__ == "__main__":
    unittest.main()
