#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_scan 端到端断言：文件进 → detail JSON 出，断言数值而不是只断言退出码。

注：任务包 A-2 原列的两条要求在生产代码里没有对应能力，已核过全库：
``seg_area`` 0 命中、「相对坐标」判定 0 命中。面积计算改由 ``cad_measure.polygon_area``
承担（见 test_hand_calculated_area），越界坐标判相对一条无实现，未写假测试。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402

sys.path.insert(0, str(es.SCRIPTS_DIR))
import cad_measure  # noqa: E402


class ScanSampleTest(unittest.TestCase):
    def test_counts_match_file_declaration(self):
        detail = es.sample_detail()
        files = detail["files"]
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0]["texts"], 2, "文件声明 2 条文字")
        self.assertEqual(len(detail["text_records"]), 2, "明细里的文字条数必须与声明一致")
        self.assertEqual(files[0]["layers"], 3)
        self.assertEqual(sorted(detail["layers"]), ["0", "TEXT", "WALL"])
        self.assertEqual(detail["meta"]["insert_count"], 0, "样例图没有块引用")

    def test_texts_are_the_expected_two(self):
        detail = es.sample_detail()
        texts = sorted(r["text"] for r in detail["text_records"])
        self.assertEqual(texts, ["C30", "KL-1 300x600"])

    def test_geometry_segments_are_four_tuple(self):
        detail = es.sample_detail()
        segs = [seg for seg_file in detail["geometry_segments"] for seg in seg_file]
        self.assertEqual(len(segs), 4, "样例是 3000x2000 矩形闭合多段线，4 段")
        for seg in segs:
            self.assertEqual(len(seg), 4, seg)
            self.assertTrue(all(isinstance(v, (int, float)) for v in seg), seg)

    def test_hand_calculated_area(self):
        """3000 x 2000 手算 = 6,000,000 图纸单位²；用生产里的 polygon_area 复算。"""
        detail = es.sample_detail()
        segs = detail["geometry_segments"][0]
        polygon = [[segs[0][0], segs[0][1]]] + [[s[2], s[3]] for s in segs]
        self.assertEqual(len(polygon), 5, "四段串起来是 5 个点（首尾同点）")
        self.assertAlmostEqual(cad_measure.polygon_area(polygon), 6_000_000.0, places=6)

    def test_segments_form_a_closed_ring(self):
        detail = es.sample_detail()
        segs = detail["geometry_segments"][0]
        for a, b in zip(segs, segs[1:]):
            self.assertEqual((a[2], a[3]), (b[0], b[1]), "相邻段必须首尾相接")
        self.assertEqual((segs[-1][2], segs[-1][3]), (segs[0][0], segs[0][1]),
                         "末段终点必须回到首段起点")


class ScanDegenerateInputTest(unittest.TestCase):
    def test_empty_file_fails_fast_with_reason(self):
        with tempfile.TemporaryDirectory(prefix="cad-e2e-empty-") as tmpd:
            tmp = Path(tmpd)
            empty = tmp / "empty.dxf"
            empty.write_bytes(b"")
            proc, payload = es.scan_detail(empty, tmp)
            self.assertNotEqual(proc.returncode, 0, "空文件不能返回 0")
            blob = proc.stdout + proc.stderr
            self.assertIn("空文件", blob)
            self.assertLess(proc.returncode, 10, f"退出码应可预期，实际 {proc.returncode}")
            # 明细仍会写出，但必须是「空且带原因」，不能是一份看着正常的结果
            self.assertIsNotNone(payload)
            self.assertEqual(payload["text_total"], 0)
            self.assertEqual(payload["text_records"], [])
            self.assertEqual(payload["geometry_segments"], [])
            self.assertEqual(payload["files"], [])
            self.assertTrue(any("空文件" in n for n in payload["notes"]), payload["notes"])

    def test_single_line_entity(self):
        with tempfile.TemporaryDirectory(prefix="cad-e2e-line-") as tmpd:
            tmp = Path(tmpd)
            dxf = es.make_dxf(tmp / "one_line.dxf",
                              lambda doc: doc.modelspace().add_line((0, 0), (1000, 0)))
            proc, detail = es.scan_detail(dxf, tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(len(detail["text_records"]), 0, "只有线，没有文字")
            segs = [s for f in detail["geometry_segments"] for s in f]
            self.assertEqual(len(segs), 1)
            self.assertEqual(tuple(segs[0]), (0.0, 0.0, 1000.0, 0.0))

    def test_chinese_layer_name_is_not_mojibake(self):
        layer = "墙体-混凝土"
        with tempfile.TemporaryDirectory(prefix="cad-e2e-cn-") as tmpd:
            tmp = Path(tmpd)
            def build(doc):
                doc.layers.add(layer)
                doc.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": layer})
            dxf = es.make_dxf(tmp / "cn_layer.dxf", build)
            proc, detail = es.scan_detail(dxf, tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn(layer, detail["layers"])

    @unittest.expectedFailure
    def test_close_flag_polyline_keeps_closing_segment(self):
        """已知缺陷：close=True 的闭合多段线少输出闭合段。

        显式写 5 个点（末点=首点）时输出 4 段；只设 close 标志时只输出 3 段。
        少这一段，下游按段累加周长/面积会偏小，闭合判定也会失真。
        修好后本用例会变成 unexpected success，届时去掉 expectFailure。
        """
        with tempfile.TemporaryDirectory(prefix="cad-e2e-close-") as tmpd:
            tmp = Path(tmpd)
            def build(doc):
                doc.modelspace().add_lwpolyline([(0, 0), (3000, 0), (3000, 2000), (0, 2000)],
                                                close=True, dxfattribs={"layer": "WALL"})
            dxf = es.make_dxf(tmp / "rect_closed.dxf", build)
            proc, detail = es.scan_detail(dxf, tmp)
            segs = [s for f in detail["geometry_segments"] for s in f]
            self.assertEqual(len(segs), 4, f"close=True 应输出 4 段（含闭合段），实际 {len(segs)}")


if __name__ == "__main__":
    unittest.main()
