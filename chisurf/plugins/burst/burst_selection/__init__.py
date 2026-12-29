"""Single Molecule Burst Selection Plugin.

The tool is the emtk app ``gui.native:create_app`` over the toolkit-free model ``gui.model``; the search, the CLI and the
backend services import no GUI toolkit either.
"""

# The command that the conda package installs (rattler-recipe/collect_entry_points.py reads this line).
cli_entrypoint = "burst-selection=chisurf.plugins.burst.burst_selection.cli:cli"
