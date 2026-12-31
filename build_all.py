# ==============================================================================
# ENCYDOS Build Pipeline
# Copyright (c) 2026 ByteFolium
# 
# Permission to use, copy, modify, and/or distribute this software for any
# purpose with or without fee is hereby granted.
# 
# THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
# REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
# AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
# INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
# LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
# OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
# PERFORMANCE OF THIS SOFTWARE.
#
# ------------------------------------------------------------------------------
# ARCHITECTURE OVERVIEW:
# This script transforms a 2008 MediaWiki static HTML dump into a lightweight,
# 8.3 compliant, pure ASCII archive for browsers from about 1996 on: DOS
# browsers (MicroWeb, Arachne), Windows 95 (Internet Explorer 3) and e-readers.
# 
# It operates in four distinct phases:
#   1. Scanning: Maps long Wikipedia titles to strict 8.3 DOS filenames.
#   2. Redirects: Resolves Wikipedia redirects to their final destination.
#   3. Sanitization: Strips modern CSS/JS/images, fixes layout for VGA, and 
#      converts complex MediaWiki templates into basic HTML tables.
#   4. Indexing: Generates the A-Z navigation, the 2008 calendar, and the 
#      analog "Dice Function" search grid.
# ==============================================================================

import os
import sys
import re
import urllib.parse
import shutil
import hashlib
import html.entities
import unicodedata
from urllib.parse import unquote
from bs4 import BeautifulSoup, Comment, NavigableString
from collections import defaultdict

# --- CONFIGURATION ---
# The source directory containing the raw 2008 HTML dump.
SOURCE_DIR = './simple/articles'
# The output directory where the DOS-compatible archive will be built.
OUTPUT_DIR = './ENCYDOS'
# Set to 1 to include Category: pages, 0 to exclude them.
INCLUDE_CATEGORIES = 1 
# Set to 1 to delete pages that came out empty and turn links to them into plain text.
PRUNE_EMPTY = 1

# Namespaces to completely ignore during the build.
DROP_NAMESPACES = {'User', 'User_talk', 'Talk', 'Template', 'Template_talk', 
                   'Wikipedia', 'Wikipedia_talk', 'Image', 'Image_talk', 
                   'MediaWiki', 'MediaWiki_talk', 'Help', 'Help_talk', 
                   'Special', 'Transwiki', 'Utente', 'WP', 'WT', 'CAT'}
if INCLUDE_CATEGORIES == 0: 
    DROP_NAMESPACES.update({'Category', 'Category_talk'})

# --- THE LOOK (ENCYDOS 1.1: "reference book" with Monobook touches) ---
# White paper, one strong color. Every value is one of the 16 standard DOS (EGA)
# colors, so Arachne never has to dither. On a Kindle the blue reads as dark gray
# and the white text on it stays readable. The build works in the old colors below
# and swaps them in one last pass, so changing the look is these lines.
VERSION = '1.1'
BLUE   = '#0000AA'   # masthead rule, nav strip, table headers, links
LGRAY  = '#AAAAAA'   # thin rules and box borders
DGRAY  = '#555555'   # footer text
TOCBG  = '#F9F9F9'   # FIX 33: the 2005 Wikipedia contents box (LGRAY was too dark to read)
YELLOW = '#FFFF55'   # FIX 39: the current page in the nav strip (bold as well)
CYAN   = '#55FFFF'   # FIX 30: text on blue in series boxes (MicroWeb draws white as gray)
VISIT  = '#AA00AA'   # visited links (old Wikipedia's purple)
HEADER = BLUE        # was #6463FE: table headers, infobox labels (text is already white)
DESK   = '#FFFFFF'   # was #E6E6E6: category box, contents box, notices -> white box
BORDER = LGRAY       # was #666666: box frames
FRAME  = LGRAY       # was #000000: 1px frames around the letter grids and lists
STRIPE = '#B0B0B0'   # FIX 38: zebra stripes; the lightest gray MicroWeb keeps (#C0C0C0 and up turn white)
OLD_COLORS = [(r"(?i)(bgcolor=['\"])#6463FE", HEADER),
              (r"(?i)(bgcolor=['\"])#E6E6E6", DESK),
              (r"(?i)(bordercolor=['\"])#666666", BORDER),
              (r"(?i)(<table[^>]*bgcolor=['\"])#000000", FRAME),
              (r"(?i)(bgcolor=['\"])#DCDCDC", STRIPE),
              # FIX 56: 2008's off-white rows (year boxes and others) are not an
              # EGA color; MicroWeb already turns them white, so say so.
              (r"(?i)(bgcolor=['\"])#F0F0F0", '#FFFFFF'),
              # FIX 31: all light text sits on blue cells (fact boxes, series
              # boxes, nav strip, Dice). MicroWeb draws white text as gray,
              # so it becomes light cyan, which every browser tested shows.
              (r"(?i)(<font[^>]*?\bcolor=['\"])#FFFFFF", CYAN)]
SERIF = "Times New Roman, Times, serif"
SANS  = "Arial, Helvetica, sans-serif"
BODY  = f"<body bgcolor='#FFFFFF' text='#000000' link='{BLUE}' vlink='{VISIT}'>"

# --- LICENSES (ENCYDOS 1.1) ---
# The article text is CC BY-SA 3.0 (and GFDL). Both licenses must travel with the
# copy, so the build copies these two files from the folder this script is in.
LICENSE_FILES = ('gfdl.htm', 'ccbysa3.htm')
SOURCE_SITE = 'simple.wikipedia.org/wiki/'
# A 1x1 transparent GIF: table cells holding it draw the thick and thin rules.
X_GIF = bytes.fromhex('47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b')

# FIX 18: the favicon (an open book with a red ribbon, 16 and 32 pixels),
# stored as a classic 16-color icon so Windows 95 can show it on the CD.
# Kept inside the script so the build needs no extra file.
FAVICON_B64 = (
    'AAABAAIAEBAQAAEABAAoAQAAJgAAACAgEAABAAQA6AIAAE4BAAAoAAAAEAAAACAAAAABAA'
    'QAAAAAAMAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAKoAAAAAqgAAqqoAAAAAqgCqAKoAAFWq'
    'AKqqqgBVVVUA/1VVAFX/VQD//1UAVVX/AP9V/wBV//8A////AAAAAAAAwMAAAAAAAADMwA'
    'D//////8zP//ERERERzMEfERERERHMwREAAAABEMzAAA////APzM/wD///8A/Mz/APd3/w'
    'D8zP8A////APzM/wD3d38A/Mx/AP///wD8zP8A93d/APzMfwD///8A/Mz/AAAAAAAMzAAA'
    'AAAAAAAAAA/9cAAP/HAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAACBgQAA//8AACgAAAAgAAAAQAAAAAEABAAAAAAAgAIAAAAAAAAAAAAAEA'
    'AAAAAAAAAAAAAAqgAAAACqAACqqgAAAACqAKoAqgAAVaoAqqqqAFVVVQD/VVUAVf9VAP//'
    'VQBVVf8A/1X/AFX//wD///8AAAAAAAAAAAAAAMwAzAAAAAAAAAAAAAAAAADMAMwAAAAAAA'
    'AAAAAAAAAAzMzMAAAAAAAAAAAAAAAAAMzMzAAAAP/////////////MzMz/////////////'
    '////zMzM/////xEREREREREREczMzBER//8RERERERERERHMzMwREf8RERERERERERERzM'
    'zMEREREREREREREREREczMzBEREQAAAAAAAAAREQDMzMwAAAAAAAAAAAAAEREAzMzMAAAA'
    'AP///////wAA/8zMzP//AAD///////8AAP/MzMz//wAA////////AAD/zMzM//8AAP////'
    '///wAA/8zMzP//AAD/d3d3//8AAP/MzMz//wAA/3d3d///AAD/zMzM//8AAP///////wAA'
    '/8zMzP//AAD///////8AAP/MzMz//wAA/3d3d3f/AAD/zMzMd/8AAP93d3d3/wAA/8zMzH'
    'f/AAD///////8AAP/MzMz//wAA////////AAD/zMzM//8AAP93d3d3/wAA/8zMzHf/AAD/'
    'd3d3d/8AAP/MzMx3/wAA////////AAD/zMzM//8AAP///////wAA/8zMzP//AAAAAAAAAA'
    'AAAADMzMwAAAAAAAAAAAAAAAAAzMzMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAD///M////zP///8D////A/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAwAPAA8ADwAP//////////w=='
)


# FIX 69: an <h2> keeps its bottom margin inside the table cell, so modern
# browsers and the Kindle left a gap between a heading and its line (2005 and
# today's Wikipedia close it with style sheets). An inline style closes it in
# every browser that reads CSS; Arachne and MicroWeb ignore it (KNOWN item 13)
# and HTML 3.2 browsers simply skip the attribute.
H2_TIGHT = 'margin-bottom:0'

# FIX 70: the largest letter page MicroWeb lays out cleanly (L, 143 KB, loads;
# T, 151 KB, garbles). A letter whose whole list fits shows it on its own page.
ONE_PAGE_KB = 145


def head_line(title, prefix=''):
    """FIX 52/53: a section heading and its thin line in one table (HEADTEST C),
    so the title sits on its line instead of floating above it. A real <h2>,
    so screen readers can jump between sections."""
    return ("<table width='100%' border='0' cellpadding='0' cellspacing='0'><tr><td>"
            f"<h2 style='{H2_TIGHT}'>{title}</h2></td></tr><tr><td bgcolor='{LGRAY}'>"
            f"<img src='{prefix}x.gif' width='1' height='1' alt=''></td></tr></table>")


def rule(color, height, prefix=''):
    """A horizontal line. FIX 16: thin (1px) rules are a plain HR, which is
    one element instead of a table (lighter pages, faster on old browsers).
    Thicker rules stay a table cell so their color is exact."""
    if height <= 1:
        return "<hr noshade size='1'>"
    return (f"<table width='100%' border='0' cellpadding='0' cellspacing='0'><tr>"
            f"<td bgcolor='{color}'><img src='{prefix}x.gif' width='1' height='{height}' alt=''></td></tr></table>")


# FIX 16: a section heading with nothing under it (as in 2008's Xbox 360:
# "Accessories", "Software") is removed, with its contents-box line, and the
# contents numbers are closed up.
SECTION_EMPTY = re.compile(
    r'<p><a name="([^"]+)"></a></p>\s*<h2[^>]*>(?:(?!</h2>).)*</h2>\s*'
    r'(?=<p><a name="[^"]+"></a></p>\s*<h2|<table[^>]*><tr><td[^>]*><font[^>]*><a name="mw-normal-catlinks"|<br clear)',
    re.S)


def unbox_column_lists(page):
    """FIX 20: a one-row table with two or more cells is a column layout
    (a long list split into columns), not a data table: no border."""
    def fix(m):
        tbl = m.group(0)
        if tbl.count('<tr') == 1 and tbl.count('<td') >= 2 and '<table' not in tbl[6:]:
            return re.sub(r'border="1"', 'border="0"', tbl, count=1)
        return tbl
    return re.sub(r'(?s)<table[^>]*>(?:(?!<table).)*?</table>', fix, page)


NAVBOX = re.compile(
    r'(?s)<div>\s*<div>(?P<title>(?:(?!</?div|<table|<p>).){1,200})</div>\s*'
    r'<div align="left">\s*<table[^>]*>(?P<body>(?:(?!<table).)*?)</table>\s*</div>\s*</div>')


def white_links(html, color='#FFFFFF'):
    return re.sub(r'(<a [^>]*>)(.*?)(</a>)', r"\1<font color='%s'>\2</font>\3" % color, html, flags=re.S)


LIGHT_LINK = re.compile(r"""(?i)<a ((?:(?!style=)[^>])*?)>(<font color=['"](#55FFFF|#FFFF55)['"]>)""")


# FIX 68: box section labels that 2008 drew as full-width plain cells with a
# pale tint ("Developer", "Release information" on Windows 3.x, #e8ece4) came
# out black on white, while <th> labels are blue. Same look for both now: a
# full-width cell that had a light background and holds only bold text (no
# link) becomes the ENCYDOS label, blue with cyan text. enc_looks flags the
# same pattern as PLAINHEAD.
_LABEL_CELL = re.compile(r"(?is)<td\b([^>]*\bcolspan=['\"]?[2-9][^>]*)>((?:(?!<td\b|</td>|<table\b).)*)</td>")


def label_cells(page):
    def fix(m):
        attrs, body = m.group(1), m.group(2)
        if not re.search(r"(?i)\bbgcolor=['\"]#(?:FFFFFF|F9F9F9)['\"]", attrs):
            return m.group(0)
        inner = re.sub(r'(?is)<br\s*/?>|&nbsp;|\s', '', body)
        if '<a' in inner.lower() or not re.fullmatch(r'(?is)(?:<big>)?<b>(?:(?!<b>|</b>).)+</b>(?:</big>)?', inner):
            return m.group(0)
        attrs = re.sub(r"(?i)\bbgcolor=['\"]#(?:FFFFFF|F9F9F9)['\"]", f"bgcolor='{BLUE}'", attrs)
        return f"<td{attrs}><font color='{CYAN}'>{body}</font></td>"
    return _LABEL_CELL.sub(fix, page)


def style_light_links(page):
    return LIGHT_LINK.sub(lambda m: f"<a {m.group(1)} style='color:{m.group(3)}'>{m.group(2)}", page)


# FIX 57: century pages list their decades as a table: each row starts with a
# bold decade link ("1890s") and then that decade's years. Give it the Calendar's
# look (blue label cells, white rows, no stripes) instead of 2008's stripes.
_FLAT_TABLE = re.compile(r'(?is)(<table\b[^>]*>)((?:(?!<table\b).)*?)(</table>)')
_ROW_TAG = re.compile(r'(?is)<tr\b[^>]*>(.*?)</tr>')
# FIX 64: the link is optional (21st century: 2050s and later have no article).
_DECADE_CELL = re.compile(r'(?is)^\s*<td\b[^>]*>\s*(<i>)?\s*<b>\s*(<a\b[^>]*>)?\s*(\d{3,4}s)\s*(?:</a>)?\s*</b>\s*(</i>)?\s*</td>')


def calendar_look_decades(page):
    def fix(m):
        rows = _ROW_TAG.findall(m.group(2))
        if len(rows) < 3 or not all(_DECADE_CELL.match(r) for r in rows):
            return m.group(0)
        out = []
        for r in rows:
            c = _DECADE_CELL.match(r)
            close = '</a>' if c.group(2) else ''
            label = (f"<td bgcolor='{BLUE}'>{c.group(1) or ''}<b>{c.group(2) or ''}<font color='{CYAN}'>{c.group(3)}</font>{close}</b>"
                     f"{c.group(4) or ''}</td>")
            rest = re.sub(r"(?i)\s*\bbgcolor=['\"]#[0-9A-F]{6}['\"]", '', r[c.end():])
            rest = re.sub(r'(?i)<td\b', "<td bgcolor='#FFFFFF'", rest)
            out.append('<tr>\n' + label + rest + '</tr>')
        head = re.sub(r"(?i)\bbgcolor=['\"]#[0-9A-F]{6}['\"]", "bgcolor='#FFFFFF'", m.group(1))
        return head + '\n' + '\n'.join(out) + '\n' + m.group(3)
    return _FLAT_TABLE.sub(fix, page)


# FIX 60: every 2008 color onto the ENCYDOS palette (user 2026-12-29: "roll with
# the EGA palette"). F1TEST showed why: on MicroWeb 2008's pale gold (win) and
# pale bronze (3rd) both became the same yellow, so the meaning was lost.
EGA_LIGHT = ['FFFFFF', 'AAAAAA', '55FFFF', '55FF55', 'FFFF55', 'FF55FF', 'FF5555']
EGA_DARK = ['000000', '0000AA', '00AA00', '00AAAA', 'AA0000', 'AA00AA', 'AA5500', '555555', '5555FF']
KEEP = set(EGA_LIGHT) | set(EGA_DARK) | {'B0B0B0', 'F9F9F9'}
# The results key (Formula One and other results tables), picked by hand (F1TEST C).
RESULT_KEY = {'FFFFBF': 'FFFF55',   # win: yellow (the one allowed yellow fill: results cells)
              'DFDFDF': 'AAAAAA',   # 2nd: silver to gray
              'FFDF9F': 'AA5500',   # 3rd: bronze to brown, with yellow text (below)
              'DFFFDF': '55FF55',   # other points
              'CFCFFF': '55FFFF',   # finished, no points
              'EFCFFF': 'FF55FF',   # retired: magenta
              'FFCFCF': 'FF5555',   # did not qualify
              'CC9966': 'AA5500',   # bronze medal (medal tables): the same brown as 3rd place
              'EEDD88': '0000AA'}   # "ed8": the 2008 person infobox title bar (227 pages): infobox blue
NAMED = {'white': 'FFFFFF', 'black': '000000', 'red': 'FF0000', 'blue': '0000FF', 'green': '008000',
         'gray': '808080', 'grey': '808080', 'silver': 'C0C0C0', 'gold': 'FFD700', 'goldenrod': 'DAA520',
         'pink': 'FFC0CB', 'lavender': 'E6E6FA', 'lightgrey': 'D3D3D3', 'lightgray': 'D3D3D3',
         'darkgray': 'A9A9A9', 'darkgrey': 'A9A9A9', 'dimgray': '696969', 'khaki': 'F0E68C',
         'lightgreen': '90EE90', 'lightblue': 'ADD8E6', 'darkblue': '00008B', 'yellowgreen': '9ACD32',
         'yellow': 'FFFF00', 'purple': '800080', 'lime': '00FF00', 'orange': 'FFA500', 'navy': '000080',
         'maroon': '800000', 'teal': '008080', 'aqua': '00FFFF', 'fuchsia': 'FF00FF', 'olive': '808000'}


def _hex_of(v):
    m = re.fullmatch(r'(?i)\s*rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)\s*', v)
    if m:                                            # FIX 62: CSS rgb(171,83,172)
        return ''.join('%02X' % min(255, int(x)) for x in m.groups())
    v = v.strip().lstrip('#')
    if re.fullmatch(r'[0-9A-Fa-f]{6}', v):
        return v.upper()
    if re.fullmatch(r'[0-9A-Fa-f]{3}', v):          # CSS shorthand old browsers misread
        return ''.join(c * 2 for c in v).upper()
    return NAMED.get(v.lower())


def _rgb(h):
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _light(h):
    r, g, b = _rgb(h)
    return 0.299 * r + 0.587 * g + 0.114 * b >= 120     # mid gray (#808080) counts as light: black text stays readable


def _gray(h):
    r, g, b = _rgb(h)
    return max(r, g, b) - min(r, g, b) < 24


def _nearest(h, choices):
    if _gray(h):                                     # grays stay grays
        choices = [c for c in choices if _gray(c)] or choices
    r, g, b = _rgb(h)
    return min(choices, key=lambda c: sum((x - y) ** 2 for x, y in zip(_rgb(c), (r, g, b))))


def ega_background(h):
    if h in KEEP:
        return h
    if h in RESULT_KEY:
        return RESULT_KEY[h]
    if not _light(h):
        return _nearest(h, EGA_DARK)
    r, g, b = _rgb(h)
    if max(r, g, b) - min(r, g, b) >= 64:            # a clearly colored pastel keeps a color, not gray
        return _nearest(h, ['55FFFF', '55FF55', 'FFFF55', 'FF55FF', 'FF5555'])
    return _nearest(h, EGA_LIGHT)                    # near-white tints stay white or gray


def ega_text(h):
    """Text: light text sits on dark cells, so it becomes cyan (MicroWeb grays white);
    dark text keeps a dark EGA color so it stays readable on white."""
    if h in KEEP and h not in ('FFFFFF',):
        return h
    r, g, b = _rgb(h)
    if 0.299 * r + 0.587 * g + 0.114 * b >= 200:     # near-white text: it sits on a dark cell
        return '55FFFF'
    return _nearest(h, EGA_DARK)                     # anything else is text on a light page


_TAG = re.compile(r'<[a-zA-Z][^>]*>')
_BG = re.compile(r"""(?i)\s*\b(bgcolor|bordercolor)(\s*=\s*)(['"]?)(rgb\([^)]*\)|#?[0-9A-Za-z]+)\3""")
_FG = re.compile(r"""(?i)(\s*\bcolor)(\s*=\s*)(['"]?)(rgb\([^)]*\)|#?[0-9A-Za-z]+)\3""")
_STYLE_FG = re.compile(r"(?i)(\bcolor\s*:\s*)(#?[0-9A-Za-z]+)")
_BRONZE_CELL = re.compile(r"(?is)(<td\b[^>]*\bbgcolor=['\"]#AA5500['\"][^>]*>)(.*?)(</td>)")


# FIX 61: a cell that ends up dark but sets no text color would show black text on
# a dark cell. Give it cyan text, links included (with the IE3 style, added later).
_DARK_CELL = re.compile(r"(?is)(<td\b[^>]*\bbgcolor=['\"]#(?:000000|0000AA|AA0000|AA00AA|555555)['\"][^>]*>)(.*?)(</td>)")


def _light_text(m):
    body = m.group(2)
    low = body.lower()
    if not body.strip() or '<table' in low or 'x.gif' in low:
        return m.group(0)
    if 'color=' in low:
        # FIX 63: 2008 templates (the football player box) set their own dark text
        # inside a header cell; on a dark cell that text turns cyan too.
        return m.group(1) + re.sub(r"(?i)(<font\b[^>]*\bcolor=['\"])#(?:000000|0000AA|00AA00|00AAAA|AA0000|AA00AA|AA5500|555555|5555FF)(['\"])",
                                   lambda f: f"{f.group(1)}{CYAN}{f.group(2)}", body) + m.group(3)
    body = re.sub(r'(?is)(<a\b[^>]*>)(.*?)(</a>)', lambda a: f"{a.group(1)}<font color='{CYAN}'>{a.group(2)}</font>{a.group(3)}", body)
    return f"{m.group(1)}<font color='{CYAN}'>{body}</font>{m.group(3)}"


# FIX 62: light text on a light cell (a 2008 box with white text on a pale cell,
# which became cyan): unreadable everywhere, so that text turns black again.
# The middle EGA colors (dark cyan, green, light blue) read better with black text than with cyan.
_LIGHT_CELL = re.compile(r"(?is)(<td\b[^>]*\bbgcolor=['\"]#(?:FFFFFF|F9F9F9|B0B0B0|AAAAAA|55FFFF|55FF55|FFFF55|FF55FF|FF5555|00AAAA|00AA00|5555FF)['\"][^>]*>)((?:(?!<td\b|<table\b).)*?)(</td>)")


def _dark_text(m):
    body = m.group(2)
    if '55ffff' not in body.lower() and 'ffff55' not in body.lower():
        return m.group(0)
    body = re.sub(r"(?i)(<font\b[^>]*\bcolor=['\"])#(?:55FFFF|FFFF55)(['\"])", r"\g<1>#000000\2", body)
    body = re.sub(r"(?i)\s*style='color:#(?:55FFFF|FFFF55)'", '', body)
    return m.group(1) + body + m.group(3)


# FIX 64: a link on a middle color (dark cyan, green, light blue) keeps the
# browser's link blue in IE3 (it ignores <font> inside a link), which barely
# shows. It gets black text, as plain text there already does.
_MID_CELL = re.compile(r"(?is)(<td\b[^>]*\bbgcolor=['\"]#(?:00AAAA|00AA00|5555FF)['\"][^>]*>)((?:(?!<td\b|<table\b).)*?)(</td>)")


def _black_links(m):
    body = re.sub(r"(?is)<a\b(?![^>]*\bstyle=)([^>]*)>(.*?)</a>",
                  lambda a: f"<a style='color:#000000'{a.group(1)}><font color='#000000'>{a.group(2)}</font></a>", m.group(2))
    return m.group(1) + body + m.group(3)


def ega_colors(page):
    def tag(m):
        t = m.group(0)
        if t[:5].lower() == '<body':                 # our own body colors are already right
            return t
        is_table = t[:6].lower() == '<table'
        def bg(n):
            h = _hex_of(n.group(4))
            if h is None:                            # FIX 62: not a color ("rblue"): browsers ignore it, so drop it
                return ''
            c = ega_background(h)
            if is_table and n.group(1).lower() == 'bgcolor' and c not in EGA_LIGHT and c not in ('B0B0B0', 'F9F9F9'):
                c = _nearest(c, EGA_LIGHT)           # FIX 62: a table background sits behind body text: keep it light
            return f" {n.group(1)}{n.group(2)}'#{c}'"
        t = _BG.sub(bg, t)
        if t[:5].lower() == '<font':
            def fg(n):
                h = _hex_of(n.group(4))
                return '' if h is None else f" color{n.group(2)}'#{ega_text(h)}'"
            t = _FG.sub(fg, t)
        if 'style=' in t.lower():
            def sf(n):
                h = _hex_of(n.group(2))
                return n.group(0) if h is None else f"{n.group(1)}#{ega_text(h)}"
            t = _STYLE_FG.sub(sf, t)
        return t
    page = _TAG.sub(tag, page)
    page = _DARK_CELL.sub(_light_text, page)
    page = _LIGHT_CELL.sub(_dark_text, page)
    page = _MID_CELL.sub(_black_links, page)
    # 3rd place: black text on brown is too dark, so its text turns yellow (F1TEST C)
    return _BRONZE_CELL.sub(lambda m: m.group(1) + f"<font color='{YELLOW}'>" + m.group(2) + "</font>" + m.group(3)
                            if 'FFFF55' not in m.group(2).upper() else m.group(0), page)


def color_navboxes(page):
    """FIX 20: series boxes at the bottom of articles ("Tekken": Main Games,
    Main characters...) lost their colors. Give them the fact-box look:
    a centered blue title row and blue label cells, white text."""
    def fix(m):
        title = white_links(m.group('title').strip(), CYAN)
        body = re.sub(r'(<tr>\s*<td)([^>]*)>(.*?)(</td>)',
                      lambda r: f"{r.group(1)}{r.group(2)} bgcolor='{BLUE}'><font color='{CYAN}'>"
                                f"{white_links(r.group(3), CYAN)}</font>{r.group(4)}",
                      m.group('body'), flags=re.S)
        return (f"<table width='100%' bgcolor='#FFFFFF' border='1' bordercolor='{LGRAY}' cellpadding='2' cellspacing='0'>"
                f"<tr><td colspan='2' align='center' bgcolor='{BLUE}'><font color='{CYAN}'>{title}</font></td></tr>"
                f"{body}</table>")
    return NAVBOX.sub(fix, page)


# FIX 32: 2008 family trees (cladograms, like Chordate's "Phylogeny") are
# tables inside tables, one per branch: 40+ tags deep, which crashes MicroWeb.
# Every row is "branch name | everything under it" (the second cell spans two
# rows). Such a tree becomes an indented list: same branches, same links.
_TABLE_TAG = re.compile(r'(?i)<(/?)table\b')


def _is_clade(table):
    rows = table.find_all('tr', recursive=False)
    if not rows:
        return False
    for tr in rows:
        cells = tr.find_all('td', recursive=False)
        if len(cells) != 2 or cells[1].get('rowspan') != '2':
            return False
    return True


def _clade_lines(table, level, out):
    for tr in table.find_all('tr', recursive=False):
        label_td, body_td = tr.find_all('td', recursive=False)
        label = re.sub(r'(?i)<br\s*/?>', '', label_td.decode_contents()).strip()
        if label_td.get_text(strip=True).lower() == 'void':
            label = ''              # an unnamed branch: its children stay at this level
        sub = body_td.find('table')
        if sub is not None and _is_clade(sub):
            if label:
                out.append((level, label))
                _clade_lines(sub, level + 1, out)
            else:
                _clade_lines(sub, level, out)
        else:
            leaf = re.sub(r'(?i)</?p>|<br\s*/?>', '', body_td.decode_contents()).strip()
            if label:
                out.append((level, label))
                if leaf:
                    out.append((level + 1, leaf))
            elif leaf:
                out.append((level, leaf))


def flatten_cladograms(page):
    """Replace each family-tree table with an indented list (see FIX 32)."""
    if 'rowspan="2"' not in page:
        return page
    pieces, pos, i = [], 0, 0
    starts = [m for m in _TABLE_TAG.finditer(page)]
    while i < len(starts):
        m = starts[i]
        if m.group(1) or m.start() < pos:
            i += 1
            continue
        depth, j, end = 0, i, None
        while j < len(starts):          # find this table's own </table>
            depth += -1 if starts[j].group(1) else 1
            if depth == 0:
                end = page.index('>', starts[j].start()) + 1
                break
            j += 1
        if end is None:
            break
        chunk = page[m.start():end]
        table = BeautifulSoup(chunk, 'html.parser').find('table')
        nested = table.find('table') if table is not None else None
        if table is not None and nested is not None and _is_clade(table) and _is_clade(nested):
            lines = []
            _clade_lines(table, 0, lines)
            html_lines = [('&nbsp;' * 4 * lv + '- ' if lv else '') + text for lv, text in lines]
            pieces.append(page[pos:m.start()])
            pieces.append('<p>' + '<br>\n'.join(html_lines) + '</p>\n')
            pos = end
            i = j + 1
        else:
            i += 1
    pieces.append(page[pos:])
    return ''.join(pieces)


def promote_top_headings(page):
    """FIX 36: the contents box numbers sections by position (1, 2, 3...), so a
    section a 2008 editor wrote one level too low (=== instead of ==) still
    shows as "1 Characters" there, but lost its rule and size on the page.
    A heading the box numbers as top level becomes an <h2> like the others;
    the levels under it move up one step as well."""
    top = set(re.findall(r'<a href="#([^"]+)"><span>\d+</span>', page))
    if not top:
        return page
    heads = list(re.finditer(r'(?is)<p><a name="([^"]+)"></a></p>\s*<h([2-6])\b', page))
    if not heads:
        return page
    out, pos, shift = [], 0, 0
    for i, m in enumerate(heads):
        name, level = m.group(1), int(m.group(2))
        if name in top:
            shift = level - 2          # how far this section sits below <h2>
        new_level = max(2, level - shift) if shift > 0 else level
        if new_level == level:
            continue
        end = page.lower().find('</h%d>' % level, m.end())
        if end < 0:
            continue
        open_at = m.end() - 3          # where "<h" + digit of the opening tag starts
        out.append(page[pos:open_at])
        out.append('<h%d' % new_level)
        out.append(page[open_at + 3:end])
        out.append('</h%d>' % new_level)
        pos = end + 5
    out.append(page[pos:])
    return ''.join(out)


# FIX 37: MicroWeb ignores a row's color (<tr bgcolor>) and paints only cell
# colors, so the zebra stripes vanished. Each colored row now also gives its
# color to every cell in it that has none of its own. Rows holding a whole
# table inside them are left alone.
_ROW = re.compile(r"""(?is)<tr\b([^>]*?)\bbgcolor=(['"])(#[0-9A-Fa-f]{6})\2([^>]*)>(.*?)</tr>""")


def color_row_cells(page):
    def fix(m):
        body = m.group(5)
        if '<table' in body.lower():
            return m.group(0)
        color = m.group(3)
        body = re.sub(r"(?i)<td\b(?![^>]*\bbgcolor=)", "<td bgcolor='%s'" % color, body)
        return m.group(0)[:m.start(5) - m.start(0)] + body + '</tr>'
    return _ROW.sub(fix, page)


# FIX 41: the year boxes on year, decade and century pages (Centuries: /
# Decades: / Years:) get the series-box look: blue label cells, cyan text.
# Only cells holding exactly that label shape are touched.
_YB_WORDS = r'(?:Millennia|Millennium|Centuries|Century|Decades|Decade|Years|Year)'
# FIX 56: a label can also be plain text: on a decade page "Years:" is not a
# link (you are already in that decade), and it kept its old off-white cell.
YEARBOX_LABEL = re.compile(
    r'(?is)<td align="right">\s*<small><b>(?:(<a [^>]*>)(' + _YB_WORDS + r')</a>|(' + _YB_WORDS + r')):</b></small>\s*</td>')


def color_year_boxes(page):
    def fix(m):
        if m.group(1):
            label = f'{m.group(1)}<font color="{CYAN}">{m.group(2)}</font></a>'
        else:
            label = f'<font color="{CYAN}">{m.group(3)}</font>'
        return f'<td align="right" bgcolor="{BLUE}"><small><b>{label}<font color="{CYAN}">:</font></b></small></td>'
    return YEARBOX_LABEL.sub(fix, page)


# FIX 42: two more boxes get the label-cell look of the fact and series boxes.
# The month box on day pages ("December: 1 2 3 ...") and the category box at
# the foot of every article: see FIX 43 below. Only these exact shapes change.
MONTHBOX = re.compile(
    r'(?s)<td bgcolor="#FFFFFF"><font color="#000000"><b>'
    r'(January|February|March|April|May|June|July|August|September|October|November|December):\s*</b>')
# FIX 43: the category box instead takes Wikipedia's own gray, like the
# Contents box (#F9F9F9; plain white with its gray border on 16-color DOS).
CATBOX = re.compile(
    r'(?s)<table bgcolor="#FFFFFF"([^>]*)><tr><td bgcolor="#FFFFFF"><font color="#000000"( face="[^"]*")?( size="[^"]*")?>'
    r'<a name="mw-normal-catlinks"></a>(Categor(?:y|ies)):\s*')


def label_cell_boxes(page):
    page = MONTHBOX.sub(
        lambda m: (f'<td bgcolor="{BLUE}" align="right" nowrap><font color="{CYAN}"><b>{m.group(1)}</b></font></td>'
                   f'<td bgcolor="#FFFFFF"><font color="#000000">'), page)
    page = CATBOX.sub(
        lambda m: (f'<table bgcolor="{TOCBG}"{m.group(1)}><tr><td bgcolor="{TOCBG}">'
                   f'<font color="#000000"{m.group(2) or ""}{m.group(3) or ""}>'
                   f'<a name="mw-normal-catlinks"></a><b>{m.group(4)}:</b> '), page)
    # FIX 65: when a maintenance category is dropped its " | " stayed behind
    # ("Formula One Championships |"): no pipe at the end, none doubled.
    page = re.sub(r'(?s)(<a name="mw-normal-catlinks"></a>)(.*?)(</font></td></tr></table>)',
                  lambda m: m.group(1) + re.sub(r'\s*\|\s*$', ' ', re.sub(r'(?:\s*\|\s*){2,}', ' | ', m.group(2))) + m.group(3), page)
    return page


# FIX 45: browsers without JavaScript (Internet Explorer 2, Netscape 1, Mosaic)
# print a script's code as page text ("var P='../';"). The 1990s fix: the code
# sits inside an HTML comment, which those browsers skip and script engines
# ignore. External scripts (src=, nothing inside) are left alone.
_INLINE_SCRIPT = re.compile(r'(?is)(<script\b[^>]*>)(?!\s*<!--)(?!\s*</script>)((?:(?!</script>).)+)(</script>)')


def hide_scripts(page):
    return _INLINE_SCRIPT.sub(lambda m: m.group(1) + '<!--\n' + m.group(2).strip() + '\n// -->' + m.group(3), page)


def drop_empty_sections(page):
    gone = []
    def cut(m):
        gone.append(m.group(1))
        return ''
    page = SECTION_EMPTY.sub(cut, page)
    if not gone:
        return page
    for name in gone:
        page = re.sub(r'(?:<p>)?<a href="#%s">.*?</a>(?:</p>|<br>)\s*' % re.escape(name), '', page, count=1, flags=re.S)
    # renumber the top-level contents entries 1, 2, 3... (sub-entries follow their parent)
    numbers = {}
    def renum(m):
        top, dot, rest = m.group(2).partition('.')
        if top not in numbers:
            numbers[top] = str(len(numbers) + 1)
        return '%s"><span>%s%s%s</span>' % (m.group(1), numbers[top], dot, rest)
    page = re.sub(r'(<a href="#[^"]+)"><span>([\d.]+)</span>', renum, page)
    return page

# --- SEARCH (FIX 8) ---
RANDOM_SAMPLE = 3000     # how many articles random.htm picks from

# (No longer written to the disc: see FIX 46.) nav.js wrote the search box into the nav bar. A visible "Search:" label, no
# text that clears itself on click: screen readers read the label.
NAV_JS = """document.write('<form action="' + P + 'results.htm" method="get" style="margin:0">'
 + '<font size="2" face="Arial, Helvetica, sans-serif" color="#55FFFF">Search: </font>'
 + '<input type="text" name="q" size="14" title="Search article titles">'
 + ' <input type="submit" value="Go"></form>');
"""

# results.htm: partial title match anywhere in the title, titles that START with the
# words first, at most 100 shown, and "did you mean" for typos (from GameTXTs).
# Old-browser JavaScript only: var, indexOf, plain loops.
RESULTS_JS = r"""
function esc(s){return String(s).replace(/&(?![a-zA-Z#0-9]+;)/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function dist(a,b){if(Math.abs(a.length-b.length)>3)return 99;var p=[],c=[],i,j;for(j=0;j<=b.length;j++)p[j]=j;
for(i=1;i<=a.length;i++){c[0]=i;for(j=1;j<=b.length;j++){var x=c[j-1]+1,y=p[j]+1,z=p[j-1]+(a.charAt(i-1)===b.charAt(j-1)?0:1);
c[j]=x<y?(x<z?x:z):(y<z?y:z);}for(j=0;j<=b.length;j++)p[j]=c[j];}return p[b.length];}
var raw=location.search.replace(/^\?/,''),q='',parts=raw.split('&');
for(var i=0;i<parts.length;i++){var kv=parts[i].split('=');if(kv[0]==='q'&&kv.length>1)q=unescape(kv[1].replace(/\+/g,' '));}
q=q.replace(/^\s+|\s+$/g,'');var ql=q.toLowerCase();
if(!q){document.write('<p>Type all or part of a title in the box above.</p>');}
else if(typeof T==='undefined'){document.write('<p>The search list (search.js) is missing.</p>');}
else{var first=[],rest=[];
for(var n=0;n<T.length;n++){var f=T[n].split('|'),k=f.length>2?f[2]:f[0].toLowerCase(),at=k.indexOf(ql);
if(at===0)first.push(f);else if(at>0)rest.push(f);}
var all=first.concat(rest);
document.write('<p><b>'+all.length+'</b> '+(all.length===1?'title matches':'titles match')+' <b>'+esc(q)+'</b>'+(all.length>100?' (showing the first 100; type more to narrow it down)':'')+'.</p>');
for(var m=0;m<all.length&&m<100;m++)document.write('<p><a href="'+all[m][1]+'">'+all[m][0]+'</a></p>');
if(!all.length){var sug=[],md=ql.length<=4?1:2;
for(var s=0;s<T.length&&sug.length<30;s++){var g=T[s].split('|'),w=(g.length>2?g[2]:g[0].toLowerCase()).split(/[^a-z0-9]+/),best=99;
for(var v=0;v<w.length;v++){if(w[v].length<2)continue;var d=dist(ql,w[v]);if(d<best)best=d;}
if(best<=md)sug.push([best,g]);}
sug.sort(function(a,b){return a[0]-b[0];});
if(sug.length){document.write('<p>Did you mean:</p>');for(var t=0;t<sug.length&&t<7;t++)document.write('<p><a href="'+sug[t][1][1]+'">'+sug[t][1][0]+'</a></p>');}
else document.write('<p>Nothing found. Try the <a href="index.htm">A-Z index</a>.</p>');}}
"""

def tidy_markup(s):
    """FIX 10: wiki markup that leaked through as text (applied to each article's HTML).
    - unfilled template slots:  {{{group4}}} ----- {{{group5}}}   -> removed
    - table code left over:     |}  {|                           -> removed
    - hand-typed link brackets:  [[Japanese]], ]]home theater]]   -> plain words
    - entities escaped twice:   &amp;sup1;                        -> ^1 (via the usual swaps)
    """
    s = re.sub(r'\{\{\{[^{}]*\}\}\}', '', s)
    s = re.sub(r'(?:\s*-{3,}\s*){2,}', ' ', s)                 # dash runs left between removed slots
    s = re.sub(r'<p>\s*(?:-{3,}\s*)*</p>', '', s)                 # paragraphs that are only dashes
    s = re.sub(r'(?m)^\s*\|\}\s*', '', s)
    s = re.sub(r'\|\}(?=\s*</)', '', s)
    s = re.sub(r'\{\|', '', s)
    s = re.sub(r'\{\{wikt:[^|{}]*\|([^{}]*?)\}\}', r'\1', s)       # {{wikt:x|words}} -> words
    s = re.sub(r'\{\{wikt:[^|{}]*\|', '', s)                        # same, never closed
    s = re.sub(r'(>[^<>|{}]*?)\|[^<>{}]*?\}\}(?=<)', r'\1', s)       # <td>Bulgaria|y=2008}}</td>
    s = re.sub(r'>\s*Template:[A-Za-z0-9 _-]+\s*<', '>-<', s)          # a cell that is only "Template:Inesc"
    s = re.sub(r'\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]', r'\1', s)  # [[target|words]] -> words
    s = re.sub(r'\[\[|\]\]', '', s)                            # any bracket pair left
    s = re.sub(r'(?<=\w)\[(?=\s|<|$)', '', s)                  # "[[Japanese[]]" leaves "Japanese["
    # FIX 15 (1.1): template calls that leaked through as text in a few dozen pages.
    s = re.sub(r'\{\{\s*cite[^{}]*\}\}', '', s, flags=re.I)                 # {{cite web | url=... }}
    s = re.sub(r'<p>\s*\{[\[{]?\s*(?:stub|commons)[^<]*</p>', '', s, flags=re.I)  # {[stub}}  {{commons|X}
    s = re.sub(r'\{\{?convert\|([\d.,]+)\|([A-Za-z]+)\|[^{}<]*\}\}', r'\1 \2', s)  # {convert|17|km|mi..}} -> 17 km
    s = re.sub(r'\{\{lang-[a-z]+\|([^|{}<]+)\}\}?', r'\1', s)                # {{lang-de|Word}} -> Word
    s = re.sub(r'(https?://[^"\s<{}]+)\}\}', r'\1', s)                        # a URL ending in }}
    s = re.sub(r'\[?\{\{fullurl:[^{}]*\}\}', '', s)                           # navbox "edit" link code
    s = re.sub(r'(<p>\s*\*?\s*)\{\{[A-Za-z][A-Za-z0-9 ]{1,30}\}\}\s*', r'\1', s)  # <p>* {{GovGermany}} <a..
    prev = None
    while prev != s:                                           # &amp;amp;x; -> &x;
        prev = s
        s = re.sub(r'&amp;(#\d+|[a-zA-Z]+);', r'&\1;', s)
    return s

# FIX 13: categories that are Wikipedia's backstage (for editors, not readers).
# A category page with one of these in its name is not built, and links to it are dropped.
BACKSTAGE_CATS = (r'(need to be|cleanup|stub|wikify|maintenance|articles with|complex|redlinks'
                  r'|^users |wikipedia|redirects|templates|proxies|^proposed|^move to'
                  r'|needed|^pages with|navigational boxes)')

# A marker for links to pages this archive does not have; they become plain text.
DEAD = '#ENCYDOS-DEAD'

# --- CHARACTER ENCODING MAPS ---
# Maps Unicode characters to CP437/DOS-compatible HTML entities or ASCII fallbacks.
latin_to_entity = {chr(c): f"&{e};" for c, e in html.entities.codepoint2name.items()}
ascii_swaps = {
    '·': '-', '•': '*', '–': '-', '—': '-', '“': '"', '”': '"', 
    '‘': "'", '’': "'", '×': 'x', '°': '&deg;', '²': '^2', '³': '^3',
    '′': "'", '″': '"', '½': '1/2', '¼': '1/4', '¾': '3/4',
    '\u200b': '', '\u200c': '', '\u200d': '', '\ufeff': '', '\xa0': ' '
}

# FIX 27: HTML 3.2 only knows the Latin-1 names (&eacute; &copy; ...) and
# &amp; &lt; &gt; &quot;. Newer names (&uarr; &bull; &ndash; ...) print as raw
# text in strict DOS browsers, so they become plain ASCII where there is a
# clear equivalent. Anything else is left alone and counted at the end.
HTML32_NAMES = {n for c, n in html.entities.codepoint2name.items() if 160 <= c <= 255} | {'amp', 'lt', 'gt', 'quot'}
HTML4_TO_ASCII = {
    'uarr': '^', 'darr': 'v', 'rarr': '-&gt;', 'larr': '&lt;-', 'harr': '&lt;-&gt;',
    'rArr': '=&gt;', 'lArr': '&lt;=', 'hArr': '&lt;=&gt;',
    'bull': '*', 'hellip': '...', 'ndash': '-', 'mdash': '-', 'minus': '-',
    'lsquo': "'", 'rsquo': "'", 'sbquo': "'", 'ldquo': '"', 'rdquo': '"', 'bdquo': '"',
    'lsaquo': '&lt;', 'rsaquo': '&gt;', 'prime': "'", 'Prime': '"',
    'trade': '(TM)', 'euro': 'EUR', 'le': '&lt;=', 'ge': '&gt;=', 'ne': '!=',
    'asymp': '~', 'sim': '~', 'frasl': '/', 'oline': '-', 'permil': '0/00',
    'dagger': '+', 'Dagger': '++', 'ensp': ' ', 'emsp': ' ', 'thinsp': ' ',
    'zwnj': '', 'zwj': '', 'lrm': '', 'rlm': '', 'infin': 'infinity',
    # FIX 35: Latin letters HTML 3.2 has no name for
    'Scaron': 'S', 'scaron': 's', 'OElig': 'OE', 'oelig': 'oe', 'Yuml': 'Y', 'fnof': 'f',
    'circ': '^', 'tilde': '~',
}
ENTITY_RE = re.compile(r'&(#x[0-9a-fA-F]+|#\d+|[a-zA-Z][a-zA-Z0-9]*);')

def downgrade_entities(page, leftover):
    """Swap HTML 4-only characters for ASCII; count the ones with no swap."""
    def swap(m):
        ref = m.group(1)
        if ref[0] == '#':
            code = int(ref[2:], 16) if ref[1] in 'xX' else int(ref[1:])
            if code < 256:
                return m.group(0)
            name = html.entities.codepoint2name.get(code)
            if name is None:
                leftover[m.group(0)] = leftover.get(m.group(0), 0) + 1
                return m.group(0)
        else:
            name = ref
        if name in HTML32_NAMES:
            return '&' + name + ';'
        if name in HTML4_TO_ASCII:
            return HTML4_TO_ASCII[name]
        key = '&' + name + ';'
        leftover[key] = leftover.get(key, 0) + 1
        return m.group(0)
    return ENTITY_RE.sub(swap, page)

# FIX 35: letters with no HTML name were silently dropped (Dvorak lost its r,
# Lodz its L). Now: take the accent off and keep the plain letter, or the Greek
# letter under it; a few letters that do not split need a hand-made swap.
NO_SPLIT = {'\u0141': 'L', '\u0142': 'l', '\u0110': 'D', '\u0111': 'd', '\u0131': 'i',
            '\u0126': 'H', '\u0127': 'h', '\u0152': 'OE', '\u0153': 'oe'}


def _fallback(char):
    if char in NO_SPLIT:
        return NO_SPLIT[char]
    base = ''.join(c for c in unicodedata.normalize('NFKD', char) if not unicodedata.combining(c))
    out = []
    for c in base:
        if ord(c) < 128: out.append(c)
        elif c in latin_to_entity: out.append(latin_to_entity[c])
    return ''.join(out)


def clean_text(text):
    """Convert Unicode text to strict ASCII, using HTML entities where necessary."""
    new_text = []
    for char in text:
        if char in ascii_swaps: new_text.append(ascii_swaps[char])
        elif ord(char) < 128: new_text.append(char)
        elif ord(char) <= 255 and char in latin_to_entity: new_text.append(latin_to_entity[char])
        elif char in NO_SPLIT: new_text.append(NO_SPLIT[char])
        else:
            plain = _fallback(char)
            new_text.append(plain if plain else latin_to_entity.get(char, ''))
    return "".join(new_text)

def get_dos_name(title, original_filename):
    """
    Generate an 8.3 compliant filename. 
    Format: <4-char-prefix><4-char-hash>.htm (e.g., 'chob2a77.htm')
    """
    clean_title = re.sub(r'[^a-z0-9]', '', title.lower())
    prefix = (clean_title + "xxxx")[:4]
    match = re.search(r'_([0-9a-f]{4})\.html$', original_filename)
    hash_str = match.group(1) if match else hashlib.md5(title.encode('utf-8')).hexdigest()[:4]
    return f"{prefix}{hash_str}.htm"

def remove_matching_text_blocks(root, matcher, container_names):
    """
    Remove matching notice text and its nearest enclosing container.
    Ensures the DOM root is never accidentally destroyed (which causes BS4 crashes).
    """
    matches = list(root.find_all(string=matcher))
    for text_node in matches:
        parent = getattr(text_node, 'parent', None)
        if parent is None:
            continue # Already deleted by a previous match in this loop
        
        container = None
        # Walk up the tree, but stop before reaching the article root
        while parent is not None and parent is not root:
            if parent.name in container_names:
                container = parent
                break
            parent = parent.parent
            
        if container is not None:
            container.decompose()
        else:
            text_node.extract()

def make_nav_bar(current=None, prefix='', title=None, subtitle=None, right=''):
    """
    Masthead plus the blue nav strip, all in ONE table: Arachne adds gaps
    between consecutive tables, so the title, the thick blue rule, the subtitle
    and the nav are rows of the same table.
    """
    items = [
        ('home',     f'{prefix}index.htm',    'Home'),
        ('search',   f'{prefix}results.htm',  'Search'),     # FIX 46: a page, not a script box
        ('calendar', f'{prefix}calendar.htm', 'Calendar'),
        ('dice',     f'{prefix}dice.htm',     'Dice'),
        ('random',   f'{prefix}random.htm',   'Random'),
        ('about',    f'{prefix}about.htm',    'About'),
        ('faq',      f'{prefix}faq.htm',      'FAQ'),
    ]
    rendered = []
    for key, href, label in items:
        if key == current:
            rendered.append(f"<b><font color='{YELLOW}'>{label}</font></b>")   # FIX 39: where you are
        else:
            rendered.append(f"<a href='{href}'><font color='#FFFFFF'>{label}</font></a>")

    html = "<table width='100%' cellpadding='0' cellspacing='0' border='0'>"
    if title:
        if subtitle is None:
            subtitle = 'From ENCYDOS, the offline encyclopedia.'
        size = '7' if current == 'home' else '6'
        html += (f"<tr><td valign='bottom'><font face='{SERIF}' size='{size}'><b>{title}</b></font></td>"
                 f"<td align='right' valign='bottom' nowrap><font face='{SANS}' size='2'>{right}</font></td></tr>"
                 f"<tr><td colspan='2' bgcolor='{BLUE}'><img src='{prefix}x.gif' width='1' height='4' alt=''></td></tr>"
                 f"<tr><td colspan='2'><font face='{SANS}' size='2'><i>{subtitle}</i></font></td></tr>")
    html += (
        f"<tr><td colspan='2' bgcolor='{BLUE}'><table cellpadding='4' cellspacing='0' border='0'><tr><td>"
        f"<font size='2' face='{SANS}'>"
        + " <font color='#FFFFFF'>|</font> ".join(rendered) +
        "</font></td></tr></table></td></tr>"
        # FIX 46: no scripts on ordinary pages. Internet Explorer 3.0 crashes on a
        # script loaded from a file (nav.js), and IE 2 printed the code as text.
        # Search is now its own page (results.htm), reached from the nav strip.
        "</table><br>"
    )
    return html

def page_footer(prefix='', top=True, here=None):
    """Bottom of every non-article page: rule, Home, License.
    FIX 40: on the Home or License page itself, its name is bold text, not a link."""
    def item(key, href, label):
        return f"<b>{label}</b>" if here == key else f"<a href='{prefix}{href}'>{label}</a>"
    links = (["<a href='#top'>Back to top</a>"] if top else []) + [
        item('home', 'index.htm', 'Home'), item('license', 'license.htm', 'License')]
    return ("<br>" + rule(LGRAY, 1, prefix) +
            f"<p align='center'><font size='2' face='{SANS}'>" + " &nbsp;|&nbsp; ".join(links) +
            f"</font><br><font size='1' face='{SANS}' color='{DGRAY}'>ENCYDOS {VERSION} &nbsp;|&nbsp; BYTEFOLIUM</font></p>")

def generate_docs():
    """Generate the static About, FAQ, and Home page documentation."""
    about_content = """
    <p><b>Welcome to ENCYDOS: The Offline Encyclopedia.</b></p>
    <p>ENCYDOS is a static copy of the Simple English Wikipedia as it stood in June 2008: about 31,000 articles, an A-Z index, a calendar of days and a dice-based way to browse.</p>
    <p>It needs no internet connection and nothing to install. Open it in a web browser, new or old, even a lean one on a very old computer, and start reading. The <a href='faq.htm'>FAQ</a> says which browsers work best.</p>
    <p><b>Project Goals:</b></p>
    <p>&bull; Preserve a snapshot of early wiki culture.</p>
    <p>&bull; Show that a hyperlinked encyclopedia needs very little computer.</p>
    <p>&bull; Give a calm, distraction-free reading experience.</p>
    <p><b>About the Name:</b><br>ENCYDOS is said "en-SIGH-doss". The name joins "encyclopedia" and "DOS", the kind of machine it was first built to run on.</p>
    <p><b>Development Note:</b><br>The Python build pipeline that converted this archive was developed in an AI-assisted collaboration. It turns 2008 MediaWiki HTML into pages simple enough for lean and old browsers.</p>
    <hr>
    <p align='center'><font size='1' color='#555555'>
    The build script is &copy; 2026 ByteFolium, released under 0BSD.<br>
    The article text is by the Simple English Wikipedia's contributors, under CC BY-SA 3.0 (also GFDL).
    See <a href='license.htm'>License</a>.
    </font></p>
    """

    faq_content = """
    <p><b>Q: What can I read it on?</b><br>A: Most web browsers from about 1996 on: today's browsers, e-readers, and lean browsers (small browsers made for very old or limited computers). Browsers older than that may show the pages badly. The "See all" letter pages are large, so they may be slow or may not open on older or smaller devices. If the text is too small, use your browser's zoom (often Ctrl and +) or your reader's text-size setting.</p>
    <p><b>Q: Is everything in it correct and up to date?</b><br>A: No. The articles were written by volunteers and show the world as it was in June 2008. Prices, leaders, records and science may have changed since, and some articles contain mistakes. ENCYDOS is for reading and learning. It is not medical, legal, money or safety advice.</p>
    <p><b>Q: Does it go online?</b><br>A: No. Everything is on the disc or in the folder, and nothing is sent anywhere. A few links point to other websites; those open only if you click them while connected to the internet, and many of those sites no longer exist.</p>
    <p><b>Q: Can I copy it and share it?</b><br>A: Yes. Copy the whole ENCYDOS folder to a CD, USB stick or other drive, and open <b>index.htm</b>. You may share it freely. If you change the articles, say so, keep the license pages with it, and share your version under the same license. See <a href='license.htm'>License</a>.</p>
    <p><b>Q: Why are there no images?</b><br>A: The original 2008 HTML copy did not include the image files. Image tags, empty picture boxes and leftover captions were removed so that no page shows broken boxes.</p>
    <p><b>Q: Why are some characters missing or replaced?</b><br>A: So that the oldest machines can show every page, the text uses only the most basic characters. Western European accents are kept (like &eacute;). Other accented letters keep their plain letter, so some names lose an accent. Most other writing systems, such as Japanese, could not be shown and were removed.</p>
    <p><b>Q: Why are the filenames so strange?</b><br>A: Every article has a short name of 8 letters plus a 3-letter ending, so it works on old file systems and on CDs. The A-Z index matches the names to the titles.</p>
    <p><b>Q: How do I search?</b><br>A: Click <b>Search</b> in the blue bar at the top. It finds titles even from part of a word. Some older browsers cannot run it; if nothing appears, or you see a script error, use the <b>Dice</b> page, which picks a letter with two 6-sided dice, or browse the A-Z index. On a fast computer, a letter's "See all" page also lets you use your browser's own Find.</p>
    <p><b>Q: Why don't some words link anywhere?</b><br>A: This copy includes articles and categories only. Links to pages that are not in it, such as user and talk pages, were turned into plain text. Links to other websites are kept as they were in 2008, so many now point to sites that no longer exist.</p>
    <p><b>Q: What is the license?</b><br>A: The text in this June 2008 copy is available under CC BY-SA 3.0 and also under the GNU Free Documentation License (GFDL). Every article names its source page, where the full list of authors is kept. See <a href='license.htm'>License</a>.</p>
    """

    license_content = f"""
    <p><font face='{SERIF}' size='3'>ENCYDOS has two parts, and they are under different licenses.</font></p>
    <p><b>The articles.</b> The text comes from the Simple English Wikipedia as it stood in June 2008,
    written by its volunteer contributors. It is available under the
    <a href='ccbysa3.htm'>Creative Commons Attribution-ShareAlike 3.0 Unported License</a> (CC BY-SA 3.0),
    and also under the <a href='gfdl.htm'>GNU Free Documentation License</a> (GFDL).
    You may copy, share and change it, as long as you credit the authors and share
    your version under the same license.</p>
    <p><b>Who wrote each article.</b> The bottom of every article names its source page
    on {SOURCE_SITE[:-6]}. That page's history lists every author. The names shown on the
    page are the ones the 2008 copy listed.</p>
    <p><b>What ENCYDOS changed.</b> The articles were converted to plain, simple HTML
    that opens in old and new browsers alike. Images, editor notices, maintenance categories, links to pages
    that are not in this copy, and broken wiki markup were removed, and the colors were changed.
    The words of the articles were not rewritten.</p>
    <p><b>The build script.</b> The program that made ENCYDOS (build_all.py) is
    &copy; 2026 ByteFolium, released under 0BSD. That license covers the script only, not the articles.</p>
    <p>ENCYDOS is not made or endorsed by the Wikimedia Foundation or the article authors.</p>
    """

    def build(title, current, content, here=None):
        return (
            f"<html><head><title>{title} - ENCYDOS</title></head>{BODY}\n"
            "<a name='top'></a>\n"
            f"{make_nav_bar(current=current, title=title, subtitle='ENCYDOS, the offline encyclopedia')}"
            f"{content}\n"
            f"{page_footer(here=here)}\n"
            "</body></html>"
        )

    with open(os.path.join(OUTPUT_DIR, 'about.htm'), 'w', encoding='ascii') as f:
        f.write(build("About", 'about', about_content))
    with open(os.path.join(OUTPUT_DIR, 'faq.htm'), 'w', encoding='ascii') as f:
        f.write(build("FAQ", 'faq', faq_content))
    with open(os.path.join(OUTPUT_DIR, 'license.htm'), 'w', encoding='ascii') as f:
        f.write(build("License", None, license_content, here='license'))

def main():
    # LICENSES: stop now, not after an hour of building, if they are missing.
    here = os.path.dirname(os.path.abspath(__file__))
    missing = [n for n in LICENSE_FILES if not os.path.exists(os.path.join(here, n))]
    if missing:
        print("STOP: these license files must sit next to the build script:", ', '.join(missing))
        print("They come in ENCYDOS_LICENSES.zip. Nothing was changed.")
        sys.exit(1)
    # FIX 58: never delete a finished build without asking. The old folder is
    # renamed to ENCYDOS_OLD (instant, nothing lost); an ENCYDOS_OLD already there
    # is never deleted by this script: it stops and says so. --yes skips the
    # question for unattended runs, but still only renames.
    if os.path.exists(OUTPUT_DIR):
        old = OUTPUT_DIR.rstrip('/\\') + '_OLD'
        if os.path.exists(old):
            print(f"STOP: {OUTPUT_DIR} and {old} both exist.")
            print(f"Move or delete {old} yourself (it is your previous build), then run again. Nothing was changed.")
            sys.exit(1)
        if '--yes' not in sys.argv:
            if not sys.stdin.isatty():
                print(f"STOP: {OUTPUT_DIR} already exists and there is no one to ask. "
                      "Run again with --yes to rename it to " + old + ". Nothing was changed.")
                sys.exit(1)
            answer = input(f"{OUTPUT_DIR} already exists. Rename it to {old} and build a new one? [y/N] ")
            if answer.strip().lower() not in ('y', 'yes'):
                print("Stopped. Nothing was changed.")
                sys.exit(0)
        os.rename(OUTPUT_DIR, old)
        print(f"Your previous build is now {old}. Delete it yourself once the new one checks out.")
    os.makedirs(os.path.join(OUTPUT_DIR, 'art'), exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, 'x.gif'), 'wb') as f:
        f.write(X_GIF)
    import base64
    with open(os.path.join(OUTPUT_DIR, 'favicon.ico'), 'wb') as f:
        f.write(base64.b64decode(FAVICON_B64))
    for n in LICENSE_FILES:
        shutil.copyfile(os.path.join(here, n), os.path.join(OUTPUT_DIR, n))
    
    file_map = {}
    title_to_dos = {}
    empty_pages = set()
    
    # === PHASE 1: SCANNING & FILENAME MAPPING ===
    print("Phase 1: Scanning source files and mapping 8.3 filenames...")
    used_paths = set()      # FIX 19: two titles must never share a file
    clashes = 0
    for root, dirs, files in os.walk(SOURCE_DIR):
        dirs.sort()                         # same order on every machine, so
        for file in sorted(files):          # clash fixes always land the same way
            if not file.endswith('.html'): continue
            title = re.sub(r'(_[0-9a-f]{4})?\.html$', '', file).replace('~', ':')
            if title.split(':')[0] in DROP_NAMESPACES: continue
            
            # Drop read-only maintenance category pages entirely
            if title.startswith('Category:'):
                clean_title = title[len('Category:'):].replace('_', ' ')   # FIX 13b: match the name only
                if re.search(BACKSTAGE_CATS, clean_title, re.I):
                    continue
            
            dos_name = get_dos_name(title, file)
            letters = re.sub(r'[^a-z]', '', title.lower()) + "xxx"
            rel_dir = os.path.join('art', letters[0], letters[1], letters[2])
            
            orig_path = os.path.join(root, file)
            dos_path = os.path.join(rel_dir, dos_name)
            # FIX 19: the 2008 dump's 4-character hashes repeat, and every
            # "Category:" title shares one folder and one prefix, so two pages
            # could get the same name and the second overwrote the first.
            # On a clash, try other hashes of the title until a free name is found.
            k = 0
            while dos_path.lower() in used_paths:
                k += 1
                h = hashlib.md5(f"{title}#{k}".encode('utf-8')).hexdigest()[:4]
                dos_name = dos_name[:4] + h + '.htm'
                dos_path = os.path.join(rel_dir, dos_name)
            if k:
                clashes += 1
            used_paths.add(dos_path.lower())
            
            file_map[orig_path] = (dos_path, title)
            title_to_dos[title] = dos_path

    print(f"Mapped {len(file_map)} files ({clashes} name clashes given new names).")

    # === PHASE 2: REDIRECT RESOLUTION ===
    print("Phase 2: Resolving redirects...")
    redirects = {}
    for orig_path, (dos_path, title) in file_map.items():
        if os.path.getsize(orig_path) < 1000:
            with open(orig_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                match = re.search(r'url=\.\./\.\./\.\./\.\./articles/[^"/]+/[^"/]+/[^"/]+/([^"]+\.html)', content)
                # FIX 1b: the href fallback only counts on a page with no article area.
                # A short real article that merely links somewhere is not a redirect.
                if not match and 'bodyContent' not in content and 'firstHeading' not in content:
                    match = re.search(r'href="\.\./\.\./\.\./\.\./articles/[^"/]+/[^"/]+/[^"/]+/([^"]+\.html)"', content)
                if match:
                    target_title = re.sub(r'(_[0-9a-f]{4})?\.html$', '', match.group(1)).replace('~', ':')
                    if target_title in title_to_dos:
                        redirects[title] = title_to_dos[target_title]

    # === PHASE 3: SANITIZATION & FORMATTING ===
    print("Phase 3: Sanitizing HTML and fixing layout for old browsers...")
    count = 0
    for orig_path, (dos_path, title) in file_map.items():
        # FIX 1: a redirect is not an article. Links to it already go to its target,
        # so building it only made an empty page that also showed in the index.
        if title in redirects:
            continue
        with open(orig_path, 'r', encoding='utf-8', errors='ignore') as f:
            soup = BeautifulSoup(f.read(), 'lxml')

        # Extract page title
        h1 = soup.find('h1', class_='firstHeading')
        page_title = clean_text(h1.get_text(strip=True)) if h1 else clean_text(title)

        # Extract metadata (last modified and contributors)
        last_modified = ""
        credits_line = ""
        credits_li = soup.find('li', id='f-credits') or soup.find('li', id='f-lastmod')
        if credits_li:
            # FIX 19: get_text(strip=True) glued linked names together
            # ("SieBotandRTG"); keep the spaces, then tidy them.
            raw = clean_text(credits_li.get_text(' ', strip=True))
            raw = re.sub(r'\s+', ' ', raw)
            raw = re.sub(r'\s+([.,])', r'\1', raw)
            if ' by ' in raw:
                date_part, rest = raw.split(' by ', 1)
                last_modified = date_part.strip()
                # the last editor counts as an author too
                last_editor = rest.split('. Based on work by ', 1)[0]
                last_editor = re.sub(r'^Wikipedia (anonymous )?user\(?s?\)?\s*', '', last_editor).strip(' .')
                if '. Based on work by ' not in rest and last_editor:
                    credits_line = last_editor
                if '. Based on work by ' in rest:
                    _, contributors_part = rest.split('. Based on work by ', 1)
                    contributors_part = contributors_part.strip()
                    contributors_part = re.sub(r'^Wikipedia user\(s\)\s*', '', contributors_part)
                    contributors_part = re.sub(r'\s+of the Simple English Wikipedia\.?$', '', contributors_part)
                    contributors_part = re.sub(r'\.$', '', contributors_part)
                    names = re.split(r',\s*|\s+and\s+', contributors_part)
                    names = [n.strip() for n in names if n.strip()]
                    if last_editor and last_editor not in names:
                        names.insert(0, last_editor)
                    if len(names) > 10:
                        credits_line = f"{', '.join(names[:10])} and {len(names) - 10} others"
                    else:
                        credits_line = ', '.join(names)
            else:
                last_modified = raw

        content_div = soup.find('div', id='bodyContent') or soup.find('div', id='content')
        if content_div is not None:
                # FIX 65: a picture that was never uploaded shows in 2008 as a link to
                # the upload page with the file name as text ("Image:Flag of US.svg",
                # F1 results headers). Pictures are removed, so its name goes too.
                for a in content_div.find_all('a', href=re.compile(r'Special(?:%7E|~|:)Upload', re.I)):
                    if a.get_text(strip=True).lower().startswith(('image:', 'file:')):
                        a.decompose()

        if not content_div:
            empty_pages.add(title)          # FIX 2: no article area at all
        if content_div:
            # Remove old MediaWiki skin elements
            for element_id in ('siteSub', 'jump-to-nav'):
                for node in list(content_div.find_all(id=element_id)):
                    node.decompose()
            # Remove empty subtitle containers (like "From Wikipedia, the free encyclopedia")
            for element_id in ('contentSub', 'contentSub2'):
                for node in list(content_div.find_all(id=element_id)):
                    if not node.get_text(" ", strip=True):
                        node.decompose()
        
        # Setup document shell
        nav_bar = make_nav_bar(prefix='../../../../', title=page_title)
        clean_html = f"<html><head><title>{page_title} - ENCYDOS</title></head>{BODY}<a name='top'></a>{nav_bar}"
        
        if content_div:
            # --- 1. MEDIA REMOVAL ---
            for tag in content_div.find_all(['script', 'style', 'link', 'img']): tag.decompose()
            # Strip ALL superscripts (citations, audio links, etc.)
            for sup in content_div.find_all('sup'):
                sup.decompose()

            # Strip empty spans and isolated commas that were used for formatting
            for span in content_div.find_all('span'):
                if not span.get_text(strip=True) or span.get_text(strip=True) == ',':
                    span.decompose()
            
            # Strip standard image captions
            for cap in content_div.find_all(['td', 'div'], class_=re.compile(r'(thumbcaption|image_caption|infobox-caption|infobox-image)')):
                cap.decompose()

            # Strip orphaned captions in infobox cells that used to hold images
            for td in content_div.find_all('td'):
                if td.find('a', class_='image') or td.find('a', title=re.compile(r'\.(jpg|png|gif|svg)$', re.I)):
                    for small in td.find_all('small'):
                        small.decompose()
                    for text_node in list(td.find_all(string=True)):
                        if re.match(r'^\s*(View|Map|Location|Image|Picture) of [A-Z]', str(text_node)):
                            text_node.extract()
            
            # FIX 12: "X within Y" captions left in a cell whose map was removed
            for td in content_div.find_all('td'):
                divs = td.find_all('div', recursive=False)
                if divs and all(not d.get_text(strip=True) for d in divs):
                    for small in td.find_all('small', recursive=False):
                        small.decompose()
                    for d in divs:
                        d.decompose()
                    if not td.get_text(strip=True) and not td.find(['a', 'table']):
                        tr = td.find_parent('tr')
                        if tr is not None and not tr.get_text(strip=True):
                            tr.decompose()

            # Clean up empty "Location" headers left behind by removed maps
            for td in content_div.find_all(['td', 'th']):
                if td.get_text(strip=True) in ('Location', 'Map'):
                    tr = td.find_parent('tr')
                    if tr:
                        next_tr = tr.find_next_sibling('tr')
                        if next_tr and not next_tr.get_text(strip=True):
                            next_tr.decompose()
                            tr.decompose()
            
            # Clean up consecutive <br> tags left by removed images
            for br_tag in content_div.find_all('br'):
                if br_tag.get('clear'):
                    br_tag.decompose()
                if br_tag.next_sibling and br_tag.next_sibling.name == 'br':
                    br_tag.decompose()
                elif br_tag.previous_sibling and br_tag.previous_sibling.name == 'br':
                    br_tag.decompose()
                    
            for ambox in content_div.find_all(['table', 'div'], class_='ambox'):
                ambox.decompose()

            # Remove infobox media cells (posters, images, covers) and their captions
            for td in content_div.find_all('td'):
                if not hasattr(td, 'attrs') or td.attrs is None:
                    continue
                if td.get('colspan') == '2':
                    text = td.get_text(strip=True).lower()
                    if ('image:' in text or 
                        'poster' in text or 
                        'screenshot' in text or 
                        'dvd cover' in text or 
                        'movie poster' in text):
                        td.decompose()

            # --- 2. BOILERPLATE & MAINTENANCE REMOVAL ---
            for noart in content_div.find_all(['div', 'table'], class_='noarticletext'):
                noart.decompose()
            for noart_text in content_div.find_all(string=re.compile(r'Wikipedia does not yet have an article with this name')):
                parent = noart_text.find_parent(['div', 'table'])
                if parent: parent.decompose()

            for complex_text in content_div.find_all(string=re.compile(r'may not be easy for everybody to understand')):
                parent = complex_text.find_parent(['table', 'div'])
                if parent: parent.decompose()
            
            remove_matching_text_blocks(
                content_div, lambda t: t and "This short article" in t, ('div', 'table', 'p')
            )
            
            for stub_div in content_div.find_all(['div', 'table'], class_=re.compile(r'(notice|metadata|stub)')):
                if 'stub' in stub_div.get('class', []) or 'short article' in stub_div.get_text():
                    stub_div.decompose()

            remove_matching_text_blocks(
                content_div, re.compile(r'(scheduled or expected future events|This article or section)'), ('table', 'div')
            )
            remove_matching_text_blocks(
                content_div, re.compile(r'Wikimedia Commons has media related'), ('table', 'div')
            )
            # FIX 14: editor notices written as plain boxes
            remove_matching_text_blocks(
                content_div,
                re.compile(r'(needs to be cleaned up|needs to be wikified|needs more sources'
                           r'|may need to be rewritten|does not cite any|is not neutral)', re.I),
                ('table', 'div')
            )
            # FIX 11: the "too many red links" maintenance box
            remove_matching_text_blocks(
                content_div, re.compile(r'has too many red links'), ('table', 'div')
            )
            remove_matching_text_blocks(
                content_div, re.compile(r'You\s+can\s+help(?:\s+Wikipedia)?\s+by'), ('div', 'table', 'p')
            )
            # Absolutely bulletproof spoiler removal (catches tags inside text)
            for container in content_div.find_all(['div', 'table', 'p']):
                if 'Spoiler warning' in container.get_text():
                    # Only decompose if it's a short notice, not a massive article
                    if len(container.get_text()) < 200:
                        container.decompose()

            # Handle stubs that wrap the "help" and "adding to it" links in multiple text nodes
            stub_candidates = []
            for container in list(content_div.find_all(['div', 'table', 'p'])):
                txt = container.get_text()
                if 'This section is a stub' in txt and 'adding to it' in txt:
                    stub_candidates.append(container)
            for cand in stub_candidates:
                if not any('This section is a stub' in c.get_text() for c in cand.find_all(['div', 'table', 'p'])):
                    if cand.parent is not None:
                        cand.decompose()

            for thumb in content_div.find_all(class_='thumb'): thumb.decompose()
            for comment in content_div.find_all(string=lambda text: isinstance(text, Comment)): comment.extract()
            for edit_link in content_div.find_all(class_=['editsection', 'mw-editsection']): edit_link.decompose()

            # --- 3. CALENDAR ARTICLE HANDLING ---
            day_match = re.match(r'^(January|February|March|April|May|June|July|August|September|October|November|December)_(\d+)$', title)
            calendar_table = content_div.find('table', id='calendar')
            if calendar_table:
                is_day_article = bool(day_match) and 1 <= int(day_match.group(2)) <= 31
                if is_day_article:
                    month_name = day_match.group(1)
                    month_table = None
                    for inner_table in calendar_table.find_all('table'):
                        header = inner_table.find('th')
                        if header and month_name in header.get_text():
                            month_table = inner_table
                            break
                    day_links = []
                    if month_table:
                        for a in month_table.find_all('a'):
                            txt = a.get_text(strip=True)
                            if txt.isdigit() and 1 <= int(txt) <= 31:
                                day_links.append(a.extract())
                    calendar_table.decompose()
                    if day_links:
                        nav_table = soup.new_tag('table')
                        nav_table['border'] = '1'
                        nav_table['bordercolor'] = '#666666'
                        nav_table['bgcolor'] = '#E6E6E6'
                        nav_table['cellpadding'] = '3'
                        nav_table['cellspacing'] = '0'
                        
                        nav_tr = soup.new_tag('tr')
                        nav_td = soup.new_tag('td')
                        nav_td['bgcolor'] = '#E6E6E6'
                        
                        nav_font = soup.new_tag('font')
                        nav_font['color'] = '#000000'
                        nav_b = soup.new_tag('b')
                        nav_b.string = f'{month_name}: '
                        nav_font.append(nav_b)
                        
                        for i, link in enumerate(day_links):
                            nav_font.append(link)
                            if i < len(day_links) - 1:
                                nav_font.append(' ')
                                
                        nav_td.append(nav_font)
                        nav_tr.append(nav_td)
                        nav_table.append(nav_tr)
                        
                        site_sub = content_div.find('h3', id='siteSub')
                        if site_sub:
                            site_sub.insert_after(nav_table)
                            nav_table.insert_after(soup.new_tag('br'))
                        else:
                            content_div.insert(0, nav_table)
                            content_div.insert(1, soup.new_tag('br'))
                else:
                    calendar_table.decompose()

            # --- 4. ANCHOR INJECTION ---
            seen_anchors = set()
            for el in content_div.find_all(attrs={'id': True}):
                anchor_name = el.get('id')
                if not anchor_name or anchor_name in seen_anchors:
                    continue
                if el.name == 'a' and el.get('name') == anchor_name:
                    seen_anchors.add(anchor_name)
                    continue
                if anchor_name in ('toc', 'bodyContent', 'content', 'catlinks', 'globalWrapper'):
                    continue
                seen_anchors.add(anchor_name)
                anchor = soup.new_tag('a')
                anchor['name'] = anchor_name
                el.insert_before(anchor)

            # --- 5. HATNOTE & NOTICE STYLING ---
            for notice in content_div.find_all(['div', 'table', 'p'], class_=re.compile(r'(hatnote|dablink|rellink|notice)')):
                new_table = soup.new_tag('table')
                new_table['border'] = '1'
                new_table['bordercolor'] = '#666666'
                new_table['bgcolor'] = '#E6E6E6'
                new_table['cellpadding'] = '4'
                new_table['cellspacing'] = '0'
                
                tr = soup.new_tag('tr')
                td = soup.new_tag('td')
                td['bgcolor'] = '#E6E6E6'
                
                font_tag = soup.new_tag('font')
                font_tag['size'] = '2'
                font_tag['face'] = 'Arial, Helvetica, sans-serif'
                font_tag['color'] = '#000000'
                
                for child in list(notice.contents):
                    font_tag.append(child.extract())
                    
                td.append(font_tag)
                tr.append(td)
                new_table.append(tr)
                
                # Check parent to avoid invalid <table> inside <p> nesting
                if notice.parent.name in ('p', 'span', 'font'):
                    notice.unwrap()
                    content_div.insert(0, new_table)
                else:
                    notice.replace_with(new_table)

            # --- 6. TABLE HEADER & COLOR CONVERSION ---
            for th in content_div.find_all('th'):
                for a in th.find_all('a'): a.unwrap()
                th.name = 'td'
                
                font_tag = soup.new_tag('font')
                font_tag['color'] = '#FFFFFF'
                b = soup.new_tag('b')
                for child in list(th.contents):
                    b.append(child.extract())
                font_tag.append(b)
                th.append(font_tag)
                
                th['bgcolor'] = '#6463FE'
                
                style = th.get('style', '') or ''
                if 'text-align:center' in style.replace(' ', '') or 'text-align: center' in style:
                    th['align'] = 'center'
                elif 'text-align:right' in style.replace(' ', '') or 'text-align: right' in style:
                    th['align'] = 'right'

            # Unwrap offline coordinate links
            for a in content_div.find_all('a', href=re.compile(r'geohack|tools\.wikimedia')):
                a.unwrap()

            # --- COORDINATE HANDLING ---
            coords = content_div.find(id='coordinates') or content_div.find(class_='geo')
            if coords:
                coord_text = coords.get_text(strip=True)
                coord_text = re.sub(r'(?:Coordinates:\s*)+', '', coord_text, flags=re.I).strip()
                coord_text = re.sub(r'\s*/\s*', ' / ', coord_text)
                
                # Check if we are inside an Infobox cell (td/th)
                if coords.find_parent(['td', 'th']):
                    # Just replace the span with pure text. No new tables.
                    coords.replace_with(NavigableString(coord_text))
                else:
                    # Standalone coordinates: create the grey pod
                    new_table = soup.new_tag('table')
                    new_table['border'] = '1'
                    new_table['bordercolor'] = '#666666'
                    new_table['bgcolor'] = '#E6E6E6'
                    new_table['cellpadding'] = '4'
                    new_table['cellspacing'] = '0'
                    
                    tr = soup.new_tag('tr')
                    td = soup.new_tag('td')
                    td['bgcolor'] = '#E6E6E6'
                    
                    font_tag = soup.new_tag('font')
                    font_tag['size'] = '2'
                    font_tag['face'] = 'Arial, Helvetica, sans-serif'
                    font_tag['color'] = '#000000'
                    font_tag.string = f"Coordinates: {coord_text}"
                    
                    td.append(font_tag)
                    tr.append(td)
                    new_table.append(tr)
                    coords.replace_with(new_table)

            # Handle non-th headers with background colors
            for td in content_div.find_all('td'):
                style = td.get('style', '') or ''
                bgcolor = td.get('bgcolor', '') or ''
                has_header_bg = bool(
                    bgcolor.upper() in ('#6463FE', '#CCCCFF') or
                    re.search(r'background[^;]*:\s*#(?:6463FE|CCCCFF)', style, re.I)
                )
                if has_header_bg:
                    td['bgcolor'] = '#6463FE'
                    for a in td.find_all('a'): a.unwrap()
                    if not td.find('font', color='#FFFFFF'):
                        font_tag = soup.new_tag('font')
                        font_tag['color'] = '#FFFFFF'
                        for child in list(td.contents):
                            font_tag.append(child.extract())
                        td.append(font_tag)

            # Convert single-character category headers
            for td in content_div.find_all('td'):
                text = td.get_text(strip=True)
                if len(text) == 1 and text.isalpha() and td.find('a'):
                    td['bgcolor'] = '#6463FE'
                    for a in td.find_all('a'): a.unwrap()
                    if not td.find('font', color='#FFFFFF'):
                        font_tag = soup.new_tag('font')
                        font_tag['color'] = '#FFFFFF'
                        b = soup.new_tag('b')
                        for child in list(td.contents):
                            b.append(child.extract())
                        font_tag.append(b)
                        td.append(font_tag)

            # --- 7. CATEGORY LINKS BOX ---
            catlinks = content_div.find('div', id='catlinks')
            if catlinks:
                # Unwrap any nested divs/p tags so they don't break the grey table
                for p in catlinks.find_all(['div', 'p', 'span']):
                    p.unwrap()
                
                for hidden in catlinks.find_all(class_='mw-hidden-catlinks'):
                    hidden.decompose()
                for hidden_text in catlinks.find_all(string=re.compile(r'Hidden categor')):
                    hidden_text.extract()

                # Strip out the visible maintenance links, but keep real categories
                maintenance_regex = re.compile(BACKSTAGE_CATS, re.I)
                for a in catlinks.find_all('a'):
                    if maintenance_regex.search(a.get_text()):
                        a.decompose()
                
                # Clean up pipes safely (keep one pipe, just fix the spacing)
                for text_node in list(catlinks.find_all(string=True)):
                    if isinstance(text_node, NavigableString):
                        s = str(text_node)
                        s = re.sub(r'\s*\|\s*', ' | ', s) # Normalize to " | "
                        s = re.sub(r'(\s*\|\s*)+', ' | ', s) # Collapse double pipes
                        if s != str(text_node):
                            text_node.replace_with(NavigableString(s))
                            
                new_table = soup.new_tag('table')
                new_table['border'] = '1'
                new_table['bordercolor'] = '#666666'
                new_table['bgcolor'] = '#E6E6E6'
                new_table['cellpadding'] = '4'
                new_table['cellspacing'] = '0'
                
                tr = soup.new_tag('tr')
                td = soup.new_tag('td')
                td['bgcolor'] = '#E6E6E6'
                
                font_tag = soup.new_tag('font')
                font_tag['size'] = '2'
                font_tag['face'] = 'Arial, Helvetica, sans-serif'
                font_tag['color'] = '#000000'
                
                for child in list(catlinks.contents):
                    font_tag.append(child.extract())
                    
                td.append(font_tag)
                tr.append(td)
                new_table.append(tr)
                catlinks.replace_with(new_table)

            # --- 8. NAVBOX REFORMATTING ---
            for navbox in content_div.find_all('table', class_='navbox'):
                for junk in navbox.find_all('a', title=re.compile(r'(View this template|Discussion about this template|You can edit this template)')):
                    junk.decompose()
                for span in navbox.find_all('span'):
                    if span.get_text(strip=True) in ('•', 'v', 'd', 'e', '·', '|'):
                        span.decompose()
                for noprint in navbox.find_all(class_='noprint'):
                    noprint.decompose()
                
                navbox['border'] = '1'
                navbox['bordercolor'] = '#666666'
                navbox['cellpadding'] = '4'
                navbox['cellspacing'] = '0'
                navbox['bgcolor'] = '#FFFFFF'
                if 'width' in navbox.attrs: del navbox['width']
                if 'style' in navbox.attrs: del navbox['style']
                for div in navbox.find_all('div'): div.unwrap()

                for td in navbox.find_all('td'):
                    if 'bgcolor' in td.attrs:
                        td['bgcolor'] = '#6463FE'
                        for font in td.find_all('font'):
                            font['color'] = '#FFFFFF'
                
                for td in navbox.find_all('td'):
                    if td.get('bgcolor') != '#6463FE':
                        td['bgcolor'] = '#FFFFFF'
                        if not td.find('font', color='#000000'):
                            font_tag = soup.new_tag('font')
                            font_tag['color'] = '#000000'
                            for child in list(td.contents):
                                font_tag.append(child.extract())
                            td.append(font_tag)

                rows = navbox.find_all('tr', recursive=False)
                if rows:
                    last_row = rows[-1]
                    cells = last_row.find_all('td', recursive=False)
                    if len(cells) == 1 and cells[0].get('colspan'):
                        link_count = len(cells[0].find_all('a'))
                        text = cells[0].get_text(strip=True)
                        if link_count == 1 and len(text) < 40:
                            last_row.decompose()

            # --- 9. TOC STYLING ---
            # FIX 64: only the real contents box. 2008 station boxes ("Station
            # Navigation") also use id='toc'; on a page with no contents box the
            # first of them was styled as one and lost all its colors (Pakenham).
            toc = None
            for cand in content_div.find_all(id='toc'):
                if 'toc' in (cand.get('class') or []) or cand.find(id='toctitle'):
                    toc = cand
                    break
            if toc:
                toc['border'] = '1'
                toc['bordercolor'] = '#666666'
                toc['bgcolor'] = TOCBG          # FIX 33: Wikipedia's own #F9F9F9 (white on 16-color DOS)
                toc['cellpadding'] = '2'
                toc['cellspacing'] = '0'
                if 'width' in toc.attrs: del toc['width']
                for td in toc.find_all('td'):
                    td['bgcolor'] = TOCBG
                toctoggle = toc.find(class_='toctoggle')
                if toctoggle: toctoggle.decompose()
                # FIX 28: the box title is bold text, not a section heading
                # (as in Monobook). As an <h2> it got a rule, and a rule
                # stretches the box to the full page width.
                for head in toc.find_all(['h1', 'h2', 'h3']):
                    head.name = 'b'
                    head.attrs = {}
                    head.insert_after(soup.new_tag('br'))
                # FIX 29: one line per entry, no blank line between them
                # (a <p> per entry doubled the height of the box)
                for li in toc.find_all('li'):
                    link = li.find('a', recursive=False)
                    if link:
                        link.insert_after(soup.new_tag('br'))   # before any sub-list
                    else:
                        li.append(soup.new_tag('br'))
                    li.unwrap()
                for lst in toc.find_all(['ul', 'ol']):
                    lst.unwrap()
                for div in toc.find_all('div'): div.unwrap()

            # --- 10. ZEBRA STRIPES ---
            for table in content_div.find_all('table'):
                if table is toc: continue
                # FIX 64: in 2008 the infobox and wikitable style sheet painted these
                # boxes #F9F9F9 over any bgcolor (the station boxes say #0066FF but
                # showed pale gray). Do the same, so the box reads as white, not gray.
                if (set(table.get('class') or []) & {'infobox', 'wikitable'}) and table.get('bgcolor'):
                    table['bgcolor'] = TOCBG
                if table.get('id') == 'toc' and 'infobox' not in (table.get('class') or []):
                    continue
                if 'infobox' in (table.get('class') or []): continue
                if 'navbox' in (table.get('class') or []): continue
                data_rows = []
                for tr in table.find_all('tr'):
                    if tr.find_parent('table') is not table: continue
                    cells = tr.find_all(['td', 'th'], recursive=False)
                    if not cells: continue
                    if tr.get('bgcolor') == '#6463FE' or any(cell.get('bgcolor') == '#6463FE' for cell in cells): continue
                    data_rows.append(tr)
                
                if len(data_rows) < 4: continue
                for i, tr in enumerate(data_rows):
                    tr['bgcolor'] = '#DCDCDC' if i % 2 == 0 else '#FFFFFF'

            # --- 10b. PRESERVE LIST BULLETS ---
            for list_tag in content_div.find_all(['ul', 'ol']):
                # Skip the Table of Contents (it has its own numbering)
                if toc is not None and (list_tag is toc or list_tag.find_parent(lambda t: t is toc)):
                    continue
                    
                if list_tag.name == 'ol':
                    for i, li in enumerate(list_tag.find_all('li', recursive=False), 1):
                        li.insert(0, NavigableString(f'{i}. '))
                else:
                    # FIX 66: only a FLAT list in a table cell gets one line per item
                    # (FIX 64). A nested one (Organism's tree of life) keeps <p> items:
                    # nested <span>s stacked 21 tags deep, past MicroWeb's 20.
                    flat = (list_tag.find_parent(['td', 'th']) is not None and list_tag.find(['ul', 'ol']) is None
                            and list_tag.find_parent('li') is None)
                    for li in list_tag.find_all('li', recursive=False):
                        li.insert(0, NavigableString('* '))
                        if flat:
                            li['data-encflat'] = '1'

            # --- 11. ATTRIBUTE & TEXT CLEANUP ---
            for tag in content_div.find_all(True):
                for child in tag.children:
                    if isinstance(child, str): child.replace_with(clean_text(child))
                
                new_attrs = {}
                if tag.name in ('table', 'td', 'th'):
                    if 'width' in tag.attrs: del tag.attrs['width']
                    if 'height' in tag.attrs: del tag.attrs['height']
                    if 'style' in tag.attrs:
                        new_style = re.sub(r'\b(?:width|height|float|clear|white-space)\s*:\s*[^;]+;?', '', tag['style'])
                        if new_style.strip(' ;'):
                            tag['style'] = new_style
                        else:
                            del tag['style']
                if tag.name == 'a':
                    if 'name' in tag.attrs: new_attrs['name'] = tag['name']
                    elif 'id' in tag.attrs: new_attrs['name'] = tag['id']
                
                if tag.name == 'font':
                    if 'color' in tag.attrs: new_attrs['color'] = tag['color']
                    if 'size' in tag.attrs: new_attrs['size'] = tag['size']
                    if 'face' in tag.attrs: new_attrs['face'] = tag['face']
                
                # Convert structural tags to DOS-friendly equivalents
                if tag.name in ('ul', 'ol', 'dl'): tag.name = 'div'
                if tag.name in ('li', 'dt', 'dd'):
                    # FIX 64: inside a table cell (infobox lists) a <p> per item put a
                    # blank line between items; there each item is one line instead.
                    if tag.name == 'li' and tag.get('data-encflat'):
                        tag.name = 'span'
                        tag.append(soup.new_tag('br'))
                    else:
                        tag.name = 'p'
                if tag.name == 'pre': tag.name = 'p'
                
                bgcolor = tag.get('bgcolor')
                if not bgcolor and 'style' in tag.attrs:
                    match = re.search(r'background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})', tag['style'])
                    if match: bgcolor = match.group(1)
                
                if bgcolor and tag.name in ('td', 'tr', 'table'):
                    new_attrs['bgcolor'] = bgcolor
                
                if 'href' in tag.attrs:
                    href = unquote(tag['href'])
                    href = re.sub(r'^http://simple\.wikipedia\.org\.\./\.\./\.\./\.\./', '../../../../', href)
                    
                    # Preserve the #section anchor
                    fragment = ""
                    if '#' in href:
                        href, fragment = href.split('#', 1)
                        fragment = '#' + fragment

                    match = re.search(r'articles/[^"]*?/([^"/]+\.html)', href)
                    if match:
                        link_title = re.sub(r'(_[0-9a-f]{4})?\.html$', '', match.group(1)).replace('~', ':')
                        if link_title in redirects: href = f"../../../../{redirects[link_title]}"
                        elif link_title in title_to_dos: href = f"../../../../{title_to_dos[link_title]}"
                        else: href, fragment = DEAD, ""     # FIX 3: no such page here
                    new_attrs['href'] = href + fragment
                
                if 'colspan' in tag.attrs: new_attrs['colspan'] = tag['colspan']
                if 'rowspan' in tag.attrs: new_attrs['rowspan'] = tag['rowspan']
                if 'align' in tag.attrs: new_attrs['align'] = tag['align']
                if 'valign' in tag.attrs: new_attrs['valign'] = tag['valign']

                tag.attrs = new_attrs
            
            # FIX 3: a link to a page this archive does not have becomes plain text
            for a in content_div.find_all('a', href=DEAD):
                a.unwrap()

            # --- 12. TABLE DEFAULTS & EMPTY ROW REMOVAL ---
            for tr in content_div.find_all('tr'):
                cells = tr.find_all(['td', 'th'], recursive=False)
                if not cells and not tr.get_text(strip=True):
                    tr.decompose()          # FIX 4: a row left with no cells at all
                    continue
                if cells and all(not c.get_text(strip=True) and not c.find('a') and not c.find('table') for c in cells):
                    tr.decompose()
                    continue
                # FIX 4: a label with an empty value (a removed flag or image)
                if (len(cells) == 2 and cells[0].get('bgcolor') == '#6463FE'
                        and not cells[1].get_text(strip=True) and not cells[1].find('table')):
                    tr.decompose()
            
            for table in content_div.find_all('table'):
                if 'cellpadding' not in table.attrs: table['cellpadding'] = '2'
                if 'cellspacing' not in table.attrs: table['cellspacing'] = '0'
                if 'border' not in table.attrs: table['border'] = '1'
                if 'bordercolor' not in table.attrs: table['bordercolor'] = '#666666'
                if 'bgcolor' not in table.attrs: table['bgcolor'] = '#FFFFFF'
            
            for weird_tag in content_div.find_all(['template', 'svg', 'math']):
                weird_tag.decompose()

            # --- 13. ESCAPED MARKUP & LEAKED ATTRIBUTE STRIPPING ---
            garbage_wrappers = []
            for tag in content_div.find_all(['span', 'div']):
                html_repr = str(tag)
                if ('&lt;span class=' in html_repr or '&lt;div style=' in html_repr or '&lt;cite ' in html_repr):
                    garbage_wrappers.append(tag)
            for tag in garbage_wrappers:
                if tag.parent is not None: tag.decompose()

            for text_node in list(content_div.find_all(string=True)):
                if not isinstance(text_node, NavigableString): continue
                s = str(text_node)
                new_s = re.sub(r'^(?:\s*(?:colspan|rowspan|style|class|align|valign|width|height)="[^"]*")+', '', s)
                if new_s != s: text_node.replace_with(NavigableString(new_s))

            for text_node in list(content_div.find_all(string=True)):
                if not isinstance(text_node, NavigableString): continue
                s = str(text_node)
                if not re.match(r'\s*\{\|\s*class=', s): continue
                new_s = re.sub(r'\{\|.*?(?=\|\}|\Z)', '', s, flags=re.DOTALL)
                if new_s != s: text_node.replace_with(NavigableString(new_s))

            for text_node in list(content_div.find_all(string=True)):
                if not isinstance(text_node, NavigableString): continue
                s = str(text_node)
                new_s = re.sub(r'</?[a-zA-Z][^<>]{0,300}?>', '', s)
                new_s = re.sub(r'&lt;/?[a-zA-Z][^<>]{0,300}?&gt;', '', new_s)
                if new_s != s: text_node.replace_with(NavigableString(new_s))

            # --- 14. FINAL PRE-FLIGHT CLEANUP ---
            remove_matching_text_blocks(
                content_div, re.compile(r'(The title of this article is wrong|that this article is completely)'), ('div', 'table', 'p')
            )

            for child in list(content_div.children):
                if isinstance(child, NavigableString) and child.strip():
                    new_p = soup.new_tag('p')
                    new_p.append(child.extract())
                    content_div.append(new_p)

            for comment in content_div.find_all(string=lambda text: isinstance(text, Comment)):
                comment.extract()

            # --- 15. EMPTY PAGE CHECK ---
            # FIX 2b: the category box alone is not an article
            body_text = content_div.get_text(strip=True)
            for box in content_div.find_all('table'):
                box_text = box.get_text(strip=True)
                if box_text.startswith('Categories'):
                    body_text = body_text.replace(box_text, '', 1)
            if not body_text.strip():
                empty_pages.add(title)
                empty_notice = soup.new_tag('p')
                empty_notice['align'] = 'center'
                empty_notice.string = "[ This article's content could not be converted for DOS. It likely consisted entirely of images or complex templates. ]"
                content_div.append(empty_notice)

            # === SERIALIZATION ===
            try:
                content_str = ''.join(str(c) for c in content_div.contents)
            except TypeError as exc:
                raise RuntimeError(
                    f"Serialization failed: {orig_path}; tag_name={content_div.name!r}; "
                    f"decomposed={getattr(content_div, 'decomposed', 'unknown')}"
                ) from exc

            # Normalize XHTML <br/> to <br> BEFORE whitespace cleanup
            content_str = re.sub(r'<br\s*/?>', '<br>', content_str, flags=re.I)

            # Post-serialization formatting fixes
            content_str = re.sub(r'</td>\s*<tr', '</td></tr><tr', content_str)
            # FIX 6: strip leading blanks and EMPTY paragraphs only, never the first <p>
            content_str = re.sub(r'^(\s|<br>|<p>\s*</p>)+', '', content_str, flags=re.I)
            content_str = re.sub(r'<(p|div)>(\s|&nbsp;|<br>)*</\1>', '', content_str)
            content_str = re.sub(r'(<br>\s*){2,}', '<br>', content_str)
            content_str = tidy_markup(content_str)          # FIX 10
            content_str = re.sub(r'&amp;(#\d+|[a-zA-Z]+);', r'&\1;', content_str)
            content_str = content_str.replace('&sup1;', '^1').replace('&sup2;', '^2').replace('&sup3;', '^3')
            content_str = content_str.replace('&frac12;', '1/2').replace('&frac14;', '1/4').replace('&frac34;', '3/4')
            content_str = content_str.replace('&prime;', "'").replace('&Prime;', '"')
            content_str = content_str.replace('&ndash;', '-').replace('&mdash;', '-').replace('&middot;', '-')
            
            # FIX 5: no stray pipe right after "Categories:"
            content_str = re.sub(r'(Categories(?:</a>)?:)\s*\|\s*', r'\1 ', content_str)

            # Universal language template cleanup
            content_str = re.sub(r'\([^,)]+?:\s*,\s*([^)]+)\)', r'(\1)', content_str)
            content_str = re.sub(r'\(\s*,\s*([^)]+)\)', r'(\1)', content_str)
            content_str = re.sub(r'\([^,)]+?:\s*\)', '', content_str)
            content_str = re.sub(r'\(\s*\)', '', content_str)
            content_str = re.sub(r'\?\)', ')', content_str)
            
            clean_html += content_str
        
        # Footer (1.1): page links, then attribution as CC BY-SA asks:
        # authors (source page + its history), the license, and what was changed.
        up = '../../../../'
        src = SOURCE_SITE + urllib.parse.quote(title.replace(' ', '_'), safe=":_()',-.!")
        clean_html += "\n<br clear='all'><br>" + rule(LGRAY, 1, up)
        clean_html += (
            f"<p align='center'><font size='2' face='{SANS}'>"
            "<a href='#top'>Back to top</a> &nbsp;|&nbsp; "
            f"<a href='{up}index.htm'>Home</a></font></p>\n"
        )
        clean_html += rule(LGRAY, 1, up)
        credit = []
        if last_modified:
            credit.append(f"{last_modified}.".replace('..', '.'))
        if credits_line:
            credit.append(f"Contributors: {credits_line}.")
        credit.append(f"Source: {src} (its history lists all authors).")
        credit.append("Reformatted for ENCYDOS: images, editor notices and missing links removed.")
        credit.append(f"Text available under <a href='{up}ccbysa3.htm'>CC BY-SA 3.0</a> "
                      f"and the <a href='{up}gfdl.htm'>GFDL</a>. <a href='{up}license.htm'>License details</a>.")
        clean_html += (f"<p><font size='1' face='{SANS}' color='{DGRAY}'>" + "<br>".join(credit) +
                       f"<br>ENCYDOS {VERSION} &nbsp;|&nbsp; BYTEFOLIUM</font></p>\n")
        clean_html += "</body></html>"
        clean_html = clean_html.replace('<br/>', '<br>').replace('<br />', '<br>')

        # Write file
        out_path = os.path.join(OUTPUT_DIR, dos_path)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, 'w', encoding='ascii', errors='ignore') as f:
            f.write(clean_html)
            
        count += 1
        if count % 10000 == 0: print(f"  Sanitized {count} files...")

    # === PHASE 3b: PRUNE EMPTY PAGES (FIX 7) ===
    # Pages with nothing to read are deleted, and every link to them becomes plain text,
    # so no click in the archive lands on an empty page.
    if PRUNE_EMPTY and empty_pages:
        print(f"Phase 3b: Pruning {len(empty_pages)} empty pages...")
        dead_paths = {title_to_dos[t].replace(os.sep, '/') for t in empty_pages if t in title_to_dos}
        for p in dead_paths:
            full = os.path.join(OUTPUT_DIR, p)
            if os.path.exists(full):
                os.remove(full)
        link = re.compile(r'<a href="\.\./\.\./\.\./\.\./([^"#]+)(?:#[^"]*)?">(.*?)</a>', re.S)
        def unlink(m):
            return m.group(2) if m.group(1) in dead_paths else m.group(0)
        for d, _sub, files in os.walk(os.path.join(OUTPUT_DIR, 'art')):
            for name in files:
                full = os.path.join(d, name)
                with open(full, 'r', encoding='ascii', errors='ignore') as f:
                    page = f.read()
                new = link.sub(unlink, page)
                if new != page:
                    with open(full, 'w', encoding='ascii', errors='ignore') as f:
                        f.write(new)

    # === PHASE 4: INDEX GENERATION ===
    print("Phase 4: Generating A-Z, Calendar, and Dice Indexes...")
    index_tree = defaultdict(lambda: defaultdict(list))
    for orig_path, (dos_path, title) in file_map.items():
        if title in empty_pages or title in redirects:      # FIX 1 and 7
            continue
        safe_title = clean_text(title).replace('_', ' ')     # FIX 9: titles read with spaces
        stripped = title
        while stripped:
            c = unicodedata.normalize('NFKD', stripped[0]).encode('ASCII', 'ignore').decode('ASCII')
            if c and c[0].isalnum():
                break
            stripped = stripped[1:]
        if not stripped: continue

        first_char = stripped[0]
        first_ascii = unicodedata.normalize('NFKD', first_char).encode('ASCII', 'ignore').decode('ASCII')
        if not first_ascii or not first_ascii[0].isalnum(): continue
        if first_ascii[0].isdigit(): first_ascii = '0-9'
        else: first_ascii = first_ascii[0].upper()

        first_two_raw = unicodedata.normalize('NFKD', stripped[:2]).encode('ASCII', 'ignore').decode('ASCII')
        if len(first_two_raw) >= 2 and first_two_raw[1].isalnum(): second = first_two_raw.capitalize()
        elif first_ascii == '0-9': second = '0-'
        else: second = first_ascii + '-'

        index_tree[first_ascii][second].append((safe_title, dos_path))

    letters = sorted([k for k in index_tree.keys() if len(k) == 1 or k == '0-9'])

    # 4b. Calendar Index
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    days_in_month = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

    with open(os.path.join(OUTPUT_DIR, 'calendar.htm'), 'w', encoding='ascii') as f:
        f.write(f"<html><head><title>Calendar - ENCYDOS</title></head>{BODY}")
        f.write("<a name='top'></a>")
        f.write(make_nav_bar(current='calendar', title='Calendar', subtitle='Every day of the year, as the 2008 encyclopedia saw it.'))
        # FIX 41: one table, a row per month: the month in a blue label cell
        # (cyan text, like the fact and series boxes), its days on white.
        f.write(f"<table border='1' bordercolor='{LGRAY}' bgcolor='#FFFFFF' cellpadding='4' cellspacing='0'>\n")
        for m_idx, month in enumerate(months):
            f.write(f"<tr><td bgcolor='{BLUE}' align='right' valign='top' nowrap>"
                    f"<font size='2' face='{SANS}' color='{CYAN}'><b>{month}</b></font></td>"
                    f"<td bgcolor='#FFFFFF'><font size='2' face='{SANS}' color='#000000'>")
            for d in range(1, days_in_month[m_idx] + 1):
                day_key = f"{month}_{d}"
                day_path = redirects.get(day_key) or (None if day_key in empty_pages else title_to_dos.get(day_key))
                if day_path:        # FIX 1: follow a redirect; skip a pruned page
                    f.write(f"<a href='{day_path}'>{d}</a> ")
                else:
                    f.write(f"{d} ")
            f.write("</font></td></tr>\n")
        f.write("</table>\n")
        f.write(page_footer())
        f.write("</body></html>")

    # 4c. Main Home Page (1.1: masthead, letter grid, wander links)
    # 1.1: category pages are lists, not articles, so they are counted apart
    shown = [t for t in title_to_dos if t not in redirects and t not in empty_pages]
    n_cats = sum(1 for t in shown if t.startswith('Category:'))
    n_articles = len(shown) - n_cats
    with open(os.path.join(OUTPUT_DIR, 'index.htm'), 'w', encoding='ascii') as f:
        f.write(f"<html><head><title>ENCYDOS</title></head>{BODY}")
        f.write("<a name='top'></a>")
        f.write(make_nav_bar(current='home', title='ENCYDOS',
                             subtitle='The offline encyclopedia: Simple English Wikipedia, June 2008',
                             right=f'Version {VERSION}'))
        f.write(f"<p><font face='{SERIF}' size='3'>{n_articles:,} articles and {n_cats:,} category pages in plain HTML.</font></p>")
        f.write(f"<p><font face='{SANS}' size='2'><b>Please note:</b> these articles describe the world as it was "
                "in June 2008. Some facts have changed since. See the <a href='faq.htm'>FAQ</a>.</font></p>")
        f.write(head_line('Pick a letter') + "<br>")   # FIX 53: same heading look as the articles
        f.write(f"<table border='0' cellspacing='0' cellpadding='1' width='100%'><tr><td bgcolor='{LGRAY}'>"
                "<table border='0' cellspacing='1' cellpadding='4' width='100%'>")
        for i in range(0, len(letters), 9):
            f.write("<tr>")
            for letter in letters[i:i+9]:
                f.write(f"<td bgcolor='#FFFFFF' align='center' width='11%'><font face='{SERIF}' size='4'>"
                        f"<b><a href='idx_{letter}.htm'>{letter}</a></b></font></td>")
            f.write("</tr>")
        f.write("</table></td></tr></table><br>")
        f.write(head_line('Wander') + "<br>")
        f.write(f"<font size='2' face='{SANS}'><a href='random.htm'>Random article</a> &nbsp;|&nbsp; "
                "<a href='dice.htm'>Roll the dice</a> &nbsp;|&nbsp; <a href='calendar.htm'>Calendar</a></font>")
        f.write(page_footer(top=False, here='home'))
        f.write("</body></html>")

    # 4d. Dice Function
    with open(os.path.join(OUTPUT_DIR, 'dice.htm'), 'w', encoding='ascii') as f:
        f.write(f"<html><head><title>Dice Function - ENCYDOS</title></head>{BODY}")
        f.write("<a name='top'></a>")
        f.write(make_nav_bar(current='dice', title='Dice', subtitle='The analog search: two dice pick a page.'))
        f.write("<p>Some older browsers can't run JavaScript, which the Search page needs. So ENCYDOS also has an analog search: "
                "roll two ordinary 6-sided dice (2d6), and they pick where you start reading.</p>")
        # FIX 55: the steps are real section headings, like the rest of the disc
        f.write(head_line('Step 1: Find your starting letter'))
        f.write("<p>Roll the dice. Your first die is the <b>ROW</b>, and your second die is the <b>COLUMN</b>. "
                "Find the square where they meet on the grid below and click it.</p>")
        
        grid = [
            ['A', 'B', 'C', 'D', 'E', 'F'],
            ['G', 'H', 'I', 'J', 'K', 'L'],
            ['M', 'N', 'O', 'P', 'Q', 'R'],
            ['S', 'T', 'U', 'V', 'W', 'X'],
            ['Y', 'Z', '0', '1', '2', '3'],
            ['4', '5', '6', '7', '8', '9']
        ]
        
        f.write("<table border='0' cellspacing='1' cellpadding='4' bgcolor='#000000' width='100%'>")
        f.write("<tr><td bgcolor='#FFFFFF'></td>")
        for col in range(1, 7):
            f.write(f"<td align='center' bgcolor='#6463FE'><font color='#FFFFFF'><b>Col {col}</b></font></td>")
        f.write("</tr>")
        
        for row_idx, row in enumerate(grid):
            f.write("<tr>")
            f.write(f"<td align='center' bgcolor='#6463FE'><font color='#FFFFFF'><b>Row {row_idx + 1}</b></font></td>")
            for cell in row:
                if cell:
                    if cell.isdigit(): link = "idx_0-9.htm"
                    else: link = f"idx_{cell}.htm"
                    f.write(f"<td align='center' bgcolor='#E6E6E6'><font size='+1'><a href='{link}'>[ {cell} ]</a></font></td>")
                else:
                    f.write("<td align='center' bgcolor='#E6E6E6'>&nbsp;</td>")
            f.write("</tr>")
            
        f.write("</table>")
        
        f.write("<br>" + head_line('Step 2: Pick a two-letter group'))
        f.write("<p>A small letter goes straight to its list of articles. A big letter shows a grid of two-letter groups "
                "(like [ Ca ] or [ Ce ]). Each letter has a different number of groups, so the dice can't choose here: "
                "pick the group that catches your eye.</p>")
        f.write(head_line('Step 3: If you land on a number'))
        f.write("<p>All ten numbers (0 to 9) open the same page: the Number Index, for every title that starts with a "
                "digit, such as years. Like a big letter, it shows two-digit groups (like [ 15 ] or [ 42 ]): pick the one "
                "that catches your eye.</p>")
        
        f.write(page_footer())
        f.write("</body></html>")

    # 4e. Letter and Sub-Letter Indexes
    for letter, sub_dict in index_tree.items():
        if letter not in letters: continue 
        total_articles = sum(len(arts) for arts in sub_dict.values())
        
        with open(os.path.join(OUTPUT_DIR, f'idx_{letter}.htm'), 'w', encoding='ascii') as f:
            f.write(f"<html><head><title>Index {letter} - ENCYDOS</title></head>{BODY}")
            f.write("<a name='top'></a>")
            f.write(make_nav_bar(title=f'Index: {letter}', subtitle=f'{total_articles:,} articles under {letter}'))

            continue_letter = False
            if total_articles < 200:
                f.write("<table border='0' cellspacing='0' cellpadding='1' bgcolor='#000000' width='100%'><tr><td bgcolor='#000000'>")
                f.write("<table border='0' cellpadding='2' cellspacing='0' bgcolor='#FFFFFF' width='100%'>")
                all_arts = [art for arts in sub_dict.values() for art in arts]
                all_arts.sort()
                for i, (title_str, path) in enumerate(all_arts):
                    bg = "#DCDCDC" if i % 2 == 0 else "#FFFFFF" 
                    f.write(f"<tr bgcolor='{bg}'><td><a href='{path}'>{title_str}</a></td></tr>\n")
                f.write("</table></td></tr></table>")
                f.write(page_footer())
            else:
                # FIX 70: the whole letter on one page is built first. MicroWeb lays out
                # about 145 KB at most (L at 143 KB loads; T at 151 KB and A at 195 KB
                # garble where a block starts). A letter that fits shows its full list
                # right here, no grid and no extra click. A bigger letter keeps the
                # two-letter grid plus the "See all" page with its warning. The two-letter
                # pages are built either way, so links from 1.0 still work.
                all_arts = sorted(art for arts in sub_dict.values() for art in arts)
                blocks = "".join(
                    # FIX 49: Windows 95 draws with 16-bit coordinates, so IE3 cannot paint
                    # one cell taller than about 32,767 pixels: blocks of 800 rows.
                    "<table border='0' cellspacing='0' cellpadding='1' bgcolor='#000000' width='100%'><tr><td bgcolor='#000000'>"
                    "<table border='0' cellpadding='2' cellspacing='0' bgcolor='#FFFFFF' width='100%'>"
                    # FIX 50/51: guide words, a blue first row naming the block's first and last titles.
                    + f"<tr><td bgcolor='{BLUE}'><font face='{SANS}' size='2' color='{CYAN}'>"
                      f"<b>{all_arts[b][0]}</b> to <b>{all_arts[min(b + 800, len(all_arts)) - 1][0]}</b></font></td></tr>\n"
                    + "".join(f"<tr bgcolor='{'#DCDCDC' if i % 2 == 0 else '#FFFFFF'}'><td><a href='{path}'>{t}</a></td></tr>\n"
                              for i, (t, path) in enumerate(all_arts[b:b + 800], start=b))
                    + "</table></td></tr></table>\n"
                    for b in range(0, len(all_arts), 800))
                all_name = f'all_{letter}.htm'
                all_page = (
                    f"<html><head><title>All of {letter} - ENCYDOS</title></head>{BODY}"
                    "<a name='top'></a>"
                    + make_nav_bar(title=f'All of {letter}', subtitle=f'{total_articles:,} articles on one page')
                    + f"<p><font size='2' face='{SANS}'><a href='idx_{letter}.htm'>Back to {letter}</a></font></p>\n"
                    + blocks
                    + f"<p><font size='2' face='{SANS}'><a href='idx_{letter}.htm'>Back to {letter}</a></font></p>"
                    + page_footer() + "</body></html>")
                kb = max(1, round(len(all_page) / 1024))
                if kb <= ONE_PAGE_KB:
                    f.write(blocks)
                    f.write(page_footer())
                    f.write("</body></html>")
                    continue_letter = True
                else:
                    continue_letter = False
                if not continue_letter:
                    f.write(head_line('Select a two-letter combination:') + "<br>")   # FIX 54: same heading look (path fixed when idx pages move)
                    subs = sorted(sub_dict.keys())
                    subs = [s for s in subs if len(s) == 2 and all((c.isalnum() or c == '-') for c in s)]
                    if letter == '0-9': subs = [s for s in subs if s[0].isdigit()]
                    # FIX 67: grid frame on a gray CELL (IE3 and Arachne ignore table bgcolor).
                    f.write(f"<table border='0' cellspacing='0' cellpadding='1' width='100%'><tr><td bgcolor='{LGRAY}'>"
                            "<table border='0' cellspacing='1' cellpadding='4' width='100%'>")
                    for i in range(0, len(subs), 7):
                        f.write("<tr>")
                        for sub in subs[i:i+7]:
                            f.write(f"<td bgcolor='#FFFFFF' align='center' width='14%'><font size='+1'><a href='idx_{sub}.htm'>[ {sub} ]</a></font></td>")
                        padding_needed = 7 - len(subs[i:i+7])
                        if padding_needed > 0:
                            for _ in range(padding_needed):
                                f.write("<td bgcolor='#FFFFFF'>&nbsp;</td>")
                        f.write("</tr>")
                    f.write("</table></td></tr></table>")
                    # FIX 17: "See all" page for fast machines (and Ctrl+F).
                    with open(os.path.join(OUTPUT_DIR, all_name), 'w', encoding='ascii', errors='ignore') as fa:
                        fa.write(all_page)
                    f.write(f"<p><font size='2' face='{SANS}'><a href='{all_name}'>See all of {letter} on one page</a>"
                            f" (about {kb:,} KB).<br>"
                            "<i>Large page: may be slow or may not open on older or smaller devices.</i></font></p>")
                    f.write(page_footer())
            if total_articles < 200 or not continue_letter:
                f.write("</body></html>")

        # Sub-indexes that need pagination (e.g. "Ca")
        if total_articles >= 200:
            for sub, arts in sub_dict.items():
                if len(sub) != 2 or not all((c.isalnum() or c == '-') for c in sub): continue
                arts.sort()
                
                SUB_PAGE_SIZE = 800
                chunks = [arts[i:i+SUB_PAGE_SIZE] for i in range(0, len(arts), SUB_PAGE_SIZE)]
                page1_name = f'idx_{sub}.htm'
                
                for page_idx, chunk in enumerate(chunks, 1):
                    page_name = page1_name if page_idx == 1 else f'idx_{sub}{page_idx:02d}.htm'   # FIX 21: 8.3-safe
                    with open(os.path.join(OUTPUT_DIR, page_name), 'w', encoding='ascii') as f:
                        f.write(f"<html><head><title>Index {sub} - ENCYDOS</title></head>{BODY}")
                        f.write("<a name='top'></a>")
                        f.write(make_nav_bar(title=f'Index: {sub}', subtitle=f'Articles starting with {sub}'))
                        f.write(f"<p><font size='2' face='Arial, Helvetica, sans-serif'><a href='idx_{letter}.htm'>[ &lt; Back to {letter} ]</a></font></p>")
                        if len(chunks) > 1:
                            f.write("<p><font size='2' face='Arial, Helvetica, sans-serif'>")
                            f.write(f"Page {page_idx} of {len(chunks)} &mdash; ")
                            for i in range(1, len(chunks) + 1):
                                if i == page_idx:
                                    f.write(f"<b>[ {i} ]</b> ")
                                else:
                                    link = page1_name if i == 1 else f"idx_{sub}{i:02d}.htm"
                                    f.write(f"<a href='{link}'>[ {i} ]</a> ")
                            f.write("</font></p>")
                        
                        f.write("<table border='0' cellspacing='0' cellpadding='1' bgcolor='#000000' width='100%'><tr><td bgcolor='#000000'>")
                        f.write("<table border='0' cellpadding='2' cellspacing='0' bgcolor='#FFFFFF' width='100%'>")
                        for i, (title_str, path) in enumerate(chunk):
                            bg = "#DCDCDC" if i % 2 == 0 else "#FFFFFF"
                            f.write(f"<tr bgcolor='{bg}'><td><a href='{path}'>{title_str}</a></td></tr>\n")
                        f.write("</table></td></tr></table>")
                        f.write(f"<p align='center'><font size='2' face='{SANS}'><a href='idx_{letter}.htm'>Back to {letter}</a></font></p>")
                        f.write(page_footer())
                        f.write("</body></html>")

    generate_docs()

    # === PHASE 4f: SEARCH AND RANDOM (FIX 8) ===
    # Same idea as the GameTXTs pages: scripts add the extras, and without scripts
    # every page still works (Dice and the A-Z index). The titles live in one
    # search.js that the browser loads once, not inside the results page.
    print("Phase 4f: Writing search and random pages...")
    import json, random as _random
    entries = []
    for letter_dict in index_tree.values():
        for arts in letter_dict.values():
            for title_str, path in arts:
                entries.append((title_str, path.replace(os.sep, '/')))
    entries.sort(key=lambda e: e[0].lower())
    def plain(t):
        t = re.sub(r'&([a-zA-Z])[a-z]*;', r'\1', t)       # &eacute; -> e, for matching
        return re.sub(r'&[^;]+;', ' ', t).lower()
    rows = []
    for title_str, path in entries:
        key = plain(title_str)
        shown = title_str.replace('<', '&lt;').replace('>', '&gt;').replace('|', '/')
        rows.append(shown + '|' + path + ('|' + key if key != title_str.lower() else ''))
    with open(os.path.join(OUTPUT_DIR, 'search.js'), 'w', encoding='ascii') as f:
        f.write('var T=' + json.dumps(rows, ensure_ascii=True, separators=(',', ':')) + ';\n')
    with open(os.path.join(OUTPUT_DIR, 'results.htm'), 'w', encoding='ascii') as f:
        f.write(f"<html><head><title>Search - ENCYDOS</title></head>{BODY}")
        f.write("<a name='top'></a>" + make_nav_bar(current='search', title='Search',
                                                   subtitle='Find an article by its title.'))
        # FIX 46: a plain HTML box, so every browser shows it; the script below
        # lists the matches in browsers that run scripts
        f.write(f"<form action='results.htm' method='get'><font face='{SANS}' size='2'><b>Title:</b> </font>"
                "<input type='text' name='q' size='24'> <input type='submit' value='Search'></form>")
        # FIX 47: shown in every browser. IE3 runs scripts but this one fails there
        # (no regular expressions), so <noscript> would hide the note exactly there.
        f.write(f"<p><font face='{SANS}' size='2'>If nothing appears below after you press Search, or your browser "
                "shows a script error, this browser cannot run the search. Use the "
                "<a href='index.htm'>A-Z index</a> or the <a href='dice.htm'>Dice</a> page instead.</font></p>")
        f.write("<script type='text/javascript' src='search.js'></script>")
        f.write("<script type='text/javascript'>" + RESULTS_JS + "</script>")
        f.write(page_footer() + "</body></html>")
    # A fixed sample, picked the same way every build (same input, same pages).
    pick = _random.Random(2008).sample([p for _t, p in entries], min(RANDOM_SAMPLE, len(entries)))
    with open(os.path.join(OUTPUT_DIR, 'random.htm'), 'w', encoding='ascii') as f:
        f.write(f"<html><head><title>Random - ENCYDOS</title></head>{BODY}")
        f.write("<a name='top'></a>" + make_nav_bar(current='random', title='Random Article'))
        f.write("<script type='text/javascript'>var U=" + json.dumps(pick, separators=(',', ':')) +
                ";var u=U[Math.floor(Math.random()*U.length)];if(location.replace)location.replace(u);else location.href=u;</script>")
        f.write(f"<p><font face='{SANS}' size='2'>If no article opens, this browser cannot pick a page by itself. "
                "Use the <a href='dice.htm'>Dice</a> page instead: roll two dice and let them choose.</font></p>")
        f.write(page_footer() + "</body></html>")

    # === PHASE 5: THE LOOK ===
    print("Phase 5: Applying the ENCYDOS 1.1 look...")
    recolor = [(re.compile(pat), new) for pat, new in OLD_COLORS]
    # FIX 21: a real DOS CD only sees ISO 9660 names: A-Z, 0-9 and _, at most
    # 8.3. A '-' (idx_0-9, sub-letters like "X-") becomes '_' on the disc, so
    # links to it would break. Rename those files now and fix every link.
    leftover = {}
    renames = {}
    for name in os.listdir(OUTPUT_DIR):
        if '-' in name and name.lower().endswith('.htm'):
            newname = name.replace('-', '_')
            os.rename(os.path.join(OUTPUT_DIR, name), os.path.join(OUTPUT_DIR, newname))
            renames[name] = newname
    if renames:
        print(f"  Renamed {len(renames)} page(s) for DOS CDs (e.g. {next(iter(renames))}).")
    for d, _sub, files in os.walk(OUTPUT_DIR):
        for name in files:
            if not name.lower().endswith('.htm'):
                continue
            full = os.path.join(d, name)
            with open(full, 'r', encoding='ascii', errors='ignore') as f:
                page = f.read()
            new = page
            for old_name, new_name in renames.items():
                if old_name in new:
                    new = new.replace(f"'{old_name}'", f"'{new_name}'").replace(f'"{old_name}"', f'"{new_name}"')
            if 'favicon.ico' not in new:            # FIX 18: icon link, with the right path depth
                depth = os.path.relpath(full, OUTPUT_DIR).count(os.sep)
                new = re.sub(r'(?i)</head>', "<link rel='icon' href='%sfavicon.ico'></head>" % ('../' * depth), new, count=1)
            if os.sep + 'art' + os.sep in full:     # 1.1: thin rule under each section head
                new = drop_empty_sections(new)
                new = unbox_column_lists(new)
                new = color_navboxes(new)
                new = flatten_cladograms(new)
                new = promote_top_headings(new)
                new = color_year_boxes(new)
                # FIX 19: category page lists (pages, subcategories) are plain
                # columns, as in 2008 Wikipedia, not boxed tables
                new = re.sub(r'(?s)(<a name="mw-(?:pages|subcategories)"></a>.*?<table[^>]*?)border="1"',
                             r'\1border="0"', new)
                # FIX 52: heading and its line in one table (HEADTEST C): an <h2>
                # then an <hr> stacked two sets of margins, so titles floated far
                # above their line. The <h2> stays, for screen readers.
                # FIX 59: 2008 left some empty section headings (<h2></h2>, often after a
                # removed template). Drop them and their empty anchor instead of drawing an
                # empty heading row.
                new = re.sub(r'(?is)(?:<p>\s*<a name="[^"]*"></a>\s*</p>\s*)?<h2[^>]*>(?:\s|<span>\s*</span>)*</h2>', '', new)
                new = re.sub(r'(?is)<h2[^>]*>(.*?)</h2>',            # FIX 62: any heading with no visible text
                             lambda m: m.group(0) if re.sub(r'(?s)<[^>]+>|&nbsp;|\s', '', m.group(1)) else '', new)
                new = re.sub(r'(?is)(<h2[^>]*>.*?</h2>)',
                             lambda m: ("<table width='100%' border='0' cellpadding='0' cellspacing='0'><tr><td>"
                                        + re.sub(r'(?i)^<h2\b', f"<h2 style='{H2_TIGHT}'", m.group(1))
                                        + f"</td></tr><tr><td bgcolor='{LGRAY}'>"
                                        "<img src='../../../../x.gif' width='1' height='1' alt=''></td></tr></table>"), new)
            for pat, color in recolor:
                new = pat.sub(lambda m, c=color: m.group(1) + c, new)
            # FIX 44: the month and category boxes are restyled only after the
            # recolor, when they have their final colors (before it they are
            # still #E6E6E6, and FIX 42/43 never matched them)
            if os.sep + 'art' + os.sep in full:
                new = label_cell_boxes(new)
            if not name.lower().startswith(('gfdl', 'ccbysa')):   # license texts stay word-for-word
                new = downgrade_entities(new, leftover)
            new = color_row_cells(new)
            new = calendar_look_decades(new)      # FIX 57: before the link styling, so the cyan links get it too
            new = ega_colors(new)                 # FIX 60: every color onto the palette, after the row copies
            new = label_cells(new)                # FIX 68: pale-tinted label cells get the blue label look
            new = style_light_links(new)          # FIX 47: after the recolor, so the nav's #FFFFFF is cyan by now
            new = hide_scripts(new)
            if new != page:
                with open(full, 'w', encoding='ascii', errors='ignore') as f:
                    f.write(new)

    if leftover:
        top = sorted(leftover.items(), key=lambda kv: -kv[1])[:8]
        print(f"  {sum(leftover.values())} character(s) older browsers may show as text, "
              f"no plain-ASCII swap (e.g. " + ", ".join(f"{k} x{v}" for k, v in top) + ").")
    else:
        print("  Every character is one HTML 3.2 browsers know.")

    # FIX 22: a tidy disc. The few hundred index pages (idx_*, all_*) move
    # into an IDX folder, so opening the CD shows INDEX.HTM and a short list,
    # not a wall of files. Every link to, from and between them is adjusted.
    print("Phase 6: Moving the index pages into their own folder...")
    idx_dir = os.path.join(OUTPUT_DIR, 'idx')
    os.makedirs(idx_dir, exist_ok=True)
    is_index = re.compile(r'(?:idx|all)_[^/\'"#]+\.htm$', re.I)
    moved = [n for n in os.listdir(OUTPUT_DIR) if is_index.match(n)]
    for n in moved:
        os.replace(os.path.join(OUTPUT_DIR, n), os.path.join(idx_dir, n))
    # FIX 23: skip web and mail links (anything with a scheme such as http:)
    url = re.compile(r"""((?:href|src)=['"])(?![a-zA-Z][a-zA-Z0-9+.-]*:)([^'"#:][^'"]*)(['"])""", re.I)
    def inside_idx(m):          # a moved page: everything else is one level up
        target = m.group(2)
        if is_index.match(target.split('#')[0]):
            return m.group(0)
        return m.group(1) + '../' + target + m.group(3)
    def from_root(m):           # a root page pointing at a moved page
        target = m.group(2)
        if is_index.match(target.split('#')[0]):
            return m.group(1) + 'idx/' + target + m.group(3)
        return m.group(0)
    for n in moved:
        fp = os.path.join(idx_dir, n)
        with open(fp, encoding='ascii', errors='ignore') as f:
            page = f.read()
        page = url.sub(inside_idx, page)
        page = page.replace("var P='';", "var P='../';")
        with open(fp, 'w', encoding='ascii', errors='ignore') as f:
            f.write(page)
    for n in os.listdir(OUTPUT_DIR):
        fp = os.path.join(OUTPUT_DIR, n)
        if os.path.isfile(fp) and n.lower().endswith('.htm'):
            with open(fp, encoding='ascii', errors='ignore') as f:
                page = f.read()
            new_page = url.sub(from_root, page)
            if new_page != page:
                with open(fp, 'w', encoding='ascii', errors='ignore') as f:
                    f.write(new_page)
    print(f"  Moved {len(moved)} index pages into idx/.")

    # FIX 24: links to files that are not on the disc (sound files the 2008
    # dump never had, pages pruned as empty, other-language wikis) are
    # unlinked. The words stay; only the dead link goes.
    # Only article pages: a dead link on Home, Dice or an index page is a
    # build mistake, and the link check below must still catch it.
    print("Phase 7: Unlinking links to files that are not on the disc...")
    disc_root = os.path.abspath(OUTPUT_DIR)
    def on_disc(d, href):
        target = os.path.abspath(os.path.join(d, href.split('#')[0]))
        inside = os.path.commonpath([disc_root, target]) == disc_root
        return inside and os.path.exists(target)
    # FIX 26: an attribute starts after a space and ends at its MATCHING
    # quote, as in a browser ('s-Hertogenbosch, &src= inside a web address)
    anchor = re.compile(r"""(?is)<a\b[^>]*?\shref\s*=\s*(['"])(?![a-zA-Z][a-zA-Z0-9+.-]*:)(?!#)((?:(?!\1).)+)\1[^>]*>(.*?)</a>""")
    SCHEME = re.compile(r'^[a-zA-Z][a-zA-Z0-9+.-]*:')
    area_re = re.compile(r"""(?is)<area\b[^>]*?\shref\s*=\s*(['"])(?![a-zA-Z][a-zA-Z0-9+.-]*:)(?!#)((?:(?!\1).)+)\1[^>]*>""")
    img_re = re.compile(r"""(?is)<img\b[^>]*?\ssrc\s*=\s*(['"])((?:(?!\1).)+)\1[^>]*>""")
    unlinked = 0
    for d, _, files in os.walk(os.path.join(OUTPUT_DIR, 'art')):
        for n in files:
            if not n.lower().endswith('.htm'):
                continue
            fp = os.path.join(d, n)
            with open(fp, encoding='ascii', errors='ignore') as f:
                page = f.read()
            # FIX 25: timelines were drawn as a picture with an image map
            # (<area href="/wiki/...">). The picture is not in the dump, so a
            # dead area goes, and a dead picture becomes its alt text.
            def drop_area(m, d=d):
                nonlocal unlinked
                if on_disc(d, m.group(2)):
                    return m.group(0)
                unlinked += 1
                return ''
            def drop_img(m, d=d):
                nonlocal unlinked
                if SCHEME.match(m.group(2)) or on_disc(d, m.group(2)):
                    return m.group(0)
                unlinked += 1
                alt = re.search(r"""(?i)\balt=(['"])(.*?)\1""", m.group(0))
                return alt.group(2) if alt else ''
            def unwrap(m, d=d):
                nonlocal unlinked
                if on_disc(d, m.group(2)):
                    return m.group(0)
                unlinked += 1
                return m.group(3)
            new = anchor.sub(unwrap, page)
            new = area_re.sub(drop_area, new)
            new = img_re.sub(drop_img, new)
            if new != page:
                with open(fp, 'w', encoding='ascii', errors='ignore') as f:
                    f.write(new)
    print(f"  Unlinked {unlinked} link(s) and picture(s) not on the disc (articles only; the words are kept).")

    # FIX 21: final check - every name must survive a DOS CD (ISO 9660 level 1)
    bad = []
    seen = {}
    for d, dirs, files in os.walk(OUTPUT_DIR):
        for n in dirs + files:
            base, dot, ext = n.partition('.')
            ok = (re.fullmatch(r'[A-Za-z0-9_]{1,8}', base) and re.fullmatch(r'[A-Za-z0-9_]{0,3}', ext)
                  and '.' not in ext)
            key = os.path.join(d, n).lower()
            if not ok or key in seen:
                bad.append(os.path.relpath(os.path.join(d, n), OUTPUT_DIR))
            seen[key] = 1
    if bad:
        print(f"WARNING: {len(bad)} name(s) will not survive a DOS CD (8.3, A-Z 0-9 _ only):")
        for b in bad[:20]:
            print("   ", b)
    else:
        print("DOS name check: every file and folder name is CD-safe (8.3).")
    # FIX 22: every link inside the disc must lead to a file that exists
    link_re = re.compile(r"""\s(?:href|src)\s*=\s*(['"])(?![a-zA-Z][a-zA-Z0-9+.-]*:)(?!#)((?:(?!\1).)+)\1""", re.I | re.S)
    broken = []
    for d, _, files in os.walk(OUTPUT_DIR):
        for n in files:
            if not n.lower().endswith('.htm'):
                continue
            with open(os.path.join(d, n), encoding='ascii', errors='ignore') as f:
                # links built by scripts (search results) are not links on the disc
                for m in link_re.finditer(re.sub(r'(?is)<script\b.*?</script>', '', f.read())):
                    if not on_disc(d, m.group(2)):
                        broken.append((os.path.relpath(os.path.join(d, n), OUTPUT_DIR), m.group(2)))
    if broken:
        print(f"WARNING: {len(broken)} link(s) lead to files that do not exist, for example:")
        for page, target in broken[:10]:
            print(f"    {page} -> {target}")
    else:
        print("Link check: every link on the disc leads to a real file.")
    print("Done! The build is complete. Copy the ENCYDOS folder to DOS.")

if __name__ == '__main__': main()