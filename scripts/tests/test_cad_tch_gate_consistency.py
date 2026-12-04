#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cad_tch 的 gate 与完整模式一致性断言。

这一条是本轮唯一能防住「结论回潮」的测试。实测踩过的坑：
科技园总图用 ``cad_tch --gate`` 判「总平面图无天正构件，转 DXF 即可恢复标注」，
完整模式在同一张图上恢复出 103 条 TCH 标注——两条路径结论相反，而当时没有任何测试会红。

判据（gate_vs_full_issues）：
- gate 说「未发现天正对象」，完整模式却判定是天正图或恢复出标注 → 矛盾
- gate 说「数量很少 / 影响有限」（verdict=tch_minor）而实测标注 ≥ 50 条 → 矛盾
  50 条以上不能再叫「这几个标注」，这是把 gate 的定性话术钉到实测数字上。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_support as es  # noqa: E402

sys.path.insert(0, str(es.SCRIPTS_DIR))
import cad_tch  # noqa: E402

LABEL_CLAIM_LIMIT = 50


def _label_total(full: dict) -> int:
    return sum(int(r.get("count") or 1) for r in (full.get("labels") or []))


def gate_vs_full_issues(gate: dict, full: dict) -> list[str]:
    """返回 gate 结论与完整模式实测之间的矛盾清单；空列表 = 一致。"""
    issues: list[str] = []
    verdict = gate.get("verdict")
    label_total = _label_total(full)

    if verdict == "not_tch":
        if full.get("is_tch") or label_total:
            issues.append(
                f"gate 判「未发现天正对象」，完整模式 is_tch={full.get('is_tch')}、"
                f"恢复标注 {label_total} 条")

    if verdict == "tch_minor" and label_total >= LABEL_CLAIM_LIMIT:
        issues.append(
            f"gate 判「数量很少、影响有限」，完整模式实际恢复 {label_total} 条标注"
            f"（阈值 {LABEL_CLAIM_LIMIT}）")

    return issues


def _fake_gate(verdict: str) -> dict:
    return {"verdict": verdict, "say": [], "actions": []}


def _fake_full(labels: int, is_tch: bool = True) -> dict:
    return {"is_tch": is_tch, "labels": [{"text": f"t{i}", "count": 1} for i in range(labels)]}


class GateVsFullModeTest(unittest.TestCase):
    def test_sample_drawing_agrees(self):
        """真图正跑：gate 与完整模式对同一张图的结论必须一致。"""
        gate = cad_tch.gate(es.SAMPLE_DXF)
        full = cad_tch.analyze(es.SAMPLE_DXF)
        self.assertEqual(gate_vs_full_issues(gate, full), [])
        self.assertEqual(gate.get("verdict"), "not_tch")
        self.assertEqual(full.get("verdict"), "not_tch")
        self.assertFalse(full.get("labels"))

    def test_reverse_gate_says_not_tch_but_labels_exist(self):
        """反向验证：gate 结论被改错时，判据必须报矛盾（等价于测试 FAIL）。"""
        gate = _fake_gate("not_tch")
        full = _fake_full(103)
        issues = gate_vs_full_issues(gate, full)
        self.assertTrue(issues, "gate 说没有天正对象、实测却有 103 条标注，必须判矛盾")

    def test_tch_minor_with_103_labels_is_contradiction(self):
        """科技园总图那一例：gate 说「数量很少」，实测 103 条。"""
        issues = gate_vs_full_issues(_fake_gate("tch_minor"), _fake_full(103))
        self.assertEqual(len(issues), 1, issues)
        self.assertIn("103", issues[0])

    def test_threshold_boundary(self):
        self.assertEqual(gate_vs_full_issues(_fake_gate("tch_minor"), _fake_full(49)), [],
                         "49 条仍在「很少」的量级内，不应报警")
        self.assertTrue(gate_vs_full_issues(_fake_gate("tch_minor"), _fake_full(50)),
                        "50 条起就不能再叫「这几个标注」")

    def test_gate_never_claims_no_labels_when_full_probed_labels(self):
        """gate 结论若为 not_tch，完整模式又确实跑过恢复，两者不能同时成立。"""
        full = {"is_tch": False, "labels": [{"text": "标高 3.600", "count": 1}]}
        self.assertTrue(gate_vs_full_issues(_fake_gate("not_tch"), full))


if __name__ == "__main__":
    unittest.main()
