#!/usr/bin/env python3
"""enc_looks.py - one example page per table look (read-only).

Nobody can open 41,000 pages. But the pages are built from a few hundred
table looks (which colors a box uses), so looking at ONE page per look
covers them all. This tool groups every table on the disc by its colors and
writes ENC_LOOKS.TXT: each look, how many pages use it, and one example page.

Looks that are likely to be wrong come first:
  GRAYBODY  most cells of the box are mid gray (#AAAAAA): a gray slab
  MIDLINK   a link with no color of its own on a teal, green or light-blue
            cell (IE3 draws it in its link blue, which barely shows)
  PLAINHEAD a full-width row that is only bold text on a light background
            (a box's section label, like "Release information") left black on
            white instead of the ENCYDOS blue label with cyan text

Usage: python3 -I enc_looks.py ENCYDOS        (nothing is changed)
"""
import os
import re
import sys
from collections import defaultdict

TABLE = re.compile(r'(?is)<table\b[^>]*>(?:(?!<table\b).)*?</table>')   # innermost tables
CELL = re.compile(r"(?is)<t[dh]\b([^>]*)>((?:(?!<t[dh]\b|</t[dh]>).)*)")
BG = re.compile(r"(?i)\bbgcolor=['\"]?#?([0-9A-F]{6})")
MID = {'00AAAA', '00AA00', '5555FF'}
SKIP = {'gfdl.htm', 'ccbysa3.htm'}


def looks_of(text):
    for t in TABLE.finditer(text):
        tb = t.group(0)
        head = BG.search(tb[:tb.find('>') + 1])
        cells = CELL.findall(tb)
        if not cells:
            continue
        colors = []
        midlink = False
        for attrs, body in cells:
            m = BG.search(attrs)
            c = m.group(1).upper() if m else (head.group(1).upper() if head else 'NONE')
            colors.append(c)
            if c in MID and re.search(r"(?i)<a\b(?![^>]*style=)[^>]*\bhref=", body):
                midlink = True
        plainhead = False
        for attrs, body in cells:
            if not re.search(r"(?i)colspan=['\"]?[2-9]", attrs):
                continue
            m = BG.search(attrs)
            c = m.group(1).upper() if m else 'NONE'
            if c not in ('FFFFFF', 'F9F9F9'):    # only a label that HAD a light tint
                continue                         # (a plain title row is fine)
            inner = re.sub(r'(?is)<br\s*/?>|&nbsp;|\s', '', body)
            if re.fullmatch(r'(?is)(?:<big>)?<b>(?:(?!<b>|</b>).)+</b>(?:</big>)?', inner) and '<a' not in inner.lower():
                plainhead = True
                break
        gray = colors.count('AAAAAA') >= max(3, len(colors) // 2)
        sig = ' '.join(sorted(set(colors)))
        flags = ('GRAYBODY ' if gray else '') + ('MIDLINK ' if midlink else '') + ('PLAINHEAD' if plainhead else '')
        yield sig, flags.strip()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    root = args[0] if args else 'ENCYDOS'
    if not os.path.isdir(root):
        print('No folder named', root)
        return 1
    count = defaultdict(set)
    example = {}
    flagged = defaultdict(set)
    n = 0
    print('Checking every page in %s (this takes a few minutes)...' % root, flush=True)
    for d, _, files in os.walk(root):
        for f in files:
            if not f.lower().endswith('.htm') or f.lower() in SKIP:
                continue
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            text = open(p, encoding='latin-1').read()
            n += 1
            for sig, flags in looks_of(text):
                if flags:                       # a flagged table is its own look,
                    sig = flags + ': ' + sig    # so its page count is exact
                count[sig].add(rel)
                example.setdefault(sig, rel)
                if flags:
                    flagged[sig].add(flags)
            if n % 5000 == 0:
                print('  Checked %d pages...' % n, flush=True)
    order = sorted(count, key=lambda s: (not flagged[s], -len(count[s])))
    out = ['ENCYDOS LOOKS  %s' % root,
           '%d pages read, %d table looks, %d flagged' % (n, len(count), sum(1 for s in count if flagged[s])),
           'Open the EXAMPLE page of each look once. Flagged looks first.', '',
           '%-18s %6s  %-40s %s' % ('FLAG', 'PAGES', 'EXAMPLE PAGE', 'CELL COLORS')]
    for s in order:
        out.append('%-18s %6d  %-40s %s' % (' '.join(sorted(flagged[s])) or '-', len(count[s]), example[s], s.split(': ', 1)[-1]))
    report = os.path.join(os.path.dirname(os.path.abspath(root)), 'ENC_LOOKS.TXT')
    open(report, 'w', encoding='ascii', errors='replace').write('\n'.join(out) + '\n')
    for line in out[:4]:
        print(line)
    for line in out[4:30]:
        print(line)
    if len(out) > 30:
        print('... (%d more looks)' % (len(out) - 30))
    print('\n(full list in %s; nothing was changed)' % report)
    return 0


if __name__ == '__main__':
    sys.exit(main())
