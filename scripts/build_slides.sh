#!/usr/bin/env bash
# Собирает Marp-слайды из slides/lecture-NN/slides.md в docs/assets/slides/lecture-NN.html
set -euo pipefail

SRC_DIR="slides"
OUT_DIR="docs/assets/slides"

[ -d "$SRC_DIR" ] || { echo "Нет каталога $SRC_DIR — пропускаю слайды"; exit 0; }
mkdir -p "$OUT_DIR"
command -v marp >/dev/null 2>&1 || npx --yes @marp-team/marp-cli --version >/dev/null 2>&1 || {
  echo "marp не найден — пропускаю слайды"; exit 0; }

for f in "$SRC_DIR"/lecture-*/slides.md; do
  [ -f "$f" ] || continue
  nn=$(basename "$(dirname "$f")")
  out="$OUT_DIR/$nn.html"
  marp --html -o "$out" "$f" || { echo "Не удалось собрать $f — пропускаю"; continue; }
done
echo "Слайды собраны в $OUT_DIR"
