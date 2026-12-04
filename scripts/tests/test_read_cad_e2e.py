#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""read_cad 端到端断言：DXF 进 → 结构化摘要出，文字条数必须与声明一致且与 cad_scan 对得上。"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402


def _payload(text: str) -> dict:
    """CLI 会先打一行内存闸提示，JSON 从第一个 { 开始。"""
    start = text.find("{")
    if start < 0:
        raise AssertionError(f"没有 JSON 输出：{text[:200]}")
    return json.loads(text[start:])


class ReadCadEndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc = es.run_script("read_cad", es.SAMPLE_DXF, "--json")
        cls.data = _payload(cls.proc.stdout)

    def test_reads_the_file(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertTrue(self.data["ok"])
        self.assertEqual(self.data["format"], "DXF")
        self.assertEqual(self.data["file_name"], "sample_room.dxf")

    def test_text_count_matches_declaration(self):
        self.assertEqual(self.data["text_count_total"], 2)
        self.assertEqual(len(self.data["text"]), 2)

    def test_texts_match_cad_scan(self):
        read_texts = sorted(str(t.get("text") if isinstance(t, dict) else t)
                            for t in self.data["text"])
        scan_texts = sorted(r["text"] for r in es.sample_detail()["text_records"])
        self.assertEqual(read_texts, scan_texts,
                         "两个入口读同一张图的文字集合必须一致")

    def test_entity_counts_are_present_and_nonempty(self):
        counts = self.data["entity_counts"]
        self.assertIsInstance(counts, dict)
        self.assertGreater(sum(counts.values()), 0)
        self.assertTrue(set(counts) & {"LINE", "LWPOLYLINE", "TEXT"})


if __name__ == "__main__":
    unittest.main()
