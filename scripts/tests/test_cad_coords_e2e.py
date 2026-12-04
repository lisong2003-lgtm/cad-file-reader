#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_coords 端到端断言：detail JSON 进 → 坐标表出（行数、轴序、坐标系判定）。

样例图没有成对坐标标注，因此核心断言是「没有就明说没有」：
points=0、crs=unknown、habit 未决，而不是编一组坐标出来。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


class CoordsExtractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-coords-")
        cls.proc, cls.data = es.run_detail_tool("cad_coords", es.sample_detail(),
                                               Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contract(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(self.data["kind"], "coords_extract")
        self.assertIs(self.data["final_quantity"], False)

    def test_row_count_consistent_with_points(self):
        self.assertEqual(self.data["points"], 0)
        self.assertEqual(self.data["csv_rows"], 0)
        self.assertEqual(self.data["coverage"]["rows"], 0)

    def test_axis_order_not_guessed_without_pairs(self):
        self.assertIs(self.data["habit"]["decided"], False,
                      "没有成对标注就不能定 X/Y 谁是北")
        self.assertTrue(self.data["habit"]["reason"])

    def test_crs_unknown_when_no_declaration(self):
        self.assertEqual(self.data["crs"]["kind"], "unknown")
        self.assertIsNone(self.data["declaration"]["crs"])
        self.assertIs(self.data["transform"]["ok"], False)

    def test_agrees_with_survey_on_same_drawing(self):
        tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-coords-x-")
        try:
            _, survey = es.run_detail_tool("cad_survey", es.sample_detail(), Path(tmp.name))
        finally:
            tmp.cleanup()
        self.assertEqual(self.data["points"], len(survey["coords"]),
                         "两个入口对「有几个坐标点」必须一致")


if __name__ == "__main__":
    unittest.main()
