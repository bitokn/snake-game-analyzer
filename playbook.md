# Snake game replay analysis playbook

Domain reference for analysing Google Snake games: the board, the 90-cell double-spiral loop, corner-cut and detour safety rules, the SVG drawing specification, and the game log. Use together with `workflow.md`.

---

## 1. Overview

**Goal:** take the preprocessed output of a recorded Google Snake game (Small board, 10 × 9) and produce:

1. A short verdict and a collapsed summary of Iteration 0 free play.
2. A frame-by-frame table of the spiral phase: frame number, video time, apples, head position, pass number, and what is happening.
3. One inline SVG drawing per spiral **iteration** (pass of the loop), tracing the snake's full actual path with numbered head markers.
4. "Thoughts": comparison against the game log and recurring lessons, plus 2–3 concrete, cell-specific tips.
5. A single `./log_game.py` command that appends the new game to section 11.

**The strategy being analysed:** a 90-cell **double-spiral Hamiltonian cycle**, a closed loop through every cell. Following it exactly makes crashing impossible, because the cell ahead is always one the tail has already left.

---

## 2. Setup

| Item | Detail |
|---|---|
| Game | Google Snake, Small board: **10 columns × 9 rows = 90 cells** |
| Start length | **3**, so **length = apples + 3** at every moment |
| Win condition | Length 90, which means **87 apples** |
| Move rule | The head may move into the cell the tail is leaving that same tick |
| Apples on board | 1 or 3 depending on settings. High scores (trophies) are kept separately per settings combination |
| Recording | macOS screen recording of the Snake game panel (no external clock needed) |

---

## 3. Input pipeline

Recordings are preprocessed locally by `./prep` (`prep_game.py`), which auto-crops the game panel, isolates the last game, emits deterministic 2-second ASCII board states (`game_data.txt`), renders high-resolution 2 × 2 grid-labeled contact sheets (`sheet_XX.png`), and saves the final score card (`last_frame.png`). See `workflow.md` for how to consume these files.

---

## 4. Reading a frame

### 4.1 Naming cells

- **Always write 1-based "column C, row R" in answers.** Columns count 1–10 from the left; rows count 1–9 from the top.
- `game_data.txt` and the 2 × 2 contact-sheet axis labels both use 1-based coordinates.

### 4.2 Reading the sprite on contact sheets

| Clue | Meaning |
|---|---|
| Lighter blue (`S` in `game_data.txt`) | The head end, the newest part of the body |
| Darker blue (`s` in `game_data.txt`) | The tail end, the oldest part |
| Eyes side by side (horizontal pair) | Head moving up or down |
| Eyes stacked vertically | Head moving left or right; the nostril dots are on the leading side |
| Mouth open, dark semicircle | An apple is directly ahead, or is being eaten |
| Round bulge in the body | A swallowed apple travelling toward the tail |
| Red tongue | Decoration only; ignore it |
| Red apple drawn small (`A` in `game_data.txt`) | Newly spawned apple |

### 4.3 Settling mid-move head cells

The head is drawn *between* cells while moving. When a cell count in `game_data.txt` is 1 higher than `apples + 3` (or `head_straddling=true` is flagged), the head or tail is straddling a boundary: confirm the exact apple count from the top bar of the contact sheet and place the head in the cell consistent with `length = apples + 3`.

---

## 5. The reference loop (90-cell double spiral)

### 5.1 Shape

- **Edge:** the outer ring, 34 cells.
- **Way in:** coils inward clockwise through every other ring.
- **S-bend:** the turnaround in the centre.
- **Way out:** comes back out anticlockwise through the one-cell lanes the way in left open, and finishes next to where the edge loop started.

### 5.2 Exact order, 1-based (clockwise version, games 2 onward)

| Section | Cells in order | Count |
|---|---|---|
| Edge | (2,9) → (1,9) → up col 1 rows 8→1 → right row 1 cols 2→10 → down col 10 rows 2→9 → left row 9 cols 9→3 | 34 |
| Way in | up col 3 rows 8→3 → right row 3 cols 4→8 → down col 8 rows 4→7 → left row 7 cols 7→5 | 18 |
| S-bend | (5,6) → (5,5) → (6,5) → (6,6) → (7,6) | 5 |
| Way out | (7,5) → (7,4) → left row 4 cols 6→4 → down col 4 rows 5→8 → right row 8 cols 5→9 → up col 9 rows 7→2 → left row 2 cols 8→2 → down col 2 rows 3→8 → back to (2,9) | 33 |
| **Total** | | **90** |

The cells to know by heart:

- **Turn-in cell:** column 3, row 9 → up.
- **Way-in top turn:** column 3, row 3 → right (never turn right at row 2; that traps you in a single spiral).
- **S-bend:** from (5,5) go right to (6,5), then **down** to (6,6), right to (7,6), up through (7,5).
- **S-bend exit:** column 7, row 5 → **always up**.
- **Way-out lane through the centre:** column 4 and row 4. Never use them on the way in.
- **On row 4 inside the spiral:** only left, then down at column 4.
- **Corner:** column 2, row 8 → (2,9) → (1,9) → up column 1.

### 5.3 Mirror version (anticlockwise, game 1)

Flip the columns left to right: `C → 11 − C`. The turn-in becomes column 8 from the bottom row, the way out ends down column 9, and so on. Moving left along the bottom row means clockwise; moving right means anticlockwise.

### 5.4 Ring sizes

- Rings from the edge inward hold 34, 26, 18, 10 and 2 cells (a 2-cell strip in the centre). 34 + 26 + 18 + 10 + 2 = 90.
- The way in holds the edge, ring 3 (18 cells) and the centre. The way out holds ring 2 (26) and ring 4 (10). Each arm crosses the other's ring once, in a staircase in the bottom-left.

### 5.5 Other board sizes

The general rule: the way in takes rings 0, 2, 4…, the way out takes rings 1, 3, 5…, and they cross in a staircase at the bottom-left. The two arms are joined at the centre by a zig-zag across the centre strip.

- **Standard 17 × 15 = 255 cells.** Because 255 is odd, a closed Hamiltonian loop over every cell is impossible (checkerboard parity: a closed loop needs equal numbers of both colours, and 255 splits 128 to 127). The longest closed loop is 254 cells and always leaves out one corner-coloured cell. Ring sizes: 60, 52, 44, 36, 28, 20, 12 and a 3-cell centre strip, totalling 255.
- **Large 24 × 21 = 504 cells.** A full closed loop works. Ring sizes: 86, 78, 70, 62, 54, 46, 38, 30, 22, 14 and a 4-cell centre strip, totalling 504. The centre turnaround is a 4-cell zig-zag.
- Odd × odd boards always need one cell left out of the loop.

---

## 6. Reconstructing the snake and checking it

For every spiral-phase frame:

1. Take the occupied cells, head position, and structural hints (`bl_cut`, `bl_hook`) from `game_data.txt` as ground truth.
2. Read the exact apple counter (`A`) and trophy from the corresponding 2 × 2 contact-sheet tile, and verify `length = A + 3`.
3. Compare the occupied cells against the reference loop order. Any occupied segment off the loop is a **deviation**: a corner cut, a bottom-left entry hook or pocket, a centre shortcut, or an improvised S-bend.
4. **Check timing between frames:** at normal speed the snake moves roughly 5–6 cells per second (~11–12 moves per 2 s frame, ~22–24 moves per 4 s tile). Use intermediate 2 s frames in `game_data.txt` to catch short detours that occur between 4 s sheet tiles.
5. **Check apples:** an apple present in frame N and gone in frame N+1 should lie on the path travelled in between, and the apple counter should rise accordingly.

---

## 7. Iterations and frame tags

- **Iteration boundary:** the move where the head leaves the bottom edge at column 3, row 9 and turns up into column 3, row 8 (or finishes a bottom-left entry detour into column 3, row 8). That starts the way in.
- **Iteration 0:** everything before the first full spiral turn-in (free play, edge circling, and any pre-spiral shortcut laps). Collapse Iteration 0 into a short prose summary and a single summary row at the top of the frame table.
- **Iteration n (pass n):** way in → S-bend → way out → corner → edge back to column 3, row 9.
- Frames on the edge (column 1, top row, column 10, row 9) belong to the pass whose way out just finished.
- Use the `FXX` frame numbers from `game_data.txt` and the contact-sheet badges consistently across tables, prose, and SVG markers.

---

## 8. Drawing spec

### 8.1 Root SVG and hard-coded styles

- **One inline SVG per spiral pass.** Put a 1–3 sentence lead-in paragraph before each drawing, ending with `"The drawing follows:"`.
- Root element:
  `<svg width="100%" viewBox="0 0 680 470" role="img" xmlns="http://www.w3.org/2000/svg">`
  with `<title>` and `<desc>` as its first children.
- **Hard-coded attributes only (no `<style>` block, no CSS classes, no gradients, no emoji):**
  - Text: `font-family="sans-serif" fill="#444441"`, sentence case, `font-size="12"` for labels and 2-digit marker numbers, `font-size="14"` for 1-digit marker numbers.
  - Grid: `stroke="#B4B2A9" stroke-width="0.5" fill="none"`.
  - Markers: `<circle cx="X" cy="Y" r="12" fill="#EEEDFE" stroke="#534AB7" stroke-width="0.8"/>` (use `r="11"` for 2-digit numbers) and `<text font-family="sans-serif" font-size="14" font-weight="600" fill="#3C3489" x="X" y="Y" text-anchor="middle" dominant-baseline="central">N</text>` (`font-size="12"` for 2-digit numbers).
- **Unique arrow marker ID per SVG:** use `id="arrow-p1"`, `id="arrow-p2"`, … in `<defs>` so multiple inline SVGs never collide in the DOM:

```xml
<defs><marker id="arrow-p1" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>
```

### 8.2 Full-actual-path rule (mandatory)

1. Always draw the full 90-cell reference loop faintly (`opacity="0.25"`) underneath for context.
2. On top of it, trace **every cell and manoeuvre the snake actually traversed during that pass** at full strength, verified directly against `game_data.txt`. Never snap off-loop bends back onto the ideal loop.
3. Standard on-loop segments use width `3`, `fill="none" stroke-linejoin="round"`:
   - Edge: `#888780` (gray)
   - Way in + S-bend: `#D85A30` (coral)
   - Way out: `#1D9E75` (teal)
4. **Off-loop deviations** (bottom-left entry hooks, pockets, centre shortcuts, edge zig-zags, wrong turns):
   - Draw in **amber (`#854F0B`, width 3, `fill="none" stroke-linejoin="round"`)**.
   - Add a concise margin label (`x="128" text-anchor="end"` on the left, `x="552"` on the right).
   - Add a legend entry showing the exact cell delta (for example `Detour (+6)` or `Shortcut (−32)`).

### 8.3 Board coordinates (10 × 9)

- Grid spans `x = 140..540` and `y = 40..400`, with 40 px cells.
- **Cell centre (1-based):** `x = 120 + 40·C`, `y = 20 + 40·R`.

Grid path (copy exactly):

```xml
<path d="M140 40V400 M180 40V400 M220 40V400 M260 40V400 M300 40V400 M340 40V400 M380 40V400 M420 40V400 M460 40V400 M500 40V400 M540 40V400 M140 40H540 M140 80H540 M140 120H540 M140 160H540 M140 200H540 M140 240H540 M140 280H540 M140 320H540 M140 360H540 M140 400H540" fill="none" stroke="#B4B2A9" stroke-width="0.5"/>
```

### 8.4 Reference loop path strings (clockwise version)

| Part | Path `d` | Stroke |
|---|---|---|
| Edge, full corner | `M200 380H160V60H520V380H240` | `#888780` (gray), width 3 |
| Way in + S-bend | `M240 380V140H440V300H320V220H360V260H400` | `#D85A30` (coral), width 3 |
| Way out, full corner | `M400 260V180H280V340H480V100H200V380` | `#1D9E75` (teal), width 3 |

### 8.5 Corner-cut coordinates (rows 8 → 4)

For a cut at 1-based row `R`, let `Y = 20 + 40·R`:
- Way out ends `…H200V{Y}`.
- Edge starts `M200 {Y}H160V60H520V380H240`.
- Skipped-cells box: `<rect x="143" y="{43+40R}" width="74" height="{354−40R}" rx="4" fill="none" stroke="#5F5E5A" stroke-width="1.2" stroke-dasharray="4 3"/>`.

| Cut at row | Y | Rect y | Rect height | Cells skipped |
|---|---|---|---|---|
| 8 | 340 | 363 | 34 | 2 |
| 7 | 300 | 323 | 74 | 4 |
| 6 | 260 | 283 | 114 | 6 |
| 5 | 220 | 243 | 154 | 8 |
| 4 | 180 | 203 | 194 | 10 |

### 8.6 Documented bottom-left entry detours (amber `#854F0B`)

| Detour | Cells traversed | Path `d` | Net delta |
|---|---|---|---|
| `+4` pocket (to row 8) | `(3,9)→(2,9)→(1,9)→(1,8)→(2,8)→(3,8)` | `M240 380H160V340H240` | `+4` cells |
| `+6` S-hook (to row 7) | `(3,9)→(2,9)→(1,9)→(1,8)→(1,7)→(2,7)→(2,8)→(3,8)` | `M240 380H160V300H200V340H240` | `+6` cells (reclaims a prior row-6 cut) |
| `+8` S-hook (to row 6) | `(3,9)→(2,9)→(1,9)→col 1 up to (1,6)→(2,6)→col 2 down to (2,8)→(3,8)` | `M240 380H160V260H200V340H240` | `+8` cells |
| `+10` S-hook (to row 5) | `(3,9)→(2,9)→(1,9)→col 1 up to (1,5)→(2,5)→col 2 down to (2,8)→(3,8)` | `M240 380H160V220H200V340H240` | `+10` cells |
| `+12` S-hook (to row 4) | `(3,9)→(2,9)→(1,9)→col 1 up to (1,4)→(2,4)→col 2 down to (2,8)→(3,8)` | `M240 380H160V180H200V340H240` | `+12` cells |
| `+24` full-reclaim entry loop (Game 12 Pass 3) | Climbs col 1 to row 2, drops col 2 to row 8, turns into `(3,8)` | `M240 380H160V100H200V340H240` | `+24` cells |

General formula: a bottom-left S-hook peaking at row `R` (`2 ≤ R ≤ 8`) adds `2·(9 − R) + 2` cells.

### 8.7 Direction arrows (36 px lines)

| Where | Line | Colour |
|---|---|---|
| Way in, up column 3 | `240,300 → 240,264` | `#993C1D` |
| Way out, right along row 8 | `400,340 → 436,340` (shift if a marker sits there) | `#085041` |
| Way out, down column 2 | `200,120 → 200,156` | `#085041` |
| Edge, right along the top | `300,60 → 336,60` | `#444441` |

Each arrow uses `stroke-width="2"` and `marker-end="url(#arrow-pN)"`.

### 8.8 Legend and margin labels

- One row at `y = 448`. Each entry is a 32 px swatch line plus a `12 px` `#444441` label.
- Typical entries: `Edge`, `Way in`, `Way out`, `Skipped (k)`, `Detour (+6)` / `Shortcut (−32)`.
- Labels outside the grid go at `x = 128` (`text-anchor="end"`) on the left, `x = 552` on the right, or `y = 418–420` below the grid.

---

## 9. Corner-cut and detour safety rule

> **Length + net cells skipped + apple buffer ≤ 90**

- Following the full loop leaves `90 − L` free cells ahead of the head.
- A shortcut or corner cut that skips `k` cells adds `+k` to `net_cells_skipped` until the head comes all the way around.
- A **positive-delta entry detour** — such as the `+4` bottom-left pocket or `+6` S-hook — **subtracts** from `net_cells_skipped`, reclaiming cells skipped by an earlier cut (for example, a `+6` S-hook fully cancels a prior row-6 cut of `−6`).
- Because Google Snake allows stepping into the cell the tail is leaving, a margin of `0` is still alive.
- **Buffer:** use **4** apples per pass in 1-apple mode, and **8** in 3-apple mode.

| Cut or shortcut | Cells skipped | Safe up to length (1-apple, buffer 4) | Safe up to length (3-apple, buffer 8) |
|---|---|---|---|
| Column 2 → column 1 at row 8 | 2 | 84 | 80 |
| … row 7 | 4 | 82 | 78 |
| … row 6 | 6 | 80 | 76 |
| … row 5 | 8 | 78 | 74 |
| … row 4 | 10 | 76 | 72 |
| … row 3 | 12 | 74 | 70 |
| … row 2 | 14 | 72 | 68 |
| `(3,2) → (3,1)` top shortcut | 18 | 68 | 64 |
| `(6,2) → (6,1)` top shortcut | 24 | 62 | 58 |
| `(7,2) → (7,1)` top shortcut | 26 | 60 | 56 |
| Bottom row → row 8 lane at col 4 / col 5 (skips way in + S-bend) | 32 / 34 | 54 / 52 | 50 / 48 |
| Column 9 → column 10 edge shortcut (skips top-left way out + col 1 edge) | 32 | 54 | 50 |
| `(9,3) → (10,3)` right-edge shortcut | 34 | 52 | 48 |
| Column 3 → column 2 (way in to way out) | 44–54 | 32–42 | 28–38 |

---

## 10. Structure of each game answer

1. **Verdict:** 2–3 sentences covering final score vs. starting trophy, pass count, and win or where the last visible frame left off.
2. **Iteration 0 summary:** 2–3 sentences summarizing free play and any pre-spiral shortcut laps.
3. **Spiral frame table:** `Frame | Time | Apples | Head at | Pass | What's happening`, starting with one collapsed Iteration 0 summary row followed by all spiral-phase tiles.
4. **Per spiral pass:** 1–3 sentences ending with `"The drawing follows:"`, then one inline SVG obeying section 8.
5. **Thoughts:** comparison against section 11's game log and recurring lessons, plus 2–3 concrete, cell-specific tips.
6. **Playbook update:** one fenced `bash` block invoking `./log_game.py` (exact syntax in `workflow.md`).

---

## 11. Game log

| Game | Apples | Passes | How it ended |
|---|---|---|---|
| Spiral intro | 27–28 | — | Snake left the edge loop and coiled inward. This identified the double spiral. |
| Game 1 (anticlockwise) | to 36 | ~1 | At column 9, row 2 went right to the wall instead of down the column 9 lane. Trapped itself in the top-row corridor. |
| Game 2 | 28 → 34 | 2 + | Crashed sideways at the S-bend exit (column 7, row 5). Up was the only safe move. |
| Game 3 | 30 → 42 | 4 + | Way in went one cell too far along row 7, into column 4 (a way-out cell), and sealed the centre. |
| Game 4 | 30 → 44 (record) | 4 + | Turned right toward an apple at the S-bend exit (column 7, row 5). |
| Game 5 | 30 → 74 (record) | 9 + | Corner cuts of 8, 2, 2, 4, 8, 10, then full corners. Made-up S-bend; at column 6, row 4 went up instead of left. |
| Game 6 (3-apple mode) | 1 → 39 (3-apple record) | 1 + | Shortened the S-bend: went up at column 6, row 6 instead of down, then crashed on row 4. |
| Game 7 (3-apple mode) | 0 → 87 (board full) | 4 + final | **Won.** Clean S-bend exits, a centre shortcut on pass 3 (about 24 cells skipped, safe), full corners late. |
| Game 8 (1-apple mode) | 1 → 35 (new trophy, up from 11) | 0 + (started pass 1) | Long free play and edge circling (including a row 1–2 zig-zag); turned in at 33 apples and ended shortly after col 8, row 4 on pass 1 way in. |
| Game 9 (1-apple mode) | 1 → 45 (new trophy, up from 35) | 12 shortcut + 1 | Ran 12 col 3 → col 2 row-2 hairpin laps (−42 cells) to 44 apples, then turned right one row too high at col 3, row 2 on pass 1 and coiled into a single spiral at col 6, row 6. |
| Game 10 (1-apple mode) | 2 → 87 (board full) | 8 | **Won.** Clean transition at col 3, row 3 after shortcut laps; 8 textbook S-bends, Pass 1 (7,2)-(8,2) edge dip (+2); col 9 → col 10 shortcut (−32) on pass 3, +6 bottom-left entry hooks on passes 4 and 5, three row-6 cuts (−6) on Passes 1, 4 & 5, full corners from pass 6 to win at col 6, row 2. |
| Game 11 (1-apple mode) | 1 → 62 | 4 + | 4 textbook S-bends; Pass 1 top-edge wave (+6) and row-2 cut (-14); Pass 2 +10 bottom-left S-hook (to row 5) and (7,2) → (7,1) shortcut (-26); Pass 3 +2 col-2 jog and row-3 cut (-12); Pass 4 +12 bottom-left S-hook (to row 4) and row-3 cut (-12); ended on Pass 5 after turning up early at col 6, row 7 into row 4 (last visible frame at col 5, row 6) |
| Game 12 (1-apple mode) | 0 → 77 | 7 + | 7 textbook S-bends; Pass 1 (9,3) → (10,3) shortcut (-34); Pass 2 +4 pocket and (6,2) → (6,1) shortcut (-24); Pass 3 +24 full-reclaim entry loop and (6,2) → (6,1) shortcut (-24); Pass 4 +4 pocket and (3,2) → (3,1) shortcut (-18); Pass 5 row-2 cut (-14); Passes 6 & 7 +12 bottom-left S-hooks (to row 4) paired with row-3 cuts (-12); Pass 8 +12 S-hook and ended inside S-bend at col 6, row 6 (F118, 77 apples) |
| Game 13 (1-apple mode) | 0 → 56 (new trophy, up from 45) | 5 + | 4 col 3 → col 2 hairpin shortcut laps with detours/top-edge waves (Passes 1–4: -32, -24, -36, -36), then clean transition at col 3, row 3; 2 textbook S-bends on Passes 5–6; Pass 5 row-2 cut (-14); Pass 6 +4 bottom-left pocket and ended on way out at col 5, row 4 entering col 4, row 4 (F106, 56 apples) |

**Recurring lessons:**
- Both Small-board modes have now been cleared to 87 apples: 3-apple mode in Game 7 and 1-apple mode in Game 10.
- Turn right onto the way in at **column 3, row 3** — turning one row too high at column 3, row 2 (Game 9) collapses the double spiral into a dead-end single spiral.
- The S-bend is always the same: from column 5, row 7 go up to row 5, then right, **down**, right, up column 7 to row 4, then left along row 4.
- The exit at column 7, row 5 is always up.
- Column 4 and row 4 inside the spiral belong only to the way out. Once on row 4, the only moves are left, then down at column 4.
- Corner cuts are safe within the section 9 table, and a bottom-left `+6` S-hook `(3,9)→(2,9)→(1,9)→(1,8)→(1,7)→(2,7)→(2,8)→(3,8)` cleanly reclaims all 6 cells of a prior row-6 cut.

---

## 12. Pitfalls and corrections made along the way

1. **An edge-ring premise was wrong.** A 34-cell snake on the edge loop *can* turn inward from any non-corner edge cell.
2. **The ring count was garbled once** (17 × 15). The correct sizes are in section 5.5.
3. **The first corner-cut advice was too cautious.** "Stop cutting by 70" became "a 2-cell cut is safe up to 84 (1-apple) / 80 (3-apple)" once the safety rule was worked out.
4. **Head position can be off by one** while mid-move. Settle it with `length = apples + 3`.
5. **Odd × odd boards can't have a full closed loop.** Always note this when 17 × 15 comes up.
6. **A recording can hold more than one game.** `prep_game.py` automatically isolates only the last game.
7. **High scores depend on settings.** A trophy lower than another mode's record reflects separate per-mode trophies, not a lost record.
8. **The snake starts 3 cells long, not 4.** `length = apples + 3`; the board is full at 87 apples.
9. **Never eyeball coordinates over `game_data.txt`.** Low-res contact sheets caused Game 10's row-6 cuts and `+6` bottom-left S-hooks to be misread as row-5 cuts and `+4` pockets before `prep_game.py` was introduced.
