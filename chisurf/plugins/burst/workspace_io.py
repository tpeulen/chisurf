"""The burst tools' side of the Datasets workspace: what they read, and what they write back.

A burst tool takes a **burst run** from the workspace -- a run of its photon dataset's analysis
container in the project (``<name>.pto/<run>``, shown under its photon stream;
:mod:`chisurf.core.project.analysis`) -- as an address (:mod:`chisurf.plugins.core.formats.address`), never from
a file dialog. What it computes per burst is a companion table of that run (``<run>/<table>``),
written into the same container and read back with the run by ndX's reader; it is not a dataset of
its own.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable

from chisurf.core.plugin.workspace_input import WorkspaceInputMixin

if TYPE_CHECKING:
    from chisurf.plugins.core.formats.fluorescence.run_background import RunRates

_log = logging.getLogger(__name__)

__all__ = [
    "NamedWorkspaceInput",
    "input_spec",
    "container_run_setup",
    "estimate_run_background",
    "is_burst_source",
    "photon_file",
    "plain_errors",
    "register_container",
    "run_fret_streams",
    "run_of",
    "run_setup",
]


def is_burst_source(address) -> bool:
    """True for a legacy burst-analysis folder or a measurement container (or a run in one)."""
    from chisurf.plugins.core.formats.fluorescence import burst_tree

    path = Path(str(address))
    return path.is_dir() or burst_tree.is_container_path(path)


def plain_errors(*errors: type[Exception]):
    """Decorator of a burst command: a run that is not there or holds no bursts (and any of
    *errors*) is an error line of the command, not a traceback."""
    import functools

    import click

    def decorate(command):
        @functools.wraps(command)
        def wrapped(*args, **kwargs):
            try:
                return command(*args, **kwargs)
            except (FileNotFoundError, *errors) as exc:
                raise click.ClickException(str(exc)) from exc

        return wrapped

    return decorate


def run_of(address) -> str:
    """The run named by *address* (``m000.pto/<run>`` -> ``<run>``); empty for a folder or a bare container."""
    from chisurf.plugins.core.formats.address import split_address

    _container, member = split_address(str(address))
    return str(member or "").strip("/")


def recorded_setup_for_runs(addresses: Iterable[str]) -> dict:
    """Read a common recorded detector setup; refuse to mix incompatible runs."""
    from chisurf.core.setup_channel_definition import setup_signature
    from chisurf.plugins.burst.burst_2cde.backend.services import setup_from_run

    setup, signature, missing = {}, None, False
    for address in addresses:
        try:
            candidate = setup_from_run(address)
        except (OSError, KeyError, FileNotFoundError):
            missing = True
            continue
        if not candidate.get("detectors"):
            missing = True
            continue
        fingerprint = setup_signature(candidate)
        if signature is not None and fingerprint != signature:
            raise ValueError("The selected burst runs have different recorded detector setups.")
        setup, signature = candidate, fingerprint
    if setup and missing:
        raise ValueError(
            "Some selected burst runs have no recorded detector setup; select one run at a time."
        )
    return setup


def run_setup(address) -> dict:
    """The detector setup of one burst run: the one its search recorded, else the one stored with
    the container's background estimate (:func:`.alternation_model.container_setup`); ``{}``: none.

    Every step that is given only a run reads its setup here, so the hub, the command line and
    Python apply the same detectors and gates.
    """
    from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup
    from chisurf.plugins.core.formats.address import split_address

    recorded = recorded_setup_for_runs([address])
    if recorded:
        return recorded
    container, _member = split_address(str(address))
    return container_setup(container) if container is not None else {}


def container_run_setup(container) -> dict:
    """The detector setup stored in a measurement *container*: the one its burst runs recorded, when
    they agree, else the one of its background estimate. ``{}``: none, or no container."""
    from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup
    from chisurf.plugins.core.formats.classify import container_entries
    from chisurf.plugins.core.formats.pto import SUFFIX

    container = Path(container)
    if container.suffix.lower() != SUFFIX or not container.is_file():
        return {}
    runs = [address for kind, address in container_entries(container) if kind == "bursts"]
    try:
        return recorded_setup_for_runs(runs) or container_setup(container)
    except ValueError:  # runs searched with different setups: none of them is the container's
        return {}


def run_fret_streams(address) -> dict:
    """The donor and FRET-acceptor streams of a burst run's own setup, as engine settings:
    ``donor_channels``, ``donor_micro_time_ranges`` (inclusive), ``acceptor_*``,
    ``micro_time_resolution_ps`` and, where recorded, ``file_type``. ``{}``: the run records no
    detectors, and the caller's own channels apply.

    Without the gates a PIE or ALEX run counts the directly excited acceptor photons as FRET.
    """
    from chisurf.core.fluorescence.burst.streams import fret_pair_from_workflow

    setup = run_setup(address)
    if not setup.get("detectors"):
        return {}
    pair = fret_pair_from_workflow({"channel_settings": setup})
    return {**pair["settings"], "micro_time_resolution_ps": pair["micro_time_resolution_ps"]}


def estimate_run_background(address) -> RunRates:
    """Estimate the background of one burst run from the photons around its bursts (the strict
    selection the hub and the ALEX Suite use), store it as ``<run>/background`` and return the
    rates (kHz) per detector. Empty: the run records no detectors, or the background was not
    determined (its ``reason``)."""
    from chisurf.core.fluorescence.burst.background import _applied_detectors
    from chisurf.plugins.core.formats.analysis_path import split_container_path
    from chisurf.plugins.core.formats.fluorescence.run_background import (
        RunRates,
        write_strict_background,
    )
    from chisurf.plugins.core.formats.pto import Measurement, queue_writers
    from chisurf.plugins.core.formats.staging import open_tttr

    container, run = split_container_path(address)
    streams = run_fret_streams(address)
    if container is None or not streams:
        return RunRates()
    tttr = open_tttr(str(container))
    detectors = _applied_detectors(
        tttr, run_setup(address)["detectors"], streams["micro_time_resolution_ps"]
    )
    with queue_writers(60.0), Measurement.open(container, writable=True) as measurement:
        return write_strict_background(measurement, tttr, detectors, run=run)


class NamedWorkspaceInput(WorkspaceInputMixin):
    """An Input section bound to one named ``accepts`` entry of the plugin.

    The generic mixin takes the plugin's first workspace entry (of a kind); a tool with several
    inputs of the same kind -- the bursts, a measured IRF and a measured background are all
    workspace data -- names the entry each section feeds (:attr:`workspace_input_handoff`).
    """

    workspace_input_handoff: str = ""

    def __init__(self, plugin: str = "", handoff: str = "", app: Any = None) -> None:
        if plugin:
            self.workspace_input_plugin = plugin
        if handoff:
            self.workspace_input_handoff = handoff
        self.workspace_input_app = app

    def _workspace_input(self):
        # Asked several times a frame (rows, hint): the manifest does not change while the tool is open.
        key = (self.workspace_input_plugin, self.workspace_input_handoff)
        cached = getattr(self, "_workspace_input_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        from chisurf.core.plugin.handoff import specs_of
        from chisurf.emtk.plugins import manifest

        found = None
        for spec in specs_of(manifest(self.workspace_input_plugin)):
            if spec.name == self.workspace_input_handoff and spec.from_workspace is not None:
                found = (spec, spec.from_workspace)
                break
        self._workspace_input_cache = (key, found)
        return found


def input_spec(manifest_path, handoff: str = "", *, title: str = "Input") -> dict:
    """The generated Input section (an AutoForm spec) of the ``accepts`` entry *handoff* of the
    manifest at *manifest_path* (the first workspace entry when *handoff* is empty)."""
    import json

    from chisurf.core.plugin.handoff import specs_of
    from chisurf.core.plugin.workspace_input import input_section

    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    for spec in specs_of(manifest):
        if spec.from_workspace is not None and (not handoff or spec.name == handoff):
            return {"sections": [input_section(spec.from_workspace, title=title)]}
    return {"sections": []}


def register_container(container) -> list:
    """Put a measurement container into the workspace the way the drop does: its photon streams,
    and its burst runs as children of the stream (a demo the tool generated enters this way)."""
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.plugins.core.formats.classify import container_entries

    added, stream = [], None
    for kind, address in container_entries(container):
        if kind == "photons":
            stream = register_result(address, kind="photons")
            added.append(stream)
        elif kind == "bursts":
            added.append(
                register_result(
                    address,
                    kind="bursts",
                    result_of=getattr(stream, "unique_identifier", "") if stream else "",
                )
            )
    return added


def photon_file(address) -> Path | None:
    """The file a search reads the photons of *address* from: the file itself, or the container
    whose first photon stream *address* names (``m000.pto/m000.spc`` -> ``m000.pto``; that is the
    stream read when only the container is given). ``None`` for anything else."""
    from chisurf.plugins.core.formats.address import split_address

    container, member = split_address(str(address))
    if container is None:
        return None
    if member:
        from chisurf.plugins.core.formats.pto import Measurement

        try:
            with Measurement.open(container) as measurement:
                names = measurement.photon_member_names()
        except (OSError, RuntimeError, ValueError):  # not a container with photons
            return None
        if names[:1] != [member]:
            return None
    return container.resolve()
