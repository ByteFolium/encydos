# ENCYDOS: The Offline Encyclopedia (v1.1)

Published by [ByteFolium](https://archive.org/details/@bytefolium)

## What is ENCYDOS?

ENCYDOS is an offline copy of the Simple English Wikipedia as it stood in June 2008: **41,295 articles** as plain HTML pages on one CD image. It needs no installation, no internet connection and no programs beyond a web browser. It was built for browsers from about 1996 on: DOS browsers (MicroWeb, Arachne), Internet Explorer 3 on Windows 95, and e-readers.

> **Download:** this repository holds the build scripts. The ready-to-read CD image (about 334 MB) is on the Internet Archive: [ENCYDOS 1.1](https://archive.org/details/encydos-1-1)
>
> `ENCYDOS_1_1.ISO` sha256: `21d8593faaa595ed46061e61a1e06fed55497fb7bf816e8b39ea2c173797bcd2`

Version 1.1 (December 31, 2026) replaces 1.0. The [1.0 upload](https://archive.org/details/encydos-2008/) is kept for reference.

## Screenshots

| MicroWeb (DOS) | Internet Explorer 3 (Windows 95) |
|---|---|
| ![Home page in MicroWeb](screenshots/01_home_microweb.png) | ![2007 Formula One results in IE3](screenshots/07_f1_drivers_ie3.png) |
| ![Windows 3.x article in MicroWeb](screenshots/05_windows_3x_microweb.png) | ![All of B list in IE3](screenshots/03_all_of_B_ie3.png) |

## What's new in 1.1

- Tested in more browsers: MicroWeb, Internet Explorer 3 and the Kindle, not just Arachne.
- Tables, infoboxes and labels redrawn in the 16 EGA colors, so they read on 16-color screens.
- Long lists are split so Windows 95 can draw them, and very large letter lists are split for MicroWeb.
- Guide words on long lists, as in a printed dictionary.
- Search, a Random page, a Calendar, and the Dice page, which picks a letter with two 6-sided dice and works in every browser.
- Every link on the disc checked, and every file name DOS-safe (8.3).

## Tested in

- DOSBox-X 2025.02.01, *not on real hardware*: Internet Explorer 3.02 on Windows 95, MicroWeb 2.1 and Arachne 1.99, all on 16-color VGA.
- Kindle 4 built-in browser.
- Firefox 127 on Android, over Wi-Fi from a local web server.

Reports from real PC hardware are welcome. The README on the disc lists the known limits.

## Project goals and constraints

- **The challenge:** "Can it run Doom?" tests a 3D renderer. "Can it read ENCYDOS?" tests text parsing, hyperlinks and data structures.
- **Old machines:** a 41,000-article reference library should not need a new computer. ENCYDOS aims at the cheap, low-power, thrift-store PC.
- **Preservation:** keep the 2008 text and its internal links as they were, and fix only how pages are drawn. Modern CSS, JavaScript and pictures that old browsers can't show are removed.
- **Build like it's 1996:** HTML 3.2, the 16 EGA colors, and the browsers of the time as the test list.

## AI disclosure

ENCYDOS was made by one person, working with an AI model as a programming partner. The model helped write and debug the Python build scripts that convert the 2008 pages for old browsers. The article text is Wikipedia's own, from 2008, and is not changed by AI.

## Building from source

To rebuild ENCYDOS yourself, see [BUILD.md](BUILD.md).

The build script expects the June 2008 static HTML dump of the Simple English Wikipedia, which you can download from Wikimedia: https://dumps.wikimedia.org/other/static_html_dumps/2008-06/simple/

Extract the dump so your folders look like this: `./simple/articles/...`

## License

- **The Python scripts:** 0BSD, a license that lets anyone use them for anything, with no conditions.
- **The Wikipedia text:** GFDL and CC BY-SA 3.0.

See [LICENSE](LICENSE) for the full terms.

---

*An encyclopedia shouldn't need a modern computer to remain useful.*
