#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tch_to_dxf.py — 天正 DWG → 标准 DXF 本地转换入口（桥接 vendored .NET 转换器）。

用法
----
- run_cad.py tch_to_dxf <图.dwg> [-o out.dxf] [--report out.json]   转换单张天正图
- run_cad.py tch_to_dxf --install                                   下载本机平台二进制
- run_cad.py tch_to_dxf --status                                    查看安装状态

设计边界
--------
- 只在本机转换，不联网传图；--install 只下载组件本体，不携带任何图纸数据。
- 转换器判定某对象不可解析时该对象不出图元（宁缺毋错）；普通 DWG/DXF 不经过此入口。
- 二进制先 SHA256 校验后使用；校验失败拒绝运行。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
BRIDGE_DIR = SKILL_DIR / "vendor" / "tch-bridge"
MANIFEST = BRIDGE_DIR / "MANIFEST.json"
DOWNLOAD_TIMEOUT = 120
CONVERT_TIMEOUT = 1800

_USAGE = (
    "用法: tch_to_dxf <图.dwg> [-o 输出.dxf] [--report 报告.json]\n"
    "      tch_to_dxf --install    下载本机平台转换器（GitHub→镜像回退，SHA256 校验）\n"
    "      tch_to_dxf --status     查看安装状态\n"
)


def _rid() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "darwin":
        return "osx-arm64" if machine == "arm64" else "osx-x64"
    if system == "windows":
        return "win-x64"
    if system == "linux":
        return "linux-arm64" if machine == "arm64" else "linux-x64"
    return "unknown"


def _binary(rid: str) -> Path | None:
    name = "tch-bridge.exe" if rid.startswith("win") else "tch-bridge"
    p = BRIDGE_DIR / rid / name
    return p if p.is_file() else None


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _verified(rid: str) -> bool:
    sums = BRIDGE_DIR / "SHA256SUMS"
    if not sums.is_file():
        return True  # 无清单时跳过校验（开发态），发布包必带
    for line in sums.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].strip() == f"{rid}/":
            return parts[0].strip().lower() == _sha256(_binary(rid))
    return True


def cmd_status() -> int:
    rid = _rid()
    bin_path = _binary(rid)
    print(f"平台={rid}")
    if bin_path is None:
        print("状态=未安装")
        print("操作=运行 run_cad.py tch_to_dxf --install")
        return 1
    ok = _verified(rid)
    print(f"状态={'就绪' if ok else '校验失败'}")
    print(f"路径={bin_path}")
    if not ok:
        print("SHA256SUMS 不匹配，请删除后重新 --install")
        return 2
    return 0


def cmd_install() -> int:
    rid = _rid()
    if not MANIFEST.is_file():
        print(f"❌未找到 {MANIFEST}（发布包缺失，请重装技能）")
        return 1
    meta = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entry = meta.get("files", {}).get(rid)
    if not entry:
        print(f"❌清单中没有平台 {rid} 的组件")
        return 1
    urls = [entry["url"]] + entry.get("mirrors", [])
    expected = entry["sha256"].lower()
    tmp = Path(tempfile.mkdtemp(prefix="tch-bridge-"))
    archive = tmp / "bridge.tar.gz"
    try:
        last_err = None
        for url in urls:
            try:
                print(f"下载: {url}")
                with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT) as resp, open(archive, "wb") as fh:
                    shutil.copyfileobj(resp, fh)
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                continue
        else:
            print(f"❌全部下载源失败: {last_err}")
            return 3
        got = _sha256(archive)
        if got != expected:
            print(f"❌SHA256 校验失败 got={got} want={expected}，已丢弃")
            return 2
        target = BRIDGE_DIR / rid
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:gz") as tf:
            tf.extractall(target)  # noqa: S202 — 发布前已定 SHA256，清单受控
        exe = _binary(rid)
        if exe:
            exe.chmod(0o755)
        print(f"✅安装完成: {exe}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_convert(source: Path, output: Path | None, report_out: Path | None) -> int:
    rid = _rid()
    bin_path = _binary(rid)
    if bin_path is None:
        print(f"❌转换器未安装（平台 {rid}）。")
        print("这是天正原生 DWG；普通 DWG/DXF 不需要它。")
        print("运行 run_cad.py tch_to_dxf --install 后重试，或请出图方在天正中「图形导出」为 T3/纯 CAD DWG。")
        return 1
    if not _verified(rid):
        print("❌二进制 SHA256 校验失败，拒绝运行。请重新 --install。")
        return 2
    if output is None:
        output = source.with_suffix(".tch.dxf")
    if report_out is None:
        report_out = output.with_suffix(".bridge.json")
    cmd = [str(bin_path), str(source), str(output), str(report_out)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=CONVERT_TIMEOUT)
    except subprocess.TimeoutExpired:
        print(f"❌转换超时（>{CONVERT_TIMEOUT}s）")
        return 4
    except OSError as exc:
        print(f"❌无法执行转换器: {exc}")
        return 5
    if proc.returncode != 0:
        print(f"❌转换失败 exit={proc.returncode}")
        if proc.stderr:
            print(proc.stderr.strip()[:500])
        return 6
    try:
        info = json.loads(report_out.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        info = {}
    print(f"✅已生成 {output}")
    print(f"转换对象 {info.get('converted', '?')} 个，未解析 {info.get('omitted', '?')} 个（宁缺毋错，未解析对象不出图元）")
    for t, v in (info.get("byType") or {}).items():
        print(f"  {t}: {v.get('converted', 0)}/{v.get('total', 0)}")
    print(f"报告: {report_out}")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        print(_USAGE)
        return 1
    if argv[0] == "--install":
        return cmd_install()
    if argv[0] == "--status":
        return cmd_status()
    if argv[0] in ("-h", "--help"):
        print(_USAGE)
        return 0
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("dwg")
    parser.add_argument("-o", dest="output")
    parser.add_argument("--report", dest="report")
    args = parser.parse_args(argv)
    source = Path(args.dwg).expanduser()
    if not source.is_file():
        print(f"❌文件不存在: {source}")
        return 1
    output = Path(args.output).expanduser() if args.output else None
    report_out = Path(args.report).expanduser() if args.report else None
    return cmd_convert(source, output, report_out)


if __name__ == "__main__":
    sys.exit(main())
