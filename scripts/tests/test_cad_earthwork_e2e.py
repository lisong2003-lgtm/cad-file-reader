#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_earthwork 端到端断言：detail JSON 进 → 土方前置盘点出。

重点断言「没有地形数据时必须明确判不能算」——这一支错了，下游会拿着一张
平面图算出方量来，是这类工具最贵的错。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


class EarthworkPrecheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-earth-")
        cls.proc, cls.data = es.run_detail_tool("cad_earthwork", es.sample_detail(),
                                                Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contract(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(self.data["kind"], "earthwork_precheck")
        self.assertIs(self.data["final_quantity"], False, "本工具不出土方量")

    def test_all_four_terrain_channels_are_absent_on_flat_plan(self):
        self.assertIs(self.data["grid"]["is_grid"], False)
        self.assertIs(self.data["contour"]["found"], False)
        self.assertIs(self.data["section"]["found"], False)
        self.assertEqual(self.data["point_cloud"]["count"], 0)

    def test_verdict_refuses_to_compute(self):
        verdict = self.data["verdict"]
        self.assertIs(verdict["can"], False, "四类地形数据都没有，不能判可算")
        self.assertTrue(verdict["reason"])
        self.assertGreaterEqual(len(verdict["need"]), 1, "必须给出需要补什么")

    def test_elevation_stats_not_faked_when_empty(self):
        self.assertEqual(self.data["elev_labels"], [])
        self.assertIsNone(self.data["elev_range"], "没有高程点就不该编一个范围出来")
        self.assertEqual(self.data["elev_label_stats"]["count"], 0)


if __name__ == "__main__":
    unittest.main()
