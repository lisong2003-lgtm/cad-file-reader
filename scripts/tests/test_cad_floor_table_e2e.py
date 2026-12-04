#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_floor_table 端到端断言：层高表表头识别与楼层行还原。

两条路都测：
- 图上没有层高表 → 明说没有（不能把别的东西当层高表）
- 手写一张 3 层层高表 → 层名、结构标高、层高逐项对上
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


def floor_table_detail(rows, header_y=9000.0, row_pitch=1000.0) -> dict:
    """按图纸排版造一份层高表：表头一行，每层一行，自下而上 y 递增。"""
    columns = [("层号", 0.0, "floor_no"), ("建筑标高", 2000.0, "elev_arch"),
               ("结构标高", 4000.0, "elev_struct"), ("层高", 6000.0, "height")]
    records = [es.text_record(label, x, header_y, layer="层高表") for label, x, _ in columns]
    for idx, values in enumerate(rows):
        y = header_y - row_pitch * (len(rows) - idx)
        for (_, x, _), value in zip(columns, values):
            records.append(es.text_record(value, x, y, layer="层高表"))
    return es.detail_from_texts(records, layers=["层高表"])


class FloorTableMissingTest(unittest.TestCase):
    def test_sample_has_no_floor_table_and_says_so(self):
        with tempfile.TemporaryDirectory(prefix="cad-e2e-ft-") as tmpd:
            proc, data = es.run_detail_tool("cad_floor_table", es.sample_detail(), Path(tmpd))
        # 现状：未读到层高表也返回 1，与「读失败」同码。这是既有行为，本测试只钉住它，
        # 不在此处改语义（要区分得另开一条：0=读到 / 1=未读到 / 2=读失败）。
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("未读到层高表", proc.stdout)
        self.assertEqual(data["floors"], [])
        self.assertEqual(data["tables"], [])
        self.assertTrue(data["notes"], "没读到要说明原因，不能静默返回空")
        self.assertTrue(any("层高表" in n or "表头" in n for n in data["notes"]), data["notes"])
        self.assertIs(data["final_quantity"], False)


class FloorTableParsedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [("1", "3.600", "3.550", "3.600"),
                    ("2", "7.200", "7.150", "3.600"),
                    ("3", "10.800", "10.750", "3.600")]
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-ft2-")
        cls.proc, cls.data = es.run_detail_tool("cad_floor_table",
                                               floor_table_detail(cls.rows),
                                               Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_header_recognised(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(len(self.data["tables"]), 1, "应识别出 1 张层高表")

    def test_row_count(self):
        self.assertEqual(len(self.data["floors"]), 3)

    def test_floor_names_from_drawing_numbers(self):
        self.assertEqual([f["name"] for f in self.data["floors"]], ["1F", "2F", "3F"])
        self.assertTrue(all(f["name_source"] == "drawing_no" for f in self.data["floors"]))

    def test_elevations_follow_struct_column(self):
        self.assertEqual([f["elev_struct_m"] for f in self.data["floors"]], [3.55, 7.15, 10.75])
        self.assertEqual([f["elev_arch_m"] for f in self.data["floors"]], [3.6, 7.2, 10.8])

    def test_heights(self):
        self.assertEqual([f["height_m"] for f in self.data["floors"]], [3.6, 3.6, 3.6])

    def test_no_final_quantity(self):
        self.assertIs(self.data["final_quantity"], False)


if __name__ == "__main__":
    unittest.main()
