#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse a plain-text question bank into normalized JSON.

Input is the text produced by docx_text.py or pdf_text.py (or a hand-cleaned
.txt in the same style). The parser is deliberately tolerant because course
banks are inconsistent: full-width vs half-width type tags, options crammed on
one line, judge questions without any tag, answers written as 对/错/√/X.

Usage:
    python parse_bank.py RAW.txt --id bigdata --name 大数据 --icon 数 -o big.json

Output JSON:
    {
      "bank": {"id","name","icon","desc","types"},
      "sections": [{"chapter": int, "name": str, "count": int}],
      "questions": [{
          "id", "section", "section_no", "no", "type",
          "stem", "options": [{"key","text"}], "answer", "raw_answer"
      }]
    }

type is one of single / multi / judge. Judge questions get options
A=正确 / B=错误 and answer A or B, so the frontend needs one uniform shape.
"""
import argparse
import json
import re
import sys
from collections import Counter

PREFIX = re.compile(r"^\[P\d+\]\[[^\]]*\]\s*")
PAGE = re.compile(r"^===== PAGE \d+ =====$")

# Section: "2.1数据", "3.2.1 数据采集", "1.1 社会科学方法论（一）"
SECTION_RE = re.compile(r"^(\d+(?:\.\d+)+)\s*(.{1,60})$")
# Question: "1.【单选题】..." / "2、[多选题]" / "3. 题干"
QUESTION_RE = re.compile(
    r"^(\d+)\s*[.、．]\s*(?:[【\[]\s*(单选题|多选题|判断题)\s*[】\]])?\s*(.*)$")
ANSWER_RE = re.compile(r"^我的答案\s*[：:]\s*(.*)$")
OPTION_RE = re.compile(r"^([A-D])\s*[.、．]\s*(.*)$")
OPTION_SPLIT = re.compile(r"(?=[A-D]\s*[.、．])")

JUDGE_TRUE = {"对", "√", "正确", "是", "T", "TRUE", "对的", "✓"}
JUDGE_FALSE = {"错", "X", "×", "错误", "否", "F", "FALSE", "错的", "✗"}

TYPE_MAP = {"单选题": "single", "多选题": "multi", "判断题": "judge"}


def clean_lines(path):
    out = []
    for raw in open(path, encoding="utf-8").read().splitlines():
        s = raw.strip()
        if not s or PAGE.match(s) or s.startswith("=== ") or s.startswith("--- table"):
            continue
        s = PREFIX.sub("", s).strip()
        if s:
            out.append(s)
    return out


def split_options(line):
    opts = []
    for part in OPTION_SPLIT.split(line):
        part = part.strip()
        m = OPTION_RE.match(part)
        if m:
            opts.append([m.group(1), m.group(2).strip()])
    return opts


def norm_answer(raw):
    a = (raw or "").strip().replace(" ", "").replace("\u3000", "")
    if not a:
        return ""
    if a in JUDGE_TRUE or a.upper() in JUDGE_TRUE:
        return "A"
    if a in JUDGE_FALSE or a.upper() in JUDGE_FALSE:
        return "B"
    if re.fullmatch(r"[A-Da-d]{1,4}", a):
        return "".join(sorted(a.upper()))
    return a


def infer_type(declared, options, raw_answer):
    if declared:
        return TYPE_MAP[declared]
    if options and len(options) >= 2:
        if re.fullmatch(r"[A-D]{2,}", norm_answer(raw_answer)):
            return "multi"
        return "single"
    return "judge"


def parse(lines):
    questions = []
    section = section_no = None
    cur = None

    def flush():
        nonlocal cur
        if not cur:
            return
        stem = re.sub(r"\s{2,}", " ", " ".join(cur["stem_parts"]).strip())
        qtype = infer_type(cur["declared"], cur["options"], cur["raw_answer"])
        answer = norm_answer(cur["raw_answer"])

        if qtype == "judge":
            opts = [{"key": "A", "text": "正确"}, {"key": "B", "text": "错误"}]
            if answer not in ("A", "B"):
                answer = "A" if cur["raw_answer"].strip() in JUDGE_TRUE else "B"
        else:
            opts = [{"key": k, "text": t} for k, t in cur["options"]]
            keys = [o["key"] for o in opts]
            answer = "".join(k for k in answer if k in keys)

        questions.append({
            "section": section,
            "section_no": section_no,
            "no": cur["no"],
            "type": qtype,
            "stem": stem or "(题干缺失)",
            "options": opts,
            "answer": answer,
            "raw_answer": cur["raw_answer"].strip(),
            "declared": cur["declared"],
        })
        cur = None

    for line in lines:
        m = SECTION_RE.match(line)
        if m and not line.endswith("。") and not line.endswith("？"):
            flush()
            section_no = m.group(1)
            section = line
            continue

        m = QUESTION_RE.match(line)
        if m:
            flush()
            cur = {"no": int(m.group(1)), "declared": m.group(2),
                   "stem_parts": [], "options": [], "raw_answer": ""}
            if m.group(3).strip():
                cur["stem_parts"].append(m.group(3).strip())
            continue

        if cur is None:
            continue

        m = ANSWER_RE.match(line)
        if m:
            cur["raw_answer"] = m.group(1).strip()
            continue

        if OPTION_RE.match(line):
            cur["options"].extend(split_options(line))
            continue

        # Continuation: before options it belongs to the stem, after options it
        # is almost always a wrapped option line.
        if not cur["options"]:
            cur["stem_parts"].append(line)
        else:
            cur["options"][-1][1] += line

    flush()
    return questions


def build_sections(questions):
    sections, seen = [], set()
    for q in questions:
        name = q["section"]
        if name in seen:
            continue
        seen.add(name)
        sections.append({
            "chapter": int(q["section_no"].split(".")[0]) if q["section_no"] else 1,
            "name": name,
            "count": sum(1 for x in questions if x["section"] == name),
        })
    return sections


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--id", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--icon", default="题")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    questions = parse(clean_lines(args.raw))
    sections = build_sections(questions)

    for i, q in enumerate(questions, 1):
        q["id"] = "%s-%03d" % (args.id, i)

    types = Counter(q["type"] for q in questions)
    chapters = sorted({s["chapter"] for s in sections})
    desc = ("%d 章 · %d 个小节" % (len(chapters), len(sections))
            if len(chapters) > 1 else "%d 个小节" % len(sections))
    bank = {
        "id": args.id,
        "name": args.name,
        "icon": args.icon,
        "count": len(questions),
        "desc": desc,
        "types": " / ".join({"single": "单选", "multi": "多选", "judge": "判断"}[t]
                            for t in ("single", "multi", "judge") if types.get(t)),
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"bank": bank, "sections": sections,
                   "questions": questions}, f, ensure_ascii=False, indent=1)

    # --- diagnostics: read these before trusting the output ---
    print("%s: %d questions, %d sections, types %s"
          % (args.name, len(questions), len(sections), dict(types)))
    missing = [q["id"] for q in questions if not q["answer"]]
    bad_opt = [q["id"] for q in questions
               if q["type"] != "judge" and len(q["options"]) < 2]
    bad_ans = [q["id"] for q in questions if q["type"] != "judge" and any(
        k not in [o["key"] for o in q["options"]] for k in q["answer"])]
    if missing:
        print("  !! %d without answer: %s" % (len(missing), missing[:8]), file=sys.stderr)
    if bad_opt:
        print("  !! %d with <2 options: %s" % (len(bad_opt), bad_opt[:8]), file=sys.stderr)
    if bad_ans:
        print("  !! %d answer not in options: %s" % (len(bad_ans), bad_ans[:8]), file=sys.stderr)
    dup = [s for s, c in Counter(q["stem"] for q in questions).items() if c > 1]
    if dup:
        print("  note: %d duplicate stems (may be legit repeats): %s"
              % (len(dup), [d[:20] for d in dup[:5]]))
    print("  -> %s" % args.out)


if __name__ == "__main__":
    main()
