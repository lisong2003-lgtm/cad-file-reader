#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""比例尺正则收敛测试：19 处定义 / 7 种写法 → packs/_common.json 内 2 个定义。

三类真实差异（不是风格问题）：
1. 分母位数上限：``\\d{1,4}`` 认不到 ``1:20000``，会把 "地形图 1:20000" 静默读成 1:2000。
2. 捕获组有无：有的写法带 ``(\\d{1,4})``，有的不带；下游统一 ``m.group(1)`` 会 IndexError。
3. 锚定与否：``^...$`` 只认整条就是比例尺，匹配不到「比例尺 1:50」。
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from cad_common import common_pattern, common_rules, load_rules  # noqa: E402

PACKS_DIR = SKILL_DIR / "packs"
RULES_DIR = SKILL_DIR / "rules"
COMMON_PATH = PACKS_DIR / "_common.json"

# 曾经出现过的 7 种写法里，硬编码在消费方代码里的那一份
LEGACY_HARDCODED = r"1\s*[:：]\s*\d{1,4}"


class CommonRulesSourceTest(unittest.TestCase):
    def test_common_file_exists_and_has_two_definitions(self):
        self.assertTrue(COMMON_PATH.is_file(), "缺 packs/_common.json")
        data = json.loads(COMMON_PATH.read_text(encoding="utf-8"))
        self.assertIn("scale_pattern", data)
        self.assertIn("scale_pattern_strict", data)
        self.assertEqual(common_rules().get("scale_pattern"), data["scale_pattern"])

    def test_no_scale_pattern_left_in_packs_or_rules(self):
        offenders = []
        for path in sorted(PACKS_DIR.glob("*/rules.json")) + sorted(RULES_DIR.glob("*.json")):
            if "scale_pattern" in path.read_text(encoding="utf-8"):
                offenders.append(str(path.relative_to(SKILL_DIR)))
        self.assertEqual(offenders, [], f"仍有自带 scale_pattern 的规则文件：{offenders}")

    def test_no_hardcoded_legacy_regex_in_consumers(self):
        consumers = ("cad_deep_geometry", "cad_descriptive_geometry", "cad_electrical_geometry",
                     "cad_mep_geometry", "cad_site_geometry", "cad_elevation", "cad_hygiene",
                     "cad_survey")
        for name in consumers:
            path = SKILL_DIR / "scripts" / f"{name}.py"
            source = path.read_text(encoding="utf-8")
            with self.subTest(module=name):
                self.assertNotIn(LEGACY_HARDCODED.replace("\\", "\\\\"), source,
                                 f"{name} 里还留着硬编码的 4 位分母正则")
                self.assertIn("common_pattern(", source,
                              f"{name} 未使用 common_pattern() 取公共定义")


class ScalePatternBehaviourTest(unittest.TestCase):
    def setUp(self):
        self.loose = re.compile(common_pattern("scale_pattern"))
        self.strict = re.compile(common_pattern("scale_pattern_strict"))

    def test_five_digit_denominator_not_truncated(self):
        m = self.loose.search("地形图 1:20000")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), "20000",
                         "1:20000 被截成 1:2000 是最难发现的错——数值看着合法")

    def test_decimal_denominator(self):
        m = self.loose.search("详图 1:20000.5")
        self.assertEqual(m.group(1), "20000.5")

    def test_chinese_colon_and_prefix_text(self):
        for text in ("比例尺 1:500", "比例尺 1：500", "本图比例尺1:100"):
            with self.subTest(text=text):
                m = self.loose.search(text)
                self.assertIsNotNone(m, f"宽松版应能从任意文字里找到比例尺：{text}")
                self.assertTrue(m.group(1))

    def test_loose_pattern_always_has_capture_group(self):
        """下游统一用 group(1) 取分母，没有捕获组就会 IndexError。"""
        self.assertGreaterEqual(self.loose.groups, 1)

    def test_strict_pattern_only_matches_whole_string(self):
        self.assertTrue(self.strict.fullmatch("1:50"))
        self.assertTrue(self.strict.fullmatch("1:20000"))
        self.assertIsNone(self.strict.fullmatch("比例尺 1:50"),
                          "锚定版按设计只认整条文字，前缀带字的属于宽松版职责")

    def test_strict_pattern_has_no_capture_group(self):
        """hygiene 只用它判「是不是一条独立比例尺」，不需要取分母。"""
        self.assertEqual(self.strict.groups, 0)


class PackResolutionTest(unittest.TestCase):
    def test_every_pack_still_resolves_a_scale_pattern(self):
        """pack 删掉自带定义后，加载方仍须能拿到正则（来自 _common.json）。"""
        patterns = set()
        for rules_path in sorted(PACKS_DIR.glob("*/rules.json")):
            data = load_rules(rules_path)
            value = data.get("scale_pattern") or common_pattern("scale_pattern")
            patterns.add(value)
        self.assertEqual(patterns, {common_pattern("scale_pattern")})

    def test_survey_rules_scale_list_is_empty_so_fallback_applies(self):
        data = json.loads((RULES_DIR / "survey.json").read_text(encoding="utf-8"))
        self.assertEqual(data["declaration_patterns"]["scale"], [],
                         "survey 自带 scale 列表非空就绕过了公共定义（1:20000 截断的老路）")

    def test_elevation_rules_no_scale_patterns_key(self):
        data = json.loads((RULES_DIR / "elevation.json").read_text(encoding="utf-8"))
        self.assertNotIn("scale_patterns", data.get("units") or {})


class ExtendsInheritanceTest(unittest.TestCase):
    """extends 不只要「声明了」，还要「真的继承到」——否则又是一句空话。"""

    def test_every_pack_and_rules_file_declares_extends(self):
        # 只要求「用到公共正则的那批」声明：19 个 pack + rules/{elevation,hygiene}。
        # rules/ 下其余文件（土方、图框、图例等）本就不含比例尺正则，不强制背 extends。
        targets = sorted(PACKS_DIR.glob("*/rules.json")) + [
            RULES_DIR / "elevation.json", RULES_DIR / "hygiene.json"]
        missing = []
        for path in targets:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not data.get("extends"):
                missing.append(str(path.relative_to(SKILL_DIR)))
        self.assertEqual(missing, [], f"没声明 extends 的规则文件：{missing}")

    def test_inherited_key_actually_arrives(self):
        for path in sorted(PACKS_DIR.glob("*/rules.json")):
            with self.subTest(pack=path.parent.name):
                data = load_rules(path)
                self.assertEqual(data.get("scale_pattern"), common_pattern("scale_pattern"),
                                 "extends 生效后 pack 应直接拿到公共定义")
                self.assertNotIn("extends", data, "extends 是加载指令，不该留在规则里")

    def test_pack_local_key_overrides_common(self):
        with tempfile.TemporaryDirectory(prefix="cad-extends-") as tmpd:
            tmp = Path(tmpd)
            (tmp / "_common.json").write_text(
                json.dumps({"scale_pattern": "COMMON", "note": "共享"}), encoding="utf-8")
            pack = tmp / "pack"
            pack.mkdir()
            (pack / "rules.json").write_text(json.dumps(
                {"extends": "../_common.json", "scale_pattern": "LOCAL"}), encoding="utf-8")
            data = load_rules(pack / "rules.json")
            self.assertEqual(data["scale_pattern"], "LOCAL", "pack 显式定义必须优先于公共定义")
            self.assertEqual(data["note"], "共享", "未覆盖的公共键要继承过来")

    def test_extends_cycle_is_loud(self):
        with tempfile.TemporaryDirectory(prefix="cad-extends-cycle-") as tmpd:
            tmp = Path(tmpd)
            (tmp / "a.json").write_text(json.dumps({"extends": "b.json"}), encoding="utf-8")
            (tmp / "b.json").write_text(json.dumps({"extends": "a.json"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_rules(tmp / "a.json")

    def test_extends_missing_target_is_loud(self):
        with tempfile.TemporaryDirectory(prefix="cad-extends-miss-") as tmpd:
            tmp = Path(tmpd)
            (tmp / "a.json").write_text(json.dumps({"extends": "nope.json"}), encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                load_rules(tmp / "a.json")


if __name__ == "__main__":
    unittest.main()
