---
type: Getting Started
title: Settings, theme and fonts
description: Where ChiSurf keeps its settings, how to switch between the dark and the light theme, and how to set the fonts, sizes and magnification of the window.
tags: [getting-started, settings]
---

# Settings, theme and fonts

**Settings** (*File → Setup → Settings*, or *Settings → Edit*)
opens the Settings tool: a list of destinations on the left, the selected one on the right.
Every destination edits `settings_chisurf.yaml` in your settings folder (or a file beside it);
the packaged defaults sit underneath it, so the file holds only what you changed.

## Theme

The **Theme** destination shows every theme as a card: a small window with real controls, drawn in
that theme. The card with the frame is in use; a click on another one switches every window at once.
The menu *Settings → Themes* lists the same themes. **Dark** is the shipped one; **Light** is its counterpart.
**Dark Blue**, **Dark Green**, **Dark Orange** and **Dark Violet** are *Dark* with a tint.
**Classic Dark** and **Classic Light** are the look of earlier versions: one monospaced face, square
corners and coloured dock headers. A click switches the whole window at once: docks, tabs, tables,
fields, menus, plots, the console and the workspace. The choice is saved, so the next start opens in
it.

A theme sets colours, distances, the rounding of corners and the face of the interface text. Every
theme keeps text readable on every surface (WCAG contrast of at least 4.5:1). The colours of data in
a plot, task colours and button roles (green starts a computation, blue is the main action of a
dialog, red deletes or stops) each have a
light and a dark variant of their own.

```{figure} ../images/settings_theme.png
:alt: The Settings tool with the Theme destination: a card for each theme, Dark with the frame of the chosen one, Light, four tints of Dark and the two classic themes, each showing buttons, a check box, a field, a chosen row and a decay curve in its own colours.

Settings → Theme. Each card is drawn in its own theme.
```

**Changes to every theme** on that page lie over whatever theme is in use and stay when you choose
another one. The cards show them at once.

| Setting | Meaning |
|---|---|
| Compact | Rows stand close together; on by default. Off, a field is 20 pixels high instead of 17 and a row takes 24 instead of 19. Also in the menu: *Settings → Compact layout*. |
| Accent | The colour of the main button, of ticks, of the chosen row and the chosen tab. **Own colour** takes any. |
| Tint | The colour the greys of windows, fields and tables lean to. |
| Corners | The radius of fields, buttons and tabs in pixels; 0 is square. |
| Outlines | A line round fields, tables, lists and tool bars. |
| Table lines | Lines between the columns of a table. |
| Shadows | The shadows of floating windows, menus and dialogs. |

A colour gives its hue and its strength, not its brightness, so text keeps its contrast in every
accent and tint. **Reset changes** brings the themes back as they were made. The settings file keeps
the changes under `gui.theme_options`; `null` leaves a matter to the theme:

```yaml
gui:
  theme_options: {compact: false, corners: 4, accent: "#3d9b5c", tint: null}
```

**Edit style sheets…** on that page, or the **Styles** destination, edits a theme as a style sheet
and keeps your own, which then has a card too
({doc}`/reference/settings`, `style_sheet`).

```{figure} ../images/settings_theme_light.png
:alt: The ChiSurf window in the light theme with a TCSPC lifetime fit: light docks, white tables and plots, a green Fit button and a red Remove fit button.

The light theme, with a TCSPC lifetime fit open.
```

From Python: `from emtk import theme; theme.apply_theme("light")` switches the running window
without saving; `chisurf.core.settings.theme.choose("light")` also saves it.
`chisurf.core.settings.theme.change_options(compact=False)` changes every theme and saves that.

## Fonts

The **Fonts** destination sets the faces, sizes and magnification of the window. Every change
applies at once -- text is drawn again in the new face or size and every dock relays itself
out -- and is saved to `gui.fonts`, so the next start uses it too. **Reset to defaults** returns
to the shipped look. Each control explains itself in its tooltip; **Help** and **Guide** walk
through them.

```{figure} ../images/settings_fonts.png
:alt: The Settings tool with the Fonts destination: Interface, Editor and console, Documentation, Formulas and Rendering sections, each with a sample line in its font.

The **Fonts** destination of the Settings tool. Under each section a sample line is drawn in that
section's font and follows every change.
```

| Section | Setting | What it does |
|---|---|---|
| Interface | Face | The face of buttons, labels, menus and tables. `theme` is the face of the theme: Inter with *Dark* and *Light*, the built-in `monospace` with the classic themes. |
| | Size | All interface text, in points (8 pt shipped). Code, documentation and formulas follow it unless they have a size of their own. |
| | Magnification | Scales the whole window -- text, spacing, icons and plots -- like a browser zoom. Clicks still land where things are drawn. |
| Editor and console | Face, Size | The Console dock, the code editor and code blocks. Only monospaced faces are listed. A font picked in the code editor's own settings wins in that tool. |
| Documentation | Text face, Text size | Running text of the Documentation dock and the help windows. Its A− / A+ zoom on top. |
| | Heading face, Heading scale, Bold headings | Headings; the scale is the ratio between levels (a page title is the text size times its fourth power). |
| | Caption size | Figure captions and footnotes; by default one step below the text. |
| Formulas | Face, Size | The text face of formulas (`auto`: STIX Two, else Times New Roman, else DejaVu Serif). |
| Rendering | Resolution | Glyph raster scale of installed faces: 1× puts one glyph pixel on one screen pixel (sharpest); higher is smoother and softer. |
| | Smooth edges | Grey-scale anti-aliasing on or off. |
| | Fallback faces | Faces tried, in order, for a character the chosen face lacks (CJK, symbols, subscripts). |

Sizes of 0 read *Same as interface* (or *Same as text*): the role follows the size it is set
against rather than a number of its own. Any face field also takes a fallback chain,
`Inter, Verdana, prose`.

```{figure} ../images/settings_fonts_zoom125.png
:alt: The ChiSurf window at magnification 1.25 with the documentation open: larger text, the ribbon groups Correlation, Single-Molecule, Kinetics and Imaging folded into menus, long captions shortened.

The window at magnification 1.25, with the documentation open. Text and controls are larger, and
the window lays itself out for the smaller room: the ribbon folds the group **Correlation** into a
menu as well, and captions that no longer fit are shortened.
```

### Without the window

The block is plain YAML and can be edited by hand; a value out of range is clamped and a face
that is not installed falls back to the default, so a settings file copied from another
machine never stops ChiSurf from starting:

```yaml
gui:
  fonts:
    ui: {family: theme, size: 9.0, bold: null}   # null: the weight of the theme; true, false: always
    code: {family: "Menlo, monospace", size: 11.0, bold: false}
    prose: {family: prose, size: 10.5, bold: false}
    zoom: 1.25
```

From Python (the console, a macro) the same settings are emtk's font configuration:

```python
from emtk import fonts
fonts.update(zoom=1.25, code={"family": "Menlo"})   # applies on the next frame
fonts.config().to_dict()                              # what the Fonts destination saves
```
