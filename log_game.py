#!/usr/bin/env python3
"""log_game.py: Atomic Markdown game-log appender for playbook.md Section 11."""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

GAME_ROW_RE = re.compile(r"^\|\s*Game\s+(\d+)\b")
SECTION_11_RE = re.compile(r"^##\s+11\.\s+Game log\b")
NEXT_SECTION_RE = re.compile(r"^##\s+\d+\.")


def sanitize(value: str) -> str:
    cleaned = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    return cleaned.replace("|", "/")


def parse_args() -> argparse.Namespace:
    default_playbook = Path(__file__).resolve().parent / "playbook.md"
    parser = argparse.ArgumentParser(
        description="Atomically append a new game row to Section 11 of playbook.md."
    )
    parser.add_argument("--mode", required=True, help='Mode label, e.g. "1-apple mode" or "3-apple mode"')
    parser.add_argument("--apples", required=True, help='Apple range, e.g. "2 → 87 (board full)"')
    parser.add_argument("--passes", required=True, help='Pass count, e.g. "8"')
    parser.add_argument("--notes", required=True, help="How the game ended and key notes")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the proposed row and context without modifying playbook.md",
    )
    parser.add_argument(
        "--playbook",
        type=Path,
        default=default_playbook,
        help=f"Path to playbook.md (default: {default_playbook})",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    playbook_path = args.playbook.expanduser().resolve()
    if not playbook_path.is_file():
        print(f"Error: playbook not found: {playbook_path}", file=sys.stderr)
        return 1

    raw_text = playbook_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines(keepends=True)

    sec_start = None
    sec_end = len(lines)
    for idx, line in enumerate(lines):
        if sec_start is None:
            if SECTION_11_RE.match(line):
                sec_start = idx
        elif NEXT_SECTION_RE.match(line):
            sec_end = idx
            break

    if sec_start is None:
        print("Error: could not find '## 11. Game log' in playbook.md.", file=sys.stderr)
        return 1

    max_game = 0
    last_idx = None
    for idx in range(sec_start, sec_end):
        m = GAME_ROW_RE.match(lines[idx])
        if m:
            num = int(m.group(1))
            if num >= max_game:
                max_game = num
                last_idx = idx

    if last_idx is None:
        print("Error: no existing '| Game N ...' rows found in Section 11.", file=sys.stderr)
        return 1

    next_n = max_game + 1
    mode = sanitize(args.mode)
    apples = sanitize(args.apples)
    passes = sanitize(args.passes)
    notes = sanitize(args.notes)
    new_row = f"| Game {next_n} ({mode}) | {apples} | {passes} | {notes} |\n"

    if args.dry_run:
        print(f"Dry run (no changes written to {playbook_path.name}):")
        print(f"Latest existing row: Game {max_game} (line {last_idx + 1})")
        print()
        ctx_start = max(sec_start, last_idx - 2)
        for i in range(ctx_start, last_idx + 1):
            print(f"  {i + 1}: {lines[i].rstrip()}")
        print(f"+ {last_idx + 2}: {new_row.rstrip()}")
        if last_idx + 1 < len(lines):
            print(f"  {last_idx + 3}: {lines[last_idx + 1].rstrip()}")
        return 0

    new_lines = lines[: last_idx + 1] + [new_row] + lines[last_idx + 1 :]
    new_text = "".join(new_lines)

    fd, tmp_name = tempfile.mkstemp(
        prefix=".playbook_tmp_", suffix=".md", dir=str(playbook_path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_f:
            tmp_f.write(new_text)
        os.replace(tmp_name, playbook_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    print(f"Added Game {next_n} to {playbook_path.name}:")
    for idx, line in enumerate(new_lines, start=1):
        if GAME_ROW_RE.match(line):
            print(f"{idx}:{line.rstrip()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
