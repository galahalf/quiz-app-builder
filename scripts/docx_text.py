#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dump a .docx (paragraphs + tables) to plain text, preserving line order.

Usage:
    python docx_text.py INPUT.docx OUTPUT.txt

Each paragraph is written as ``[P<index>][<style>] <text>``; tables are written
after the paragraphs with a ``--- table`` header. Downstream parsers strip the
``[P..][..]`` prefix, so keep it: it makes mis-parses easy to trace back.

Needs: python-docx.
"""
import sys
import docx


def dump(in_path, out_path):
    document = docx.Document(in_path)
    lines = []
    lines.append("=== PARAGRAPHS: %d ===" % len(document.paragraphs))
    for i, para in enumerate(document.paragraphs):
        text = para.text.strip()
        if text:
            lines.append("[P%d][%s] %s" % (i, para.style.name, text))
    lines.append("=== TABLES: %d ===" % len(document.tables))
    for ti, table in enumerate(document.tables):
        lines.append("--- table %d rows=%d cols=%d" % (ti, len(table.rows), len(table.columns)))
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " / ") for c in row.cells]
            lines.append(" | ".join(cells))
    text = "\n".join(lines)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    print("paragraphs=%d tables=%d chars=%d -> %s"
          % (len(document.paragraphs), len(document.tables), len(text), out_path))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    dump(sys.argv[1], sys.argv[2])
