---
type: Subsystem
title: Light and dark theme
description: The look of the emtk window. A theme of emtk (0.1.63) carries colours, measures, faces and button colours; dark and light follow Blender, the old look is classic_dark / classic_light. The Settings menu switches it live and stores it. A guard keeps literal colours out of the windows.
resource: chisurf/core/settings/theme.py
tags: [gui, emtk, theme, colour, settings, accessibility]
timestamp: '2026-12-29T00:00:00Z'
---

# State on 29 December 2026: a theme is the whole look

This section is current; the ones below tell how it came about. The owner asked on 28 December for
nicer windows with Blender as the example, and for themes in emtk.

**What a theme is.** `emtk.theme.Theme` has a palette, measures (`emtk.style.METRICS`: corner radii,
padding, spacing, shadow, how far an accent colours a tab), faces (`ui_font`, `prose_font`) and the
colours of the button roles. emtk's manual has the page *Themes* (`docs/themes.rst` there).

| Theme | Look |
|---|---|
| `dark`, `light` | after Blender: neutral grey, round corners, sections as cards, one blue, Inter |
| `classic_dark`, `classic_light` | the look until 0.1.62: square, near-black or white, monospaced |
| `dark_blue`, `dark_green`, `dark_orange`, `dark_violet` | `dark` with a tint, as style sheets in `emtk/styles` |

**Who applies it.** An emtk `ImApp` or host applies `$EMTK_THEME`, else `dark`, when nobody has
applied a theme. ChiSurf applies the one stored in the settings. ChiMOL and ndXplorer inside
ChiSurf take what is applied; alone, ChiMOL has the setting `internal_gui_theme`. A program that
only draws with a painter and widgets keeps the classic values until it calls `apply_theme`.

**ChiSurf's own style sheets are gone.** The dark blue default was ChiSurf's `dark.css`. A sheet the
user edited in the settings folder stays and is offered under *User styles*.

**Rules for code that draws**

- Read a colour while drawing (`style.TEXT`), never into a module constant or a default argument.
- `style.VALUE` is the value a control shows, `style.GOLD` the text cursor and what has the
  keyboard. Good, warning, error and hint: `chisurf/emtk/status_colours.py` (`STATUS["warn"]`).
- Boxes with the corners of the theme: `emtk.boxes` (`frame`, `fill`, `popup`, `card`).
- Colours with a meaning (detectors, data sets, gates) stay constants. Look at them in `light` too.
- Something kept between frames has the theme in its key: `theme.on_change`, `fonts.generation()`,
  and `ImageAtlas.moves` for vertices, because letters are images in the atlas.
- Text beside a button or a field (`im.same_line`) is level with its label by itself (since
  29 December). `im.align_text_to_frame_padding()` is needed only for text *before* the control.
- A window that is no dock begins with `emtk_layout.begin_with_margin`, else its text touches the
  edge. One with a frame drawn around it takes `NO_BACKGROUND`, else it has two frames.
- A menu under a button: `emtk_layout.open_menu_below(name)`, `im.begin_popup(name)`, `im.menu_item`.
  It floats. `im.open_popup` lays its contents out in place: right for a question in a page, but a
  toolbar one row high cuts it off (the help menu of Acquisition was unusable for that reason).
- A height computed beforehand counts the gaps (`im.get_style().item_spacing[1]`), which differ
  between themes: the agent's *Send* stood partly below the window, the fit's lowest plot too.

**Traps that were met**

- A host whose atlas took only its own images failed with *Selected font glyph does not fit the host
  image atlas*: a theme with a real face sends letters as images. Take emtk's `ImageAtlas`.
- A guided tour pointed at controls below the visible part of a form. `im.scroll_to_rect(rect)`
  scrolls the region that hides an item; the tour calls it for every step.
- A test that aims at a button must aim after the window has settled: a message that wraps moves
  what is below it one frame later.
- Which look a test ran in depended on the files before it. The root `conftest.py` now applies
  `classic_dark` before every test file: emtk's `RecordingPainter` gives every letter 7 pixels, as the
  classic face does, and with the spacing of `dark` it reports cut tab names where the program shows
  them whole (about 100 tests). The click tests of all tools run in the look the program opens with,
  real letters included. A test that needs `dark` applies it itself.
- Anything counted in characters needs the `code` face: `painter_font(p, role_font("code"))`. The
  The same holds for a text lined up with spaces (`im.push_font(role_font("code"))`). The
  terminal took the width of "W" of the interface face for its cells, and its columns and its cursor
  were out of line in every theme but the classic ones.
- Digits of Inter are wider than those of the old face: a field that has to show twelve characters
  needs 99 instead of 95 pixels.

**To look at it**: `python docs/make_screenshots.py gallery` in emtk draws every widget in both
themes; `docs/guides/screenshots/run.py` in ChiSurf draws the tools.

# Where to pick this up

The list of 2026-10-14 is closed. What remains is retired with the Qt host or is by design.

1. Measure: `test/test_theme_tokens.py` now scans three kinds of colour in shipped emtk
   code: (a) literal colours handed to `text_colored` / `push_style_color`; (b) literal colours handed to
   painter and draw-list calls (`fill_rect`, `add_rect_filled`, `add_text`, …); (c) module constants named as
   a surface or its text (`*_BG`, `BACKDROP`, `PANEL*`, `*TITLE*`, `*TEXT*`, `DIM`, `BRIGHT`, `*GRID*`) that are
   drawn with. It reports zero. Exempt by design: the games (`plugins/misc/games/`), which keep their own board
   palettes; the splash (`emtk/splash.py`), artwork drawn before a theme is applied. Data colours (series, gates,
   regions, graph edges) and accent rims are free to be constants. Trap: a data colour picked for the dark plot
   can vanish on a white one. Fixed so far: `burst_background` `REGION_FILL` was white at 30, and
   `tttr_time_windows` `BOUNDARY_COLOUR` was a light grey. The scan cannot see this: read a light screenshot of
   the tool on its data.
2. Open: Retired with the Qt host (S6), not emtk surfaces. `WINDOW_BG` exports that only colour a Qt
   `ControlHost` (`test_theme_tokens.qt_host_only_constants`): (a) in use: `help/gui/help_app.py` (via `help/gui/tool.py`),
   `calculator/kappa2_dist/gui/app.py` (via `gui/widgets/models/tcspc/kappa2_helpers.py`),
   `code_editor/gui/editor_app.py` (via its `gui/tool.py`), `gui/widgets/fitting/plot_settings_host.py` `BACKGROUND`;
   (b) exported, read by nothing: `fit_pages/surface.py` `BACKGROUND`, and `WINDOW_BG` in accurate_fret,
   alex_suite, burst_2cde, burst_analysis (2), burst_background, burst_browser, burst_bva, burst_fusion,
   burst_gs, burst_irf_bg, phasor_calculator, tttr_count_rate_analysis, tttr_header_edit, tttr_splitter and
   tttr_time_windows. Delete them with their Qt tools.
3. Open: Not screenshotted: the ProteinMC network page. It needs a ProteinMC fit with a labelling file. Its
   background now follows the theme, and its nodes, edges, labels and frame cursor are mid tones or theme
   text. Check it on the next ProteinMC session.

# How it works

**emtk (0.1.18, 0.1.19).** Every colour emtk draws with is a palette name in `emtk.style`.
Controls read it as they draw; a fresh immediate-mode `Style()` copies it.
`emtk.theme.apply_theme(name, styles=[…])` sets all of them at once:

- `DARK`: the shipped values, unchanged;
- `LIGHT`: designed;
- also sets `FRAME_BORDER_SIZE` (a light field needs an edge, 1 px);
- re-themes the styles it is handed;
- resets ImPlot to its automatic colours;
- notifies `on_change` listeners.

What made the old inverted "light" (`im.style_colors_light`) leave the docks dark, and was
fixed:

- 13 widget modules bound palette colours at import (`from ..style import TEXT as _TEXT`).
  They now read `emtk.style.<NAME>` at draw time.
- Plot chrome, the auto-range button, child scrollbars, markdown, chat and the tour card
  used literals. They are now palette names:
  - `PLOT_BG`, `PLOT_GRID`, `PLOT_TICK_TEXT`, `PLOT_LABEL_TEXT`, `PLOT_LEGEND_BG`, …;
  - `SCROLL_*`;
  - `HEADING_1..4`, `TEXT_NOTE`/`TIP`/`WARNING`/`DANGER`/`QUOTE`;
  - `CODE_BG`, `CODE_INLINE_BG`, `CARD_BG`.
- Host surfaces (`ControlSurface`, the wgpu and Qt hosts) cleared to a fixed (30, 32, 38).
  Without a given background they now read `HOST_BG` every frame, and so does the test
  `Driver`'s screenshot.
- A `TextEditor` without an assigned palette takes `LIGHT_PALETTE` on a light window.

`tests/test_theme.py` (emtk) holds both themes to WCAG AA:

- `TEXT` on 17 surfaces;
- headings, links, the table header and plot text on theirs.

**chisurf.**

- `chisurf/core/settings/theme.py`: `stored()` / `apply_stored()` / `choose(name)` over
  `gui.theme`. The default is `dark`, declared in `settings_chisurf.yaml`.
- The shell applies the stored theme at startup, next to the fonts.
- *Settings → Dark theme / Light theme* (`EmtkShellApp._theme_actions`, checked items)
  switches and saves.
- chiplot's emtk canvas resolves its background and axis text from `PLOT_*` unless a caller
  set them; `set_background(None)` returns to the theme. A `themed=True` text box (the fit
  plot's χ² readout) takes the theme's legend colours.
- The console picks `OUTPUT_PALETTE_LIGHT` on a light window.
- The help window, the tour card and about 45 plugin captions and status lines (errors,
  warnings, section captions) name theme colours instead of literals.
- Hand-painted green/red buttons became button roles ([UI vocabulary](ui-vocabulary.md)).

**Second pass (emtk 0.1.20 `4e3f3b0` + `d1d07c9`, chisurf).**

- The node editor follows the theme.
  - emtk: `nodes.Style.follow_theme` / `sync_theme`; a light mini map.
  - chisurf: the node-graph settings draw the grid in the theme's text colour.
    `GraphControl` rebuilds its style on a theme switch and runs host `style_hooks`, which
    keep Global View's background, now the theme's `PLOT_BG`.
- ImPlot3D is reset to automatic colours with ImPlot.
- **State-scheme canvas:** backdrop, grid, frame and plain rate badges come from the theme;
  the coloured discs and badges keep white ink.
- **ProteinMC network page:** the plot background follows the theme; the cursor, edges and
  nodes are mid tones.
- **ebFRET:** frames, dialog, titles and errors come from the theme.
- **Smaller sites:** the channel-definition cells, notebook cell headers, the Global View
  legend, help callouts, the mmfdb spectra placeholder, the IRF crosshair, the plot-settings
  grid preview and the chiplot grips.
- **Code editor:** its colour scheme defaults to `Theme` (Light on a light window, Dark on a
  dark one). A picked scheme or an edited colour wins.
- **emtk tk host:** its wheel notch comes from `tk_wheel_unit` (Tk 8.6 on macOS reports
  lines). That was the root cause of `test_tk_host`'s -360.

**Guard.** `test/test_theme_tokens.py` checks:

- no shipped emtk code hands `text_colored` / `push_style_color`, or a painter / draw-list
  call, a literal colour tuple, and draws no surface constant;
- the choice round-trips through `gui.theme`;
- the plot background follows the theme unless set;
- the Settings menu switches the theme.

Two more guards look at the colours themselves:

- `test/test_plot_colours.py` reads the sources: a fixed colour of a curve, a text or a formula
  that would be lost in one theme fails. `chisurf.emtk.plot_ink` has the way out: `ink()`,
  `readable()` for curves, `readable_text()` for texts in a window.
- `test/e2e/contrast.py` measures the screen: after its clicks, every tool of the click test is
  drawn in both themes, and each text is compared with the pixels under it. It finds what the
  sources do not show: a label on an image, a colour computed from data, a colour kept from
  before a change of the theme. A label on an image needs `implot.plot_text(..., backed=True)`.

**Screenshots read** (headless, arm64, scratch settings):

- the shell with a TCSPC Lifetime fit, dark and light. Docks, tables, fields, tabs, plots,
  the χ² box, the console and the gaps between docks all follow; nothing is left dark;
- tttr_splitter and burst_2cde in both themes.

The light shot is `docs/images/settings_theme_light.png`. User docs:
`docs/getting_started/settings.md` § Theme.

See also: [Fonts](fonts.md), [UI vocabulary](ui-vocabulary.md), [chiplot](chiplot.md).
