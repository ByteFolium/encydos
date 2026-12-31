"""enc_check.py - read-only checker for a built ENCYDOS folder.

usage: python3 enc_check.py ENCYDOS [--list 20]
       python3 enc_check.py ENCYDOS --accept           (show what KNOWN.TXT would hold)
       python3 enc_check.py ENCYDOS --accept --write   (write it; old one kept as KNOWN.BAK)

Walks every article page under ENCYDOS/art, counts the leftovers that make
pages feel broken, and writes ENC_CHECK.TXT next to the folder. Changes
no pages. Ends with READY or NOT READY, like the ON THE AIR checkers.

KNOWN.TXT (next to the folder) lists problems that were looked at and
accepted, one per line:  TAG  art/path.htm  title. Those show as [known]
and do not block READY. A NEW problem still does. A known entry that is
no longer found is reported, so the list can be trimmed.
"""
import os
import re
import sys
from collections import defaultdict

TINY = 200          # pages with less body text than this are "tiny"

CHECKS = [
    # tag, what it means
    ("EMPTY",     "no article text at all (often a redirect built as a page)"),
    ("TINY",      "under %d characters of text" % TINY),
    ("NOCONVERT", "the 'could not be converted for DOS' notice"),
    ("DEADLINK",  "links to href='#' that go nowhere"),
    ("EMPTYROW",  "table rows with nothing in any cell"),
    ("CATPIPE",   "category box starting with a stray '|'"),
    ("MARKUP",    "leftover wiki markup ({{ }} {| [[ ]] [edit])"),
    ("DUPTITLE",  "same title in other case (often real: Mud and MUD)"),
    # added 2026-12-29: what only a browser showed until now (all pages, not just articles)
    ("COLOR",     "a color outside the ENCYDOS palette (16 EGA colors, #B0B0B0, #F9F9F9)"),
    ("SCRIPT",    "a script on a page that should have none (only results.htm, random.htm)"),
    ("TALL",      "one table over 1,400 rows (IE3 on Windows 95 cannot draw it)"),
    ("CONTRAST",  "light text on a light cell, or black text on a dark cell"),
    ("ENTITY",    "character names HTML 3.2 does not know (Greek is kept on purpose)"),
]
PALETTE = {"000000", "0000AA", "00AA00", "00AAAA", "AA0000", "AA00AA", "AA5500", "AAAAAA",
           "555555", "5555FF", "55FF55", "55FFFF", "FF5555", "FF55FF", "FFFF55", "FFFFFF",
           "B0B0B0", "F9F9F9"}
COLOR_ATTR = re.compile(r"""(?i)\b(?:bgcolor|color|bordercolor|text|link|vlink|alink)\s*=\s*['"]?(#?[0-9A-Za-z]+)|color\s*:\s*(#?[0-9A-Za-z]+)""")
HTML32 = set("""amp lt gt quot nbsp iexcl cent pound curren yen brvbar sect uml copy ordf laquo not shy reg
macr deg plusmn sup2 sup3 acute micro para middot cedil sup1 ordm raquo frac14 frac12 frac34 iquest Agrave
Aacute Acirc Atilde Auml Aring AElig Ccedil Egrave Eacute Ecirc Euml Igrave Iacute Icirc Iuml ETH Ntilde
Ograve Oacute Ocirc Otilde Ouml times Oslash Ugrave Uacute Ucirc Uuml Yacute THORN szlig agrave aacute
acirc atilde auml aring aelig ccedil egrave eacute ecirc euml igrave iacute icirc iuml eth ntilde ograve
oacute ocirc otilde ouml divide oslash ugrave uacute ucirc uuml yacute thorn yuml""".split())
FLAT = re.compile(r"(?is)<table\b(?:(?!<table\b).)*?</table>")
SCRIPT_OK = {"results.htm", "random.htm"}
CELL = re.compile(r"(?is)<td\b[^>]*\bbgcolor=['\"]#([0-9A-Fa-f]{6})['\"][^>]*>((?:(?!<td\b|<table\b|</td>).)*)")
LIGHT_BG = {"FFFFFF", "F9F9F9", "B0B0B0", "AAAAAA", "55FFFF", "55FF55", "FFFF55", "FF55FF", "FF5555", "00AAAA", "00AA00", "5555FF"}
DARK_BG = {"000000", "0000AA", "AA0000", "AA00AA", "555555"}
SKIP = {"gfdl.htm", "ccbysa3.htm"}            # license texts as published

TITLE = re.compile(r"<title>(.*?) - ENCYDOS</title>", re.I | re.S)
TAGS = re.compile(r"<[^>]+>")
FOOT = "\n<hr>\n<p align='center'>"            # 1.0 footer
FOOT11 = "\n<br clear='all'><br>"              # 1.1 footer
NAV11 = ("nav.js'></script></td></tr></table><br>",        # 1.1 with the nav.js box
         "</td></tr></table></td></tr></table><br>")          # 1.1 with a Search link (FIX 46)
RULE = re.compile(r"<table[^>]*><tr><td bgcolor='#[0-9A-Fa-f]{6}'><img src='[^']*x\.gif'[^>]*></td></tr></table>")


def body_of(page):
    """The article part: after the nav bar, before the footer (1.0 and 1.1 layouts)."""
    hits = [(page.find(mark), mark) for mark in NAV11 if page.find(mark) >= 0]
    if hits:
        i, mark = min(hits)
        start = i + len(mark)
    else:
        i = page.find("</table><hr>")
        start = i + len("</table><hr>") if i >= 0 else 0
    j = page.rfind(FOOT11)
    if j < start:
        j = page.rfind(FOOT)
    body = page[start:j if j >= start else len(page)]
    return RULE.sub("", body)        # 1.1 drawn rules are not table rows of the article


def text_of(html):
    t = TAGS.sub(" ", html)
    t = re.sub(r"&nbsp;", " ", t)
    t = re.sub(r"&[a-zA-Z#0-9]+;", "x", t)      # a character code is text (a heading that is only "&Icirc;")
    return re.sub(r"\s+", " ", t).strip()


def style_checks(page, name, found):
    """The checks that apply to every page: palette, scripts, height, character names."""
    n = 0
    for t in re.findall(r"<[a-zA-Z][^>]*>", page):      # inside tags only: not words in addresses or prose
        if t.lower().startswith("<a ") and "style=" not in t.lower():
            continue                                     # a link's href can hold "color=" or "text=" words
        for m in COLOR_ATTR.finditer(t):
            v = (m.group(1) or m.group(2) or "").lstrip("#").upper()
            if v and v not in PALETTE:
                n += 1
    if n:
        found["COLOR"] = n
    n = 0
    for bg, body in CELL.findall(page):
        bg, low = bg.upper(), body.lower()
        if bg in LIGHT_BG and re.search(r"color=['\"]#(?:55ffff|ffff55)", low):
            n += 1
        elif bg in DARK_BG and re.search(r"color=['\"]#000000", low):
            n += 1
    if n:
        found["CONTRAST"] = n
    if name not in SCRIPT_OK and re.search(r"(?i)<script\b", page):
        found["SCRIPT"] = 1
    tall = sum(1 for t in FLAT.findall(page) if len(re.findall(r"(?i)<tr\b", t)) > 1400)
    if tall:
        found["TALL"] = tall
    n = sum(1 for e in re.findall(r"&([A-Za-z][A-Za-z0-9]*);", page) if e not in HTML32)
    n += sum(1 for e in re.findall(r"&#(\d+);", page) if int(e) > 255)
    if n:
        found["ENTITY"] = n


def check_page(page):
    found = defaultdict(int)
    body = body_of(page)
    cat = body.rfind(">Categories")          # the category box is not article text
    cat = body.rfind("<table", 0, cat) if cat >= 0 else -1
    prose = text_of(body[:cat] if cat >= 0 else body)
    if not prose:
        found["EMPTY"] = 1
    elif len(prose) < TINY:
        found["TINY"] = 1
    if "could not be converted for DOS" in page:
        found["NOCONVERT"] = 1
    n = len(re.findall(r"""href=["']#["']""", body))
    if n:
        found["DEADLINK"] = n
    # A row with nothing in any cell. A single blank cell inside a data table
    # (a race not entered, a description nobody wrote) is normal and not counted.
    n = 0
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
        # a row holding only x.gif is a drawn line (FIX 52 heading lines), not an empty row
        if "<table" not in row and "<a " not in row and "x.gif" not in row and not text_of(row):
            n += 1
    if n:
        found["EMPTYROW"] = n
    if re.search(r"Categories</a>:\s*\|", body):
        found["CATPIPE"] = 1
    n = len(re.findall(r"\{\{|\}\}|\{\||\[\[|\]\]|\[edit\]", body))
    if n:
        found["MARKUP"] = n
    return found


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = args[0] if args else "ENCYDOS"
    show = 20
    if "--list" in sys.argv:
        show = int(sys.argv[sys.argv.index("--list") + 1])
    art = os.path.join(root, "art")
    if not os.path.isdir(art):
        print("NOT READY  no art folder in %s" % root)
        return 2

    print("Checking every page in %s (this takes a few minutes)..." % root, flush=True)
    pages = {}          # path -> (title, found)
    by_title = defaultdict(list)
    others = 0
    for d, _sub, files in os.walk(root):          # the other pages get the style checks only
        if os.path.abspath(d).startswith(os.path.abspath(art)):
            continue
        for f in sorted(files):
            if not f.lower().endswith(".htm") or f.lower() in SKIP:
                continue
            p = os.path.join(d, f)
            page = open(p, encoding="ascii", errors="replace").read()
            m = TITLE.search(page)
            found = defaultdict(int)
            style_checks(page, f.lower(), found)
            pages[p] = (m.group(1).strip() if m else f, found)
            others += 1
    for d, _sub, files in os.walk(art):
        for f in sorted(files):
            if not f.lower().endswith(".htm"):
                continue
            p = os.path.join(d, f)
            page = open(p, encoding="ascii", errors="replace").read()
            m = TITLE.search(page)
            title = m.group(1).strip() if m else f
            found = check_page(page)
            style_checks(page, f.lower(), found)
            pages[p] = (title, found)
            if len(pages) % 5000 == 0:
                print("  Checked %d pages..." % len(pages), flush=True)
            by_title[title.lower()].append(p)
    for paths in by_title.values():
        if len(paths) > 1:
            for p in paths:
                pages[p][1]["DUPTITLE"] = 1

    totals = defaultdict(int)       # pages with each problem
    for _t, found in pages.values():
        for k in found:
            totals[k] += 1
    # TINY and DUPTITLE are notes, not faults: 2008 stubs and real same-name
    # articles. They are listed, but they do not make the build NOT READY.
    NOTES = {"TINY", "DUPTITLE", "ENTITY"}
    base = os.path.dirname(os.path.abspath(root))
    known_path = os.path.join(base, "KNOWN.TXT")
    known = set()                    # (tag, relpath)
    if os.path.exists(known_path):
        for line in open(known_path, encoding="ascii", errors="replace"):
            line = line.split("#", 1)[0].strip()
            parts = line.split()
            if len(parts) >= 2:
                known.add((parts[0].upper(), parts[1].replace("\\", "/")))
    rel = {p: os.path.relpath(p, root).replace(os.sep, "/") for p in pages}
    def faults(p):
        return {t for t in pages[p][1] if t not in NOTES and (t, rel[p]) not in known}
    found_pairs = {(t, rel[p]) for p in pages for t in pages[p][1] if t not in NOTES}
    known_hit = known & found_pairs
    known_gone = sorted(known - found_pairs)
    bad = sum(1 for p in pages if faults(p))

    if "--accept" in sys.argv:
        lines = ["# KNOWN.TXT - problems looked at and accepted (enc_check.py --accept)",
                 "# TAG  page  title. Delete a line to make that problem count again."]
        for p in sorted(pages, key=lambda q: rel[q]):
            for t in sorted(t for t in pages[p][1] if t not in NOTES):
                lines.append("%-9s %s  %s" % (t, rel[p], pages[p][0]))
        text = "\n".join(lines) + "\n"
        if "--write" in sys.argv:
            if os.path.exists(known_path):
                bak = os.path.join(base, "KNOWN.BAK")
                open(bak, "w", encoding="ascii").write(open(known_path, encoding="ascii", errors="replace").read())
                print("old list kept as", bak)
            open(known_path, "w", encoding="ascii", errors="replace").write(text)
            print("wrote %s (%d entries)" % (known_path, len(lines) - 2))
        else:
            print(text + "\n(dry run: nothing written. Add --write to save this as %s)" % known_path)
        return 0

    out = ["ENCYDOS CHECK  %s" % root, "%d article pages and %d other pages, %d with something to fix"
           % (len(pages) - others, others, bad), ""]
    for tag, what in CHECKS:
        k = sum(1 for t, _p in known_hit if t == tag)
        out.append("%-9s %6d pages  %s%s" % (tag, totals[tag] - k, what, "  [note]" if tag in NOTES else ""))
    if known:
        out.append("%-9s %6d        accepted in KNOWN.TXT  [known]" % ("KNOWN", len(known_hit)))
    for tag, _what in CHECKS:
        hits = sorted((p for p in pages if tag in pages[p][1] and (tag, rel[p]) not in known),
                      key=lambda p: -pages[p][1][tag])
        if not hits:
            continue
        out += ["", "== %s (first %d of %d)" % (tag, min(show, len(hits)), len(hits))]
        for p in hits[:show]:
            title, found = pages[p]
            n = found[tag]
            out.append("  %s  %s%s" % (os.path.relpath(p, root), title, "  (%d)" % n if n > 1 else ""))
    if known_gone:
        out += ["", "== KNOWN entries no longer found (fixed; can be removed from KNOWN.TXT)"]
        out += ["  %s  %s" % (t, p) for t, p in known_gone]
    verdict = "READY" if not bad else "NOT READY"
    out += ["", verdict]
    report = os.path.join(os.path.dirname(os.path.abspath(root)), "ENC_CHECK.TXT")
    open(report, "w", encoding="ascii", errors="replace").write("\n".join(out) + "\n")
    print("\n".join(out[:len(CHECKS) + 3 + (1 if known else 0)]))
    print("\n%s  (full list in %s)" % (verdict, report))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
