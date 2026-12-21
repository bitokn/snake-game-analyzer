# Snake analysis guide (full reference)

Complete setup, daily routine, CLI reference, troubleshooting, and playing quick reference for this repository.

---

## Workspace files

| File | Purpose |
|---|---|
| `setup.sh` | One-time bootstrap: verifies `ffmpeg` and Python 3, creates `.venv`, installs Pillow and numpy, sets execute bits |
| `prep_game.py` | Core preprocessor: extracts 2 s frames, auto-crops the game panel, isolates the last game, emits `game_data.txt`, 2 × 2 grid-labeled sheets, per-pass SVGs, `last_frame.png`, and auto-zips when > 10 files |
| `prep` | Executable wrapper invoking `.venv/bin/python prep_game.py "$@"` |
| `log_game.py` | Atomic Markdown appender for `playbook.md` section 11 (replaces BSD `sed`, leaves zero `.bak` files) |
| `cleanup.sh` | Archives older `.mov` files and their `… prep/`, `… prep.zip`, or `… sheets/` outputs into `archive/`, and deletes any stray `.bak` files after a y/N prompt |
| `playbook.md` | Full domain reference, SVG drawing spec, and game log (upload to new analysis chats) |
| `workflow.md` | Analysis execution contract for reading `game_data.txt`, 2 × 2 sheets, and `last_frame.png` |
| `guide.md` | Short everyday cheat sheet |
| `guide_full.md` | This file |
| `archive/` | Old recordings and their output folders |

**Key facts:**
- Board: Small, **10 × 9 = 90 cells**.
- Start length: **3**, so **length = apples + 3**.
- Win condition: **87 apples** (board full).
- Mode buffer: **4** in 1-apple mode, **8** in 3-apple mode.

---

## Part A: One-time setup

### A1. Install ffmpeg and Python 3
1. Open **Terminal** and check `ffmpeg -version` and `python3 --version`.
2. If Homebrew is missing, install it from `https://brew.sh`.
3. Install `ffmpeg` if missing: `brew install ffmpeg`.

### A2. Bootstrap the Python environment
```bash
cd <repo-dir>
./setup.sh
```
This creates `.venv`, installs `pillow` and `numpy`, sets execute permissions on all scripts, and prints the installed tool versions.

### A3. Save screen recordings into the folder
1. Press **⇧⌘5**.
2. Click **Options → Save to → Other Location…** and choose `<repo-dir>` (note: macOS will also save unrelated screenshots there unless you change the save location back).
3. Turn **Show Mouse Pointer** off and set **Timer** to **None**.
4. Press **Esc**.

### A4. Game settings
1. Open Google Snake and click **Settings**.
2. Choose **Board: Small** and **Apples: 1** or **Apples: 3** (each settings combination keeps its own trophy).

---

## Part B: Every game

### B1. Record the game panel
1. Press **⇧⌘5** and choose **Record Selected Portion**.
2. Drag the selection to cover **only the Snake game panel** (the dark-green header bar with apple counter and trophy, plus the full playfield). No `time.is` window is needed; timestamps come directly from the video.
3. Click **Record**, then click **Play**. Record one game per file.
4. When the score card appears (crash or 87-apple win), wait about 1 second and stop recording with **■** in the menu bar or **⌃⌘Esc**.

### B2. Preprocess the recording
```bash
cd <repo-dir>
./prep
```

`./prep` creates `"<recording name> prep/"` and opens it in Finder with:
- `game_data.txt` — 2-second ASCII board grids, cell counts, 1-based head/apple coordinates, phase tags (`free_play` / `spiral`), cut/hook hints, and `# PASS SUMMARY`.
- `sheet_01.png`, `sheet_02.png`, … — high-resolution 2 × 2 contact sheets (984 px wide) with 1 px gridlines, yellow `1–10` / `1–9` labels, and `FXX MM:SS L=XX` header badges.
- `pass_01.svg`, `pass_02.svg`, … — deterministically generated per-pass SVG diagrams following `playbook.md` section 8.
- `last_frame.png` — cropped final score card.
- If the folder contains **more than 10 files**, `./prep` also writes `"<recording name> prep.zip"` next to it for single-file upload.

### B3. Quick check (5 seconds)
1. Open `sheet_01.png`: verify crisp 2 × 2 tiles, visible yellow `1–10` / `1–9` labels, and readable apple/trophy digits.
2. Open `last_frame.png`: confirm it shows the final score card.

---

## Part C: Getting the analysis and logging the game

### C1. New analysis chat
1. Open a new analysis chat.
2. Attach `playbook.md`, `workflow.md`, and either `<recording name> prep.zip` (when generated) or all files inside `<recording name> prep/`.
3. Type: **"Follow workflow.md and playbook.md. Analyse this game."**

### C2. Next game in the same chat
1. Attach `<recording name> prep.zip` (when generated) or all files inside `<recording name> prep/`.
2. Type: **"Same analysis for this game. Thoughts?"**
3. Start a fresh chat roughly every **5–6 games** with the updated `playbook.md`.

### C3. Append the game to the log
Copy the `bash` block at the end of the analysis and paste it into Terminal:
```bash
cd <repo-dir>
./log_game.py --mode "1-apple mode" --apples "2 → 87 (board full)" --passes "8" --notes "**Won.** ..."
```
`log_game.py` increments the game number automatically, sanitizes any `|` characters, writes atomically without `.bak` files, and prints the updated game log. Pass `--dry-run` to preview without writing.

---

## Part D: `./prep` CLI reference

```text
./prep [VIDEO_PATH] [OPTIONS]
```

| Option | Default | Description |
|---|---|---|
| `VIDEO_PATH` | Newest `.mov`/`.MOV` | Explicit recording path to process |
| `--interval SEC` | `2` | Extraction interval (seconds) for `game_data.txt` |
| `--sheet-interval SEC` | `4` | Sampling interval (seconds) for spiral frames on sheets (must be a multiple of `--interval`) |
| `--board SIZE` | `small` | Board size: `small` (10 × 9), `standard` (17 × 15), or `large` (24 × 21) |
| `--dense-sheets` | off | Render spiral frames at `--interval` (2 s) instead of `--sheet-interval` (4 s) |
| `--all-sheets` | off | Render all gameplay frames (including Iteration 0) at `--sheet-interval` |
| `--no-svg` | off | Skip generating per-pass SVG diagrams (`pass_01.svg`, …) |
| `--zip` | off | Always create `<stem> prep.zip` next to `<stem> prep/` regardless of file count |
| `--no-zip` | off | Never create `<stem> prep.zip` (default auto-zips when `> 10` files) |
| `--force` / `FORCE=1` | off | Rebuild `"<name> prep/"` even if it already exists |
| `--no-open` | off | Do not open the output directory in Finder |

---

## Part E: Troubleshooting

| Problem | Fix |
|---|---|
| `Virtual environment not found` | Run `./setup.sh` |
| `command not found: ffmpeg` | Run `brew install ffmpeg`, then `./setup.sh` |
| `permission denied` | Run `./setup.sh` (or `chmod +x setup.sh prep prep_game.py log_game.py cleanup.sh`) |
| `No .mov files` | Check `pwd` (run from `<repo-dir>`) and recording save location (step A3) |
| `Could not auto-detect a clean Google Snake playfield` | Confirm the recording shows the full Small 10 × 9 board (or pass `--board standard` / `--board large`) |
| `Already done` | Run `./prep --force` |
| Need 2 s visual frames for a tricky pass | Run `./prep --dense-sheets --force` |
| Multiple games in one recording | Handled automatically; `prep_game.py` isolates only the last game |
| Want to tidy old recordings | Run `./cleanup.sh` (shows plan and asks `y/N` before moving anything) |

---

## Part F: Quick reference for playing

**Loop and centre:**
- **Turn in:** column 3, row 9 → up.
- **Way-in top turn:** column 3, row 3 → right (never row 2; turning at row 2 collapses into a single spiral).
- **S-bend:** from column 5, row 7 go up to row 5 → right → **down** → right → up column 7.
- **S-bend exit:** column 7, row 5 → **always up**.
- **Row 4 inside the spiral:** only left, then down at column 4.
- **Corner:** column 2 down to row 8 → (2,9) → (1,9) → up column 1.

**Corner-cut limits (`length + net cells skipped + buffer ≤ 90`):**

| Cut | Cells skipped | Max length (1-apple, buffer 4) | Max length (3-apple, buffer 8) |
|---|---|---|---|
| Row 8 | 2 | 84 | 80 |
| Row 7 | 4 | 82 | 78 |
| Row 6 | 6 | 80 | 76 |
| Row 5 | 8 | 78 | 74 |
| Row 4 | 10 | 76 | 72 |
| Col 9 → col 10 shortcut | 32 | 54 | 50 |

**Bottom-left recovery detours:**
- **`+4` pocket (to row 8):** `(3,9)→(2,9)→(1,9)→(1,8)→(2,8)→(3,8)`
- **`+6` S-hook (to row 7):** `(3,9)→(2,9)→(1,9)→(1,8)→(1,7)→(2,7)→(2,8)→(3,8)` — reclaims all 6 cells of a prior row-6 cut.

**Win:** 87 apples.
