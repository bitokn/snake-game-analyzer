# Workflow: analysing a preprocessed Snake recording

Use `playbook.md` for the board rules, the 90-cell double-spiral loop, the corner-cut/detour safety rule, the SVG drawing spec, and the game log. This document defines the exact inputs, ground-truth hierarchy, and output format.

---

## Inputs I upload

When the prep folder contains **more than 10 files** (typical once pass SVGs are included), I upload the single auto-generated **`<recording name> prep.zip`** containing all of the files below; otherwise I upload the individual files from `<recording name> prep/`:

1. `game_data.txt` — deterministic 2-second ASCII board grids (`H`, `S`, `s`, `A`, `.`), exact cell counts, 1-based head and apple coordinates, `free_play` / `spiral` phase tags, advisory telemetry hints (`bl_cut`, `bl_hook`), and a `# PASS SUMMARY` table.
2. `sheet_01.png`, `sheet_02.png`, … — high-resolution **2 × 2** contact sheets with 1-based `1–10` / `1–9` axis labels, 1 px gridlines, and `FXX MM:SS L=XX` header badges. Smart filtering includes the first 2 `free_play` frames plus spiral frames every 4 seconds (and the final gameplay frame).
3. `last_frame.png` — cropped final score card. Use it **only** to confirm the final score and trophy. A final score of **87 apples** is a **win** (board full).
4. `pass_01.svg`, `pass_02.svg`, … — deterministically generated per-pass SVG diagrams from `prep_game.py` following `playbook.md` section 8.

---

## Ground-truth hierarchy (critical)

1. **`game_data.txt` is authoritative** for every cell coordinate, occupied cell, body length, bend, corner-cut row, entry hook, and shortcut. Never eyeball a row or column on an image when `game_data.txt` states it explicitly.
2. **Use the 2 × 2 contact sheets** to read exact apple counters and trophy values from the top bar, observe head orientation or mouth-open cues, and visually sanity-check `game_data.txt`.
3. **Use `last_frame.png` only** to confirm the final score and high score.

Note the mode (1-apple or 3-apple) from the first frames and apply the matching safety buffer in `playbook.md` section 9 (buffer **4** for 1-apple, buffer **8** for 3-apple).

---

## Scope: no crash analysis

- Do not diagnose the crash and do not make a crash drawing.
- End the analysis at the **last visible gameplay frame**. You may state in one line what that frame shows (for example, "coiled into a single spiral at col 6, row 6") without reconstructing the crash.

---

## Required answer format

1. **Verdict:** 2–3 sentences giving final score vs. starting trophy, number of spiral passes, and whether it ended in a win or where the last visible frame left off.
2. **Iteration 0 summary:** 2–3 sentences summarizing free play and any pre-spiral shortcut laps.
3. **Spiral frame table:** columns `Frame | Time | Apples | Head at | Pass | What's happening`.
   - **Collapse Iteration 0 into a single summary row** at the top of the table (never list dozens of free-play rows).
   - List every spiral-phase frame shown on the contact sheets, using the `FXX` frame numbers and `MM:SS` times from `game_data.txt`. Reference key intermediate 2-second frames from `game_data.txt` in prose whenever a detour, shortcut, or hook occurs between 4-second sheet tiles.
4. **One inline SVG drawing per spiral pass:**
   - Prefix each drawing with a 1–3 sentence lead-in ending with `"The drawing follows:"`.
   - When `pass_XX.svg` files are present in the upload, **verify each SVG against `game_data.txt` and the contact sheets, then reprint it verbatim inline** after the lead-in. Only edit or hand-draw an SVG if a tracking glitch, missing label, or edge case needs fixing (or if `--no-svg` was used).
   - Any hand-drawn or edited SVG must follow `playbook.md` section 8 strictly: hard-coded SVG attributes (no `<style>` block), unique arrow IDs (`arrow-p1`, `arrow-p2`, …), faint (`opacity="0.25"`) full reference loop underneath, **full actual path** traced on top verified against `game_data.txt`, and all off-loop deviations drawn in **amber (`#854F0B`)** with both a margin label and a legend delta (e.g. `Detour (+6)`, `Shortcut (−32)`).
5. **Thoughts:** compare the game against `playbook.md` section 11's game log and recurring lessons, then give 2–3 concrete tips naming specific 1-based cells.
6. **Playbook update:** end with **one fenced `bash` code block** I can paste straight into Terminal:

```bash
./log_game.py --mode "1-apple mode" --apples "2 → 87 (board full)" --passes "8" --notes "**Won.** ..."
```

Fill in `--mode`, `--apples`, `--passes`, and `--notes` accurately for the game just analysed. Do not emit `sed` commands.
