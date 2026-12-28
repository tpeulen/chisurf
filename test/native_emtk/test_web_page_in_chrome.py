"""The built page, opened in a real Chrome: it starts, fits, finds and fits bursts, saves -- and sends nothing.

Everything else about the page is tested without a browser; this is the check that it runs in one.
It needs a built site and is skipped without::

    python -m chisurf.web.pyodide_files pyodide-files
    python -m chisurf.web --build-only --out site --pyodide pyodide-files
    CHISURF_WEB_SITE=site pytest test/native_emtk/test_web_page_in_chrome.py

Chrome draws in software (SwiftShader), so no graphics card is needed or used. ``CHISURF_CHROME``
names the program when it is not called ``google-chrome``.
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

SITE = os.environ.get("CHISURF_WEB_SITE", "")
CHROME = os.environ.get("CHISURF_CHROME") or shutil.which("google-chrome") or shutil.which("chrome")
PHOTONS = Path(__file__).resolve().parents[2] / (
    "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/m000.spc"
)
#: Seconds the page may take to start (Python, NumPy and SciPy are unpacked and imported).
START_LIMIT = 420.0

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not SITE, reason="CHISURF_WEB_SITE names no built page"),
]

#: Software rendering only; no request of the browser's own.
FLAGS = (
    "--headless=new",
    "--no-sandbox",
    "--no-first-run",
    "--no-default-browser-check",
    "--no-proxy-server",
    "--password-store=basic",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--disable-extensions",
    "--disable-gpu-watchdog",
    "--disable-hang-monitor",
    "--disable-renderer-backgrounding",
    "--disable-background-timer-throttling",
    "--remote-allow-origins=*",
    "--remote-debugging-port=0",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--enable-unsafe-webgpu",
    "--use-webgpu-adapter=swiftshader",
    "--enable-features=Vulkan",
    "--use-vulkan=swiftshader",
    "--window-size=1400,900",
)


class _Files(http.server.SimpleHTTPRequestHandler):
    """The built page's files, without a line per request."""

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - the base class' name
        pass


class Page:
    """The page over Chrome's DevTools protocol: run Python in it, see its requests."""

    def __init__(self, socket) -> None:
        self.socket = socket
        self.requests: list[str] = []
        #: What the page wrote to the browser's console as an error.
        self.errors: list[str] = []
        self.sent = 0

    def send(self, method: str, **params):
        self.sent += 1
        number = self.sent
        self.socket.send(json.dumps({"id": number, "method": method, "params": params}))
        while True:
            message = json.loads(self.socket.recv(timeout=600))
            if message.get("method") == "Network.requestWillBeSent":
                self.requests.append(message["params"]["request"]["url"])
            elif message.get("method") in ("Runtime.consoleAPICalled", "Runtime.exceptionThrown"):
                self._console(message["params"])
            if message.get("id") == number:
                assert "error" not in message, f"{method}: {message['error']}"
                return message["result"]

    def _console(self, said: dict) -> None:
        """Keep an error; a page whose Python has died never answers, so that one is raised."""
        if "exceptionDetails" in said:
            problem = said["exceptionDetails"]
            text = (problem.get("exception") or {}).get("description") or problem["text"]
        elif said["type"] == "error":
            text = " ".join(str(a.get("value") or a.get("description") or "") for a in said["args"])
        else:
            return
        self.errors.append(text)
        # "... fatal error. ...", "The cause of the fatal error was:", and then the cause
        assert "cause of the fatal" not in "".join(self.errors[-2:-1]), "\n".join(self.errors)

    def js(self, code: str):
        reply = self.send(
            "Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True
        )
        problem = reply.get("exceptionDetails")
        assert not problem, (problem.get("exception") or {}).get("description") or problem["text"]
        return reply["result"].get("value")

    def python(self, code: str):
        """Run *code* in the page's Python; its last expression, which must be a JSON text."""
        # not runPythonAsync: that one runs on a small stack of its own, the page's events do not
        return json.loads(self.js(f"emtkPyodide.runPython({json.dumps(code)})"))

    def until(self, condition: str, what: str, limit: float = 180.0) -> None:
        """Wait until the Python expression *condition* holds, with the page drawing meanwhile."""
        end = time.monotonic() + limit
        while not self.python(f"json.dumps(bool({condition}))"):
            assert time.monotonic() < end, f"{what}: {self.python('json.dumps(shell.data.status)')}"
            self.js("emtkRedraw(); 0")
            time.sleep(0.3)


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    """The page, started; one Chrome for the whole file."""
    from websockets.sync import client  # not skipped without it: a skip would pass for a test

    assert CHROME, "no Chrome found; CHISURF_CHROME can name it"
    folder = Path(SITE).resolve()
    assert (folder / "index.html").is_file(), f"{folder} holds no built page"
    profile = tmp_path_factory.mktemp("chrome")
    handler = functools.partial(_Files, directory=str(folder))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_address[1]}/"
    environment = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "LD_PRELOAD")}
    with (profile / "chrome.log").open("wb") as log:
        chrome = subprocess.Popen(
            [CHROME, *FLAGS, f"--user-data-dir={profile / 'profile'}", "about:blank"],
            stdout=log,
            stderr=log,
            env={**environment, "HOME": str(profile)},
        )
    try:
        port_file = profile / "profile" / "DevToolsActivePort"
        end = time.monotonic() + 60
        while not (port_file.is_file() and port_file.read_text(encoding="utf-8").strip()):
            assert chrome.poll() is None and time.monotonic() < end, "Chrome did not start"
            time.sleep(0.2)
        port = port_file.read_text(encoding="utf-8").split()[0]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=30) as reply:
            target = next(t for t in json.load(reply) if t["type"] == "page")
        with client.connect(target["webSocketDebuggerUrl"], max_size=None) as socket:
            page = Page(socket)
            page.address = address
            for domain in ("Runtime", "Page", "Network"):
                page.send(f"{domain}.enable")
            page.send(
                "Browser.setDownloadBehavior", behavior="allow", downloadPath=str(profile / "out")
            )
            page.downloads = profile / "out"
            page.send("Page.navigate", url=address)
            end = time.monotonic() + START_LIMIT
            state = ""
            while True:
                time.sleep(1.0)
                state = page.js(
                    "(globalThis.emtkReady ? 'ready ' : '') + (globalThis.emtkError || '')"
                    " + ' / ' + (document.getElementById('status')?.textContent || '')"
                )
                if state.startswith("ready"):
                    break
                assert "failed" not in state and time.monotonic() < end, state
            page.python("import js, json; shell = js.emtkPage.app; json.dumps(0)")
            yield page
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=20)
        except subprocess.TimeoutExpired:
            chrome.kill()
        server.shutdown()
        server.server_close()


IDLE = (
    "not shell.data.busy and not shell.data._dirty and not shell.project.busy"
    " and shell.data.session is not None"
)


def test_the_example_is_read_and_fitted(page):
    page.until(IDLE, "the session")
    page.python("shell.data.read.use_demo(); shell.data.read.load(); json.dumps(0)")
    page.until(
        f"{IDLE} and any(r['name'] == 'fcs_demo' for r in shell.data.datasets.datasets)", "read"
    )
    page.python("shell.data.datasets.add_fit(); json.dumps(0)")
    page.until(f"{IDLE} and shell.data.analysis.info", "the analysis")
    page.python("shell.data.analysis.run_fit(); json.dumps(0)")
    page.until(IDLE, "the fit")
    chi2r = page.python("json.dumps(float(shell.data.analysis.info['chi2r']))")
    assert chi2r == pytest.approx(0.870, abs=0.002)  # the installed program's value


def test_the_project_is_handed_to_the_browser_as_a_download(page):
    page.python(
        "shell.project._save_file(__import__('pathlib').Path('/tmp/session.cs.pto')); json.dumps(0)"
    )
    page.until(IDLE, "the save")
    saved = page.downloads / "session.cs.pto"
    end = time.monotonic() + 60
    while not saved.is_file():
        assert time.monotonic() < end, "the browser got no download"
        page.js("emtkRedraw(); 0")
        time.sleep(0.5)
    assert saved.stat().st_size > 10_000


def test_bursts_are_found_in_a_photon_file(page):
    import base64

    data = base64.b64encode(PHOTONS.read_bytes()).decode("ascii")
    step = 4_000_000
    page.js("globalThis._photons = ''; 0")
    for start in range(0, len(data), step):
        page.js(f"globalThis._photons += {json.dumps(data[start : start + step])}; 0")
    found = page.python(
        """
import base64, tempfile, os
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisSettings, BurstDetectionSettings, DeltaMacroTimeFilterSettings, PhotonFilterSettings)
from chisurf.plugins.burst.burst_selection.api.selection import analyze_file
folder = tempfile.mkdtemp()
path = os.path.join(folder, "m000.spc")
with open(path, "wb") as out:
    out.write(base64.b64decode(js.globalThis._photons))
settings = AnalysisSettings()
settings.photon_filter = PhotonFilterSettings(
    channels=[0, 1, 8, 9], filter_active=False,
    delta_macro_time_filter=DeltaMacroTimeFilterSettings(dT_min=0.0), max_gap=4)
settings.burst_detection = BurstDetectionSettings(min_photons=20, photon_window=10, time_window=1e-3)
result = analyze_file(path, settings=settings, output_dir=folder)
json.dumps(len(next(iter(result.dataframes.values()))))
"""
    )
    assert found == 3857  # the installed program's number


#: The example of Burst MLE: 16 simulated bursts of 1000 photons, read from its files; the response
#: and the background are taken from them and every burst is fitted, photon by photon and from its
#: histogram (two different functions of tttrlib; the second one shares its work among threads).
#: The rows of each model, as JSON.
LIFETIMES = """
import json
from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel
model = MleViewModel()
model.load_example()
model.session.auto_extract()
found = {}
for name in ("photonmle", "fit23"):
    model.session.set_model(name)
    model.refit()
    model.run_batch(force=True)
    found[name] = [{k: float(v) for k, v in row.items() if isinstance(v, (int, float))}
                   for row in model.burst_results]
rows = json.dumps(found)
"""


def test_the_single_bursts_get_the_lifetimes_of_the_installed_program(
    page, tmp_path_factory, monkeypatch
):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path_factory.mktemp("settings")))
    here: dict = {}
    exec(LIFETIMES, here)  # noqa: S102 - the text above, once here and once in the page
    installed = json.loads(here["rows"])
    in_page = page.python(LIFETIMES + "rows")
    assert list(in_page) == list(installed) == ["photonmle", "fit23"]
    for model, rows in installed.items():
        assert len(in_page[model]) == len(rows) == 16
        for ours, theirs in zip(in_page[model], rows, strict=True):
            assert ours == pytest.approx(theirs, rel=1e-6, abs=1e-9, nan_ok=True), model


def test_no_request_leaves_the_page(page):
    """Data stay on the user's computer; the page loads nothing but its own files."""
    assert any(url.endswith("app.zip") or "app.zip?" in url for url in page.requests)
    own = urllib.parse.urlsplit(page.address).netloc
    foreign = {
        url
        for url in page.requests
        if not url.startswith(("data:", "blob:", "about:"))
        and urllib.parse.urlsplit(url).netloc != own
    }
    assert not foreign
