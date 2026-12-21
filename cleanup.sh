#!/usr/bin/env bash
# cleanup.sh: tidy the SnakeRecordings folder.
#   - keeps the NEWEST recording (and its prep/, prep.zip, or sheets/) where they are
#   - moves every older recording, and its "… prep/", "… prep.zip", and "… sheets/" outputs, into archive/
#   - deletes any stray .bak files
# Shows the plan first and asks before changing anything.

set -eo pipefail
shopt -s nullglob
cd "$(dirname "$0")"

files=( *.mov *.MOV )
baks=( *.bak )

newest=""
if [ "${#files[@]}" -gt 0 ]; then
  newest="$(ls -t -- "${files[@]}" | head -n 1)"
fi

to_archive=()
for f in "${files[@]}"; do
  if [ "$f" != "$newest" ]; then
    to_archive+=( "$f" )
  fi
done

if [ "${#to_archive[@]}" -eq 0 ] && [ "${#baks[@]}" -eq 0 ]; then
  echo "Nothing to clean up."
  exit 0
fi

echo "Keeping (newest): ${newest:-none}"
echo

if [ "${#to_archive[@]}" -gt 0 ]; then
  echo "Move to archive/:"
  for f in "${to_archive[@]}"; do
    echo "  $f"
    if [ -d "${f%.*} prep" ]; then
      echo "  ${f%.*} prep/"
    fi
    if [ -f "${f%.*} prep.zip" ]; then
      echo "  ${f%.*} prep.zip"
    fi
    if [ -d "${f%.*} sheets" ]; then
      echo "  ${f%.*} sheets/"
    fi
  done
  echo
fi

if [ "${#baks[@]}" -gt 0 ]; then
  echo "Delete:"
  for b in "${baks[@]}"; do
    echo "  $b"
  done
  echo
fi

read -r -p "Go ahead? [y/N] " ans
case "$ans" in
  y|Y) ;;
  *) echo "Cancelled. Nothing changed."; exit 0 ;;
esac

mkdir -p archive
for f in "${to_archive[@]}"; do
  mv -n -- "$f" archive/
  if [ -d "${f%.*} prep" ]; then
    mv -n -- "${f%.*} prep" archive/
  fi
  if [ -f "${f%.*} prep.zip" ]; then
    mv -n -- "${f%.*} prep.zip" archive/
  fi
  if [ -d "${f%.*} sheets" ]; then
    mv -n -- "${f%.*} sheets" archive/
  fi
done

for b in "${baks[@]}"; do
  rm -f -- "$b"
done

echo "Done."
ls
