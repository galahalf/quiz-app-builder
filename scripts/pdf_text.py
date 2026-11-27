#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract text from a PDF with no third-party libraries.

Why this exists: many course PDFs (Word/WPS exports) embed subset fonts. pypdf
is often unavailable offline, and even with it you can get mojibake. This script
parses the PDF objects directly and decodes glyph codes through each font's
ToUnicode CMap, so it also works on the "WinAnsi simple font + Chinese glyphs"
trick where copying text normally yields garbage.

Usage:
    python pdf_text.py INPUT.pdf OUTPUT.txt [--pages 1-5]

Output marks page boundaries with ``===== PAGE n =====``.

Known hard-won details (do not "simplify" these away):
  * Streams may start with ``stream\\r``, ``stream\\r\\n`` or ``stream\\n``;
    the regex must accept all three, and the decompressed body may itself
    contain the bytes ``endobj``/``endstream`` only at the real boundary.
  * ``[`` and ``]`` are operators in the content stream. Treating them as
    ordinary operators resets the operand stack and silently drops every
    string inside ``TJ`` arrays -- the classic empty-extraction bug.
  * ``/Resources`` is a nested dictionary (``/ExtGState<<...>>/Font<<...>>``).
    A non-greedy ``>>`` match stops at the first nested dict and loses fonts;
    parse with bracket balancing instead.
  * Identity-H (Type0) fonts use 2-byte glyph ids; simple TrueType fonts use
    1-byte codes. Decoding type0 codes with cp1252 produces the familiar
    ``H?HÒ*g`` mojibake.
"""
import re
import sys
import zlib


def read_objects(data):
    objs = {}
    for m in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", data, re.S):
        objs[int(m.group(1))] = m.group(2)
    return objs


def stream_of(body):
    if not body:
        return None
    m = re.search(rb"stream\r?\n?(.*?)\r?\n?endstream", body, re.S)
    if not m:
        return None
    raw = m.group(1)
    if b"FlateDecode" not in body:
        return raw
    for fn in (zlib.decompress, lambda d: zlib.decompressobj().decompress(d)):
        try:
            return fn(raw)
        except Exception:
            continue
    return None


def hexstr_to_str(h):
    try:
        raw = bytes.fromhex(h)
    except Exception:
        return ""
    if len(raw) % 2 == 0:
        return raw.decode("utf-16-be", "ignore")
    return raw.decode("latin-1", "ignore")


def parse_cmap(stream):
    """Parse beginbfchar / beginbfrange blocks into {code: text}."""
    txt = stream.decode("latin-1")
    cmap = {}
    for block in re.findall(r"beginbfchar(.*?)endbfchar", txt, re.S):
        for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            cmap[int(src, 16)] = hexstr_to_str(dst)
    for block in re.findall(r"beginbfrange(.*?)endbfrange", txt, re.S):
        for lo, hi, dst in re.findall(
                r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            lo_i, hi_i = int(lo, 16), int(hi, 16)
            base = hexstr_to_str(dst)
            if not base:
                continue
            first = ord(base[0])
            for i in range(lo_i, hi_i + 1):
                cmap[i] = chr(first + (i - lo_i))
        for lo, hi, arr in re.findall(
                r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", block, re.S):
            lo_i = int(lo, 16)
            for i, dst in enumerate(re.findall(r"<([0-9A-Fa-f]+)>", arr)):
                cmap[lo_i + i] = hexstr_to_str(dst)
    return cmap


def collect_fonts(objs):
    """font object id -> {'type0': bool, 'cmap': {...}}"""
    fonts = {}
    for oid, body in objs.items():
        compact = body.replace(b" ", b"")
        if b"/Type/Font" not in compact:
            continue
        entry = {"type0": b"/Subtype/Type0" in compact, "cmap": {}}
        m = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", body)
        if m:
            s = stream_of(objs.get(int(m.group(1)), b""))
            if s and (b"beginbfchar" in s or b"beginbfrange" in s):
                entry["cmap"] = parse_cmap(s)
        fonts[oid] = entry
    return fonts


def balanced_dict(buf, start):
    """buf[start:start+2] == b'<<'; return inner bytes of the balanced dict."""
    i = start + 2
    depth = 1
    while i < len(buf) - 1:
        if buf[i:i + 2] == b"<<":
            depth += 1
            i += 2
        elif buf[i:i + 2] == b">>":
            depth -= 1
            if depth == 0:
                return buf[start + 2:i]
            i += 2
        else:
            i += 1
    return b""


def page_resources(body, objs):
    m = re.search(rb"/Resources\s*<<", body)
    if m:
        return balanced_dict(body, m.end() - 2)
    m = re.search(rb"/Resources\s+(\d+)\s+0\s+R", body)
    if m:
        return objs.get(int(m.group(1)), b"")
    return b""


def page_fontmap(res):
    fontmap = {}
    m = re.search(rb"/Font\s*<<", res)
    if m:
        inner = balanced_dict(res, m.end() - 2)
        for name, num in re.findall(rb"/([A-Za-z0-9]+)\s+(\d+)\s+0\s+R", inner):
            fontmap[name.decode()] = int(num)
    return fontmap


def page_contents(body, objs):
    m = re.search(rb"/Contents\s+(\d+)\s+0\s+R", body)
    if m:
        ids = [int(m.group(1))]
    else:
        m = re.search(rb"/Contents\s*\[(.*?)\]", body, re.S)
        ids = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", m.group(1))] if m else []
    return b"\n".join(stream_of(objs.get(i, b"")) or b"" for i in ids)


NUM_RE = re.compile(rb"^-?\d*\.?\d+$")


def tokenize(content):
    i, n, toks = 0, len(content), []
    while i < n:
        c = content[i:i + 1]
        if c in b" \t\r\n":
            i += 1
            continue
        if c == b"%":
            j = content.find(b"\n", i)
            i = n if j < 0 else j + 1
            continue
        if c == b"(":  # literal string with escapes
            j, depth, buf = i + 1, 1, bytearray()
            while j < n:
                ch = content[j:j + 1]
                if ch == b"\\":
                    nxt = content[j + 1:j + 2]
                    buf += {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b",
                            b"f": b"\f", b"(": b"(", b")": b")",
                            b"\\": b"\\"}.get(nxt, nxt)
                    j += 2
                    continue
                if ch == b"(":
                    depth += 1
                    buf += ch
                elif ch == b")":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                    buf += ch
                else:
                    buf += ch
                j += 1
            toks.append(("str", bytes(buf)))
            i = j
            continue
        if c == b"<" and content[i + 1:i + 2] != b"<":  # hex string
            j = content.find(b">", i)
            if j < 0:
                break
            h = re.sub(rb"[^0-9A-Fa-f]", b"", content[i + 1:j])
            if len(h) % 2:
                h += b"0"
            toks.append(("str", bytes.fromhex(h.decode())))
            i = j + 1
            continue
        if content[i:i + 2] in (b"<<", b">>"):
            toks.append(("op", content[i:i + 2]))
            i += 2
            continue
        if c in b"[]{}":
            toks.append(("op", c))
            i += 1
            continue
        if c == b"/":
            j = i + 1
            while j < n and content[j:j + 1] not in b" \t\r\n/[]()<>{}":
                j += 1
            toks.append(("name", content[i + 1:j]))
            i = j
            continue
        j = i
        while j < n and content[j:j + 1] not in b" \t\r\n/[]()<>{}":
            j += 1
        word = content[i:j]
        toks.append(("num", word) if NUM_RE.match(word) else ("op", word))
        i = j
    return toks


def extract_page(content, fontmap, fonts, fallback_cmap):
    out = []
    stack = []
    last_font = None
    last_y = last_x = None

    def decode(raw):
        info = fonts.get(fontmap.get(last_font), {}) if last_font else {}
        if info.get("type0"):
            cmap = info.get("cmap") or fallback_cmap
            chars = []
            for k in range(0, len(raw) - 1, 2):
                chars.append(cmap.get((raw[k] << 8) | raw[k + 1], ""))
            return "".join(chars)
        return raw.decode("cp1252", "ignore")

    for typ, val in tokenize(content):
        if typ != "op":
            stack.append((typ, val))
            continue
        op = val
        if op in (b"[", b"]"):
            continue  # keep TJ array operands on the stack
        if op == b"Tf":
            if len(stack) >= 2 and stack[-2][0] == "name":
                last_font = stack[-2][1].decode()
        elif op == b"Tm":
            nums = [float(s[1]) for s in stack[-6:] if s[0] == "num"]
            if len(nums) == 6:
                x, y = nums[4], nums[5]
                if last_y is None or abs(y - last_y) > 1.5:
                    out.append("\n")
                elif last_x is not None and x - last_x > 8:
                    out.append(" ")
                last_y, last_x = y, x
        elif op in (b"Td", b"TD"):
            ys = [float(s[1]) for s in stack[-2:] if s[0] == "num"]
            if ys and abs(ys[-1]) > 0.3:
                out.append("\n")
        elif op == b"T*":
            out.append("\n")
        elif op in (b"Tj", b"'", b'"'):
            strs = [s[1] for s in stack if s[0] == "str"]
            if strs:
                out.append(decode(strs[-1]))
            if op in (b"'", b'"'):
                out.append("\n")
        elif op == b"TJ":
            for s in stack:
                if s[0] == "str":
                    out.append(decode(s[1]))
                elif s[0] == "num":
                    try:
                        if float(s[1]) < -150:
                            out.append(" ")
                    except Exception:
                        pass
        stack = []
    return "".join(out)


def iter_pages(objs):
    pages = [k for k, v in objs.items() if re.search(rb"/Type\s*/Page[^s]", v)]
    return sorted(pages)


def parse_page_range(spec, total):
    if not spec:
        return 1, total
    m = re.match(r"^(\d+)(?:-(\d+))?$", spec.strip())
    if not m:
        return 1, total
    start = int(m.group(1))
    end = int(m.group(2) or start)
    return max(1, start), min(total, end)


def extract(in_path, out_path, pages_spec=None):
    data = open(in_path, "rb").read()
    objs = read_objects(data)
    fonts = collect_fonts(objs)
    global_cmap = {}
    for f in fonts.values():
        global_cmap.update(f.get("cmap") or {})

    page_ids = iter_pages(objs)
    start, end = parse_page_range(pages_spec, len(page_ids))
    chunks = []
    empty = []
    for idx, pid in enumerate(page_ids, 1):
        if idx < start or idx > end:
            continue
        body = objs[pid]
        res = page_resources(body, objs)
        fontmap = page_fontmap(res)
        text = extract_page(page_contents(body, objs), fontmap, fonts, global_cmap)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if not text:
            empty.append(idx)
        chunks.append("===== PAGE %d =====\n%s" % (idx, text))
    text = "\n\n".join(chunks)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    print("pages=%d chars=%d -> %s" % (len(chunks), len(text), out_path))
    if empty:
        print("WARNING: no text on page(s) %s -- likely a scanned page; OCR or ask "
              "the user instead of guessing." % empty[:10], file=sys.stderr)
    if text.strip() and sum("\u4e00" <= ch <= "\u9fff" for ch in text) < 10:
        print("WARNING: almost no CJK characters decoded. Check that the font "
              "ToUnicode maps are present; try --pages to inspect one page.",
              file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    spec = None
    if "--pages" in sys.argv:
        spec = sys.argv[sys.argv.index("--pages") + 1]
    extract(sys.argv[1], sys.argv[2], spec)
