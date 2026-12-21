#!/usr/bin/env bash
# setup.sh: one-time bootstrap for the SnakeRecordings preprocessing pipeline.

set -eo pipefail
cd "$(dirname "$0")"

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg isn't installed. Run:  brew install ffmpeg"
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 isn't installed. Install Python 3 first (e.g. brew install python)."
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment in .venv..."
  python3 -m venv .venv
fi

echo "Installing Pillow and numpy into .venv..."
.venv/bin/pip install --quiet --upgrade pillow numpy

chmod +x setup.sh prep prep_game.py log_game.py cleanup.sh

ffmpeg_ver="$(ffmpeg -version | head -n 1 | awk '{print $3}')"
py_info="$(.venv/bin/python -c 'import sys, PIL, numpy; print(f"Python {sys.version.split()[0]}, Pillow {PIL.__version__}, numpy {numpy.__version__}")')"
echo "Setup complete: ffmpeg ${ffmpeg_ver}, ${py_info}"
