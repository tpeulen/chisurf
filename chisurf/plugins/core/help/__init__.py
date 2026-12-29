"""ChiSurf Help Plugin.

Documentation browser and help resource viewer for ChiSurf.
"""

# The command that the conda package installs (rattler-recipe/collect_entry_points.py reads this line).
cli_entrypoint = "help=chisurf.plugins.core.help.cli.main:cli"
