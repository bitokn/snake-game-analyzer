# Snake analysis guide

- **Folder:** `<repo-dir>` (this repository)
- **Board:** Small (10 × 9 = 90 cells). **Win:** 87 apples (`length = apples + 3`).
- Full setup and CLI options: `guide_full.md`.

---

## 1. Record a game
1. Open Google Snake (no `time.is` clock window needed).
2. **⇧⌘5** → **Record Selected Portion** covering only the Snake game panel (header bar + board).
3. Click **Record**, then **Play**. One game only.
4. When the score card appears, wait 1 second, then stop: **■** in the menu bar or **⌃⌘Esc**.

## 2. Preprocess the recording

    cd <repo-dir>
    ./prep

Finder opens the new `… prep/` folder containing `game_data.txt`, `sheet_XX.png`, `pass_XX.svg`, and `last_frame.png`. If there are more than 10 files, `./prep` also creates `<recording name> prep.zip` next to it.

## 3. Get the analysis
- **New chat:** attach `playbook.md`, `workflow.md`, and either `<recording name> prep.zip` (when generated) or all files inside `… prep/`.
  Type: **"Follow workflow.md and playbook.md. Analyse this game."**
- **Same chat, next game:** attach `<recording name> prep.zip` (or the files inside `… prep/`).
  Type: **"Same analysis for this game. Thoughts?"**
- Start a fresh chat every **5–6 games**, attaching the updated `playbook.md`.

## 4. Log the game
Copy the `bash` block at the end of the analysis (`./log_game.py …`), paste it into Terminal, and press Return. It updates `playbook.md` atomically and prints the game log.

## 5. Tidy up (optional)
Run `./cleanup.sh` now and then. It archives older recordings and their `… prep/`, `… prep.zip`, or `… sheets/` outputs into `archive/` and deletes any stray `.bak` files, asking first.

---

## If something goes wrong

| Problem | Fix |
|---|---|
| `Virtual environment not found` | `./setup.sh` |
| `command not found: ffmpeg` | `brew install ffmpeg` then `./setup.sh` |
| `Already done` | `./prep --force` (or `FORCE=1 ./prep`) |
| Need denser visual sheets | `./prep --dense-sheets --force` (2 s spiral tiles) or `--all-sheets` |
| Wrong recording processed | `./prep` uses the newest `.mov`; pass a path or run `./cleanup.sh` |
| Want to preview a log entry | Add `--dry-run` to the `./log_game.py` command |

---

## Quick reference
- **Turn in:** column 3, row 9 → up; turn right at **column 3, row 3** (never row 2).
- **S-bend:** column 5 up to row 5 → right → **down** → right → up column 7.
- **S-bend exit:** column 7, row 5 → **always up**.
- **Row 4 inside the spiral:** only left, then down at column 4.
- **Corner cuts (1-apple / 3-apple):** row 8 safe to 84 / 80, row 7 to 82 / 78, row 6 to 80 / 76, row 5 to 78 / 74, row 4 to 76 / 72.
- **Recovery `+6` hook:** `(3,9)→(2,9)→(1,9)→(1,8)→(1,7)→(2,7)→(2,8)→(3,8)` reclaims a row-6 cut.
- **Rule:** `length + net cells skipped + buffer ≤ 90` (buffer 4 for 1-apple, 8 for 3-apple).
