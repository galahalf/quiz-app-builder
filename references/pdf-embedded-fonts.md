# PDFs whose text copies as mojibake

Symptom: extraction succeeds but yields `1.1 H?HÒ*g4º;ÖZ»oo` instead of
`1.1 社会科学方法论（一）`. Structure is visible (numbers, `A=`, `B=`), Chinese
is garbage.

## Why it happens

Word/WPS exports often draw body text with a **simple TrueType font**
(`/Subtype/TrueType`, `/Encoding/WinAnsiEncoding`). The bytes in the content
stream are latin code points, and the embedded subset font's `cmap` maps those
code points to **Chinese glyphs**. The page renders correctly; copying yields
latin characters.

The same PDF usually also has a **Type0 / Identity-H** font for headings, with a
`/ToUnicode` CMap that maps glyph ids to real Unicode.

So: single-byte codes through cp1252 → the `H?HÒ*g` pattern. Two-byte codes
through cp1252 → the same look, because `0x483F` is emitted as `H` `?`.

## How the extractor handles it

`scripts/pdf_text.py`:

1. Scans all objects (`N 0 obj … endobj`) and builds a font table.
2. For each font, follows `/ToUnicode` and parses `beginbfchar` / `beginbfrange`
   into `{code: text}`.
3. Per page, reads `/Resources` → `/Font` to map resource names (`/F1`, `/F2`)
   to font objects.
4. Decodes each string with **that font's** rule: Type0 → 2-byte code through its
   CMap; simple font → cp1252.

It works because the document's Chinese text actually uses the Type0 font; the
simple font only carries spaces and labels. If a document really draws Chinese
with the simple font and has no ToUnicode for it, extraction cannot recover the
text and you must OCR.

## Diagnosis checklist

If output is empty or garbled:

- `pages=N chars=…` — zero chars means the content stream was not parsed.
- Per-page warning `no text on page(s)` — scanned page, needs OCR.
- Warning `almost no CJK characters decoded` — wrong decoding path.
- Dump one page: `--pages 3` and read it.
- Check the structure by hand: `/Filter`, `/Subtype /Type0`, `/ToUnicode` count,
  `/Subtype /Image` count (images ⇒ scan).

## Bugs already fixed in the script (don't regress)

| Symptom | Cause | Fix |
|---|---|---|
| 0 chars, streams exist | `stream\r ` separator not matched | `stream\r?\n?(.*?)\r?\n?endstream` |
| 0 chars, TJ arrays empty | `[`/`]` reset the operand stack | skip them, keep stack |
| Fonts not found | `/Resources` nested dicts | bracket-balanced parse, not `.*?>>` |
| `H?HÒ*g` | simple font decoded as type0 or vice versa | per-font decode path |
| Missing CJK in ranges | bfrange with array destination | handle `[<..> <..>]` |

## When to give up

- Page has `/Subtype /Image` and no text operators → scanned. Ask for a text
  version or run OCR; do not invent content.
- Fonts are subset with no `ToUnicode` at all and the text uses them directly →
  glyph outlines would need matching against a reference font. Not worth it;
  ask the user.

## Verify before parsing

Read the first ~15 lines of the dump. They must look like real sentences with
correct punctuation. Partial garbling (some lines fine, some not) means mixed
fonts — inspect which font those lines use before trusting the output.
