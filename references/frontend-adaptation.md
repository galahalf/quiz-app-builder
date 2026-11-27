# Frontend adaptation

The reference app is a single static page: `index.html`, `app.js`,
`styles.css`, `data.js`, plus a tiny `serve.js` for phones. `data.js` is the
whole content layer; ideally only it changes.

## data.js schema

```js
window.QUIZ_DATA = {
  meta: {
    title, subtitle, sources: [], generatedAt, total,
    corrections: [],                    // shown in 题库整理说明
    banks: [{ id, name, icon, count, desc, types }],
    sections: [{ bank, chapter, name, count }]
  },
  questions: [{
    id, bank, section, no, type,        // type: single | multi | judge | fill
    stem, options: [{ key, text }], answer,
    note, explanation,
    chapter, chapterName, bankName
  }]
};
```

`answer` is always letters. Judge uses `A=正确 / B=错误` with matching options,
so one rendering path covers every type.

## What to change when the subjects change

1. **Bank switch is data-driven.** Build the segmented control from
   `meta.banks`; never hard-code subject names.
2. **Sections must be filtered by the selected bank.** `meta.sections` carries
   `bank`; filter before grouping by chapter, otherwise a two-subject app lists
   the other subject's chapters. Group label: `第 N 章` for one bank,
   `科目 · 第 N 章` for 全部.
3. **Delete banks that no longer exist.** A leftover `fill` bank leaves dead
   buttons and `DATA.meta.banks.find(b => b.id === 'fill')` throws or renders
   `undefined`.
4. **Reset dependent filters on bank change**: `section` and `type` back to
   `all`, then re-render.
5. **Header copy.** The practice title already shows the bank name — do not
   append it again in the subtitle (`194 题 · 大数据 · 顺序排列` is redundant).
6. **localStorage key** should change when the bank set changes, so old progress
   does not attach to unrelated questions.
7. **Copy**: title, hero, help text, notes modal, page `<title>`, favicon mark.

## Keep the UX

If the user gave a reference app, preserve its interaction model: order/random,
背题模式, 答题卡, 错题本, 收藏, 本轮总结, keyboard shortcuts, dark mode, local
progress. Rewriting the UI from scratch is almost always a regression.

## Icons and labels

`meta.banks[].icon` is one CJK character (`数`, `社`) rendered in the bank card.
`types` is a display string (`单选 / 多选 / 判断`). Both come from the generator;
the frontend only prints them.

## Packaging

- `启动刷题.bat` → `start "" "%~dp0index.html"` (works from `file://` because
  everything is a plain `<script src>`).
- `手机打开.bat` → runs `serve.js`, prints `http://<lan-ip>:8000`.
- `使用说明.txt` → UTF-8 **with BOM** + CRLF so older Notepad does not garble it.
- Zip the folder itself, so extracting gives one `刷题软件/` directory.

## `file://` caveats

- `localStorage` may be blocked or per-file: wrap in try/catch and keep working.
- No `fetch()` of local JSON — embed data as a `<script>`.
- Relative paths only; no bundler, no imports.
