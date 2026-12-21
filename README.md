# snake-game-analyzer

A local toolkit for preprocessing Google Snake screen recordings into structured board telemetry, grid-labeled contact sheets, and per-pass SVG diagrams — plus a domain playbook and game-log appender.

## Why it exists

Reviewing Google Snake double-spiral runs from raw video or low-resolution contact sheets makes it easy to misread cell coordinates (for example, mistaking a row-6 corner cut for a row-5 cut). `prep_game.py` extracts frames with `ffmpeg`, auto-crops the playfield, classifies each cell deterministically into 1-based ASCII grids (`game_data.txt`), labels 2 × 2 contact sheets, and traces spiral passes into standalone SVGs.

The repo prepares the files and logs results; the actual tactical review is done manually (or in an LLM chat) using `workflow.md` and `playbook.md`.

## Files

| File | Purpose |
|---|---|
| `setup.sh` | Checks for `ffmpeg` and `python3`, creates `.venv`, installs `pillow` and `numpy`, and marks scripts executable |
| `prep` | Shell wrapper that runs `prep_game.py` with `.venv/bin/python` |
| `prep_game.py` | Extracts frames, detects the playfield, isolates the last game in a recording, writes `game_data.txt`, `sheet_XX.png`, `pass_XX.svg`, `last_frame.png`, and zips the folder when it exceeds 10 files |
| `log_game.py` | Atomically appends a new `| Game N ...` row to Section 11 of `playbook.md` (no `.bak` files) |
| `cleanup.sh` | Interactive script (`y/N`) that moves older `.mov` files and their `… prep/`, `… prep.zip`, and `… sheets/` outputs into `archive/` and deletes stray `*.bak` files |
| `playbook.md` | Rules for the Small (10 × 9) 90-cell double spiral, corner-cut/detour safety math, SVG spec, and logged runs (Games 1–13) |
| `workflow.md` | Instructions for analysing preprocessed outputs against `playbook.md` |
| `guide.md` | Short everyday cheat sheet |
| `guide_full.md` | Full setup, CLI options, and troubleshooting reference |

## Requirements

- **Python 3** (tested on Python 3.11)
- **`ffmpeg`** on `PATH` (`ffprobe` is optional and used only to probe video duration for the fallback score-card timestamp)
- **Python packages:** `pillow` and `numpy` (installed into `.venv` by `./setup.sh`)
- **macOS** is assumed for the ⇧⌘5 screen-recording instructions, system font paths, and auto-opening the output folder in Finder (use `--no-open` elsewhere)

## Setup

From the repository directory:

```bash
./setup.sh
```

On macOS with Homebrew, install `ffmpeg` first if needed:

```bash
brew install ffmpeg
```

## Usage

Preprocess the newest `.mov`/`.MOV` in the repository directory, or pass an explicit path:

```bash
./prep
./prep path/to/recording.mov --no-open
```

Outputs are written to `<recording stem> prep/` next to the video:

- `game_data.txt` — 2-second ASCII board grids (`H`, `S`, `s`, `A`, `.`), cell counts, 1-based head/apple coordinates, `free_play`/`spiral` phase tags, `bl_cut`/`bl_hook` hints, and `# PASS SUMMARY`
- `sheet_01.png`, `sheet_02.png`, … — 2 × 2 contact sheets with 1 px gridlines, `1–10` / `1–9` axis labels, and `FXX MM:SS L=XX` badges
- `pass_01.svg`, `pass_02.svg`, … — per-pass SVG trajectories (Small 10 × 9 clockwise double spiral only)
- `last_frame.png` — cropped final score card
- `<recording stem> prep.zip` — automatically created when the output folder has more than 10 files (override with `--zip` or `--no-zip`)

Run `./prep --help` for all options (`--interval`, `--sheet-interval`, `--board`, `--dense-sheets`, `--all-sheets`, `--no-svg`, `--zip`, `--no-zip`, `--force`, `--no-open`).

## Concrete example

Preview appending a finished run to `playbook.md` without modifying the file:

```bash
./log_game.py \
  --mode "1-apple mode" \
  --apples "1 → 87 (board full)" \
  --passes "7" \
  --notes "**Won.** Clean S-bends, full corners from pass 5." \
  --dry-run
```

Output:

```text
Dry run (no changes written to playbook.md):
Latest existing row: Game 13 (line 290)

  288: | Game 11 (1-apple mode) | 1 → 62 | 4 + | ... |
  289: | Game 12 (1-apple mode) | 0 → 77 | 7 + | ... |
  290: | Game 13 (1-apple mode) | 0 → 56 (new trophy, up from 45) | 5 + | ... |
+ 291: | Game 14 (1-apple mode) | 1 → 87 (board full) | 7 | **Won.** Clean S-bends, full corners from pass 5. |
```

Drop `--dry-run` to write the row atomically. For a recording workflow, see [guide.md](guide.md) or [guide_full.md](guide_full.md).

## Current status and limitations

- **Personal hobby tooling, no automated tests:** There is no test suite or `requirements.txt`; `setup.sh` installs unpinned `pillow` and `numpy`.
- **No sample recordings included:** `.mov` recordings, screenshots, and generated `… prep/` folders are excluded by `.gitignore`. `playbook.md` ships with Games 1–13 as example log entries.
- **Small board (`10×9`) only for spiral telemetry and SVGs:** `--board standard` (`17×15`) and `--board large` (`24×21`) still extract `game_data.txt`, contact sheets, and `last_frame.png`, but skip phase tagging, `bl_cut`/`bl_hook` hints, and `pass_XX.svg` generation. The SVG reference loop also assumes the clockwise variant.
- **Default Google Snake colors only:** Playfield detection, score-card detection, and snake/apple classification rely on hardcoded RGB thresholds. Custom themes or color modes will not detect reliably.
- **Heuristic head and path tracking:** Mid-move heads can straddle two cells (`head_straddling=true`; verify against the contact sheet using `length = apples + 3`). Gaps between 4 fps tracking samples in `pass_XX.svg` are filled via BFS shortest path, so verify generated SVGs against `game_data.txt` and the sheets.
- **macOS assumptions:** Font lookup checks `/System/Library/Fonts/` (falling back to Pillow's default font if absent), error messages suggest `brew install ffmpeg`, and `./prep` invokes Finder (`open`) unless `--no-open` is passed.
- **Fixed `playbook.md` structure:** `log_game.py` requires a `## 11. Game log` heading with at least one existing `| Game N ...` row.

## License

[MIT](LICENSE)
