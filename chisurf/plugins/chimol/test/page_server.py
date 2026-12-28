"""The web page of chimol, built and served for a test.

The server packs the page's archive before it listens, which takes seconds on a fast computer and
half a minute on a busy one, so the wait ends when the server does and not after a fixed short time.
A server that ends has a reason: demo data that was never fetched here is a skip that names the files
(in CI, which fetches them, a failure), everything else is a page that cannot be built and fails with
the server's own words. Skipping on "did not start" hid both.
"""

from __future__ import annotations

import contextlib
import importlib.util
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from typing import NoReturn

import pytest

#: The repository root, the server's working directory.
ROOT = pathlib.Path(__file__).resolve().parents[4]

#: What gives a Chromium without a window WebGPU. On Linux it draws with SwiftShader, the software
#: renderer it brings along: a CI runner has no graphics card, and where there is one the test is
#: about the page and not about its driver. That takes all of these: with only the adapter in
#: software, the first screenshot destroys the page's device and every later frame is black.
CHROMIUM_FLAGS = [
    "--enable-unsafe-webgpu",
    "--enable-features=Vulkan,WebGPU",
    "--ignore-gpu-blocklist",
    *(
        [
            "--use-webgpu-adapter=swiftshader",
            "--use-vulkan=swiftshader",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--disable-vulkan-surface",
        ]
        if sys.platform.startswith("linux")
        else ["--enable-gpu"]
    ),
]


def cannot(reason: str) -> NoReturn:
    """Skip the browser tests of a computer that lacks something; in CI, where nothing may, fail."""
    if os.environ.get("CI"):
        pytest.fail(reason)
    pytest.skip(reason)


class PageNotServed(RuntimeError):
    """The page was not built or the server never listened; the text is what it printed."""


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@contextlib.contextmanager
def serve(seconds: float = 180.0) -> Iterator[str]:
    """Serve a freshly packed page; its address.

    Raises
    ------
    PageNotServed
        When the server ends, or does not listen within *seconds*.
    """
    port = _free_port()
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as printed:
        command = [sys.executable, "-m", "chimol.hosts.web.serve", "--port", str(port), "--no-open"]
        server = subprocess.Popen(command, cwd=ROOT, stdout=printed, stderr=subprocess.STDOUT)
        try:
            end = time.monotonic() + seconds
            while True:
                with contextlib.suppress(OSError):
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                    break
                if server.poll() is not None or time.monotonic() > end:
                    printed.seek(0)
                    raise PageNotServed(f"exit {server.poll()}: {printed.read()[-3000:]}")
                time.sleep(0.1)
            yield f"http://127.0.0.1:{port}/"
        finally:
            server.kill()
            server.wait(timeout=10)


@pytest.fixture(scope="module")
def page_url() -> Iterator[str]:
    """The address of the page, served for the tests of one module."""
    if importlib.util.find_spec("playwright") is None:
        cannot("needs Playwright")
    try:
        with serve() as url:
            yield url
    except PageNotServed as refused:
        if "MissingDemoData" in str(refused):
            cannot(str(refused)[str(refused).index("MissingDemoData") :])
        raise
