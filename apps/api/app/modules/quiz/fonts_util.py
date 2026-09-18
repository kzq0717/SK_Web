"""Scan local system fonts; prioritize Chinese typefaces with friendly names."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any


_FONT_EXTS = {".ttf", ".ttc", ".otf"}

# Windows / common CJK font file → 中文显示名
_CJK_ALIASES: list[tuple[str, str]] = [
    # filename keywords (lowercase) , display name
    ("simsun", "宋体"),
    ("nsimsun", "新宋体"),
    ("simfang", "仿宋"),
    ("fangsong", "仿宋"),
    ("simkai", "楷体"),
    ("kaiti", "楷体"),
    ("simhei", "黑体"),
    ("msyhbd", "微软雅黑 Bold"),
    ("msyhl", "微软雅黑 Light"),
    ("msyh", "微软雅黑"),
    ("microsoft yahei", "微软雅黑"),
    ("dengxian", "等线"),
    ("simli", "隶书"),
    ("stsong", "华文宋体"),
    ("stfangso", "华文仿宋"),
    ("stkaiti", "华文楷体"),
    ("stheiti", "华文黑体"),
    ("stxihei", "华文细黑"),
    ("pingfang", "苹方"),
    ("songti", "宋体"),
    ("heiti", "黑体"),
    ("notosanscjk", "Noto 黑体"),
    ("notoserifcjk", "Noto 宋体"),
    ("sourcehan", "思源字体"),
    ("wqy-microhei", "文泉驿微米黑"),
    ("wqy-zenhei", "文泉驿正黑"),
    ("uming", "AR PL UMing"),
    ("ukai", "AR PL UKai"),
]


def _font_dirs() -> list[Path]:
    dirs: list[Path] = []
    if sys.platform.startswith("win"):
        windir = os.environ.get("WINDIR", r"C:\Windows")
        dirs.append(Path(windir) / "Fonts")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
        # common explicit fallbacks
        dirs.append(Path(r"C:\Windows\Fonts"))
    elif sys.platform == "darwin":
        dirs.extend(
            [
                Path("/System/Library/Fonts"),
                Path("/System/Library/Fonts/Supplemental"),
                Path("/Library/Fonts"),
                Path.home() / "Library" / "Fonts",
            ]
        )
    else:
        dirs.extend(
            [
                Path("/usr/share/fonts"),
                Path("/usr/local/share/fonts"),
                Path.home() / ".fonts",
                Path.home() / ".local" / "share" / "fonts",
            ]
        )
    # dedupe existing
    out: list[Path] = []
    seen: set[str] = set()
    for d in dirs:
        try:
            key = str(d.resolve())
        except Exception:
            key = str(d)
        if key in seen:
            continue
        seen.add(key)
        if d.is_dir():
            out.append(d)
    return out


def _cjk_label(path: Path) -> str | None:
    s = (path.stem + " " + path.name).lower()
    for key, label in _CJK_ALIASES:
        if key in s:
            return label
    return None


def _is_likely_cjk(path: Path) -> bool:
    if _cjk_label(path):
        return True
    s = path.name.lower()
    # extra heuristics
    return any(
        k in s
        for k in (
            "cjk",
            "chinese",
            "gb",
            "sc-",
            "tc-",
            "han",
            "kai",
            "song",
            "hei",
            "ming",
            "yuan",
        )
    )


def list_system_fonts(limit: int = 300) -> list[dict[str, str]]:
    """
    Return fonts with Chinese-friendly names when possible.
    CJK fonts are listed first. Each item: {id, name, path, cjk}.
    """
    found: dict[str, dict[str, Any]] = {}

    # 1) Prefer known Windows Chinese font files even if glob is slow/odd
    known_win = [
        ("simsun.ttc", "宋体"),
        ("simsun.ttf", "宋体"),
        ("nsimsun.ttf", "新宋体"),
        ("simfang.ttf", "仿宋"),
        ("simkai.ttf", "楷体"),
        ("simhei.ttf", "黑体"),
        ("msyh.ttc", "微软雅黑"),
        ("msyh.ttf", "微软雅黑"),
        ("msyhbd.ttc", "微软雅黑 Bold"),
        ("msyhl.ttc", "微软雅黑 Light"),
        ("Deng.ttf", "等线"),
        ("Dengb.ttf", "等线 Bold"),
        ("simli.ttf", "隶书"),
    ]
    if sys.platform.startswith("win"):
        windir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for fname, label in known_win:
            fp = windir / fname
            if fp.is_file():
                key = str(fp.resolve()).lower()
                found[key] = {
                    "id": key,
                    "name": f"{label}（{fname}）",
                    "path": str(fp.resolve()),
                    "cjk": True,
                }

    for d in _font_dirs():
        try:
            files = list(d.rglob("*"))
        except PermissionError:
            continue
        for fp in files:
            try:
                if not fp.is_file():
                    continue
                if fp.suffix.lower() not in _FONT_EXTS:
                    continue
                key = str(fp.resolve()).lower()
                if key in found:
                    continue
                label = _cjk_label(fp)
                cjk = bool(label) or _is_likely_cjk(fp)
                display = f"{label}（{fp.name}）" if label else fp.stem
                found[key] = {
                    "id": key,
                    "name": display,
                    "path": str(fp.resolve()),
                    "cjk": cjk,
                }
            except Exception:
                continue

    items = list(found.values())
    # CJK first, then by name
    items.sort(key=lambda it: (0 if it.get("cjk") else 1, it["name"]))
    # Prefer returning CJK-heavy list: all cjk + some others
    cjk_items = [x for x in items if x.get("cjk")]
    other = [x for x in items if not x.get("cjk")]
    result = cjk_items + other[: max(0, limit - len(cjk_items))]
    # normalize output
    return [
        {"id": x["id"], "name": x["name"], "path": x["path"], "cjk": bool(x.get("cjk"))}
        for x in result[:limit]
    ]


def resolve_font_path(font_path: str | None) -> str | None:
    if not font_path:
        return None
    p = Path(font_path)
    if p.is_file() and p.suffix.lower() in _FONT_EXTS:
        return str(p.resolve())
    name = font_path.lower()
    for it in list_system_fonts(400):
        if it["path"].lower() == name or it["name"].lower() == name:
            return it["path"]
        if name in it["name"].lower() or name in Path(it["path"]).name.lower():
            return it["path"]
    return None
