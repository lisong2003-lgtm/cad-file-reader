#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_elevation 端到端断言：detail JSON 进 → 高程/单位/坐标系体检出。

样例是纯平面图（全部 Z=0），所以要断言的是判定链走对了：
flat → 不能做地形分析 → 坐标系判为本地坐标而不是硬套高斯投影。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


class ElevationProfileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-elev-")
        cls.proc, cls.data = es.run_detail_tool("cad_elevation", es.sample_detail(),
                                               Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contract(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(self.data["kind"], "elevation_profile")
        self.assertIs(self.data["final_quantity"], False)

    def test_flat_drawing_detected(self):
        prof = self.data["z_profile"]
        self.assertEqual(prof["kind"], "flat")
        self.assertEqual(prof["segments"], 4, "样例 4 段")
        self.assertEqual(prof["nonzero_segments"], 0)
        self.assertEqual(prof["nonzero_ratio"], 0.0)

    def test_local_crs_not_mistaken_for_national_grid(self):
        crs = self.data["crs"]
        self.assertEqual(crs["kind"], "local")
        self.assertTrue(crs["reason"])
        self.assertEqual(crs["center"], [1500.0, 1000.0], "主簇中心应是 3000x2000 矩形的形心")

    def test_no_point_cloud_channels(self):
        self.assertEqual(self.data["point_cloud"]["kind"], "none")
        self.assertEqual(self.data["point_cloud"]["channels"], {})
        self.assertEqual(self.data["point_cloud"]["points"], 0)

    def test_verdict_blocks_terrain_analysis(self):
        verdict = self.data["verdict"]
        self.assertIs(verdict["can_terrain_analysis"], False)
        self.assertTrue(verdict["reason"])
        self.assertGreaterEqual(len(verdict["need"]), 1)

    def test_unit_stays_unknown_instead_of_guessing(self):
        self.assertEqual(self.data["unit"]["likely"], "unknown",
                         "没有任何单位线索时应留 unknown，不猜 mm 或 m")


if __name__ == "__main__":
    unittest.main()
