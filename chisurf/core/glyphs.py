"""Canonical emoji/glyph registry for ChiSurf UI.

This module is the single source of truth for the small pictographic glyphs
("emoticon icons") used throughout ChiSurf widget labels, actions, menus and
``icon`` metadata. Referencing the constants below draws a concept with the same
glyph everywhere.

Usage
-----
Prefer the named constants in widget labels::

    from chisurf.core.glyphs import Glyphs

    if im.button(f"{Glyphs.DELETE} Delete"): ...
    im.menu_item(f"{Glyphs.REFRESH} Refresh")

JSON manifests and view specs, which cannot import Python, use the same literals.

Presentation selectors
----------------------
Text-default symbols (``⚙`` U+2699, ``✏`` U+270F, ``♻`` U+267B, ``⚠`` U+26A0 …)
carry an explicit variation selector ``U+FE0F`` so they are drawn as colour
emoji rather than monochrome text glyphs. Emoji-default pictographs (``🗑``
family, ``🔄`` …) do not need it.
"""

from __future__ import annotations

VS16 = "️"  # emoji variation selector (forces colour presentation)


class Glyphs:
    """Canonical glyphs grouped by concept.

    Attributes are plain ``str`` constants; use them directly in f-strings.
    """

    # -- Files / IO --------------------------------------------------------
    SAVE = "💾"
    OPEN = "📂"  # open / browse / load (open folder)
    FOLDER = "📁"  # a directory as a concept (tab, tree node)
    FILE = "📄"
    IMPORT = "📥"  # import / download-into-app
    EXPORT = "📤"  # export / upload-out-of-app
    COPY = "📋"  # copy / clipboard
    DATABASE = "🗄" + VS16
    PACKAGE = "📦"
    NOTE = "📝"
    DOCS = "📚"
    BOOK = "📖"  # a guided tour (Guide)

    # -- Edit actions ------------------------------------------------------
    ADD = "➕"  # add / new row (non-destructive)
    REMOVE = "➖"  # remove a row from a list (non-destructive)
    DELETE = "🗑" + VS16  # destructive delete / trash
    EDIT = "✏" + VS16  # edit / rename
    CLEAR = "🧹"  # clear / clean up
    CLOSE = "✕"  # close / cancel / dismiss (interactive)
    CUT = "✂" + VS16

    # -- Run / playback / flow --------------------------------------------
    RUN = "▶" + VS16  # run / play / start
    STOP = "⏹" + VS16
    PAUSE = "⏸" + VS16
    REFRESH = "🔄"  # refresh / reload the view
    RESTART = "🔁"  # run it again from scratch (not "redraw" — that is REFRESH)
    RESET = "♻" + VS16  # reset to defaults / lifecycle
    LOOP = "🔁"  # repeat / loop semantics (not "refresh")
    SHUFFLE = "🔀"
    SKIP_BACK = "⏮" + VS16
    SKIP_FWD = "⏭" + VS16

    # -- Status ------------------------------------------------------------
    SUCCESS = "✅"  # status: succeeded
    ERROR = "❌"  # status: failed / error
    WARNING = "⚠" + VS16
    INFO = "ℹ" + VS16
    HELP = "❓"  # open the help for a window (the "?" help)
    CHECK = "✓"  # inline tick (pass, in tables)
    CROSS = "✗"  # inline ballot-x (fail, in tables)
    CHECKBOX_ON = "☑" + VS16
    CHECKBOX_OFF = "☐"
    PENDING = "⏳"  # busy / waiting
    STAR_ON = "★"  # favourite (filled)
    STAR_OFF = "☆"  # favourite (empty)
    FLAG = "🚩"

    # -- Navigation --------------------------------------------------------
    ARROW_RIGHT = "→"
    ARROW_LEFT = "←"
    ARROW_UP = "↑"
    ARROW_DOWN = "↓"
    UP = "⬆" + VS16
    DOWN = "⬇" + VS16

    # -- Search / view -----------------------------------------------------
    SEARCH = "🔍"  # search / filter / zoom
    EYE = "👁" + VS16  # visibility
    CHART = "📊"
    CHART_UP = "📈"
    CHART_DOWN = "📉"

    # -- Tools / config ----------------------------------------------------
    SETTINGS = "⚙" + VS16
    TOOLS = "🛠" + VS16
    TOOLBOX = "🧰"
    WRENCH = "🔧"
    TARGET = "🎯"
    TEST = "🧪"
    SCIENCE = "🔬"
    LINK = "🔗"
    PLUGIN = "🔌"
    PALETTE = "🎨"
    LABEL = "🏷" + VS16
    PIN = "📌"
    TIMER = "⏱" + VS16
    CLOCK = "🕐"
    ROBOT = "🤖"
    BRAIN = "🧠"
    DNA = "🧬"
    WAVE = "🌊"
    ANTENNA = "📡"
    SOUND = "🔊"  # sound on
    MUTE = "🔇"  # sound off
    LOCK = "🔒"
    UNLOCK = "🔓"
    KEY = "🔑"
    USER = "👤"
    USERS = "👥"
    SPARKLE = "✨"
    ROCKET = "🚀"  # launch / getting started — NOT "run": that is RUN (▶)
    CHAIN = "⛓" + VS16
    GRID = "🎛" + VS16
