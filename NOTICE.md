# Third-Party Notice

## Vendored runtime dependencies (`vendor/`)

Versions and licenses verified from package metadata and license files:

- `ezdwg` 0.17.3 — MIT License. Minimal read-only DWG parser (Rust core + Python API); package metadata `License-Expression: MIT` and bundled `LICENSE` file.
- `ezdxf` 1.4.4 — MIT License. Repository: https://github.com/mozman/ezdxf
- `fontTools` 4.63.0 — MIT License. Repository: http://github.com/fonttools/fonttools
- `pyparsing` 3.3.2 — MIT License. Repository: https://github.com/pyparsing/pyparsing/

These packages are vendored only to make the Skill work without installing CAD software.
They are not relicensed by this package.

## Runtime dependencies (not bundled)

- `numpy` — BSD-3-Clause License, https://numpy.org/ ; required by beam geometry estimation.

The SkillHub build does not bundle `vendor/` (the platform rejects binaries and compiled
files). It is installed automatically on first run. To install manually:

- any platform: `python3 scripts/run_cad.py install_vendor`
- Windows: `scripts\install_vendor.cmd`

Both fetch the same vendored dependencies from the GitHub Release (SHA-256 verified) or
public PyPI. Set `CAD_AUTO_SETUP=0` to disable the automatic step.
# Third-Party Notice — tch-bridge 组件

本组件基于以下 MIT 许可的开源项目改造，依照许可证要求保留版权声明：

- **ACadSharp** — MIT License — Copyright (c) DomCR and ACadSharp contributors
  https://github.com/DomCR/ACadSharp
  改造源：capskov/ACadSharp PR#1443（contrib/tianzheng-plan-annotations）commit a7feb78
  本地修改：TgDataEncrypt.cs（完整解密算法）、TchWall.cs（T20 字段边界）、TchText.cs（内容闸门）
- **CSUtilities** — MIT License — Copyright (c) DomCR
  https://github.com/DomCR/CSUtilities（commit 07a173b3）
- **算法参考** — MiniCAD — MIT License — Copyright (c) CHMOSE023/MiniCAD contributors
  https://github.com/CHMOSE023/MiniCAD（TchCipher.h 解密算法）

转换器仅在本机运行；不联网、不携带图纸数据。本技能 (CC-BY-NC-SA-4.0) 不对上述
MIT 组件再许可，使用受其原许可证约束。
