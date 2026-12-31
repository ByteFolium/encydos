"""enc_links.py - read-only link check for a built ENCYDOS folder.

Usage:  python3 -I enc_links.py ENCYDOS

Changes nothing. Reports:
  - the deepest tag nesting on any page (MicroWeb crashes at about 22-24;
    more than 20 is flagged)
  - links inside the disc that lead to a missing file,
    or that leave the disc (like ../../br/index.html)
  - web links damaged by a folder move (like ../http://...)
Web links (http:, https:, mailto:, ...) are counted, not checked.
"""
import os
import re
import sys

LINK = re.compile(r"""\s(?:href|src)\s*=\s*(['"])((?:(?!\1).)*)\1""", re.I | re.S)
SCHEME = re.compile(r'^[a-zA-Z][a-zA-Z0-9+.-]*:')
DAMAGED = re.compile(r'^(?:\.\./|idx/)+[a-zA-Z][a-zA-Z0-9+.-]*:')


DEPTH_MAX = 20
# P and LI end themselves at the next block in old browsers, so they are not counted.
NO_DEPTH = {'br', 'img', 'hr', 'input', 'meta', 'link', 'area', 'base', 'col',
            'param', 'p', 'li'}


TAG = re.compile(r'<(/?)([a-zA-Z][a-zA-Z0-9]*)')


def depth_of(text):
    """Deepest tag nesting on a page (a fast scan, no full HTML parse)."""
    stack, deepest = [], 0
    for m in TAG.finditer(text):
        tag = m.group(2).lower()
        if tag in NO_DEPTH:
            continue
        if not m.group(1):
            stack.append(tag)
            if len(stack) > deepest:
                deepest = len(stack)
        elif tag in stack:
            while stack and stack.pop() != tag:
                pass
    return deepest


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        print(__doc__)
        return 2
    root = sys.argv[1]
    print(f"Checking every page in {root} (this takes a few minutes)...", flush=True)
    disc = os.path.abspath(root)
    pages = inside = web = 0
    broken, damaged = [], []
    deep, worst = [], (0, '')
    for d, _dirs, files in os.walk(root):
        for n in sorted(files):
            if not n.lower().endswith('.htm'):
                continue
            pages += 1
            if pages % 5000 == 0:
                print(f"  Checked {pages} pages...", flush=True)
            path = os.path.join(d, n)
            rel = os.path.relpath(path, root)
            with open(path, encoding='ascii', errors='ignore') as f:
                text = f.read()
            text = re.sub(r'(?is)<script\b.*?</script>', '', text)
            depth = depth_of(text)
            if depth > worst[0]:
                worst = (depth, rel)
            if depth > DEPTH_MAX:
                deep.append((rel, str(depth)))
            for m in LINK.finditer(text):
                t = m.group(2)
                if DAMAGED.match(t):
                    damaged.append((rel, t))
                elif SCHEME.match(t):
                    web += 1
                elif t and not t.startswith('#'):
                    inside += 1
                    target = os.path.abspath(os.path.join(d, t.split('#')[0]))
                    on_disc = os.path.commonpath([disc, target]) == disc
                    if not (on_disc and os.path.exists(target)):
                        broken.append((rel, t))
    print(f"Checked {pages} pages: {inside} links inside the disc, "
          f"{web} web links (not checked).")
    print(f"Deepest tag nesting: {worst[0]} ({worst[1]}); "
          f"MicroWeb needs {DEPTH_MAX} or less.")
    for label, items in (("page(s) nested too deep for MicroWeb", deep),
                         ("damaged web link(s)", damaged),
                         ("link(s) to missing files", broken)):
        if items:
            print(f"PROBLEM: {len(items)} {label}, for example:")
            for page, t in items[:10]:
                print(f"    {page} -> {t}")
    if not broken and not damaged and not deep:
        print("OK: every link on the disc leads to a real file.")
        return 0
    return 1


if __name__ == '__main__':
    sys.exit(main())
