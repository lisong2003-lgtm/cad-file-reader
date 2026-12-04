#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""静默吞异常清零：全库不得再有 `except Exception: pass`。

原来 36 处（cad_scan 9、read_cad 6、cad_hygiene 4、i18n 2 等），出错时既不报错也不留痕，
只能在「结果本来就少」和「解析被吞了」之间猜。现在统一走 cad_common.swallow()：
首次出现写一行 stderr，之后只累加计数，结束时可用 swallowed_report() 列出来。
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import cad_common  # noqa: E402


def scan_silent_passes() -> list[str]:
    hits: list[str] = []
    for path in sorted(SCRIPTS_DIR.rglob("*.py")):
        if "tests" in path.parts:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if not re.match(r"\s*except\s+Exception\s*:\s*$", line):
                continue
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip() == "pass":
                hits.append(f"{path.relative_to(SKILL_DIR)}:{i + 1}")
    return hits


class NoSilentSwallowTest(unittest.TestCase):
    def test_zero_silent_exception_passes(self):
        hits = scan_silent_passes()
        self.assertEqual(hits, [], f"仍有静默吞异常：{hits}")

    def test_swallow_counts_and_dedupes(self):
        cad_common.SWALLOWED.clear()
        cad_common.swallow("测试位置", ValueError("第一"))
        cad_common.swallow("测试位置", ValueError("第二"))
        cad_common.swallow("测试位置", KeyError("另一种"))
        report = cad_common.swallowed_report()
        self.assertEqual(len(report), 2, "同位置不同类型各记一条")
        by_type = {r["type"]: r for r in report}
        self.assertEqual(by_type["ValueError"]["count"], 2, "同位置同类型只累加计数")
        self.assertEqual(by_type["KeyError"]["count"], 1)
        self.assertEqual(report[0]["type"], "ValueError", "按次数降序")
        cad_common.SWALLOWED.clear()

    def test_swallow_never_raises_on_weird_message(self):
        cad_common.SWALLOWED.clear()
        try:
            cad_common.swallow("奇怪位置", RuntimeError("\x00 控制字符"))
        except Exception as exc:  # noqa: BLE001
            self.fail(f"swallow 自身不允许抛异常：{exc}")
        cad_common.SWALLOWED.clear()

    def test_cad_scan_surfaces_swallowed_counts(self):
        """被跳过的地方要出现在输出里（detail JSON 的 notes + swallowed 字段）。"""
        source = (SCRIPTS_DIR / "cad_scan.py").read_text(encoding="utf-8")
        self.assertIn("swallowed_report()", source)
        self.assertIn('detail["swallowed"]', source)


if __name__ == "__main__":
    unittest.main()
