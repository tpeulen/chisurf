import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="Run slow tests (reader-heavy PDB, TTTR, etc.) without selecting them by -m",
    )


def pytest_collection_modifyitems(config, items):
    """Skip slow tests of a run that did not ask for them.

    This hook sees the items of the whole run, not only those of this folder. ``pytest -m slow``
    asks for the slow tests by name, so the hook must leave them alone: it used to skip all of
    them and the ``test-slow`` task passed without running anything.
    """
    if config.getoption("--run-slow") or "slow" in (config.option.markexpr or ""):
        return
    skip_slow = pytest.mark.skip(reason="Use --run-slow or -m slow to include")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)
