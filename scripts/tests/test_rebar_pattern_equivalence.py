#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rebar_pattern 拆分后的等价性测试。

背景：``packs/structural-geometry/rules.json`` 原来用单条 399 字符正则识别配筋，
无法单测、改一处不知道影响哪一支。现拆成 4 条具名子模式
（rebar_code / rebar_count / rebar_diameter / rebar_grade），按固定顺序拼回。

本文件冻结拆分前那条 399 字符正则作为基线，对 20 条真实标注逐条比对
``finditer`` 的 (start, end, group(0)) 三元组，要求 0 差异。
改任何一条子模式，这里会立刻红。
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

RULES_PATH = SKILL_DIR / "packs" / "structural-geometry" / "rules.json"

# 拆分前的原样正则（399 字符），仅作基线，不参与生产逻辑。
LEGACY_399 = (
    r"(?<![0-9])(%%13[0-2]\d{1,2}(?:\s*@\s*\d{2,4}(?:/\d{2,4})?(?:\(\d+\))?)?(?:\s*[xX×]\s*\d+(?:\s*[xX×]\s*\d+)*)?)"
    r"|(?<![0-9xX×])(\d{1,2}\s*(?:%%13[0-2]|[Φφ\ue000-\uf8ff])\s*\d{1,2})"
    r"|(?<![0-9])([Φφ\ue000-\uf8ff]\s*\d{1,2}(?:\s*@\s*\d{2,4}(?:/\d{2,4})?(?:\(\d+\))?)?)"
    r"|(?<![A-Za-z0-9])((?:HPB300|HRB300|HRB335|HRB400|HRB500|CRB550|RRB400|[ABC]\d{1,2})"
    r"(?:\s+\d{1,2})?\s*@\s*\d{2,4}(?:/\d{2,4})?(?:\(\d+\))?)"
)

# 20 条真实形态的配筋标注（含 3 条不该命中的反例：梁截面、比例尺、纯尺寸）
SAMPLES = [
    "Φ12@200",
    "Φ8@100/200",
    "Φ10@150(2)",
    "Φ14@100/200(4)",
    "Φ 20",
    "Φ12 @ 200",
    "2Φ20",
    "4Φ25",
    "3%%13114",
    "%%13112",
    "%%13112@150",
    "%%132 16@150",
    "%%13112@200/100(2)",
    "HPB300 8@200",
    "HRB400 20@150",
    "HRB400 25@125",
    "C12@200",
    "A10@200",
    "B12@150",
    # 反例：以下三条都不应命中（无钢筋语义）
    "KL-1 300x600",
    "1:20000",
    "1200x2400",
]

SUBKEYS = ("rebar_code", "rebar_count", "rebar_diameter", "rebar_grade")


def rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def composed_pattern() -> str:
    parts = rules().get("rebar_patterns") or {}
    return "|".join(str(parts[k]) for k in SUBKEYS if parts.get(k))


def matches(pattern: str, text: str) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), m.group(0))
            for m in re.finditer(pattern, text, re.I)]


class RebarPatternEquivalenceTest(unittest.TestCase):
    def test_single_definition_removed_from_rules(self):
        data = rules()
        self.assertNotIn("rebar_pattern", data,
                         "rules.json 里不应再有单条 rebar_pattern，应只留 rebar_patterns")
        self.assertEqual(sorted((data.get("rebar_patterns") or {})), sorted(SUBKEYS))

    def test_each_sub_pattern_is_reviewable(self):
        parts = rules()["rebar_patterns"]
        for key in SUBKEYS:
            with self.subTest(key=key):
                self.assertTrue(parts[key].strip(), f"{key} 为空")
                self.assertLessEqual(len(parts[key]), 200,
                                     f"{key} 长度 {len(parts[key])}，超过 200 就失去了拆分意义")

    def test_composition_reproduces_legacy_string(self):
        self.assertEqual(composed_pattern(), LEGACY_399,
                         "四条子模式拼回后必须与拆分前的 399 字符完全一致")

    def test_twenty_samples_zero_difference(self):
        legacy = re.compile(LEGACY_399, re.I)
        new = re.compile(composed_pattern(), re.I)
        diffs = []
        for text in SAMPLES:
            old_hits = [(m.start(), m.end(), m.group(0)) for m in legacy.finditer(text)]
            new_hits = [(m.start(), m.end(), m.group(0)) for m in new.finditer(text)]
            if old_hits != new_hits:
                diffs.append({"text": text, "old": old_hits, "new": new_hits})
        self.assertEqual(diffs, [], f"{len(diffs)} 条样例新旧不一致：{diffs[:3]}")

    def test_group_numbering_unchanged(self):
        """下游若取 group(n)，分组序号不能变。"""
        self.assertEqual(re.compile(LEGACY_399, re.I).groups,
                         re.compile(composed_pattern(), re.I).groups)

    def test_negative_samples_stay_clean(self):
        new = re.compile(composed_pattern(), re.I)
        for text in ("KL-1 300x600", "1:20000", "1200x2400"):
            with self.subTest(text=text):
                hits = [(m.start(), m.end(), m.group(0)) for m in new.finditer(text)]
                self.assertEqual(hits, [], f"反例被误判成配筋：{text}")


if __name__ == "__main__":
    unittest.main()
