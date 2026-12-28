"""Cancellable isolated MEM jobs and their result/state handoff."""

from __future__ import annotations

import os
import pickle
import queue
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from emtk.i18n import tr

from chisurf.core.support.messages import plain_message


class MEMJobs:
    def __init__(self, model):
        self.model = model
        self.process = None
        self.kind = ""
        self.snapshot = None
        self.progress = (0, 0)
        self.output = []
        self.cancelled = False
        self._queue = queue.Queue()
        self._workspace = None
        self._result_path = None
        self._reader = None

    def start(self, kind, folder=None):
        if self.process is not None:
            raise RuntimeError("A MEM job is already running.")
        if (
            kind in ("run", "lcurve")
            and self.model.settings.mode == "fret"
            and self.model.donor is None
        ):
            raise ValueError("Load a donor-only spectrum before running FRET MEM.")
        if kind == "sample" and self.model.result is None:
            raise ValueError("Run MEM before sampling.")
        self.snapshot = self.model.result_snapshot if kind == "sample" else self.model.snapshot()
        self.kind = kind
        self.progress = (0, 0)
        self.output = []
        self.cancelled = False
        self._queue = queue.Queue()
        self._workspace = tempfile.TemporaryDirectory(prefix="chisurf-mem-")
        request = Path(self._workspace.name) / "request.pkl"
        self._result_path = Path(self._workspace.name) / "result.pkl"
        job = {
            "kind": kind,
            "snapshot": self.snapshot,
            "folder": folder,
            "result": self.model.result if kind == "sample" else None,
        }
        if kind == "sample":
            job["snapshot"] = {**self.snapshot, "parameters": self.model.parameters()}
        with request.open("wb") as stream:
            pickle.dump(job, stream)
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "chisurf.plugins.fluorescence_decay.maxent_decay.gui.worker",
                str(request),
                str(self._result_path),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env={
                **os.environ,
                "PYTHONUNBUFFERED": "1",
                "PYTHONIOENCODING": "utf-8",
                "MPLBACKEND": "Agg",
                # The window shows the last line printed: a library's import warning says nothing there.
                "PYTHONWARNINGS": "ignore",
            },
        )
        process = self.process

        def read():
            try:
                for line in process.stdout:
                    self._queue.put(line.rstrip("\n"))
            finally:
                process.stdout.close()

        self._reader = threading.Thread(target=read, name="mem-output", daemon=True)
        self._reader.start()
        self.model.status = f"Running {kind}…"

    def poll(self):
        import json

        while not self._queue.empty():
            line = self._queue.get_nowait()
            try:
                item = json.loads(line)
                self.progress = (int(item["done"]), int(item["total"]))
                continue  # the worker's progress record: shown as "Progress: i/n", not as text
            except (ValueError, KeyError, TypeError):
                self.output.append(line)
        if self.process is None or self.process.poll() is None:
            return False
        process, self.process = self.process, None
        if self._reader:
            self._reader.join(timeout=0.05)
        if process.returncode == 0 and self._result_path.is_file():
            with self._result_path.open("rb") as stream:
                result = pickle.load(stream)
            status = f"{self.kind} completed."
            if self.kind == "run":
                self.model.result = result
                self.model.result_snapshot = self.snapshot
                self.model.samples = None
                self.model.settings.timeshift = float(result["timeshift"])
                self.model.settings.background = float(result["background"])
                self.model.settings.irf_background = float(result["irf_background"])
                if "x_donly" in result:
                    self.model.settings.x_donly = float(result["x_donly"])
                # The solver's "converged" flag stays False on a result that 10x the iterations
                # leave unchanged (chi2 1.0409 at 200 and 2000), so it is not echoed here.
                status = f"MEM done: chi2 = {float(result['chisq']):.4g} at nu = {float(result['nu']):.4g}."
            elif self.kind == "lcurve":
                self.model.lcurve = result
                corner = result["corner_index"]
                if corner is not None:
                    self.model.settings.nu = float(10.0 ** result["log10_nu"][corner])
                    status = f"L-curve corner at nu = {self.model.settings.nu:.4g} (set): press Run MEM to use it."
                else:
                    status = "L-curve has no corner in this span: widen it and sweep again."
            else:
                self.model.samples = result
            self.model.status = status
        else:
            while not self._queue.empty():
                self.output.append(self._queue.get_nowait())
            self.model.status = self._not_finished(process.returncode)
        self._workspace.cleanup()
        self._workspace = None
        return True

    def _not_finished(self, code):
        """Why there is no result: stopped by the user, or what the worker said last."""
        step = {"run": tr("MEM"), "lcurve": tr("L-curve"), "sample": tr("Sampling")}[self.kind]
        if self.cancelled:
            return tr("{step} cancelled. Previous results kept.").format(step=step)
        said = next((line for line in reversed(self.output) if line.strip()), "")
        reason = (
            plain_message(said) if said else tr("the process ended with code {n}").format(n=code)
        )
        return tr("{step} failed: {reason}").format(step=step, reason=reason)

    def cancel(self):
        if self.process is not None and self.process.poll() is None:
            self.cancelled = True
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        self.poll()

    def close(self):
        self.cancel()
