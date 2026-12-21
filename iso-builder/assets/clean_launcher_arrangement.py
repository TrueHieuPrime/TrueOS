#!/usr/bin/env python3
"""Drop launchers of debloated apps from dde-launchpad's saved arrangement (idea #47).

deepin-default-settings ships /etc/skel/.config/deepin/dde-launchpad/item-arrangement.ini
with a fixed layout that still names apps this image no longer ships (Deepin App
Store, music, movie, camera, games, ...). dde-launchpad tolerates missing entries,
but the stale layout is a leftover that can leave empty slots after future edits.

The script removes only the known removed desktop IDs from comma-separated
list values and keeps every other token and every other line untouched, so the
user's arrangement of the apps that remain is preserved.

Usage: clean_launcher_arrangement.py <path to item-arrangement.ini>
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REMOVED_DESKTOP_IDS = (
    # Keep in step with DEBLOAT_* groups in iso-builder/build_deepin_iso.sh.
    "deepin-app-store.desktop",
    "deepin-music.desktop",
    "deepin-movie.desktop",
    "deepin-album.desktop",
    "deepin-reader.desktop",
    "deepin-voice-note.desktop",
    "deepin-camera.desktop",
    "deepin-feedback.desktop",
    "deepin-manual.desktop",
    "deepin-ocr.desktop",
    "deepin-picker.desktop",
    "deepin-gomoku.desktop",
    "deepin-lianliankan.desktop",
    "deepin-deb-installer.desktop",
    "deepin-devicemanager.desktop",
    "deepin-diskmanager.desktop",
    "deepin-log-viewer.desktop",
    "deepin-font-manager.desktop",
    "deepin-boot-maker.desktop",
    "dde-introduction.desktop",
    "dde-cooperation.desktop",
    "downloader.desktop",
    "deepin-mail.desktop",
    "deepin-upgrade-manager.desktop",
    "uos-ai.desktop",
)
_REMOVED = frozenset(REMOVED_DESKTOP_IDS)


def clean_text(text: str) -> tuple[str, list[str]]:
    """Return (new_text, removed_tokens). Only lines with pageItems are filtered."""
    removed: list[str] = []
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        newline = line[len(body):]
        if "pageItems" not in body or "=" not in body:
            out.append(line)
            continue
        key, _, value = body.partition("=")
        tokens = [t.strip() for t in value.split(",")]
        kept: list[str] = []
        for token in tokens:
            if not token:
                continue
            if token in _REMOVED:
                removed.append(token)
            else:
                kept.append(token)
        out.append(f"{key}={', '.join(kept)}{newline}" if kept else "")
    return "".join(out), removed


def clean_file(path: Path) -> list[str]:
    original = path.read_text(encoding="utf-8")
    cleaned, removed = clean_text(original)
    if cleaned != original:
        path.write_text(cleaned, encoding="utf-8")
    return removed


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: clean_launcher_arrangement.py <item-arrangement.ini>", file=sys.stderr)
        return 2
    path = Path(args[0])
    if not path.is_file():
        print(f"skip: {path} not present")
        return 0
    removed = clean_file(path)
    print(f"launcher arrangement: removed {len(removed)} stale entries from {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
