"""Check in a process of its own that a plugin's window can be built and drawn."""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import time
import traceback


def check_factory(spec: str, screenshot: str | None = None) -> dict:
    """Construct, render and close in a fresh subprocess; not workflow proof."""
    started = time.monotonic()
    errors = []

    class DrawErrors(logging.Handler):
        def emit(self, record):
            if record.levelno >= logging.ERROR:
                errors.append(record.getMessage())

    handler = DrawErrors()
    logging.getLogger().addHandler(handler)
    app = None
    try:
        module, attribute = spec.split(":", 1)
        app = getattr(importlib.import_module(module), attribute)()
        from emtk.testing import RecordingPainter

        for width, height in ((1200, 800), (800, 600)):
            painter = RecordingPainter()
            for _ in range(2):
                app.draw(painter, 0, 0, width, height)
            if not painter.strings:
                raise AssertionError("Native control rendered no text")
        if screenshot:
            from emtk.pil_painter import PilPainter

            painter = PilPainter(1200, 800)
            app.draw(painter, 0, 0, 1200, 800)
            painter.frame.save(screenshot)
        if errors:
            raise AssertionError(f"Native drawing logged errors: {errors}")
        return {
            "factory": spec,
            "status": "pass",
            "seconds": round(time.monotonic() - started, 3),
            "sizes": [[1200, 800], [800, 600]],
        }
    finally:
        try:
            close = getattr(app, "close", None)
            if callable(close):
                close()
        finally:
            logging.getLogger().removeHandler(handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", required=True)
    parser.add_argument("--screenshot")
    args = parser.parse_args(argv)
    try:
        result = check_factory(args.factory, args.screenshot)
    except Exception as error:
        result = {
            "factory": args.factory,
            "status": "fail",
            "error": str(error),
            "error_type": type(error).__name__,
            "traceback": traceback.format_exc(),
        }
    print(json.dumps(result))
    return int(result["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
