# Question bank formats

Course banks are hand-made and inconsistent. `scripts/parse_bank.py` covers the
variants below; extend it when a new one appears, then re-run the diagnostics.

## Section headers

| Example | Rule |
|---|---|
| `2.1数据` | `^\d+(?:\.\d+)+` |
| `3.2.1 数据采集的概念和三大要点` | same; dots are not limited to two levels |
| `1.1 社会科学方法论（一）` | section name may contain spaces |

Guard: a line ending in `。` or `？` is a stem, not a section. Without this,
`2.5倍于……。` becomes a section header and splits the bank.

Chapter number = first numeric component. `3.2.4` → chapter `3`.

## Type tags

All of these appear in real files:

- `2.[多选题]`
- `1、【单选题】`
- `[判断题]` with no leading number
- no tag at all, judge implied by the answer being 对/错

Regex used:

```python
r"^(\d+)\s*[.、．]\s*(?:[【\[]\s*(单选题|多选题|判断题)\s*[】\]])?\s*(.*)$"
```

When the tag sits alone on the question line, the stem is on the next line —
append continuation lines until the first option or answer line.

## Options

Three layouts, all handled:

```
A.文本B.图片C.音频D.视频          # crammed on one line
A.1950年前后 B.1980年前后 C.…     # spaced, one line
A、福建省福州市                    # one per line, full-width separator
```

Split with a lookahead, then match each piece:

```python
OPTION_SPLIT = re.compile(r"(?=[A-D]\s*[.、．])")
```

## Answers

| Source | Normalized |
|---|---|
| `我的答案：ABCD` | `ABCD` |
| `我的答案： D` | `D` |
| `我的答案：对` / `√` | `A` (with options 正确/错误) |
| `我的答案：错` / `X` | `B` |
| `我的答案 ： √` (space before colon) | `A` |

**The space-before-colon case is the one that bites.** If the answer regex is
`^我的答案[：:]` the line is not recognized, gets appended to the stem, and a
judge question falls back to 错误 — a wrong answer that looks plausible. Always
use `^我的答案\s*[：:]\s*(.*)$` and assert no stem contains `我的答案`.

## Multiple-choice

Sort answer letters (`DABC` → `ABCD`) so comparison is order-independent; the
frontend does the same on the user's selection.

## Empty or broken entries

If a stem is missing, keep the question with `(题干缺失)` and surface it in the
count report — never drop it silently. If an answer has no matching option,
print the id: it usually means an option was lost in extraction.

## What the parser does not do

- No answer inference, no "fixing" a wrong answer.
- No dedupe. Duplicate stems are reported, not removed — real banks repeat
  questions across sections.
- No explanation generation. If the source has no 解析, leave `explanation`
  empty and tell the user; the UI hides it.
