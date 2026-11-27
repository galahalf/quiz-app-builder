#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Merge one or more parsed banks into the frontend's data.js.

Usage:
    python build_data_js.py \
        --bank bigdata=大数据=数=big.json \
        --bank social=社会科学方法论=社=soc.json \
        --title "大数据 · 社会科学方法论 · 刷题本" \
        --sources "大数据.docx,社会科学方法论(南开大学)(1).pdf" \
        -o data.js

Each --bank is  id=显示名=图标=parsed.json  (icon may be a single CJK char).
The output is a plain script:  window.QUIZ_DATA = { meta, questions }.
The frontend reads meta.banks / meta.sections to build its filters, so banks
are data-driven -- never hard-code subject names in app.js.
"""
import argparse
import datetime
import json
import os


def add_bank(spec):
    parts = spec.split("=")
    if len(parts) != 4:
        raise ValueError("--bank must be id=Name=icon=path.json, got: %s" % spec)
    bank_id, name, icon, path = parts
    data = json.load(open(path, encoding="utf-8"))
    if data["bank"]["id"] != bank_id:
        print("note: parsed bank id %r overridden by --bank id %r"
              % (data["bank"]["id"], bank_id))
    return {
        "id": bank_id,
        "name": name,
        "icon": icon,
        "desc": data["bank"]["desc"],
        "types": data["bank"]["types"],
        "sections": data["sections"],
        "questions": data["questions"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", action="append", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--sources", default="")
    ap.add_argument("--correction", action="append", default=[])
    ap.add_argument("--generated", default=datetime.date.today().isoformat())
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    banks = [add_bank(s) for s in args.bank]
    questions, sections, meta_banks = [], [], []

    for b in banks:
        meta_banks.append({
            "id": b["id"],
            "name": b["name"],
            "icon": b["icon"],
            "count": len(b["questions"]),
            "desc": b["desc"],
            "types": b["types"],
        })
        for s in b["sections"]:
            sections.append({
                "bank": b["id"],
                "chapter": s["chapter"],
                "name": s["name"],
                "count": s["count"],
            })
        for q in b["questions"]:
            chapter = int(q["section_no"].split(".")[0]) if q.get("section_no") else 1
            questions.append({
                "id": q["id"],
                "bank": b["id"],
                "section": q["section"],
                "no": q["no"],
                "type": q["type"],
                "stem": q["stem"],
                "options": q["options"],
                "answer": q["answer"],
                "note": "",
                "explanation": "",
                "chapter": chapter,
                "chapterName": "第 %d 章" % chapter,
                "bankName": b["name"],
            })

    corrections = args.correction or [
        "判断题原始答案「对 / 错」「√ / X」已统一还原为 A（正确）/ B（错误）。",
        "长题干与选项在同一行的情况已按 A–D 标记拆分。",
        "原始资料未附解析，题目仅保留标准答案。",
    ]

    meta = {
        "title": args.title,
        "subtitle": args.subtitle,
        "sources": [s.strip() for s in args.sources.split(",") if s.strip()],
        "generatedAt": args.generated,
        "total": len(questions),
        "corrections": corrections,
        "banks": meta_banks,
        "sections": sections,
    }

    js = ("window.QUIZ_DATA = "
          + json.dumps({"meta": meta, "questions": questions},
                       ensure_ascii=False, indent=2)
          + ";\n")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(js)

    print("banks: " + ", ".join("%s=%d" % (b["name"], len(b["questions"])) for b in banks))
    print("total=%d sections=%d -> %s (%d bytes)"
          % (len(questions), len(sections), args.out, len(js.encode("utf-8"))))


if __name__ == "__main__":
    main()
