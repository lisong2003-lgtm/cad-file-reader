#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_coords 的坐标可用性提示：局部坐标与超范围坐标必须显式说出来。

以前这两类情况都能静默出表——数值合法、格式正确，但一个不能放样、一个是误读。
提示不拦截输出（图上坐标本身是真实读到的），只是把「能不能直接用」写清楚。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


def detail_with_coords(north0: float, east0: float, count: int = 4) -> dict:
    recs = []
    for i in range(count):
        recs.append(es.text_record(f"X={north0 + i * 50:.3f}", i * 3000, 0))
        recs.append(es.text_record(f"Y={east0 + i * 50:.3f}", i * 3000 + 300, 0))
    return es.detail_from_texts(recs)


class CoordWarningTest(unittest.TestCase):
    def run_coords(self, detail):
        tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-cwarn-")
        self.addCleanup(tmp.cleanup)
        proc, data = es.run_detail_tool("cad_coords", detail, Path(tmp.name))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIsNotNone(data)
        return data

    def test_local_coordinates_are_flagged(self):
        data = self.run_coords(detail_with_coords(100.0, 200.0))
        self.assertEqual(data["points"], 4, "先要真读到点，否则提示无从谈起")
        self.assertTrue(any("< 1000" in w or "小于 1000" in w for w in data["warnings"]),
                        f"局部坐标没被提示：{data['warnings']}")

    def test_out_of_range_coordinates_are_flagged(self):
        data = self.run_coords(detail_with_coords(12345678.0, 23456789.0))
        self.assertTrue(any("1e7" in w for w in data["warnings"]),
                        f"超范围坐标没被提示：{data['warnings']}")

    def test_normal_survey_coordinates_are_not_flagged(self):
        # 常规高斯投影：北坐标 3.5e6、东坐标 5e5 量级
        data = self.run_coords(detail_with_coords(3512345.0, 512345.0))
        self.assertEqual(data["warnings"], [], f"正常坐标不应报异常：{data['warnings']}")

    def test_warning_also_appears_in_markdown(self):
        tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-cwarn-md-")
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name)
        proc, data = es.run_detail_tool("cad_coords", detail_with_coords(100.0, 200.0), out)
        md = next(out.glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("局部坐标", md, "JSON 里有提示，人看的报告里也必须写")


if __name__ == "__main__":
    unittest.main()
