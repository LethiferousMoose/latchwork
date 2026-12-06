# Latchwork

A desktop tool for making latch-hook rugs from pixel art. It takes a pixel-art image to a
finished pattern: match every image color to a yarn, plan how much yarn and canvas you need,
and export a pattern you can read on your phone while hooking.

![Latchwork main window](docs/images/main.png)

## What it does

- **Matches colors to yarn.** Pick an image color and Latchwork shows it side by side with the
  best-matching yarn from your palette, ranked by lightness first and color second. Step
  through the alternatives with the keyboard and assign the one you like.
- **Turns photos into rugs too.** Shrinks a photo to the size you choose in the yarns that fit
  it best, plain or dithered, with a strength setting so it stays easy to hook.
- **Plans the rug.** Packs (for pre-cut yarn) or pieces to cut per yarn, finished size, and
  how much canvas to cut including the folded borders.
- **Exports a pattern.** One self-contained HTML file: pinch-zoom grid with symbols, a legend,
  done checkmarks per yarn, and row and column trackers that read out the yarn at your spot
  and mark runs, rows or columns as hooked.
  Works offline on a phone, and prints on letter paper split into labelled pages.
- **Manages your yarn palette.** Add, edit, retire and import yarns (CSV or GIMP `.gpl`), with
  brands and pack sizes. Keep several palettes and switch between them instantly.
- **Comes with a ready-made palette** of 208 yarns from Herrschners, Red Heart and Loops &
  Threads, so you can start matching right away (see [The yarn palette](#the-yarn-palette)).

<p>
  <img src="docs/images/plan.png" alt="Plan tab with yarn quantities and canvas size" width="48%">
  &nbsp;
  <img src="docs/images/pattern-phone.png" alt="Exported pattern on a phone" width="34%">
</p>

## Getting started

### Download (nothing to install)

Get the zip for your system from the
[latest release](https://github.com/LethiferousMoose/latchwork/releases/latest), unzip it
(on macOS, see the steps below for where) and run **Latchwork** inside. The folder is portable: your palette (`data/`) and
settings (`settings/`) live next to the program, so to update, unzip the new version and copy
those two folders over.

- **Windows:** the builds aren't signed, so SmartScreen may say "Windows protected your PC".
  Click **More info → Run anyway** (once).
- **macOS** (Apple Silicon): the builds aren't signed, so macOS blocks them and would run the
  app from a hidden read-only copy where it can't find its palette. Once, after unzipping:
  1. Move the unzipped Latchwork folder out of Downloads, for example into your home folder
     or Applications. macOS guards Downloads, Desktop and Documents, and Latchwork can't use
     its palette and settings there without your permission.
  2. Open Terminal and type `xattr -dr com.apple.quarantine ` (with the space at the end).
     The command needs the folder's location after it, so don't press Return yet.
  3. Drag the Latchwork folder (or **Latchwork.app**) onto the Terminal window. Its location
     is filled in after the command. Now press Return.
  4. Open **Latchwork.app** as usual.
- **Linux:** unpack the `.tar.gz` and run `Latchwork` in the folder.

### Or run from source

You need **Python 3.8 or newer with Tkinter**. There is nothing else to install.

- **Windows:** install Python from [python.org](https://www.python.org/downloads/) (Tkinter is
  included). Then double-click **`latchwork.bat`**.
- **macOS:** install Python from [python.org](https://www.python.org/downloads/) (includes
  Tkinter), or `brew install python-tk`. Then double-click **`latchwork.command`**. The first
  time, macOS may ask you to right-click → Open.
- **Linux:** install Python and Tkinter with your package manager, e.g.
  `sudo apt install python3 python3-tk`. Then run **`./latchwork.sh`**.

Or from a terminal on any system: `python latchwork.py`. The launcher checks Python and Tkinter
first and tells you what's missing.

## How to use it

1. **File → New project from image** and pick a pixel-art PNG, GIF or BMP. The image is stored
   inside the `.latchwork` project file, so moving the original never breaks the project.
   Projects save automatically.
   Making several rugs from one game? Pick earlier projects when asked, and every color with
   exactly the same hex starts with the yarn you used before.
   Already patterned a rug by hand? **File → Assign from yarn image** reads your yarn-colored
   copy of the art (same size) and assigns every color that matches a yarn exactly.

   <img src="docs/images/carry-over.png" alt="Carrying assignments over from earlier rugs" width="60%">

   Starting from a photo instead? **File → New project from a photo** (PNG or GIF) shrinks it to
   the width you choose and picks up to *Maximum colors* yarns that cover it best, matched the
   same way as everything else (lightness first). *Dither* mixes neighboring knots to fake
   shades you have no yarn for; lower *Strength* means fewer scattered single knots. Exclude
   yarns or whole brands you don't want, then **Start project** opens it with every color
   already assigned.

   ![New project from a photo: the photo next to its yarn preview, with the yarns it picked](docs/images/photo-project.png)
2. **Colors tab:** click a color in the list (or in the image) to make it the target.
3. The main view shows the target next to its best yarn match. Use **N** / **B** to walk down
   and up the match ranking, **← →** (or the mouse wheel over the yarn strip) to step through
   the palette by lightness, **G** to compare in grayscale. Deciding between a few? **M** marks
   the yarn on screen as a candidate (or right-click its tile) and **C** (or a middle-click)
   flips between your candidates. Press **A** to assign the yarn on screen.
   For a final check, **T** (or *Texture*) shows the preview with each yarn's photo instead of
   its flat color, for yarns that have a photo in the palette.
   For small, long or wide art, **View larger** (above the sidebar image) opens the picture in
   its own window. With *Highlight selected color* on, everything but the selected color fades,
   toward dark gray around a light color like this sun.
   Made a mistake? **Ctrl+Z** / **Ctrl+Y** (or *Edit*) undo and redo assignments.

   <p>
     <img src="docs/images/larger-view.png" alt="View larger, highlighting the sun" width="48%">
     &nbsp;
     <img src="docs/images/texture.png" alt="View larger with Texture on: each yarn's photo instead of its flat color" width="48%">
   </p>
4. **Plan tab:** packs or pieces per yarn, finished size and canvas to cut. Canvas settings
   (holes per inch, borders) are per project under *Change…*.
   Buying for several rugs at once? **File → Shared yarn list for several projects** adds up
   what they need together (and exports it as CSV), so one pack can serve more than one rug.
5. **File → Export pattern** (Ctrl+E) writes the HTML pattern. Copy it to your phone and open
   it in the browser. Turn on the row and column trackers to read one cell at a time, and press
   **Done** as you go: hooked cells fade, and the pattern keeps count of what's left.

   ![The exported pattern in a desktop browser, partway through a rug](docs/images/pattern-desktop.png)

Press **F1** for the built-in help, including how matching works and when to change the color
weight.

## The yarn palette

`data/palette.csv` ships with 208 yarns from Herrschners, Red Heart and Loops & Threads. Their
colors were sampled from photos, so treat them as close approximations. Pack sizes per brand are
in `data/palette.brands.csv` (Herrschners comes pre-cut, 320 pieces per pack; the others are cut
from skeins).

To use your own yarns, open **Palette → Manage yarns** (Ctrl+P) to add or edit them, or start
an empty palette with **File → New palette**. Palettes are plain CSV files you can also edit in
a spreadsheet.

Yarns can have a photo (PNG or GIF): **Choose...** under the photo when adding or editing a
yarn. A new yarn starts with its name and color suggested from the photo. Photos are copied into a
folder next to the palette (`data/palette.swatches/`), which isn't in git, so the shipped palette
has none.

<p>
  <img src="docs/images/palette-manager.png" alt="Palette manager" width="64%">
  &nbsp;
  <img src="docs/images/yarn-dialog.png" alt="Editing a yarn with its photo" width="32%">
</p>

## How matching works

Every color is converted to CIE Lab, the same color space as GIMP's LCh selector. Each yarn is
scored against the target as `ΔL² + (weight × color difference)²`, and the lowest score is the
best match. Lightness leads; the **Color weight** (default 0.5) lets hue and colorfulness count
too, so a brown target finds a brown yarn rather than a gray of nearly the same lightness. The
default was fitted on real finished rugs. Details are in [docs/DESIGN.md](docs/DESIGN.md) and
in the app under **Help → How matching works**.

![Built-in help](docs/images/help.png)

## Project layout

```
latchwork.py        launcher (latchwork.bat / .command / .sh wrap it)
src/latchwork/      the application
data/               yarn palettes (CSV)
settings/           your settings, created on first run (not in git)
docs/               design notes and screenshots
tests/              unit tests: python -m unittest discover -s tests
tools/              build.py (portable builds), the GIMP palette export script
.github/workflows/  CI (tests and builds) and Release
```

## Versions and releases

The git tag is the version: releases are tagged `v1.2.0`, and anything in between shows as a
dev version of the next patch, like `1.2.1.dev3` (Help → About shows which one you have).
To release, run **Actions → Release → Run workflow** on GitHub and pick patch, minor or major
(or `gh workflow run release.yml -f bump=minor`). It runs the tests, builds Windows, macOS and
Linux, and only then tags the commit and publishes the release with the builds attached.
Every push to main and every pull request also runs the tests and the builds (downloadable
from the run's Artifacts).

To build locally: `pip install -r tools/build-requirements.txt` (PyInstaller, best in a
virtual environment), then `python tools/build.py`; the zip lands in `dist/`.

## More

- [docs/DESIGN.md](docs/DESIGN.md): color math, matching, file formats and design decisions.

## License

[MIT](LICENSE)
