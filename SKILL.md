---
name: quiz-app-builder
description: "Use when the user wants to turn course material or question-bank files (docx, pdf, txt) into a working practice/quiz app — 刷题软件, 刷题本, 题库, 选择题练习, 错题本, quiz app, question bank — or to swap the questions inside an existing one (e.g. '题库替换成这两份资料'). Also use when a PDF copies as mojibake and its text must be recovered. Covers: docx/pdf extraction, normalizing inconsistent question formats, generating data.js, adapting a static frontend, headless render + interaction verification, and packaging a runnable folder."
---

# Quiz App Builder

Turn source documents into an offline, double-click-to-run practice app. The
frontend is deliberately plain: `index.html` + `app.js` + `styles.css` +
`data.js`, no build step, no network. Everything the user needs is the folder.

## Contract

1. **Never invent an answer.** Answers come from the source. If the source has
   none, say so and either omit the question or ask — do not guess silently.
2. **Never silently drop a question.** Counts in → counts out. If the parser
   cannot read something, report the count and the reason.
3. **Report the numbers.** `N questions / M sections / types`, plus how many
   were repaired during normalization (judge answers, inline options).
4. The app must keep working offline from `file://` and over a plain static
   server for phones.

## Pipeline

Work in a scratch dir (e.g. `quiz-app/_work`); only the final folder is the
deliverable.

### 0. Inspect before writing

Read the existing app's `data.js` (first ~80 lines) to learn the exact schema,
and `app.js` to see which fields the UI actually consumes. If the user supplied
a reference app, **keep its UX** and replace data — do not redesign unless asked.

Decide the source type:

| Source | Path |
|---|---|
| Already a question bank (has 题号 / 题型 / 我的答案) | Steps 1→3 only, no question generation |
| Lecture notes / textbook, no questions | Generate questions from the text, mark them `generated: true`, and tell the user they are derived, not original |
| Scanned PDF (no text layer) | OCR or ask for a text version; do not guess from images |

### 1. Extract text

```bash
python scripts/docx_text.py INPUT.docx work/big.txt
python scripts/pdf_text.py INPUT.pdf work/soc.txt        # stdlib only
python scripts/pdf_text.py INPUT.pdf work/p1.txt --pages 1-2   # spot check first
```

Always read a sample of the output before parsing. If Chinese is missing or
garbled, read `references/pdf-embedded-fonts.md` — do not proceed on mojibake.

### 2. Normalize to JSON

```bash
python scripts/parse_bank.py work/big.txt --id bigdata --name 大数据 --icon 数 -o work/big.json
```

Read the diagnostics it prints. Gate on:

- `0 without answer`
- `0 with <2 options` (for non-judge)
- `0 answer not in options`
- section count plausible against the source outline

Fix the parser (or a few lines of the text) rather than hand-editing hundreds of
questions. Format edge cases: `references/question-bank-formats.md`.

### 3. Build data.js

```bash
python scripts/build_data_js.py \
  --bank "bigdata=大数据=数=work/big.json" \
  --bank "social=社会科学方法论=社=work/soc.json" \
  --title "大数据 · 社会科学方法论 · 刷题本" \
  --sources "大数据.docx,社会科学方法论(南开大学)(1).pdf" \
  -o 刷题软件/data.js
```

`--bank` is repeatable; banks are data-driven, so adding a third subject is one
more argument. Then:

```bash
node --check 刷题软件/data.js
```

### 4. Adapt the frontend

If reusing an existing app, change only what the new bank shape requires. The
usual edits: dynamic bank switch, section list filtered by the selected bank,
removing banks that no longer exist (e.g. the old 填空题 bank), and page copy.
See `references/frontend-adaptation.md` for the exact list and the traps.

### 5. Verify — this is not optional

```bash
python -m http.server 8123 --directory 刷题软件    # background
```

Then per `references/verification.md`: render home + practice with headless
Edge/Chrome, drive a click through a same-origin iframe, and check a 390px
viewport. Screenshots are the proof; read them, don't assume.

### 6. Package

Zip the app folder plus `使用说明.txt` (UTF-8 **with BOM**, CRLF). Launchers:
one `.bat` that opens `index.html`, one that runs `serve.js` for phones. Mention
the local-network URL in the readme.

## Pitfalls that cost real time

- **PDF copies as `H?HÒ*g`** — body text is a simple WinAnsi font whose glyphs
  are Chinese. Decode via the font's ToUnicode, not cp1252. Details in
  `references/pdf-embedded-fonts.md`.
- **PDF extraction returns nothing** — `[`/`]` treated as operators flush the
  `TJ` operand stack. Keep them out of the stack reset.
- **Fonts missing from the resource map** — `/Resources` nests
  `/ExtGState<<>>/Font<<>>`; a non-greedy `>>` match stops too early. Balance
  brackets.
- **Answer line swallowed into the stem** — `我的答案 ： √` has a space before
  the colon. The regex must allow `\s*` there, or the answer is lost and a judge
  question silently defaults to 错误. This bug survived a first pass; grep the
  built data for `我的答案` in stems to catch it.
- **Inline options** — `A.文本B.图片C.音频D.视频` must be split on
  `(?=[A-D][.、])`. Without it you get one giant option A.
- **Judge answers** — `对/错/√/X/正确/错误` all become A/B with options
  `正确/错误`; the UI has one uniform shape for every type.
- **Duplicate subject label** — the practice header shows the bank name already;
  don't append it again in the subtitle line.
- **Headless browser minimum width** — Edge/Chrome clamp the window to ~496px,
  so a 390px screenshot silently crops the right side. Test narrow layouts in a
  390px-wide iframe, not `--window-size=390`.
- **localStorage on `file://`** — wrap in try/catch; the app must still run when
  storage is blocked.
- **Regenerating ids invalidates saved progress** — keep the id prefix stable
  across rebuilds if users already have records.

## Quality gate (all must pass)

- [ ] question count matches the source, per bank
- [ ] 0 missing answers, 0 answers outside options, 0 `我的答案` left in stems
- [ ] types distribution sane (usually all three present)
- [ ] `node --check` clean for `data.js` and `app.js`
- [ ] home + practice screenshots reviewed at desktop and 390px
- [ ] one click-through: answer → feedback → progress increments
- [ ] zip opens to a folder with a working launcher

## Files

| Path | Purpose |
|---|---|
| `scripts/docx_text.py` | docx paragraphs + tables → text |
| `scripts/pdf_text.py` | PDF → text via ToUnicode, stdlib only |
| `scripts/parse_bank.py` | tolerant question parser + diagnostics |
| `scripts/build_data_js.py` | merge banks → `window.QUIZ_DATA` |
| `references/question-bank-formats.md` | format variants, regexes, extension points |
| `references/pdf-embedded-fonts.md` | why mojibake happens and how to fix it |
| `references/frontend-adaptation.md` | data-driven banks, section filtering |
| `references/verification.md` | headless render, iframe viewport, packaging |
