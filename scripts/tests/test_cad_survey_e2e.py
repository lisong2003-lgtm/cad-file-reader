#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_survey 端到端断言：比例尺与坐标系声明的提取。

含一条把 B 项修复钉住的断言：写「地形图 1:20000」时拿到的分母必须是 20000。
修复前这条会红——旧正则 ``\\d{2,4}`` 只吃到前 4 位，静默给出 1:2000。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


class SurveyOnSampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-survey-")
        cls.proc, cls.data = es.run_detail_tool("cad_survey", es.sample_detail(),
                                               Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contract(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(self.data["kind"], "survey_read")
        self.assertIs(self.data["final_quantity"], False)

    def test_no_scale_no_crs_no_invention(self):
        self.assertIsNone(self.data["declaration"]["scale"], "样例图上没有比例尺")
        self.assertEqual(self.data["crs"]["kind"], "unknown")
        self.assertEqual(self.data["coords"], [])
        self.assertEqual(self.data["elevation_points"]["count"], 0)


class SurveyDeclarationTest(unittest.TestCase):
    def _run(self, records):
        tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-survey-fx-")
        self.addCleanup(tmp.cleanup)
        detail = es.detail_from_texts(records)
        proc, data = es.run_detail_tool("cad_survey", detail, Path(tmp.name))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return data

    def test_five_digit_denominator_survives(self):
        data = self._run([es.text_record("地形图 1:20000", 0, 0)])
        scale = data["declaration"]["scale"]
        self.assertEqual(scale["denominator"], 20000,
                         "1:20000 被截成 1:2000 是静默取错值，比报错更危险")
        self.assertEqual(scale["text"], "1:20000")

    def test_prefix_text_still_recognised(self):
        data = self._run([es.text_record("比例尺 1:500", 0, 0)])
        self.assertEqual(data["declaration"]["scale"]["denominator"], 500)

    def test_chinese_colon(self):
        data = self._run([es.text_record("比例尺 1：1000", 0, 0)])
        self.assertEqual(data["declaration"]["scale"]["denominator"], 1000)

    def test_datum_declaration_captured(self):
        data = self._run([es.text_record("本图采用1985国家高程基准", 0, 0)])
        self.assertIsNotNone(data["declaration"]["datum"])
        self.assertIn("高程基准", data["declaration"]["datum"]["text"])

    def test_mode_wins_when_several_scales(self):
        """图上常同时有总图比例和大样比例，取众数，不取第一个。"""
        data = self._run([
            es.text_record("总平面图 1:500", 0, 0),
            es.text_record("节点大样 1:10", 0, -500),
            es.text_record("围墙大样 1:500", 0, -1000),
        ])
        self.assertEqual(data["declaration"]["scale"]["denominator"], 500)
        self.assertEqual(sorted(data["declaration"]["scale"]["all_values"]), [10, 500])


if __name__ == "__main__":
    unittest.main()
