# Building ENCYDOS 1.1 from Source

## Tested Build Environment
- OS: Linux (x86_64), Python 3
- Output tested in DOSBox-X 2025.02.01 (Internet Explorer 3.02 on Windows 95,
  MicroWeb 2.1, Arachne 1.99), on a Kindle 4 and in Firefox 127 on Android.
  See `README.TXT` for the full list and the known limits.

## Prerequisites
- Python 3.8+
- `pip install beautifulsoup4 lxml`
- `genisoimage` or `xorriso` (for ISO creation)

## Source Data
The build expects the June 2008 static HTML dump of the Simple English Wikipedia.
Extract the dump so the folder structure looks like:
`./simple/articles/...`

## Files Next to the Script
Put these in the same folder as `build_all.py` and the `./simple/` folder:

| File | What it is |
|---|---|
| `build_all.py` | the build script |
| `enc_check.py` | the read-only checker |
| `enc_links.py` | the read-only link checker |
| `enc_colors.py` | the read-only palette checker |
| `enc_looks.py` | the read-only table-look report |
| `KNOWN.TXT` | problems looked at and accepted (read by `enc_check.py`) |
| `gfdl.htm` | GNU Free Documentation License 1.3, full text |
| `ccbysa3.htm` | CC BY-SA 3.0 Unported legal code, full text |

The articles are CC BY-SA 3.0 (and GFDL), and both licenses have to travel with
every copy, so the build copies the two license pages into the output. If either
is missing, the build stops before it changes anything.

## Running the Build
1. Run: `python3 build_all.py`
   If an `ENCYDOS` folder is already there, it asks before doing anything, then renames
   the old one to `ENCYDOS_OLD` (it never deletes it). Use `--yes` to skip the question.
   If `ENCYDOS_OLD` also exists, it stops: delete or move that one yourself first.
2. The output is written to `./ENCYDOS/`.
3. Check the result: `python3 enc_check.py ENCYDOS`
   It reads the pages without changing them and writes `ENC_CHECK.TXT`.
   The build itself also ends with two checks of its own: every file name
   is safe on a DOS CD (8.3), and every link leads to a file that exists.
   For a second opinion on links: `python3 -I enc_links.py ENCYDOS`. It also
   only reads, and should end with `OK: every link on the disc leads to a
   real file.` It also reports the deepest tag nesting on any page: MicroWeb
   crashes at about 22-24 nested tags, so anything over 20 is flagged.
   Then `python3 -I enc_colors.py ENCYDOS` (should find 0 colors outside the
   palette) and `python3 -I enc_looks.py ENCYDOS`, which groups every table by
   its colors and lists one example page per look, flagged looks first, so a
   person can check one page per look instead of every page.
   `READY` means nothing needs fixing. Lines marked `[note]` (short 2008 stubs,
   titles that differ only in capitals) are reported but do not block `READY`.
   If it says `NOT READY`, fix the build script and run it again. Do not edit the
   pages by hand, because the next build would overwrite the fix.
4. Generate the ISO:
   First copy `README.TXT`, `LICENSE`, `START.BAT` and `AUTORUN.INF` into
   `./ENCYDOS/` (the build does not write them), then:
   `genisoimage -iso-level 1 -J -R -V ENCYDOS11 -publisher "BYTEFOLIUM" -p "BYTEFOLIUM" -A "ENCYDOS 1.1 - SIMPLE ENGLISH WIKIPEDIA, JUNE 2008" -copyright LICENSE -abstract README.TXT -o ENCYDOS_1_1.ISO ./ENCYDOS`
   Check it with `isoinfo -d -i ENCYDOS_1_1.ISO`.

## Settings
These are near the top of `build_all.py`:

- `PRUNE_EMPTY = 1` deletes pages with no article text and turns links to them
  into plain text. Set it to `0` to keep them.
- `INCLUDE_CATEGORIES` decides whether category pages are built.
- `RANDOM_SAMPLE = 3000` is how many articles `random.htm` picks from. The pick
  is seeded, so the same source always gives the same pages.
- The look: `BLUE`, `LGRAY`, `DGRAY` and `VISIT` set the colors. All four are
  standard 16-color DOS values. Keep them that way so Arachne does not dither.
- `VERSION` is printed on the home page and in every footer.

## What the Build Writes
- `art/x/y/z/*.htm` holds the articles, with 8.3 filenames in three-letter folders.
- `index.htm`, `calendar.htm`, `dice.htm`, `random.htm` and `results.htm`
  are the navigation pages at the top of the disc.
- `idx/` holds the A-Z index pages (`idx_*.htm`) and the "See all" pages
  (`all_*.htm`), so the top of the disc stays short and tidy.
- `search.js` is the title list behind the Search page (`results.htm`) in
  browsers that run scripts. Arachne ignores it. Ordinary pages carry no
  scripts (Internet Explorer 3.0 crashes on scripts loaded from a file).
- `about.htm`, `faq.htm`, `license.htm`, `gfdl.htm` and `ccbysa3.htm` are the
  documentation and license pages.
- `x.gif` is a 1x1 image used to draw the colored rules.

## License
`build_all.py`, `enc_check.py`, `enc_links.py`, `enc_colors.py` and `enc_looks.py`:
Copyright (C) 2026 ByteFolium, released
under 0BSD. The 0BSD license covers the scripts only. The article text they
produce is CC BY-SA 3.0 and GFDL; see `license.htm` in the output.

## Version history
- 1.1 (December 2026) replaces 1.0 (November 16, 2026). It fixes the 1.0
  pages that broke or drew wrongly in old browsers (colors moved onto the
  16-color palette, long lists split for Windows 95, box labels and headings
  drawn the same everywhere) and adds the checking tools above. Use 1.1.
