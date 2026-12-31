"""enc_colors.py - read-only tally of the colors a built ENCYDOS folder uses
that are outside its palette (16 EGA colors, #B0B0B0, #F9F9F9).

usage: python3 -I enc_colors.py ENCYDOS

For each off-palette color: how often it appears, on how many pages, an
example page, and the nearest EGA color by distance (a hint, not a choice).
Writes ENC_COLORS.TXT next to the folder. Changes no pages.
"""
import os
import re
import sys
from collections import defaultdict

EGA = ["000000", "0000AA", "00AA00", "00AAAA", "AA0000", "AA00AA", "AA5500", "AAAAAA",
       "555555", "5555FF", "55FF55", "55FFFF", "FF5555", "FF55FF", "FFFF55", "FFFFFF"]
PALETTE = set(EGA) | {"B0B0B0", "F9F9F9"}
ATTR = re.compile(r"""(?i)\b(bgcolor|color|bordercolor|text|link|vlink|alink)\s*=\s*['"]?(#?[0-9A-Za-z]+)|color\s*:\s*(#?[0-9A-Za-z]+)""")
SKIP = {"gfdl.htm", "ccbysa3.htm"}


def nearest(v):
    if not re.fullmatch(r"[0-9A-F]{6}", v):
        return "(a color name)"
    r, g, b = int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)
    best = min(EGA, key=lambda e: (int(e[0:2], 16) - r) ** 2 + (int(e[2:4], 16) - g) ** 2 + (int(e[4:6], 16) - b) ** 2)
    return "#" + best


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "ENCYDOS"
    hits = defaultdict(int)
    pages = defaultdict(set)
    kind = defaultdict(lambda: defaultdict(int))
    example = {}
    n_pages = 0
    print("Checking every page in %s (this takes a few minutes)..." % root, flush=True)
    for d, _sub, files in os.walk(root):
        for f in files:
            if not f.lower().endswith(".htm") or f.lower() in SKIP:
                continue
            p = os.path.join(d, f)
            n_pages += 1
            if n_pages % 5000 == 0:
                print("  Checked %d pages..." % n_pages, flush=True)
            page = open(p, encoding="ascii", errors="replace").read()
            for m in (mm for t in re.findall(r"<[a-zA-Z][^>]*>", page)
                      if not (t.lower().startswith("<a ") and "style=" not in t.lower())
                      for mm in ATTR.finditer(t)):
                v = (m.group(2) or m.group(3) or "").lstrip("#").upper()
                if not v or v in PALETTE:
                    continue
                hits[v] += 1
                rel = os.path.relpath(p, root).replace(os.sep, "/")
                pages[v].add(rel)
                kind[v][(m.group(1) or "style color").lower()] += 1
                example.setdefault(v, rel)
    out = ["ENCYDOS COLORS  %s" % root, "%d pages read, %d colors outside the palette" % (n_pages, len(hits)), "",
           "%-9s %8s %7s  %-9s %-22s %s" % ("COLOR", "TIMES", "PAGES", "NEAREST", "USED AS", "EXAMPLE PAGE")]
    for v in sorted(hits, key=lambda k: (-len(pages[k]), -hits[k])):
        used = ", ".join("%s %d" % (k, n) for k, n in sorted(kind[v].items(), key=lambda x: -x[1]))
        name = ("#" + v) if re.fullmatch(r"[0-9A-F]{6}", v) else v.lower()
        out.append("%-9s %8d %7d  %-9s %-22s %s" % (name, hits[v], len(pages[v]), nearest(v), used[:22], example[v]))
    report = os.path.join(os.path.dirname(os.path.abspath(root)), "ENC_COLORS.TXT")
    open(report, "w", encoding="ascii", errors="replace").write("\n".join(out) + "\n")
    print("\n".join(out[:45]))
    print("\n(full list in %s; nothing was changed)" % report)


if __name__ == "__main__":
    main()
