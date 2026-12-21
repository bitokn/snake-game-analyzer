#!/usr/bin/env python3
"""prep_game.py: Deterministic preprocessor for Google Snake screen recordings.

Extracts lossless frames, auto-detects the playfield and game panel, isolates
the last game, classifies every board cell into game_data.txt, and renders
high-resolution 2x2 grid-labeled contact sheets plus last_frame.png.
"""

from __future__ import annotations

import argparse
from collections import deque
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple
from xml.sax.saxutils import escape as xml_escape

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BOARD_SIZES = {
    "small": (10, 9, 87),
    "standard": (17, 15, 252),
    "large": (24, 21, 501),
}

TILE_W = 480
SHEET_COLS = 2
SHEET_ROWS = 2
SHEET_PADDING = 8
SHEET_MARGIN = 8


@dataclass
class PlayfieldBox:
    left: int
    top: int
    right: int
    bottom: int
    cell_w: float
    cell_h: float
    panel_left: int
    panel_top: int
    panel_right: int
    panel_bottom: int


@dataclass
class FrameAnalysis:
    raw_idx: int
    t_sec: int
    img_path: Path
    grid: List[List[str]]
    blue_means: np.ndarray
    cells: int
    apples_est: int
    head: Optional[Tuple[int, int]]
    head_straddling: bool
    apples_pos: List[Tuple[int, int]]
    phase: str = "free_play"
    hints: List[str] = field(default_factory=list)
    game_frame_num: int = 0


def format_mmss(sec: int) -> str:
    return f"{sec // 60:02d}:{sec % 60:02d}"


def longest_span(flags: np.ndarray) -> Optional[Tuple[int, int]]:
    """Return (start, end_exclusive) of the longest contiguous True run."""
    best_len = 0
    best_span: Optional[Tuple[int, int]] = None
    in_run = False
    start = 0
    for idx, val in enumerate(flags):
        if val and not in_run:
            start = idx
            in_run = True
        elif not val and in_run:
            run_len = idx - start
            if run_len > best_len:
                best_len = run_len
                best_span = (start, idx)
            in_run = False
    if in_run:
        run_len = len(flags) - start
        if run_len > best_len:
            best_span = (start, len(flags))
    return best_span


def is_score_card_box(arr: np.ndarray, left: int, top: int, right: int, bottom: int) -> bool:
    patch = arr[top:bottom, left:right]
    if patch.size == 0:
        return False
    r = patch[:, :, 0]
    g = patch[:, :, 1]
    b = patch[:, :, 2]
    sky_blue = (b > 215) & (g > 160) & (r < 120)
    return float(sky_blue.mean()) > 0.12


def detect_playfield(frame_paths: List[Path], cols: int, rows: int) -> PlayfieldBox:
    """Scan raw frames for the first clean gameplay frame with a square-celled playfield."""
    for p in frame_paths:
        img = Image.open(p).convert("RGB")
        arr = np.asarray(img)
        h, w, _ = arr.shape
        r = arr[:, :, 0].astype(np.int16)
        g = arr[:, :, 1].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)

        mask = (g > 180) & (r > 125) & (b < 110) & ((g - b) > 80)
        row_sums = mask.sum(axis=1)
        col_sums = mask.sum(axis=0)

        row_thresh = max(80, int(w * 0.20))
        col_thresh = max(80, int(h * 0.20))

        yspan = longest_span(row_sums > row_thresh)
        xspan = longest_span(col_sums > col_thresh)
        if not yspan or not xspan:
            continue

        top, bottom = yspan
        left, right = xspan
        if (right - left) < cols * 8 or (bottom - top) < rows * 8:
            continue

        if is_score_card_box(arr, left, top, right, bottom):
            continue

        cell_w = (right - left) / float(cols)
        cell_h = (bottom - top) / float(rows)
        if abs(cell_w / cell_h - 1.0) >= 0.08:
            continue

        border_x = round(cell_w * 0.75)
        header_h = round(cell_h * 1.9)
        border_b = round(cell_h * 0.75)

        panel_left = max(0, left - border_x)
        panel_right = min(w, right + border_x)
        panel_top = max(0, top - header_h)
        panel_bottom = min(h, bottom + border_b)

        return PlayfieldBox(
            left=left,
            top=top,
            right=right,
            bottom=bottom,
            cell_w=cell_w,
            cell_h=cell_h,
            panel_left=panel_left,
            panel_top=panel_top,
            panel_right=panel_right,
            panel_bottom=panel_bottom,
        )

    raise RuntimeError(
        "Could not auto-detect a clean Google Snake playfield in any extracted frame."
    )


def classify_frame(
    arr: np.ndarray,
    box: PlayfieldBox,
    cols: int,
    rows: int,
    raw_idx: int,
    t_sec: int,
    img_path: Path,
) -> FrameAnalysis:
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    blue_means = np.zeros((rows, cols), dtype=np.float32)
    eye_fracs = np.zeros((rows, cols), dtype=np.float32)
    is_snake = np.zeros((rows, cols), dtype=bool)
    apples_pos: List[Tuple[int, int]] = []

    mx = max(2, int(box.cell_w * 0.15))
    my = max(2, int(box.cell_h * 0.15))

    for r_idx in range(rows):
        y0 = int(round(box.top + r_idx * box.cell_h)) + my
        y1 = int(round(box.top + (r_idx + 1) * box.cell_h)) - my
        if y1 <= y0:
            y0 = int(round(box.top + r_idx * box.cell_h))
            y1 = int(round(box.top + (r_idx + 1) * box.cell_h))
        for c_idx in range(cols):
            x0 = int(round(box.left + c_idx * box.cell_w)) + mx
            x1 = int(round(box.left + (c_idx + 1) * box.cell_w)) - mx
            if x1 <= x0:
                x0 = int(round(box.left + c_idx * box.cell_w))
                x1 = int(round(box.left + (c_idx + 1) * box.cell_w))

            patch = arr[y0:y1, x0:x1]
            pr = patch[:, :, 0].astype(np.int16)
            pg = patch[:, :, 1].astype(np.int16)
            pb = patch[:, :, 2].astype(np.int16)

            snake_blue = (pb > 115) & ((pb - pr) > 45) & ((pb - pg) > 10) & (pg < 165)
            if float(snake_blue.mean()) > 0.22:
                is_snake[r_idx, c_idx] = True
                blue_means[r_idx, c_idx] = float(pb[snake_blue].mean())
                white_eye = (pr > 210) & (pg > 210) & (pb > 210)
                eye_fracs[r_idx, c_idx] = float(white_eye.mean())
            else:
                apple_red = (pr > 155) & (pg < 95) & (pb < 95) & ((pr - pg) > 70)
                if float(apple_red.mean()) > 0.03:
                    grid[r_idx][c_idx] = "A"
                    apples_pos.append((c_idx + 1, r_idx + 1))

    snake_coords = list(zip(*np.where(is_snake)))
    if snake_coords:
        vals = [blue_means[r_i, c_i] for r_i, c_i in snake_coords]
        med_blue = float(np.median(vals)) if len(vals) >= 2 else 185.0
        for r_i, c_i in snake_coords:
            grid[r_i][c_i] = "S" if blue_means[r_i, c_i] >= med_blue else "s"

    # Identify head cell (H)
    head: Optional[Tuple[int, int]] = None
    head_straddling = False
    eye_candidates = [
        (eye_fracs[r_i, c_i], blue_means[r_i, c_i], r_i, c_i)
        for r_i, c_i in snake_coords
        if eye_fracs[r_i, c_i] > 0.015
    ]
    if eye_candidates:
        eye_candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        _, _, hr, hc = eye_candidates[0]
        grid[hr][hc] = "H"
        head = (hc + 1, hr + 1)
        for _, _, or_i, oc_i in eye_candidates[1:]:
            if abs(or_i - hr) + abs(oc_i - hc) == 1:
                head_straddling = True
                break
    elif snake_coords:
        # Fallback if eyes are momentarily occluded: lightest blue snake cell
        hr, hc = max(snake_coords, key=lambda rc: blue_means[rc[0], rc[1]])
        grid[hr][hc] = "H"
        head = (hc + 1, hr + 1)

    cells = len(snake_coords)
    apples_est = max(0, cells - 3)

    return FrameAnalysis(
        raw_idx=raw_idx,
        t_sec=t_sec,
        img_path=img_path,
        grid=grid,
        blue_means=blue_means,
        cells=cells,
        apples_est=apples_est,
        head=head,
        head_straddling=head_straddling,
        apples_pos=apples_pos,
    )


def segment_last_game(
    frame_paths: List[Path],
    box: PlayfieldBox,
    cols: int,
    rows: int,
    interval: int,
) -> Tuple[List[FrameAnalysis], Optional[Path], Optional[int]]:
    """Classify frames and return (last_game_frames, terminal_card_path, terminal_card_sec)."""
    current_game: List[FrameAnalysis] = []
    peak_cells = 0
    in_card = False
    terminal_card_path: Optional[Path] = None
    terminal_card_sec: Optional[int] = None

    for idx, p in enumerate(frame_paths):
        t_sec = idx * interval
        arr = np.asarray(Image.open(p).convert("RGB"))
        if is_score_card_box(arr, box.left, box.top, box.right, box.bottom):
            if current_game and terminal_card_path is None:
                terminal_card_path = p
                terminal_card_sec = t_sec
            in_card = True
            continue

        fa = classify_frame(arr, box, cols, rows, idx, t_sec, p)

        # Start a new game if transitioning out of a score card or quick-restarting
        if current_game and (in_card or (peak_cells >= 15 and fa.cells <= 6)):
            current_game = []
            peak_cells = 0
            terminal_card_path = None
            terminal_card_sec = None

        in_card = False
        current_game.append(fa)
        if fa.cells > peak_cells:
            peak_cells = fa.cells

    for num, fa in enumerate(current_game, start=1):
        fa.game_frame_num = num

    return current_game, terminal_card_path, terminal_card_sec


def is_occupied(grid: List[List[str]], c1: int, r1: int) -> bool:
    return grid[r1 - 1][c1 - 1] in ("H", "S", "s")


def tag_small_board_telemetry(frames: List[FrameAnalysis]) -> Optional[FrameAnalysis]:
    """Tag phase (free_play vs spiral) and structural hints for 10x9 games."""
    spiral_start_idx: Optional[int] = None
    for i, fa in enumerate(frames):
        if fa.cells < 24:
            continue
        g = fa.grid
        col3_count = sum(1 for r in range(3, 9) if is_occupied(g, 3, r))
        col3_entry = col3_count >= 4 and is_occupied(g, 3, 3)
        row3_inner = sum(1 for c in range(4, 9) if is_occupied(g, c, 3))
        col8_inner = sum(1 for r in range(4, 8) if is_occupied(g, 8, r))
        s_bend_core = sum(
            1
            for c, r in [(5, 5), (6, 5), (6, 6), (7, 6), (7, 5), (5, 6), (5, 7)]
            if is_occupied(g, c, r)
        )

        if (
            (col3_entry and (row3_inner >= 3 or (row3_inner >= 2 and col8_inner >= 2)))
            or (col3_count >= 3 and row3_inner >= 4 and col8_inner >= 2)
            or (s_bend_core >= 4 and col3_count >= 3)
        ):
            spiral_start_idx = i
            break

    if spiral_start_idx is None:
        return None

    for i, fa in enumerate(frames):
        if i < spiral_start_idx:
            fa.phase = "free_play"
            continue

        fa.phase = "spiral"
        g = fa.grid

        # Left-side corner cut check: highest row r_cut in 2..8 where (1,r_cut) and (2,r_cut)
        # are occupied and all (1,r),(2,r) for r > r_cut are empty.
        for r_cut in range(8, 1, -1):
            if is_occupied(g, 1, r_cut) and is_occupied(g, 2, r_cut):
                below_empty = all(
                    (not is_occupied(g, 1, r)) and (not is_occupied(g, 2, r))
                    for r in range(r_cut + 1, 10)
                )
                if below_empty:
                    skipped = 2 * (9 - r_cut)
                    fa.hints.append(f"bl_cut=row{r_cut}(-{skipped})")
                    break

        # Generalized bottom-left entry hook check (+4 to row 8 through +16 to row 2)
        base_occ = all(
            is_occupied(g, c, r)
            for c in (1, 2, 3)
            for r in (8, 9)
        )
        if base_occ:
            r_top = 8
            capped = False
            for r in range(7, 1, -1):
                if not (is_occupied(g, 1, r) and is_occupied(g, 2, r)):
                    capped = True
                    break
                below_headward = g[r][0] in ("H", "S") or g[r][1] in ("H", "S")
                cur_tailward = g[r - 1][0] == "s" and g[r - 1][1] == "s"
                if below_headward and cur_tailward:
                    capped = True
                    break
                r_top = r
            if not capped:
                row1_empty = (not is_occupied(g, 1, 1)) or (not is_occupied(g, 2, 1))
                row2_headward = g[1][0] in ("H", "S") or g[1][1] in ("H", "S")
                row1_tailward = g[0][0] == "s" and g[0][1] == "s"
                if row1_empty or (row2_headward and row1_tailward):
                    capped = True
            if capped:
                delta = 2 * (9 - r_top) + 2
                fa.hints.append(f"bl_hook=+{delta}(to_row{r_top})")

    return frames[spiral_start_idx]


def write_game_data(
    out_path: Path,
    mov_name: str,
    cols: int,
    rows: int,
    win_apples: int,
    interval: int,
    sheet_interval: int,
    box: PlayfieldBox,
    frames: List[FrameAnalysis],
    terminal_card_sec: Optional[int],
    spiral_start: Optional[FrameAnalysis],
    pass_summary: Optional[List[str]] = None,
) -> None:
    lines: List[str] = []
    lines.append("# SNAKE REPLAY DATA (auto-extracted by prep_game.py)")
    lines.append(f"recording: {mov_name}")
    lines.append(
        f"board: {cols}x{rows} (1-based col C, row R; start_length=3, win_apples={win_apples})"
    )
    lines.append(f"interval_sec: {interval}")
    lines.append(f"sheet_interval_sec: {sheet_interval}")
    lines.append(
        f"playfield_px: left={box.left} top={box.top} right={box.right} bottom={box.bottom} "
        f"cell={box.cell_w:.1f}x{box.cell_h:.1f}"
    )
    start_str = format_mmss(frames[0].t_sec) if frames else "none"
    card_str = format_mmss(terminal_card_sec) if terminal_card_sec is not None else "none"
    lines.append(
        f"total_frames: {len(frames)} (last_game_start={start_str}, score_card_at={card_str})"
    )
    if spiral_start is not None:
        lines.append(
            f"spiral_start: F{spiral_start.game_frame_num:02d} ({format_mmss(spiral_start.t_sec)})"
        )
    else:
        lines.append("spiral_start: none")
    lines.append("")
    lines.append("# Legend: H=head, S=body(headward/lighter), s=body(tailward/darker), A=apple, .=empty")
    lines.append("")

    col_header = "    " + " ".join(str(c) for c in range(1, cols + 1))

    for fa in frames:
        head_str = f"({fa.head[0]},{fa.head[1]})" if fa.head else "none"
        apples_str = "[" + ", ".join(f"({c},{r})" for c, r in fa.apples_pos) + "]"
        parts = [
            f"F{fa.game_frame_num:02d}",
            format_mmss(fa.t_sec),
            f"cells={fa.cells}",
            f"est_apples={fa.apples_est}",
            f"head={head_str}",
            f"apples={apples_str}",
            f"phase={fa.phase}",
        ]
        if fa.head_straddling:
            parts.append("head_straddling=true")
        parts.extend(fa.hints)
        lines.append("=== " + " | ".join(parts) + " ===")
        lines.append(col_header)
        for r_idx, row_cells in enumerate(fa.grid, start=1):
            prefix = f"r{r_idx}: " if r_idx < 10 else f"r{r_idx}:"
            lines.append(prefix + " ".join(row_cells))
        lines.append("")

    if pass_summary:
        lines.append("# PASS SUMMARY")
        lines.extend(pass_summary)
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def draw_outlined_text(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int] = (0, 0, 0, 255),
    anchor: str = "mm",
) -> None:
    x, y = xy
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            draw.text((x + dx, y + dy), text, font=font, fill=outline, anchor=anchor)
    draw.text((x, y), text, font=font, fill=fill, anchor=anchor)


def render_annotated_tile(
    fa: FrameAnalysis,
    box: PlayfieldBox,
    cols: int,
    rows: int,
    label_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    badge_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> Image.Image:
    raw = Image.open(fa.img_path).convert("RGB")
    crop = raw.crop((box.panel_left, box.panel_top, box.panel_right, box.panel_bottom))
    cw, ch = crop.size
    scale = TILE_W / float(cw)
    tile_h = int(round(ch * scale))
    tile = crop.resize((TILE_W, tile_h), Image.Resampling.LANCZOS).convert("RGBA")

    overlay = Image.new("RGBA", tile.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    gx0 = (box.left - box.panel_left) * scale
    gy0 = (box.top - box.panel_top) * scale
    gx1 = (box.right - box.panel_left) * scale
    gy1 = (box.bottom - box.panel_top) * scale
    rcell_w = (gx1 - gx0) / float(cols)
    rcell_h = (gy1 - gy0) / float(rows)

    grid_color = (255, 255, 0, 140)
    for c in range(cols + 1):
        x = round(gx0 + c * rcell_w)
        draw.line([(x, round(gy0)), (x, round(gy1))], fill=grid_color, width=1)
    for r in range(rows + 1):
        y = round(gy0 + r * rcell_h)
        draw.line([(round(gx0), y), (round(gx1), y)], fill=grid_color, width=1)

    yellow = (255, 255, 0, 255)
    # Column labels 1..COLS in dark-green border just above playfield
    col_label_y = max(10.0, gy0 - max(9.0, rcell_h * 0.28))
    for c in range(cols):
        cx = gx0 + (c + 0.5) * rcell_w
        draw_outlined_text(draw, (cx, col_label_y), str(c + 1), label_font, yellow)

    # Row labels 1..ROWS in dark-green border just left of playfield
    row_label_x = max(10.0, gx0 * 0.5)
    for r in range(rows):
        cy = gy0 + (r + 0.5) * rcell_h
        draw_outlined_text(draw, (row_label_x, cy), str(r + 1), label_font, yellow)

    # Compact pill badge in top-center/top-right of header bar (clear of trophy & icons)
    badge_text = f"F{fa.game_frame_num:02d} {format_mmss(fa.t_sec)} L={fa.cells}"
    tb = draw.textbbox((0, 0), badge_text, font=badge_font)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]
    pad_x, pad_y = 7, 3
    pill_w = tw + 2 * pad_x
    pill_h = th + 2 * pad_y
    pill_x0 = int(round(TILE_W * 0.56 - pill_w / 2.0))
    pill_y0 = max(4, int(round((gy0 - pill_h) * 0.22)))
    pill_x1 = pill_x0 + pill_w
    pill_y1 = pill_y0 + pill_h

    draw.rounded_rectangle(
        [(pill_x0, pill_y0), (pill_x1, pill_y1)],
        radius=6,
        fill=(27, 46, 15, 220),
        outline=(255, 255, 0, 180),
        width=1,
    )
    draw.text(
        ((pill_x0 + pill_x1) / 2.0, (pill_y0 + pill_y1) / 2.0),
        badge_text,
        font=badge_font,
        fill=(255, 255, 255, 255),
        anchor="mm",
    )

    combined = Image.alpha_composite(tile, overlay).convert("RGB")
    return combined


def select_sheet_frames(
    frames: List[FrameAnalysis],
    sheet_interval: int,
    all_sheets: bool,
    dense_sheets: bool,
) -> List[FrameAnalysis]:
    if not frames:
        return []

    selected: List[FrameAnalysis] = []
    seen = set()

    def add(fa: FrameAnalysis) -> None:
        if fa.game_frame_num not in seen:
            seen.add(fa.game_frame_num)
            selected.append(fa)

    if all_sheets:
        for fa in frames:
            if fa.t_sec % sheet_interval == 0:
                add(fa)
        add(frames[-1])
        return selected

    free_frames = [f for f in frames if f.phase == "free_play"]
    spiral_frames = [f for f in frames if f.phase == "spiral"]

    for fa in free_frames[:2]:
        add(fa)

    if spiral_frames:
        if dense_sheets:
            for fa in spiral_frames:
                add(fa)
        else:
            for fa in spiral_frames:
                if fa.t_sec % sheet_interval == 0:
                    add(fa)
        add(spiral_frames[-1])
    else:
        for fa in free_frames[-4:]:
            add(fa)

    selected.sort(key=lambda f: f.game_frame_num)
    return selected


def build_contact_sheets(
    selected: List[FrameAnalysis],
    box: PlayfieldBox,
    cols: int,
    rows: int,
    out_dir: Path,
) -> int:
    if not selected:
        return 0

    label_font = load_font(12 if cols <= 10 else 10)
    badge_font = load_font(12)
    tiles = [render_annotated_tile(fa, box, cols, rows, label_font, badge_font) for fa in selected]

    tile_w, tile_h = tiles[0].size
    per_sheet = SHEET_COLS * SHEET_ROWS
    sheet_w = SHEET_COLS * tile_w + (SHEET_COLS - 1) * SHEET_PADDING + 2 * SHEET_MARGIN
    sheet_h = SHEET_ROWS * tile_h + (SHEET_ROWS - 1) * SHEET_PADDING + 2 * SHEET_MARGIN

    sheet_count = 0
    for start in range(0, len(tiles), per_sheet):
        batch = tiles[start : start + per_sheet]
        sheet = Image.new("RGB", (sheet_w, sheet_h), (255, 255, 255))
        for i, tile in enumerate(batch):
            r = i // SHEET_COLS
            c = i % SHEET_COLS
            x = SHEET_MARGIN + c * (tile_w + SHEET_PADDING)
            y = SHEET_MARGIN + r * (tile_h + SHEET_PADDING)
            sheet.paste(tile, (x, y))
        sheet_count += 1
        sheet.save(out_dir / f"sheet_{sheet_count:02d}.png", format="PNG")

    return sheet_count


def probe_video_duration_sec(mov_path: Path) -> Optional[int]:
    if shutil.which("ffprobe") is None:
        return None
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(mov_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        val = res.stdout.strip()
        if val:
            return int(round(float(val)))
    except Exception:
        return None
    return None


def save_last_frame(
    mov_path: Path,
    terminal_card_path: Optional[Path],
    terminal_card_sec: Optional[int],
    last_gameplay_sec: int,
    box: PlayfieldBox,
    out_path: Path,
    tmp_dir: Path,
) -> Optional[int]:
    src_path = terminal_card_path
    resolved_card_sec = terminal_card_sec
    if src_path is None:
        fallback = tmp_dir / "fallback_last.png"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-sseof",
                "-1",
                "-i",
                str(mov_path),
                "-an",
                "-update",
                "1",
                str(fallback),
            ],
            check=True,
        )
        src_path = fallback
        if resolved_card_sec is None:
            fb_arr = np.asarray(Image.open(fallback).convert("RGB"))
            if is_score_card_box(fb_arr, box.left, box.top, box.right, box.bottom):
                dur = probe_video_duration_sec(mov_path)
                resolved_card_sec = dur if dur is not None else (last_gameplay_sec + 1)

    img = Image.open(src_path).convert("RGB")
    crop = img.crop((box.panel_left, box.panel_top, box.panel_right, box.panel_bottom))
    crop.save(out_path, format="PNG")
    return resolved_card_sec


# ---------------------------------------------------------------------------
# Deterministic pass SVG generation (Small 10x9 clockwise double spiral)
# ---------------------------------------------------------------------------

GRID_SVG_PATH = (
    "M140 40V400 M180 40V400 M220 40V400 M260 40V400 M300 40V400 M340 40V400 "
    "M380 40V400 M420 40V400 M460 40V400 M500 40V400 M540 40V400 "
    "M140 40H540 M140 80H540 M140 120H540 M140 160H540 M140 200H540 "
    "M140 240H540 M140 280H540 M140 320H540 M140 360H540 M140 400H540"
)
REF_EDGE_PATH = "M200 380H160V60H520V380H240"
REF_WAY_IN_PATH = "M240 380V140H440V300H320V220H360V260H400"
REF_WAY_OUT_PATH = "M400 260V180H280V340H480V100H200V380"

SEGMENT_COLORS = {
    "edge": "#888780",
    "way_in": "#D85A30",
    "way_out": "#1D9E75",
    "off_loop": "#854F0B",
}


@dataclass
class TrackPoint:
    cell: Tuple[int, int]
    t_sec: float


@dataclass
class PassTrajectory:
    pass_num: int
    cells: List[Tuple[int, int]]
    times: List[float]
    is_complete: bool


def cell_center_px(cell: Tuple[int, int]) -> Tuple[int, int]:
    c, r = cell
    return (120 + 40 * c, 20 + 40 * r)


def build_reference_edge_map() -> Dict[Tuple[Tuple[int, int], Tuple[int, int]], str]:
    """Return map of all 90 directed clockwise reference edges -> segment kind."""
    edge_cells: List[Tuple[int, int]] = (
        [(2, 9), (1, 9)]
        + [(1, r) for r in range(8, 0, -1)]
        + [(c, 1) for c in range(2, 11)]
        + [(10, r) for r in range(2, 10)]
        + [(c, 9) for c in range(9, 2, -1)]
    )
    way_in_cells: List[Tuple[int, int]] = (
        [(3, r) for r in range(8, 2, -1)]
        + [(c, 3) for c in range(4, 9)]
        + [(8, r) for r in range(4, 8)]
        + [(c, 7) for c in range(7, 4, -1)]
        + [(5, 6), (5, 5), (6, 5), (6, 6), (7, 6)]
    )
    way_out_cells: List[Tuple[int, int]] = (
        [(7, 5), (7, 4)]
        + [(c, 4) for c in range(6, 3, -1)]
        + [(4, r) for r in range(5, 9)]
        + [(c, 8) for c in range(5, 10)]
        + [(9, r) for r in range(7, 1, -1)]
        + [(c, 2) for c in range(8, 1, -1)]
        + [(2, r) for r in range(3, 9)]
    )
    loop = edge_cells + way_in_cells + way_out_cells
    assert len(loop) == 90

    edge_map: Dict[Tuple[Tuple[int, int], Tuple[int, int]], str] = {}
    n_edge = len(edge_cells)  # 34
    n_way_in = len(way_in_cells)  # 23
    for i in range(90):
        u = loop[i]
        v = loop[(i + 1) % 90]
        if i < n_edge - 1:
            kind = "edge"
        elif i < n_edge - 1 + n_way_in:
            kind = "way_in"
        else:
            kind = "way_out"
        edge_map[(u, v)] = kind
    return edge_map


REFERENCE_EDGE_MAP = build_reference_edge_map()


def _bfs_shortest_path(
    start: Tuple[int, int],
    goal: Tuple[int, int],
    allowed: Optional[Set[Tuple[int, int]]],
    pref_dir: Optional[Tuple[int, int]],
    max_depth: int = 8,
) -> Optional[List[Tuple[int, int]]]:
    if start == goal:
        return [start]
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if pref_dir in dirs:
        dirs.remove(pref_dir)
        dirs.insert(0, pref_dir)

    q: deque[Tuple[Tuple[int, int], List[Tuple[int, int]]]] = deque([(start, [start])])
    visited: Set[Tuple[int, int]] = {start}
    while q:
        curr, path = q.popleft()
        if len(path) - 1 >= max_depth:
            continue
        cx, cy = curr
        for dc, dr in dirs:
            nx, ny = cx + dc, cy + dr
            if not (1 <= nx <= 10 and 1 <= ny <= 9):
                continue
            nxt = (nx, ny)
            if nxt in visited:
                continue
            if allowed is not None and nxt != goal and nxt not in allowed:
                continue
            new_path = path + [nxt]
            if nxt == goal:
                return new_path
            visited.add(nxt)
            q.append((nxt, new_path))
    return None


def reconstruct_orthogonal_path(
    samples: Sequence[Tuple[float, Tuple[int, int], Set[Tuple[int, int]]]],
) -> List[TrackPoint]:
    """Reconstruct a 4-connected orthogonal cell sequence from tracking samples."""
    traj: List[TrackPoint] = []
    pref_dir: Optional[Tuple[int, int]] = None

    for t_sec, head, occ in samples:
        if not traj:
            traj.append(TrackPoint(head, t_sec))
            continue
        prev = traj[-1].cell
        if head == prev:
            continue
        dist = abs(head[0] - prev[0]) + abs(head[1] - prev[1])
        if dist == 1:
            pref_dir = (head[0] - prev[0], head[1] - prev[1])
            traj.append(TrackPoint(head, t_sec))
        elif 2 <= dist <= 6:
            path = _bfs_shortest_path(prev, head, occ | {prev}, pref_dir, max_depth=8)
            if path is None:
                path = _bfs_shortest_path(prev, head, None, pref_dir, max_depth=8)
            if path is not None and len(path) >= 2:
                prev_t = traj[-1].t_sec
                steps = len(path) - 1
                for step_i, cell in enumerate(path[1:], start=1):
                    interp_t = prev_t + (t_sec - prev_t) * (step_i / float(steps))
                    pref_dir = (cell[0] - traj[-1].cell[0], cell[1] - traj[-1].cell[1])
                    traj.append(TrackPoint(cell, interp_t))
        else:
            # Large jump (tracking dropout): fall back to unrestricted shortest path
            path = _bfs_shortest_path(prev, head, None, pref_dir, max_depth=18)
            if path is not None and len(path) >= 2:
                prev_t = traj[-1].t_sec
                steps = len(path) - 1
                for step_i, cell in enumerate(path[1:], start=1):
                    interp_t = prev_t + (t_sec - prev_t) * (step_i / float(steps))
                    pref_dir = (cell[0] - traj[-1].cell[0], cell[1] - traj[-1].cell[1])
                    traj.append(TrackPoint(cell, interp_t))

    return traj


def split_trajectory_into_passes(traj: Sequence[TrackPoint]) -> List[PassTrajectory]:
    """Split a reconstructed trajectory into spiral passes anchored at (3,9) -> ... -> col 3 up."""
    if len(traj) < 2:
        return []

    start_indices: List[int] = []
    last_trigger_k = -100
    for k in range(1, len(traj)):
        prev_c = traj[k - 1].cell
        curr_c = traj[k].cell
        is_col3_climb = (
            (prev_c == (3, 7) and curr_c == (3, 6))
            or (prev_c == (3, 8) and curr_c == (3, 7))
        )
        if not is_col3_climb:
            continue
        if k - last_trigger_k <= 10:
            continue

        # Walk back up to 40 steps to find the nearest (3,9) anchor in the left / top-left reclaim zone
        start_idx = k - 1
        for back in range(k - 1, max(-1, k - 40), -1):
            bc, br = traj[back].cell
            if not (bc <= 5 or br <= 2):
                break
            if (bc, br) == (3, 9):
                start_idx = back
                break

        if not start_indices or start_idx > start_indices[-1] + 10:
            start_indices.append(start_idx)
            last_trigger_k = k

    if not start_indices:
        return []

    raw_passes: List[Tuple[List[Tuple[int, int]], List[float], bool]] = []
    for idx, s_i in enumerate(start_indices):
        if idx + 1 < len(start_indices):
            e_i = start_indices[idx + 1]
            # Include the closing cell (3,9) at e_i so the pass forms a full loop
            seg = traj[s_i : e_i + 1]
            is_complete = True
        else:
            seg = traj[s_i:]
            # Complete only if it returned to (3,9) after traversing at least 30 steps
            is_complete = len(seg) >= 30 and seg[-1].cell == (3, 9)

        if len(seg) < 2:
            continue
        raw_passes.append(([tp.cell for tp in seg], [tp.t_sec for tp in seg], is_complete))

    # Drop leading pre-spiral shortcut/hairpin laps that never enter both row 3 and col 8 way-in
    first_spiral = None
    for idx, (cells, _, _) in enumerate(raw_passes):
        cell_set = set(cells)
        if ((4, 3) in cell_set or (5, 3) in cell_set) and (
            (8, 4) in cell_set or (8, 5) in cell_set
        ):
            first_spiral = idx
            break
    if first_spiral is None:
        return []

    passes: List[PassTrajectory] = []
    for cells, times, is_complete in raw_passes[first_spiral:]:
        passes.append(
            PassTrajectory(
                pass_num=len(passes) + 1,
                cells=cells,
                times=times,
                is_complete=is_complete,
            )
        )

    return passes


def simplify_polyline_d(cells: Sequence[Tuple[int, int]]) -> str:
    """Convert a sequence of 1-based cells into a compact SVG M/H/V/L path string."""
    pts = [cell_center_px(c) for c in cells]
    if not pts:
        return ""
    if len(pts) == 1:
        return f"M{pts[0][0]} {pts[0][1]}"

    # Drop intermediate collinear points
    reduced: List[Tuple[int, int]] = [pts[0]]
    for pt in pts[1:]:
        if pt == reduced[-1]:
            continue
        if len(reduced) >= 2:
            x0, y0 = reduced[-2]
            x1, y1 = reduced[-1]
            x2, y2 = pt
            if (x0 == x1 == x2) or (y0 == y1 == y2):
                reduced[-1] = pt
                continue
        reduced.append(pt)

    parts = [f"M{reduced[0][0]} {reduced[0][1]}"]
    for (x0, y0), (x1, y1) in zip(reduced, reduced[1:]):
        if x1 == x0:
            parts.append(f"V{y1}")
        elif y1 == y0:
            parts.append(f"H{x1}")
        else:
            parts.append(f"L{x1} {y1}")
    return "".join(parts)


def detect_pass_annotations(
    pass_traj: PassTrajectory,
) -> Tuple[Optional[int], Optional[int], bool]:
    """Return (corner_cut_row, entry_hook_delta, has_right_shortcut)."""
    cells = pass_traj.cells
    edges = list(zip(cells, cells[1:]))
    cell_set = set(cells)

    # Left-side corner cut: (2, R) -> (1, R) for 2 <= R <= 8 with (1,r)/(2,r) for r > R untraversed
    cut_row: Optional[int] = None
    for r_cut in range(2, 9):
        if ((2, r_cut), (1, r_cut)) in edges:
            below_unvisited = all(
                ((1, r) not in cell_set) and ((2, r) not in cell_set)
                for r in range(r_cut + 1, 10)
            )
            if below_unvisited:
                cut_row = r_cut
                break

    # Entry hook at start of pass: (3,9) -> (2,9) -> ... -> (2,8) -> (3,8)
    hook_delta: Optional[int] = None
    if len(cells) >= 6 and cells[0] == (3, 9) and cells[1] == (2, 9):
        try:
            idx_38 = cells.index((3, 8), 2, min(len(cells), 30))
            hook_cells = cells[: idx_38 + 1]
            min_r = min(r for c, r in hook_cells if c in (1, 2))
            if min_r <= 8:
                # Standard entry is 1 step ((3,9)->(3,8)); extra steps = idx_38 - 1
                hook_delta = idx_38 - 1
        except ValueError:
            pass

    has_right_shortcut = any(
        (u[0] == 9 and v[0] == 10) or (u[1] == 2 and v[1] == 1 and 3 <= u[0] <= 8)
        for u, v in edges
    )
    return cut_row, hook_delta, has_right_shortcut


def render_pass_svg(
    pass_traj: PassTrajectory,
    frames: Sequence[FrameAnalysis],
    out_path: Optional[Path] = None,
) -> str:
    """Render one publication-ready pass SVG strictly following playbook.md Section 8."""
    p = pass_traj.pass_num
    cells = pass_traj.cells
    steps = len(cells) - 1
    edges = list(zip(cells, cells[1:]))

    # Match 2-second game_data frames falling inside this pass's time span
    t_start = pass_traj.times[0] - 0.5
    t_end = pass_traj.times[-1] + 0.5
    pass_frames = [
        fa for fa in frames if fa.head is not None and t_start <= fa.t_sec <= t_end
    ]
    if len(pass_frames) > 8:
        # Evenly pick 8 markers, always keeping first and last
        idxs = sorted(
            {
                int(round(k * (len(pass_frames) - 1) / 7.0))
                for k in range(8)
            }
        )
        marker_frames = [pass_frames[i] for i in idxs]
    else:
        marker_frames = list(pass_frames)

    if pass_frames:
        frame_span = f"F{pass_frames[0].game_frame_num:02d}–F{pass_frames[-1].game_frame_num:02d}"
    else:
        frame_span = f"{steps} cells"

    cut_row, hook_delta, has_right_shortcut = detect_pass_annotations(pass_traj)
    net_delta = steps - 90 if pass_traj.is_complete else None

    # Group consecutive edges by segment kind
    grouped_paths: List[Tuple[str, List[Tuple[int, int]]]] = []
    has_off_loop = False
    for u, v in edges:
        kind = REFERENCE_EDGE_MAP.get((u, v), "off_loop")
        if kind == "off_loop":
            has_off_loop = True
        if grouped_paths and grouped_paths[-1][0] == kind and grouped_paths[-1][1][-1] == u:
            grouped_paths[-1][1].append(v)
        else:
            grouped_paths.append((kind, [u, v]))

    desc_parts = [f"Pass {p} ({frame_span}), {steps} moves"]
    if net_delta is not None:
        sign = "+" if net_delta > 0 else ""
        desc_parts.append(f"net delta {sign}{net_delta}")
    else:
        desc_parts.append(f"partial pass ({steps} cells)")
    if cut_row is not None:
        desc_parts.append(f"row-{cut_row} cut (-{2 * (9 - cut_row)})")
    if hook_delta is not None:
        desc_parts.append(f"bottom-left entry detour (+{hook_delta})")

    svg_lines: List[str] = [
        '<svg width="100%" viewBox="0 0 680 470" role="img" xmlns="http://www.w3.org/2000/svg">',
        f"  <title>{xml_escape(f'Pass {p} ({frame_span})')}</title>",
        f"  <desc>{xml_escape('; '.join(desc_parts))}</desc>",
        f'  <defs><marker id="arrow-p{p}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>',
        f'  <path d="{GRID_SVG_PATH}" fill="none" stroke="#B4B2A9" stroke-width="0.5"/>',
        '  <g opacity="0.25" fill="none" stroke-width="3" stroke-linejoin="round">',
        f'    <path d="{REF_EDGE_PATH}" stroke="#888780"/>',
        f'    <path d="{REF_WAY_IN_PATH}" stroke="#D85A30"/>',
        f'    <path d="{REF_WAY_OUT_PATH}" stroke="#1D9E75"/>',
        "  </g>",
    ]

    # Actual traversed path segments on top
    svg_lines.append('  <g fill="none" stroke-width="3" stroke-linejoin="round">')
    for kind, run_cells in grouped_paths:
        d_str = simplify_polyline_d(run_cells)
        color = SEGMENT_COLORS[kind]
        svg_lines.append(f'    <path d="{d_str}" stroke="{color}"/>')
    svg_lines.append("  </g>")

    # Left-side corner-cut dashed box
    if cut_row is not None:
        rect_y = 43 + 40 * cut_row
        rect_h = 354 - 40 * cut_row
        svg_lines.append(
            f'  <rect x="143" y="{rect_y}" width="74" height="{rect_h}" rx="4" '
            'fill="none" stroke="#5F5E5A" stroke-width="1.2" stroke-dasharray="4 3"/>'
        )

    # Direction arrows (only when segment traversed and clear of markers)
    marker_centers = [cell_center_px(fa.head) for fa in marker_frames if fa.head is not None]
    edge_set = set(edges)
    arrows = [
        (((3, 7), (3, 6)), (240, 300, 240, 264), "#993C1D"),
        (((7, 8), (8, 8)), (400, 340, 436, 340), "#085041"),
        (((2, 2), (2, 3)), (200, 120, 200, 156), "#085041"),
        (((4, 1), (5, 1)), (300, 60, 336, 60), "#444441"),
    ]
    for req_edge, (x1, y1, x2, y2), color in arrows:
        if req_edge not in edge_set:
            continue
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        if any(abs(cx - mx) < 26 and abs(cy - my) < 26 for cx, cy in marker_centers):
            continue
        svg_lines.append(
            f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="2" marker-end="url(#arrow-p{p})"/>'
        )

    # Frame markers
    for fa in marker_frames:
        if fa.head is None:
            continue
        cx, cy = cell_center_px(fa.head)
        num_str = str(fa.game_frame_num)
        if len(num_str) == 1:
            rad, fsize = 12, 14
        elif len(num_str) == 2:
            rad, fsize = 11, 12
        else:
            rad, fsize = 12, 10
        svg_lines.append(
            f'  <g><circle cx="{cx}" cy="{cy}" r="{rad}" fill="#EEEDFE" stroke="#534AB7" stroke-width="0.8"/>'
            f'<text font-family="sans-serif" font-size="{fsize}" font-weight="600" fill="#3C3489" '
            f'x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="central">{num_str}</text></g>'
        )

    # Margin labels
    left_label_y = 260
    if cut_row is not None:
        skipped = 2 * (9 - cut_row)
        cut_y = 20 + 40 * cut_row
        svg_lines.append(
            f'  <text font-family="sans-serif" font-size="12" fill="#444441" '
            f'x="128" y="{cut_y}" text-anchor="end">Row-{cut_row} cut (−{skipped})</text>'
        )
        left_label_y = max(350, cut_y + 24)
    if hook_delta is not None:
        svg_lines.append(
            f'  <text font-family="sans-serif" font-size="12" fill="#854F0B" '
            f'x="128" y="{min(385, left_label_y)}" text-anchor="end">Entry hook (+{hook_delta})</text>'
        )
    if has_right_shortcut and net_delta is not None and net_delta < 0:
        svg_lines.append(
            f'  <text font-family="sans-serif" font-size="12" fill="#854F0B" '
            f'x="552" y="140">Shortcut ({net_delta})</text>'
        )
    if not pass_traj.is_complete:
        svg_lines.append(
            f'  <text font-family="sans-serif" font-size="12" fill="#444441" '
            f'x="340" y="420" text-anchor="middle">Partial ({steps} cells)</text>'
        )

    # Legend row at y = 448
    legend_items: List[Tuple[str, str, bool]] = [
        ("#888780", "Edge", False),
        ("#D85A30", "Way in", False),
        ("#1D9E75", "Way out", False),
    ]
    if cut_row is not None:
        legend_items.append(("#5F5E5A", f"Skipped ({2 * (9 - cut_row)})", True))
    if has_off_loop:
        if net_delta is None:
            off_label = f"Off-loop (Partial {steps})"
        elif net_delta > 0:
            off_label = f"Detour (+{net_delta})"
        elif net_delta < 0:
            off_label = f"Shortcut (−{abs(net_delta)})"
        else:
            off_label = "Detour (net 0)"
        legend_items.append(("#854F0B", off_label, False))

    lx = 60 if len(legend_items) >= 5 else 110
    step_x = 122 if len(legend_items) >= 5 else 130
    for color, label, dashed in legend_items:
        dash_attr = ' stroke-dasharray="4 3"' if dashed else ""
        svg_lines.append(
            f'  <line x1="{lx}" y1="448" x2="{lx + 32}" y2="448" stroke="{color}" '
            f'stroke-width="2.5"{dash_attr}/>'
        )
        svg_lines.append(
            f'  <text font-family="sans-serif" font-size="12" fill="#444441" '
            f'x="{lx + 38}" y="448" dominant-baseline="central">{xml_escape(label)}</text>'
        )
        lx += step_x

    svg_lines.append("</svg>")
    svg_text = "\n".join(svg_lines) + "\n"
    if out_path is not None:
        out_path.write_text(svg_text, encoding="utf-8")
    return svg_text


def generate_pass_svgs(
    mov_path: Path,
    box: PlayfieldBox,
    frames: List[FrameAnalysis],
    spiral_start: FrameAnalysis,
    out_dir: Path,
    tmp_dir: Path,
) -> Tuple[int, List[str]]:
    """Run a 4 fps head-tracking pass and emit pass_01.svg..pass_KK.svg + summary lines."""
    ss = max(0, spiral_start.t_sec - 4)
    end_t = frames[-1].t_sec + 1
    dur = max(1, end_t - ss)

    track_pattern = str(tmp_dir / "track_%05d.png")
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            str(ss),
            "-t",
            str(dur),
            "-i",
            str(mov_path),
            "-an",
            "-vf",
            "fps=4",
            track_pattern,
        ],
        check=True,
    )

    track_paths = sorted(tmp_dir.glob("track_*.png"))
    samples: List[Tuple[float, Tuple[int, int], Set[Tuple[int, int]]]] = []
    for idx, tp in enumerate(track_paths):
        t_sec = ss + idx * 0.25
        arr = np.asarray(Image.open(tp).convert("RGB"))
        if is_score_card_box(arr, box.left, box.top, box.right, box.bottom):
            break
        fa = classify_frame(arr, box, 10, 9, idx, int(round(t_sec)), tp)
        if fa.head is None:
            continue
        if samples and samples[-1][1] == fa.head:
            continue
        occ = {
            (c + 1, r + 1)
            for r in range(9)
            for c in range(10)
            if fa.grid[r][c] in ("H", "S", "s")
        }
        samples.append((t_sec, fa.head, occ))

    traj = reconstruct_orthogonal_path(samples)
    passes = split_trajectory_into_passes(traj)
    if not passes:
        return 0, []

    summary_lines = [
        "| Pass | SVG | Frames | Cells | Net delta |",
        "|---|---|---|---|---|",
    ]
    for pt in passes:
        svg_name = f"pass_{pt.pass_num:02d}.svg"
        render_pass_svg(pt, frames, out_path=out_dir / svg_name)
        steps = len(pt.cells) - 1
        t0, t1 = pt.times[0] - 0.5, pt.times[-1] + 0.5
        p_frames = [fa for fa in frames if t0 <= fa.t_sec <= t1]
        if p_frames:
            f_range = f"F{p_frames[0].game_frame_num:02d}–F{p_frames[-1].game_frame_num:02d}"
        else:
            f_range = "—"
        if pt.is_complete:
            delta = steps - 90
            delta_str = f"+{delta}" if delta > 0 else str(delta)
        else:
            delta_str = f"Partial ({steps})"
        summary_lines.append(
            f"| Pass {pt.pass_num} | {svg_name} | {f_range} | {steps} | {delta_str} |"
        )

    return len(passes), summary_lines


def maybe_create_zip(
    out_dir: Path,
    force_zip: bool,
    no_zip: bool,
) -> Tuple[Optional[Path], int]:
    """Create <out_dir.name>.zip if file_count > 10 (or force_zip) unless no_zip."""
    files = sorted(p for p in out_dir.iterdir() if p.is_file())
    file_count = len(files)
    zip_path = out_dir.parent / f"{out_dir.name}.zip"

    should_zip = (not no_zip) and (force_zip or file_count > 10)
    if should_zip:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, arcname=f"{out_dir.name}/{f.name}")
        return zip_path, file_count

    if zip_path.exists():
        zip_path.unlink()
    return None, file_count


def find_newest_mov(search_dir: Path) -> Path:
    candidates = [
        p
        for p in search_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".mov"
    ]
    if not candidates:
        raise FileNotFoundError(f"No .mov files in {search_dir}")
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preprocess a Google Snake .mov recording into game_data.txt, 2x2 sheets, and last_frame.png."
    )
    parser.add_argument(
        "video_path",
        nargs="?",
        help="Optional explicit .mov/.MOV path (default: newest .mov in script dir)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=2,
        help="Internal extraction interval in seconds for game_data.txt (default: 2)",
    )
    parser.add_argument(
        "--sheet-interval",
        type=int,
        default=4,
        help="Contact-sheet sampling interval for spiral frames in seconds (default: 4)",
    )
    parser.add_argument(
        "--board",
        choices=sorted(BOARD_SIZES.keys()),
        default="small",
        help="Board size: small (10x9, default), standard (17x15), or large (24x21)",
    )
    parser.add_argument(
        "--all-sheets",
        action="store_true",
        help="Render all gameplay frames onto 2x2 sheets (instead of smart filtering)",
    )
    parser.add_argument(
        "--dense-sheets",
        action="store_true",
        help="Render spiral frames at --interval instead of --sheet-interval",
    )
    parser.add_argument(
        "--no-svg",
        action="store_true",
        help="Skip generating per-pass SVG diagrams (pass_01.svg, ...)",
    )
    zip_group = parser.add_mutually_exclusive_group()
    zip_group.add_argument(
        "--zip",
        action="store_true",
        help="Always create <stem> prep.zip next to <stem> prep/ regardless of file count",
    )
    zip_group.add_argument(
        "--no-zip",
        action="store_true",
        help="Never create <stem> prep.zip",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild output directory even if it already exists (or set FORCE=1)",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not open output directory in Finder",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.interval <= 0:
        print("Error: --interval must be positive.", file=sys.stderr)
        return 1
    if args.sheet_interval <= 0 or args.sheet_interval % args.interval != 0:
        print(
            f"Error: --sheet-interval ({args.sheet_interval}) must be a positive multiple of --interval ({args.interval}).",
            file=sys.stderr,
        )
        return 1

    if shutil.which("ffmpeg") is None:
        print("ffmpeg isn't installed. Run:  brew install ffmpeg", file=sys.stderr)
        return 1

    script_dir = Path(__file__).resolve().parent
    if args.video_path:
        mov_path = Path(args.video_path).expanduser().resolve()
        if not mov_path.is_file():
            print(f"Error: file not found: {mov_path}", file=sys.stderr)
            return 1
    else:
        try:
            mov_path = find_newest_mov(script_dir)
        except FileNotFoundError as exc:
            print(str(exc))
            return 0

    out_dir = mov_path.parent / f"{mov_path.stem} prep"
    force = args.force or os.environ.get("FORCE") == "1"
    if out_dir.exists() and not force:
        print(f'Already done: "{out_dir.name}/"  (run ./prep --force to redo)')
        if not args.no_open and sys.platform == "darwin":
            subprocess.run(["open", str(out_dir)], check=False)
        return 0

    cols, rows, win_apples = BOARD_SIZES[args.board]
    print(f'Processing recording: "{mov_path.name}" ({args.board} {cols}x{rows})')

    with tempfile.TemporaryDirectory(prefix="snake_prep_") as tmp_str:
        tmp_dir = Path(tmp_str)
        raw_pattern = str(tmp_dir / "raw_%04d.png")
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(mov_path),
                "-an",
                "-vf",
                f"fps=1/{args.interval}",
                raw_pattern,
            ],
            check=True,
        )

        frame_paths = sorted(tmp_dir.glob("raw_*.png"))
        if not frame_paths:
            print("Error: ffmpeg extracted 0 frames.", file=sys.stderr)
            return 1

        box = detect_playfield(frame_paths, cols, rows)
        frames, terminal_card_path, terminal_card_sec = segment_last_game(
            frame_paths, box, cols, rows, args.interval
        )
        if not frames:
            print("Error: no gameplay frames detected in recording.", file=sys.stderr)
            return 1

        spiral_start: Optional[FrameAnalysis] = None
        if args.board == "small":
            spiral_start = tag_small_board_telemetry(frames)

        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        terminal_card_sec = save_last_frame(
            mov_path=mov_path,
            terminal_card_path=terminal_card_path,
            terminal_card_sec=terminal_card_sec,
            last_gameplay_sec=frames[-1].t_sec,
            box=box,
            out_path=out_dir / "last_frame.png",
            tmp_dir=tmp_dir,
        )

        svg_count = 0
        pass_summary: List[str] = []
        if args.board == "small" and not args.no_svg and spiral_start is not None:
            svg_count, pass_summary = generate_pass_svgs(
                mov_path=mov_path,
                box=box,
                frames=frames,
                spiral_start=spiral_start,
                out_dir=out_dir,
                tmp_dir=tmp_dir,
            )

        write_game_data(
            out_path=out_dir / "game_data.txt",
            mov_name=mov_path.name,
            cols=cols,
            rows=rows,
            win_apples=win_apples,
            interval=args.interval,
            sheet_interval=args.sheet_interval,
            box=box,
            frames=frames,
            terminal_card_sec=terminal_card_sec,
            spiral_start=spiral_start,
            pass_summary=pass_summary or None,
        )

        selected = select_sheet_frames(
            frames, args.sheet_interval, args.all_sheets, args.dense_sheets
        )
        sheet_count = build_contact_sheets(selected, box, cols, rows, out_dir)

        zip_path, total_files = maybe_create_zip(out_dir, args.zip, args.no_zip)

    svg_part = f" + {svg_count} pass SVG(s)" if svg_count > 0 else ""
    zip_part = ""
    if zip_path is not None:
        reason = f"{total_files} files > 10" if total_files > 10 else f"{total_files} files, --zip"
        zip_part = f' -> zipped to "{zip_path.name}" ({reason})'
    print(
        f'Done: game_data.txt ({len(frames)} frames) + {sheet_count} sheet(s) '
        f'({len(selected)} tiles) + last_frame.png{svg_part} in "{out_dir.name}/"{zip_part}'
    )
    if not args.no_open and sys.platform == "darwin":
        subprocess.run(["open", str(out_dir)], check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
