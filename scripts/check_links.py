#!/usr/bin/env python3
"""Проверяет внутренние ссылки и картинки в docs/ (mkdocs build --strict их не всегда ловит)."""
import re
import sys
from pathlib import Path

DOCS = Path("docs")
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)#]+?)(?:#.*)?\)")
WIKI = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")

errors = []
pages = {p for p in DOCS.rglob("*.md")}

for page in sorted(pages):
    text = page.read_text(encoding="utf-8")
    for match in MD_LINK.finditer(text):
        target = match.group(1).strip()
        if target.startswith(("http://", "https://", "mailto:", "/")):
            continue
        target = target.strip("<>").replace("%20", " ")
        if not (page.parent / target).resolve().exists():
            errors.append(f"{page}: битая ссылка -> {target}")
    for match in WIKI.finditer(text):
        target = match.group(1).strip()
        base = target.split("/", 1)[-1]
        if not any(p.stem == base for p in pages):
            errors.append(f"{page}: витики-ссылка без файла -> {target}")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("Все внутренние ссылки в порядке.")
