"""Scan local system fonts for calligraphy PDF."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any


_FONT_EXTS = {".ttf", ".ttc", ".otf"}


def _font_dirs() -> list[Path]:
    dirs: list[Path] = []
    if sys.platform.startswith("win"):
        windir = os.environ.get("WINDIR", r"C:\Windows")
        dirs.append(Path(windir) / "Fonts")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    elif sys.platform == "darwin":
        dirs.extend(
            [
                Path("/System/Library/Fonts"),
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
    return [d for d in dirs if d.is_dir()]


def _display_name(path: Path) -> str:
    name = path.stem
    # strip common weight suffixes for display
    return name


def list_system_fonts(limit: int = 200) -> list[dict[str, str]]:
    """
    Return [{id, name, path}] for TTF/TTC/OTF found on this machine.
    Prefer CJK-looking names first.
    """
    found: dict[str, dict[str, str]] = {}
    for d in _font_dirs():
        try:
            files = list(d.rglob("*"))
        except PermissionError:
            continue
        for fp in files:
            if not fp.is_file():
                continue
            if fp.suffix.lower() not in _FONT_EXTS:
                continue
            key = str(fp.resolve()).lower()
            if key in found:
                continue
            found[key] = {
                "id": key,
                "name": _display_name(fp),
                "path": str(fp.resolve()),
            }
            if len(found) >= limit * 3:
                break

    items = list(found.values())

    def rank(it: dict[str, str]) -> tuple:
        n = it["name"].lower()
        path = it["path"].lower()
        cjk_keys = (
            "simsun", "simhei", "simkai", "kaiti", "kai", "song", "hei",
            "msyh", "microsoft yahei", "yahei", "fangsong", "nsimsun",
            "noto", "source han", "wqy", "uming", "ukai", "pingfang",
            "stsong", "stheiti", "stkaiti", "dengxian", "仿宋", "楷体",
            "黑体", "宋体", "微软雅黑",
        )
        score = 0
        for i, k in enumerate(cjk_keys):
            if k in n or k in path:
                score = 100 - i
                break
        return (-score, n)

    items.sort(key=rank)
    return items[:limit]


def resolve_font_path(font_path: str | None) -> str | None:
    if not font_path:
        return None
    p = Path(font_path)
    if p.is_file() and p.suffix.lower() in _FONT_EXTS:
        return str(p.resolve())
    # match by name against scanned list
    name = font_path.lower()
    for it in list_system_fonts(300):
        if it["path"].lower() == name or it["name"].lower() == name:
            return it["path"]
        if name in it["name"].lower() or name in it["path"].lower():
            return it["path"]
    return None
