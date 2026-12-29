"""Light path simulator: excitation, dichroics, filters and detectors of a microscope."""

# The command that the conda package installs (rattler-recipe/collect_entry_points.py reads this line).
cli_entrypoint = "lightpath-simulator=chisurf.plugins.core.lightpath_simulator.cli:cli"
