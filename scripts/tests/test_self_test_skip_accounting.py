#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""self_test 的 skip 记账断言：skip 必须与 pass 分开计数，不能读成「全过」。

real_dwg_regression 在没给 --manifest 时恒 skipped，旧版 summary 只写 ``ok: true``，
读起来等同全部通过。现在要求：
- ``steps_skipped_list`` 列出跳过的步骤名
- ``summary.ok`` 只在「无 fail 且无 skip」时为 true（有跳过就不算 ok）
- ``summary.exit_code`` 与 ok 解绑：只按失败计算，默认退出码取它，
  这样无 --manifest 的常规环境不会恒返回 1
- ``--strict`` 时退出码跟 ok 走，未验证即非 0
- Markdown 报告在有跳过项时显示 PARTIAL，并注明「未验证项（不计入通过）」
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402

SKIP_FLAGS = ("--skip-doctor", "--skip-unit", "--skip-schema", "--skip-sample")


class SkipAccountingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cad-e2e-selftest-")
        cls.out = Path(cls.tmp.name)
        cls.proc = es.run_script("self_test", "--out-dir", cls.out, *SKIP_FLAGS,
                                 "--report-json", cls.out / "r.json",
                                 "--report-md", cls.out / "r.md", timeout=300)
        cls.data = json.loads((cls.out / "r.json").read_text(encoding="utf-8"))
        cls.strict = es.run_script("self_test", "--out-dir", cls.out, *SKIP_FLAGS,
                                   "--strict", "--json-only", timeout=300)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exit_code_still_zero_when_only_skips(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertEqual(self.data["summary"]["exit_code"], 0)

    def test_strict_exit_code_flags_unverified(self):
        self.assertEqual(self.strict.returncode, 1,
                         "--strict 下存在跳过项必须非 0，否则「未验证」又被读成通过")

    def test_skip_list_names_every_skipped_step(self):
        summary = self.data["summary"]
        self.assertEqual(sorted(summary["steps_skipped_list"]),
                         sorted(["doctor", "unit_tests", "schema_contract",
                                 "sample_dxf", "real_dwg_regression"]))
        self.assertEqual(summary["steps_skip"], len(summary["steps_skipped_list"]))
        self.assertEqual(summary["steps_skip"], 5)

    def test_skip_not_counted_as_pass(self):
        summary = self.data["summary"]
        self.assertEqual(summary["steps_pass"] + summary["steps_skip"]
                         + summary["steps_fail"], summary["steps_total"])

    def test_ok_false_when_anything_skipped(self):
        summary = self.data["summary"]
        self.assertFalse(summary["ok"], "有跳过项时 ok 必须为 false——没测不能算过")
        self.assertFalse(summary["verified"], "verified 与 ok 同义，也必须为 false")
        self.assertEqual(summary["verified_state"], "PARTIAL")

    def test_markdown_marks_partial_and_lists_unverified(self):
        md = (self.out / "r.md").read_text(encoding="utf-8")
        self.assertIn("PARTIAL", md, "有跳过项时不能写 PASS")
        self.assertIn("未验证项（不计入通过）", md)
        self.assertIn("real_dwg_regression", md)


if __name__ == "__main__":
    unittest.main()
