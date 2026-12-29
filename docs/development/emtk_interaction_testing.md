---
type: Development Note
title: Testing a window without a screen
description: How a ChiSurf window is drawn, clicked and typed into in a test with no screen, with the two drivers, the scratch settings and the test that opens every plugin.
tags: [development, headless, emtk, interaction, testing]
audience: developer
---

# Testing a window without a screen

A ChiSurf window is an emtk app. An app draws into a painter and gets events
(pointer, wheel, keys, dropped files) from its host. A test is such a host: it
draws the app into a painter that records, and sends the events a user would
make. No screen and no window system are needed.

## What a user can do with the keyboard

A form moves the focus with Tab and Shift-Tab inside its window. Enter and
Space press a focused button or toggle. Left and Right move a slider; Up and
Down change a focused choice. A text field is edited after Tab moved into it.
The focused control has an outline.

![A form with a focused control](../guides/figures/emtk_keyboard_focus.png)

A plugin window puts back its size, its place and its dock layout. A place
outside the screen is not used.

The documentation browser uses the font and the font size of the program.
**Reset zoom** returns to that size. Code keeps its own font.

![Documentation using the application font](../guides/figures/emtk_help_font.png)

## The painters

`emtk.testing.RecordingPainter` records every text and rectangle an app draws.
A test asks it what is on the window:

```python
from emtk.testing import RecordingPainter

painter = RecordingPainter()
app.draw(painter, 0, 0, 900, 600)
assert "Run" in " ".join(painter.strings)
```

Draw two or three frames before you read: a form measures in the first frame
and lays out in the next.

## The driver of emtk

`emtk.testing.Driver` sends events to an app and finds a control by its name
or by its caption:

```python
from emtk.keys import KEY_RETURN, KEY_TAB
from emtk.testing import Driver

driver = Driver(app, (1100, 720))
driver.frame(2)
print(driver.ids())
driver.click("run")
driver.settle(timeout=30)
driver.press(KEY_TAB)
driver.press(KEY_RETURN)
driver.screenshot("renders/checked.png")
app.close()
```

| Call | What it does |
|---|---|
| `frame(n)`, `draw()` | draw frames |
| `ids()`, `rect(name)` | the controls that can be reached, the rectangle of one |
| `hover`, `click`, `wheel` | pointer events on a name, a caption or a position |
| `press`, `key`, `type`, `escape` | keys and typed text |
| `compose`, `commit` | text of an input method |
| `settle(timeout)` | wait until the workers of the app have ended |
| `screenshot(path)` | write the window as a PNG |

A name that is not on the window raises `LookupError`. Workers that do not
end raise `TimeoutError`. A control without a rectangle (an image canvas with
no data) is not in `ids()`. The driver does not close the app.

## The driver of ChiSurf

`chisurf.plugins.emtk_test_input.Driver` is the driver of the click tests of
the plugins. It sends only what a host sends and calls no method of the model,
so a test with it shows that a control works the way a user works it.

```python
from chisurf.plugins.emtk_test_input import Driver

driver = Driver(app)                      # 1200 x 800 (px)
driver.draw()
driver.click_name("run")                  # a control by the name the app gave it
driver.click_text("Load example")         # a button by its caption
driver.type_into_name("threshold", "12")  # click the field, type, Enter
assert driver.drawn("Done")
driver.screenshot("renders/my_tool.png")
```

| Call | What it does |
|---|---|
| `draw(frames)`, `resize(size)` | draw frames, change the size |
| `rect(name)`, `text_rect(label)`, `drawn(label)` | where a control or a text is, whether a text is on the window |
| `click`, `click_name`, `click_text`, `drag`, `wheel` | pointer events |
| `type`, `enter`, `press`, `escape`, `delete`, `type_into`, `type_into_name` | keys and typed text |
| `drop(*paths)` | drop files on the window |
| `screenshot(path)` | write the window as a PNG |

## Keep a test away from the user's data

A test of a window must not read or write the settings and the database of
the person who runs it.

```python
from chisurf.plugins.emtk_hermetic import hermetic, real_chisurf_untouched  # noqa: F401
```

`hermetic` points the home folder, the settings and the database at a
temporary folder for every test of the module. `real_chisurf_untouched` fails
the module when a file in the real `~/.chisurf` changed.

## Look at the picture

A test that passes says nothing about a cut label, a status box over a panel
or two tab bars on top of each other. Write a PNG with `screenshot` and look
at it, at the first size of the window and at a narrow one.

## The test that opens every plugin

`test/e2e/test_click_all_plugins.py` opens every plugin that has a window,
each in a process of its own with scratch settings, and works its controls,
its tooltips and its guided tour. A worker writes a JSON result, a log and a
PNG to `renders/e2e`. A plugin whose window cannot be built, a control that
cannot be reached, a missing tooltip and a tour step without a target are
failures; no plugin is skipped. `test/e2e/test_click_all_harness.py` tests
the test itself.

```bash
pixi run -e test test-e2e                                                 # all
pixi run -e test python -m pytest test/e2e/test_click_all_plugins.py -k fret_calculator -q
```

## Which tests run when

| Task | Tests |
|---|---|
| `pixi run -e test test` | all without the markers `slow`, `e2e`, `gui`, `widget` |
| `pixi run -e test test-gui` | marker `gui` or `widget`: tests that drive a window or a control |
| `pixi run -e test test-e2e` | marker `e2e`: every plugin opened without a screen |
| `pixi run -e test test-slow` | marker `slow` |

The tasks build the compiled libraries first (`build-extensions`).
