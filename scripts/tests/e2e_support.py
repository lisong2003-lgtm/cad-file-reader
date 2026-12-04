#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端测试共用的最小工具：跑 CLI、造 DXF、缓存同一份 detail JSON。

放这里而不是各测试文件各写一份，是为了让“同一张样例图只扫一次”——cad_scan 单次约 4-5 秒，
九个测试文件各扫一遍会把套件拖到分钟级。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = SKILL_DIR / "scripts"
PYTHON = sys.executable
SAMPLE_DXF = SKILL_DIR / "examples" / "sample_room.dxf"

SCAN_DETAIL_FLAGS = (
    "--with-mtext", "--with-points", "--with-insert",
    "--with-geom", "--with-geom-layer", "--with-z",
)

_CACHE: dict[str, object] = {}


def run_script(name: str, *args, timeout: int = 300, cwd: Path | None = None) -> subprocess.CompletedProcess:
    cmd = [PYTHON, str(SCRIPTS_DIR / f"{name}.py"), *[str(a) for a in args]]
    return subprocess.run(cmd, cwd=str(cwd or SKILL_DIR), capture_output=True, text=True, timeout=timeout)


def scan_detail(path: Path, out_dir: Path) -> tuple[subprocess.CompletedProcess, dict | None]:
    detail = Path(out_dir) / "detail.json"
    proc = run_script("cad_scan", path, *SCAN_DETAIL_FLAGS,
                      "--detail-json", detail, "-o", Path(out_dir) / "scan.md")
    payload = json.loads(detail.read_text(encoding="utf-8")) if detail.is_file() else None
    return proc, payload


def sample_detail() -> dict:
    """examples/sample_room.dxf 的 detail JSON，进程内只扫一次。"""
    if "sample" not in _CACHE:
        tmp = Path(tempfile.mkdtemp(prefix="cad-e2e-sample-"))
        proc, payload = scan_detail(SAMPLE_DXF, tmp)
        if payload is None:
            raise RuntimeError(f"cad_scan 未产出详情：rc={proc.returncode} {proc.stdout}{proc.stderr}")
        _CACHE["sample"] = payload
        _CACHE["sample_dir"] = tmp
    return _CACHE["sample"]


def run_detail_tool(name: str, detail: dict, out_dir: Path, *extra) -> tuple[subprocess.CompletedProcess, dict | None]:
    """把一个 detail JSON 喂给下游脚本，取回它写出的那份 JSON。"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    detail_path = out_dir / "input-detail.json"
    detail_path.write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
    proc = run_script(name, detail_path, "--out-dir", out_dir, *extra)
    found = sorted(p for p in out_dir.glob("*.json") if p.name != "input-detail.json")
    payload = json.loads(found[0].read_text(encoding="utf-8")) if found else None
    return proc, payload


def make_dxf(path: Path, build) -> Path:
    """用 ezdxf 造一张合法 DXF。build(doc) 里加实体。"""
    import ezdxf

    doc = ezdxf.new("R2018", setup=False)
    build(doc)
    doc.saveas(str(path))
    return path


def text_record(text: str, x: float, y: float, layer: str = "TEXT") -> dict:
    return {"kind": "TEXT", "text": text, "x": x, "y": y, "layer": layer,
            "rotation": None, "file": 0, "sheet": None}


def detail_from_texts(records: list[dict], segments: list | None = None,
                      segments_z: list | None = None, layers: list[str] | None = None) -> dict:
    """手写一份最小 detail JSON：文本 + 几何，够下游脚本跑。"""
    segs = segments or []
    return {
        "contract": "cad-file-reader/v0",
        "text_records": records,
        "text_total": len(records),
        "layers": layers or ["0"],
        "files": [{"name": "fixture.dxf", "path": "fixture.dxf", "fmt": "DXF",
                   "texts": len(records), "layers": len(layers or ["0"])}],
        "meta": {"block_refs": {}, "sheets": [], "insert_count": 0},
        "geometry_segments": segs,
        "geometry_segments_z": segments_z or [],
        "geometry_layers": [],
    }
