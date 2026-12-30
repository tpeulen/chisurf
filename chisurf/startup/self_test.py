"""``python -m chisurf --self-test``: does this installation work, without opening a window?

The build pipeline runs it with the Python of every installer it made, and a user can run it when
something looks broken. It imports the packages ChiSurf calculates with, reads the reference data
(which checks their checksum), finds a data folder of IMP.bff, loads every example the *Load
example* buttons load, saves a project and opens it again, and makes two fits with a known answer.
Everything is written to a temporary folder. One line per check goes to stdout; the process ends
with 1 when one of them failed.
"""

from __future__ import annotations

import importlib
import pathlib
import tempfile
import time
import traceback
from collections.abc import Callable, Iterator
from typing import Any

PACKAGES = ("tttrlib", "IMP.bff", "emtk", "chimol", "mmfdb", "ndxplorer", "glfw", "wgpu")


def check_packages(folder: pathlib.Path) -> str:
    """Import what ChiSurf calculates and draws with."""
    names = []
    for name in PACKAGES:
        module = importlib.import_module(name)
        names.append(f"{name} {getattr(module, '__version__', '')}".strip())
    return ", ".join(names)


def check_reference_data(folder: pathlib.Path) -> str:
    """Read the dye references, whose checksum the reader compares, and the assistant's prompts."""
    from chisurf.core.agent.example_prompts import load_examples
    from chisurf.core.fluorescence.dyes import _entries_from_package

    dyes, prompts = _entries_from_package(), load_examples()
    if not dyes or not prompts:
        raise ValueError(f"{len(dyes)} dye references, {len(prompts)} example prompts")
    return f"{len(dyes)} dye references, {len(prompts)} example prompts"


def check_structure_data(folder: pathlib.Path) -> str:
    """Look a data folder of IMP.bff up, as the rotamer dyes and the side chains do.

    ``linker`` is in every installer; ``rotamer_library`` is found by the same lookup but fetched on
    first use, and this check works without a network.
    """
    import IMP.bff

    found = pathlib.Path(IMP.bff.get_data_path("linker"))
    files = [p for p in found.rglob("*") if p.is_file()]
    fetched = [n for n in IMP.bff.get_data_registry() if n.startswith("rotamer_library/")]
    if not files or not fetched:
        raise ValueError(
            f"{len(files)} linker files in {found}, {len(fetched)} rotamer files known"
        )
    return f"{len(files)} linker files, {len(fetched)} rotamer files to fetch on first use"


def demo_modules() -> list[str]:
    """Return the name of every ``demo`` module of the program."""
    root = pathlib.Path(__file__).resolve().parents[1]
    parts = [p.relative_to(root.parent).with_suffix("").parts for p in root.rglob("demo.py")]
    return sorted(".".join(p) for p in parts if not {"test", "tests"} & set(p))


def _paths(result: Any) -> Iterator[pathlib.Path]:
    """Yield the files and folders a producer returned (a path, or a mapping or list of them)."""
    if isinstance(result, dict):
        result = list(result.values())
    if isinstance(result, (list, tuple)):
        for item in result:
            yield from _paths(item)
    elif isinstance(result, pathlib.Path):
        yield result


def _exists(path: pathlib.Path) -> bool:
    """Whether *path* is a file, a folder, or a run that its container has."""
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.analysis_path import list_runs

    if path.exists():
        return True
    container, member = split_address(path)
    return bool(container and member) and member in list_runs(container)


def check_example(name: str, folder: pathlib.Path) -> str:
    """Load the example of the module *name*; what it returned must exist."""
    result = importlib.import_module(name).make_demo(folder / name.replace(".", "_"))
    paths = list(_paths(result))
    missing = [str(p) for p in paths if not _exists(p)]
    if missing or not paths:
        raise FileNotFoundError(", ".join(missing) or "the example names no file")
    return ", ".join(p.name for p in paths)


def check_project(folder: pathlib.Path) -> str:
    """Save a session with one curve and read it back."""
    import numpy as np

    from chisurf.core.data import DataCurve
    from chisurf.core.project import capture_session, load_project, save_project

    x = np.arange(4, dtype=float)
    curve = DataCurve(x=x, y=x**2, name="self-test")
    path = pathlib.Path(save_project(capture_session([curve], [], name="self-test"), folder / "p"))
    load_project(path)
    return path.name


def check_correlation_fit(folder: pathlib.Path) -> str:
    """Fit the example correlation curve; its diffusion time and number of molecules are known."""
    import chisurf.core.data as data
    from chisurf.core.experiments.fcs import demo
    from chisurf.core.fitting.fit import FitGroup
    from chisurf.core.models.parse import ParseModel

    tau, g, sd = demo.demo_curve()
    fit = FitGroup(data=data.DataGroup([data.DataCurve(x=tau, y=g, ey=sd)]), model_class=ParseModel)
    fit.fit_range = 0, len(tau)
    s2 = demo.ASPECT_RATIO**2
    fit.model.func = f"b+1/n/(1+x/t)/(1+x/({s2}*t))**0.5"
    fit.model.find_parameters()
    values = {p.name: p for p in fit.model.parameters}
    values["b"].value, values["n"].value, values["t"].value = 1.0, 1.0, 1.0
    fit.run()
    found = values["n"].value, values["t"].value
    for value, truth in zip(found, (demo.N_MOLECULES, demo.TAU_DIFFUSION_MS), strict=True):
        if abs(value / truth - 1.0) > 0.1:
            raise ValueError(f"N, tau_D = {found}")
    return f"N = {found[0]:.3g}, diffusion time {found[1]:.3g} ms, chi2r {fit.chi2r:.2f}"


def check_lifetime_fit(folder: pathlib.Path) -> str:
    """Fit a simulated decay with the lifetimes 0.5 ns and 4 ns."""
    import numpy as np

    from chisurf.plugins.fluorescence_decay.lltf.core.convolve import convolve_lifetime_spectrum
    from chisurf.plugins.fluorescence_decay.lltf.core.fitter import Decay

    time_ns = np.arange(1024) * 0.032
    irf = np.exp(-0.5 * ((np.arange(1024) - 60.0) / 4.0) ** 2)
    irf /= irf.sum()
    model = np.zeros(1024)
    convolve_lifetime_spectrum(model, np.array([0.6, 0.5, 0.4, 4.0]), irf, time_axis=time_ns)
    counts = np.random.default_rng(0).poisson(model / model.max() * 20000.0).astype(float)
    result = Decay(counts, irf, time_ns).fit(
        n_lifetimes=2,
        seed=0,
        find_optimal=False,
        plot_probabilities=False,
        plot_weighted_residuals=False,
        save_intermediate_results=False,
    )
    lifetimes = sorted(float(t) for t in result["lifetime_spectrum"][1::2])
    if not np.allclose(lifetimes, (0.5, 4.0), rtol=0.05):
        raise ValueError(f"lifetimes {lifetimes}")
    return ", ".join(f"{t:.2f} ns" for t in lifetimes)


def checks() -> list[tuple[str, Callable[[pathlib.Path], str]]]:
    """Return every check as its name and a call that takes the folder it may write to."""
    examples = [
        (f"example {name.removeprefix('chisurf.').removesuffix('.demo')}", name)
        for name in demo_modules()
    ]
    return [
        ("packages", check_packages),
        ("reference data", check_reference_data),
        ("structure data", check_structure_data),
        *((label, lambda folder, n=name: check_example(n, folder)) for label, name in examples),
        ("project", check_project),
        ("correlation fit", check_correlation_fit),
        ("lifetime fit", check_lifetime_fit),
    ]


def run() -> int:
    """Run every check and print its result; 0 when all passed, 1 otherwise."""
    failed = []
    with tempfile.TemporaryDirectory(prefix="chisurf-self-test-", ignore_cleanup_errors=True) as f:
        for label, check in checks():
            start = time.perf_counter()
            try:
                said, word = check(pathlib.Path(f)), "ok    "
            except Exception:  # noqa: BLE001 - one broken part must not hide the next
                said, word = traceback.format_exc(), "FAILED"
                failed.append(label)
            print(f"{word} {label} ({time.perf_counter() - start:.1f} s): {said}", flush=True)
    print(f"{len(failed)} checks failed: {', '.join(failed)}" if failed else "ChiSurf works")
    return 1 if failed else 0


__all__ = ["check_example", "checks", "demo_modules", "run"]
