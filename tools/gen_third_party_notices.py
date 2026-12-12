"""生成 THIRD-PARTY-NOTICES.md(第三方组件许可证清单)。

数据来源：
  build_offline/stage/python/python/Lib/site-packages/*.dist-info  —— 便携版内置的 Python 依赖
  build_offline/stage/python/python/LICENSE.txt                    —— Python 解释器许可
  web/package-lock.json + web/node_modules/<pkg>/LICENSE*          —— 前端生产依赖

用法：python tools/gen_third_party_notices.py
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE_SP = ROOT / "build_offline" / "stage" / "python" / "python" / "Lib" / "site-packages"
STAGE_PY = ROOT / "build_offline" / "stage" / "python" / "python"
WEB = ROOT / "web"
OUT = ROOT / "THIRD-PARTY-NOTICES.md"
SEVEN_ZIP_LICENSE = ROOT / "build_offline" / "tools" / "7zip" / "License.txt"

# 除 Python / npm 依赖之外，随发行包一起分发的二进制组件
EXTRA_COMPONENTS = [
    {
        "name": "7-Zip SFX stub (7z.sfx)", "version": "26.x",
        "license": "LGPL-2.1+ (含 unRAR 限制与 BSD 代码)",
        "copyright": ["7-Zip Copyright (C) 1999-2026 Igor Pavlov"],
        "path": SEVEN_ZIP_LICENSE,
        "note": "仅用于 Windows 安装包 ChatRoom-Setup-*.exe 的自解压外壳",
    },
]

LICENSE_FILE = re.compile(r"(?i)^(licen[cs]e|copying|copyright|notice)")
COPYRIGHT_LINE = re.compile(r"(?i)^\s*(copyright|\(c\)|©|portions copyright)")

# 许可证正文里以 "COPYRIGHT ..." 开头的续行（如 "COPYRIGHT HOLDERS BE LIABLE"）不是版权声明
NOT_A_NOTICE = re.compile(
    r"(?i)\b(liable|damages|warranty|arising|distributed|permission|notice shall|"
    r"holders?|owners?|law|infringement|grant|except as|you must)\b"
)
YEAR = re.compile(r"(19|20)\d{2}")

LICENSE_HINTS = [
    (r"(?i)^\s*(the )?mit license|permission is hereby granted, free of charge", "MIT"),
    (r"(?i)apache license\s*,?\s*version 2\.0", "Apache-2.0"),
    (r"(?i)redistribution and use in source and binary forms", "BSD"),
    (r"(?i)^\s*(the )?isc license|permission to use, copy, modify, and/or distribute", "ISC"),
    (r"(?i)this is free and unencumbered software released into the public domain", "Unlicense"),
    (r"(?i)python software foundation license", "PSF-2.0"),
    (r"(?i)mozilla public license", "MPL-2.0"),
]

# 个别 npm 包只声明 license 字段、未随包携带许可证文件，用标准条文补全
CANONICAL = {
    "MIT": """MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.""",
}

# 只保留发行包中真正会被分发的组件：pip 等构建期工具仍然在运行时里，一并列出


def read_text(path: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, OSError):
            continue
    return ""


def license_files(base: Path) -> list[Path]:
    found: list[Path] = []
    if not base.is_dir():
        return found
    for name in sorted(os.listdir(base)):
        full = base / name
        if full.is_file() and LICENSE_FILE.match(name):
            found.append(full)
        elif full.is_dir() and name.lower() in ("licenses", "license"):
            for sub in sorted(full.rglob("*")):
                if sub.is_file():
                    found.append(sub)
    return found


def copyright_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        line = raw.strip().strip("*#;/ ")
        if not line or len(line) > 200:
            continue
        if COPYRIGHT_LINE.match(line) and not re.search(r"(?i)\b(law|holder|notice|owner|license)\b", line):
            if NOT_A_NOTICE.search(line):
                continue
            if not YEAR.search(line):
                continue
            lines.append(line)
    seen, out = set(), []
    for line in lines:
        if line not in seen:
            seen.add(line)
            out.append(line)
    return out[:3]


def detect_license(texts: list[str]) -> str:
    for text in texts:
        for pattern, name in LICENSE_HINTS:
            if re.search(pattern, text):
                return name
    return ""


def body_of(text: str) -> str:
    """去掉版权行，便于对同一许可证的不同副本去重。"""
    lines = [ln for ln in text.splitlines() if not COPYRIGHT_LINE.match(ln.strip())]
    return re.sub(r"\s+", " ", "\n".join(lines)).strip()


def display_of(text: str) -> str:
    """生成展示用文本：去掉各组件特有的版权行(已在表格中逐条列出)，保留许可证正文。"""
    out: list[str] = []
    skip_blank = False
    for ln in text.splitlines():
        if COPYRIGHT_LINE.match(ln.strip()):
            skip_blank = True
            continue
        if skip_blank and not ln.strip():
            skip_blank = False
            continue
        skip_blank = False
        out.append(ln.rstrip())
    return "\n".join(out).strip()


def py_packages() -> list[dict]:
    pkgs = []
    if not STAGE_SP.is_dir():
        return pkgs
    for name in sorted(os.listdir(STAGE_SP)):
        if not name.endswith(".dist-info"):
            continue
        base = STAGE_SP / name
        meta = read_text(base / "METADATA")
        pkg_name = (re.search(r"^Name: (.*)$", meta, re.M) or [None, ""])[1].strip()
        version = (re.search(r"^Version: (.*)$", meta, re.M) or [None, ""])[1].strip()
        lic = (re.search(r"^License-Expression: (.*)$", meta, re.M) or [None, ""])[1].strip()
        if not lic:
            lic = (re.search(r"^License: (.*)$", meta, re.M) or [None, ""])[1].strip()
            lic = lic.splitlines()[0].strip() if lic else ""
        texts = [read_text(p) for p in license_files(base)]
        texts = [t for t in texts if t.strip()]
        detected = detect_license(texts)
        pkgs.append({
            "name": pkg_name, "version": version, "license": lic or detected or "见许可证全文",
            "copyright": copyright_lines(texts[0]) if texts else [],
            "texts": texts, "ecosystem": "Python",
        })
    return pkgs


def node_packages() -> list[dict]:
    lock_path = WEB / "package-lock.json"
    if not lock_path.is_file():
        return []
    lock = json.loads(read_text(lock_path))
    pkgs = []
    for key, info in (lock.get("packages") or {}).items():
        if not key or info.get("dev") or info.get("link") or not info.get("version"):
            continue
        if not key.startswith("node_modules/"):
            continue
        base = WEB / key
        texts = [read_text(p) for p in license_files(base)]
        texts = [t for t in texts if t.strip()]
        name = info.get("name") or key.split("node_modules/")[-1]
        detected = detect_license(texts)
        if not texts and info.get("license") in CANONICAL:
            texts = [CANONICAL[info["license"]]]
        pkgs.append({
            "name": name, "version": info["version"],
            "license": info.get("license") or detected or "见许可证全文",
            "copyright": copyright_lines(texts[0]) if texts else [],
            "texts": texts, "ecosystem": "JavaScript",
        })
    return pkgs


def esc(text: str) -> str:
    return text.replace("|", "\\|")


def extras() -> list[dict]:
    pkgs = []
    for item in EXTRA_COMPONENTS:
        path = item["path"]
        texts = [read_text(path)] if path.is_file() else []
        texts = [t for t in texts if t.strip()]
        pkgs.append(dict(item, texts=texts, ecosystem="Binary"))
    return pkgs


def main() -> None:
    py = py_packages()
    js = node_packages()
    other = extras()

    bodies: dict[str, tuple[str, list[str]]] = {}
    for pkg in py + js + other:
        for text in pkg["texts"]:
            key = body_of(text)
            if len(key) < 120:
                continue
            entry = bodies.setdefault(key, (display_of(text), []))
            label = f"{pkg['name']} {pkg['version']}"
            if label not in entry[1]:
                entry[1].append(label)

    lines: list[str] = []
    a = lines.append
    a("# 第三方组件许可证清单")
    a("")
    a("本项目以 [Apache License 2.0](LICENSE) 发布。本项目自身代码之外，")
    a("便携版发行包（`dist_portable/`、`dist_offline/`）中还包含下列第三方组件，")
    a("它们各自按其原始许可证分发，现将清单与许可证全文一并列出，以履行署名与声明保留义务。")
    a("")
    a("> 本文件由 `tools/gen_third_party_notices.py` 依据实际打包内容自动生成，请勿手工编辑。")
    a("")
    a("## 1. 运行时与解释器")
    a("")
    a("| 组件 | 版本 | 许可证 |")
    a("|---|---|---|")
    a("| Python (CPython, Windows embeddable) | 3.13.18 | PSF-2.0 |")
    a("| Python (CPython, python-build-standalone, Linux x86_64) | 3.12 | PSF-2.0 |")
    a("| Microsoft Visual C++ 运行库 (vcruntime140*.dll) | 随 Python 分发 | Microsoft 可再分发组件 |")
    a("")
    a("Python 解释器的完整许可文本见 Windows 包内 `python/python/LICENSE.txt`、")
    a("Linux 包内 `runtime/python/lib/python3.12/LICENSE.txt`，或")
    a("<https://docs.python.org/3/license.html>。")
    a("")
    for pkg in other:
        a(f"- **{pkg['name']}** {pkg['version']} — {pkg['license']}。{pkg['note']}，"
          "许可证全文见第 4 节。")
    a("")
    a(f"## 2. Python 依赖（{len(py)} 个）")
    a("")
    a("| 组件 | 版本 | 许可证 | 版权声明 |")
    a("|---|---|---|---|")
    for pkg in sorted(py, key=lambda p: p["name"].lower()):
        cr = "<br>".join(esc(c) for c in pkg["copyright"]) or "—"
        a(f"| {esc(pkg['name'])} | {pkg['version']} | {esc(pkg['license'])} | {cr} |")
    a("")
    a(f"## 3. 前端依赖（{len(js)} 个，随构建产物一并分发）")
    a("")
    a("| 组件 | 版本 | 许可证 | 版权声明 |")
    a("|---|---|---|---|")
    for pkg in sorted(js, key=lambda p: p["name"].lower()):
        cr = "<br>".join(esc(c) for c in pkg["copyright"]) or "—"
        a(f"| {esc(pkg['name'])} | {pkg['version']} | {esc(pkg['license'])} | {cr} |")
    a("")
    a("构建期工具（Vite、ESLint、Vitest、Prettier、Sass 等 `devDependencies`）")
    a("不会进入发行包，因此不在上表列出；它们仅用于本地开发与打包。")
    a("")
    a("## 4. 许可证全文")
    a("")
    a("以下文本按许可证正文去重后收录，各组件各自的版权声明见第 2、3 节表格。")
    a("")
    ordered = sorted(
        bodies.items(), key=lambda kv: (-len(kv[1][1]), kv[1][0][:40])
    )
    for idx, (key, (text, users)) in enumerate(
        ordered, start=1
    ):
        a(f"### 4.{idx} 适用于：{', '.join(sorted(users))}")
        a("")
        a("```text")
        a(text.strip())
        a("```")
        a("")

    OUT.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    print("wrote", OUT, f"python={len(py)} js={len(js)} distinct_license_texts={len(bodies)}")


if __name__ == "__main__":
    main()
