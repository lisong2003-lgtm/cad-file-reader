#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_construction_joint 端到端断言：施工段划分依据的盘点。

注：任务包写的「缝宽取数」在这版代码里没有对应字段（全库无「缝宽」解析），
已核过 cad_construction_joint.py 全文。这里断言的是它真实提供的能力：
五类依据逐项盘点、条数可信度、以及「不替你分段」这条边界。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402

EXPECTED_KEYS = {"post_cast_strip", "expansion_joint", "settlement_joint",
                 "construction_joint", "lattice_girder"}


class ConstructionJointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-joint-")
        cls.proc, cls.data = es.run_detail_tool("cad_construction_joint",
                                               es.sample_detail(), Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contract(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(self.data["schema"], "cad-construction-joint/1")
        self.assertIs(self.data["final_quantity"], False, "只盘点位置，不出分段结论")

    def test_five_basis_kinds_all_censused(self):
        keys = {b["key"] for b in self.data["bases"]}
        self.assertEqual(keys, EXPECTED_KEYS, "五类依据必须逐项盘点，不能只报命中的")

    def test_each_basis_has_label_and_note(self):
        for base in self.data["bases"]:
            with self.subTest(key=base["key"]):
                self.assertTrue(base["label"])
                self.assertTrue(base["note"], "查不到也要说明为什么查不到")

    def test_flat_plan_reports_none_found(self):
        self.assertFalse(any(b["found"] for b in self.data["bases"]),
                         "样例图没有缝类图层，应全部为未发现")

    def test_no_floor_source_is_declared(self):
        self.assertEqual(self.data["floor_source"], "none")
        self.assertIsNone(self.data["floors"])


if __name__ == "__main__":
    unittest.main()
