from __future__ import annotations

import curses
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


BrowserMode = Literal["file", "directory", "both"]


@dataclass(frozen=True)
class BrowserEntry:
    label: str
    path: Path
    kind: Literal["parent", "select_dir", "dir", "file"]


def can_use_file_browser() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _truncate(text: str, width: int) -> str:
    if width <= 1:
        return text[:width]
    if len(text) <= width:
        return text
    return text[: max(0, width - 1)] + "…"


def list_browser_entries(
    current_dir: Path,
    mode: BrowserMode,
    allowed_extensions: set[str] | None = None,
) -> list[BrowserEntry]:
    current_dir = current_dir.resolve()
    entries: list[BrowserEntry] = []
    if current_dir.parent != current_dir:
        entries.append(BrowserEntry(label="[..] parent", path=current_dir.parent, kind="parent"))

    if mode in {"directory", "both"}:
        entries.append(
            BrowserEntry(
                label="[select this folder]",
                path=current_dir,
                kind="select_dir",
            )
        )

    dirs = sorted(
        [p for p in current_dir.iterdir() if p.is_dir()],
        key=lambda p: p.name.lower(),
    )
    for path in dirs:
        entries.append(BrowserEntry(label=f"[D] {path.name}", path=path, kind="dir"))

    if mode in {"file", "both"}:
        files = sorted(
            [p for p in current_dir.iterdir() if p.is_file()],
            key=lambda p: p.name.lower(),
        )
        for path in files:
            if allowed_extensions and path.suffix.lower() not in allowed_extensions:
                continue
            entries.append(BrowserEntry(label=f"[F] {path.name}", path=path, kind="file"))

    return entries


def browse_path(
    start_path: Path,
    mode: BrowserMode,
    allowed_extensions: set[str] | None = None,
    title: str = "File Browser",
) -> Path | None:
    if not can_use_file_browser():
        return None

    start_path = start_path.expanduser().resolve()
    current_dir = start_path if start_path.is_dir() else start_path.parent
    initial_target = start_path if start_path.is_file() else None

    def _run(stdscr: curses.window) -> Path | None:
        curses.curs_set(0)
        stdscr.nodelay(False)
        stdscr.keypad(True)
        curses.use_default_colors()

        selected_index = 0
        offset = 0
        current = current_dir
        nonlocal initial_target

        while True:
            try:
                entries = list_browser_entries(current, mode=mode, allowed_extensions=allowed_extensions)
            except PermissionError:
                entries = [BrowserEntry(label="[permission denied]", path=current, kind="select_dir")]

            if not entries:
                entries = [BrowserEntry(label="[empty]", path=current, kind="select_dir")]

            if initial_target is not None:
                target_name = initial_target.name
                for idx, entry in enumerate(entries):
                    if entry.path.name == target_name and entry.kind == "file":
                        selected_index = idx
                        break
                initial_target = None

            selected_index = max(0, min(selected_index, len(entries) - 1))
            height, width = stdscr.getmaxyx()
            body_top = 3
            body_height = max(1, height - body_top - 2)

            if selected_index < offset:
                offset = selected_index
            if selected_index >= offset + body_height:
                offset = selected_index - body_height + 1

            stdscr.erase()
            header = _truncate(f"{title} :: {current}", max(1, width - 1))
            stdscr.addstr(0, 0, header, curses.A_BOLD)
            help_text = "↑/↓ move  Enter open/select  Backspace parent  s select folder  q cancel"
            stdscr.addstr(1, 0, _truncate(help_text, max(1, width - 1)))

            visible = entries[offset : offset + body_height]
            for idx, entry in enumerate(visible, start=offset):
                row = body_top + (idx - offset)
                style = curses.A_REVERSE if idx == selected_index else curses.A_NORMAL
                stdscr.addstr(row, 0, _truncate(entry.label, max(1, width - 1)), style)

            stdscr.refresh()
            key = stdscr.getch()

            if key in (ord("q"), 27):
                return None
            if key in (curses.KEY_UP, ord("k")):
                selected_index = max(0, selected_index - 1)
                continue
            if key in (curses.KEY_DOWN, ord("j")):
                selected_index = min(len(entries) - 1, selected_index + 1)
                continue
            if key in (curses.KEY_NPAGE,):
                selected_index = min(len(entries) - 1, selected_index + body_height)
                continue
            if key in (curses.KEY_PPAGE,):
                selected_index = max(0, selected_index - body_height)
                continue
            if key in (curses.KEY_BACKSPACE, 127, curses.KEY_LEFT):
                if current.parent != current:
                    current = current.parent
                    selected_index = 0
                    offset = 0
                continue
            if key == ord("s") and mode in {"directory", "both"}:
                return current
            if key in (10, 13, curses.KEY_ENTER):
                selected = entries[selected_index]
                if selected.kind == "parent":
                    current = selected.path
                    selected_index = 0
                    offset = 0
                    continue
                if selected.kind == "select_dir":
                    return selected.path
                if selected.kind == "dir":
                    current = selected.path
                    selected_index = 0
                    offset = 0
                    continue
                if selected.kind == "file":
                    return selected.path

    try:
        return curses.wrapper(_run)
    except curses.error:
        return None
    except KeyboardInterrupt:
        return None
    except Exception:
        return None

