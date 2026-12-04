#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_scan --with-area 端到端：DXF 文件进 → closed_areas 出，面积对得上手算值。

三个真实场景各一条断言：
1. 规则矩形（3000×2000）
2. 带 bulge 的圆（两个半圆拼成，面积 πr²）
3. 未闭合多段线不该出现在结果里（不闭合就没有面积）
"""
from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


class ScanAreaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-area-")
        root = Path(cls.tmp.name)

        def build(doc):
            msp = doc.modelspace()
            msp.add_text("面积测试图", height=200).set_placement((0, 6000))
            msp.add_lwpolyline([(0, 0), (3000, 0), (3000, 2000), (0, 2000)],
                               close=True, dxfattribs={"layer": "ROOM"})
            # 圆：两点 + 两段半圆，半径 1000
            msp.add_lwpolyline([(0, 0, 1), (2000, 0, 1)], format="xyb",
                               close=True, dxfattribs={"layer": "ROUND"})
            # 不闭合的三段折线：没有面积，不应出现
            msp.add_lwpolyline([(5000, 0), (6000, 0), (6000, 1000)],
                               dxfattribs={"layer": "OPEN"})

        cls.dxf = es.make_dxf(root / "areas.dxf", build)
        cls.detail = root / "detail.json"
        cls.proc = es.run_script("cad_scan", cls.dxf, "--with-area", "--with-geom",
                                 "--detail-json", cls.detail, "-o", root / "scan.md")
        import json
        cls.data = json.loads(cls.detail.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def by_layer(self, name):
        return [r for r in self.data.get("closed_areas") or [] if r.get("layer") == name]

    def test_contract(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertIn("closed_areas", self.data)

    def test_rectangle_area_matches_hand_calc(self):
        rows = self.by_layer("ROOM")
        self.assertEqual(len(rows), 1, rows)
        self.assertAlmostEqual(rows[0]["area"], 3000 * 2000, places=3)
        self.assertEqual(rows[0]["vertices"], 4)
        self.assertIs(rows[0]["has_bulge"], False)

    def test_circle_area_uses_bulge_not_inscribed_polygon(self):
        rows = self.by_layer("ROUND")
        self.assertEqual(len(rows), 1, rows)
        self.assertIs(rows[0]["has_bulge"], True)
        # 内接多边形（两点）面积会是 0；能出 πr² 才说明真的展开了圆弧
        self.assertAlmostEqual(rows[0]["area"], math.pi * 1000 ** 2, places=3)

    def test_open_polyline_has_no_area(self):
        self.assertEqual(self.by_layer("OPEN"), [], "未闭合多段线不能给面积")

    def test_areas_absent_without_flag(self):
        with tempfile.TemporaryDirectory(prefix="cad-e2e-area-off-") as tmpd:
            detail = Path(tmpd) / "d.json"
            es.run_script("cad_scan", self.dxf, "--detail-json", detail,
                          "-o", Path(tmpd) / "s.md")
            import json
            data = json.loads(detail.read_text(encoding="utf-8"))
        self.assertEqual(data.get("closed_areas"), [], "没加 --with-area 就该是空表")


if __name__ == "__main__":
    unittest.main()
