# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
import importlib.util
import os
import sys

sys.path.insert(0, os.path.abspath('..'))
sys.path.insert(0, os.path.abspath('_ext'))

for _mod in [
    '../modules/chimol',
    '../modules/ndxplorer',
    '../modules/mmfdb/src',
    '../modules/chinet',
]:
    _abs = os.path.abspath(_mod)
    if os.path.exists(_abs) and _abs not in sys.path:
        sys.path.insert(0, _abs)


# -- Project information -----------------------------------------------------

project = 'chisurf'
copyright = '2025, chisurf developers'
author = 'chisurf developers'

# The full version, including alpha/beta/rc tags
release = '1.0'


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.doctest',
    'sphinx.ext.viewcode',
    'sphinx.ext.napoleon',
    # Marks manual pages that no human has signed off. The hard release gate is
    # the separate `docs-check-reviewed` task.
    'review_banner',
    # `{cite}`key`` against docs/references/bibliography.yaml — the same module
    # the in-application help browser expands with, so a citation reads and
    # links identically in both.
    'cite_role',
    # `{src}`path#symbol`` -- the code editor in the app, the repository
    # browser on the website. Addressed by symbol, never by line number.
    'src_role',
    # `[text](chisurf:tool/<id>)` -- opens the tool in the app; on the website it
    # leads to the tool's page of the reference. Also the line "In ChiSurf".
    'program_links',
    # Renders the `sources:` front-matter block as a visible Sources section.
    # The docs are CC BY-SA 4.0, so a page adapting outside material owes
    # attribution -- and attribution nobody can see discharges nothing.
    'source_attribution',
]

# Set to False to build the manual without human-review banners.
review_banner_enabled = True

# Set to False to build without the per-page Sources sections.
source_attribution_enabled = True

autosummary_generate = False
numpydoc_show_class_members = False
numpydoc_class_members_toctree = False

# Tolerate 'Modes' section used in ChiSurfAPI docstring (NumPy-style allows it)
numpydoc_validate = False

suppress_warnings = [
    'autodoc.cannot_be_local_function',
    # The developer API page autodocs chisurf.server, whose optional `dto`
    # submodule was removed; tolerate the import-time miss on that dev-only page.
    'autodoc.import_object',
]

_missing_c_extensions = []
for _pkg in ['tttrlib', 'chinet', 'chimol']:
    try:
        __import__(_pkg)
    except ImportError:
        _missing_c_extensions.append(_pkg)

if _missing_c_extensions:
    from sphinx.ext.autodoc.mock import MockFinder
    sys.meta_path.insert(0, MockFinder(_missing_c_extensions))

autodoc_mock_imports = _missing_c_extensions

for optional_extension in [
    'numpydoc',
    'sphinx_autodoc_typehints',
    'myst_parser',
]:
    if importlib.util.find_spec(optional_extension) is not None:
        extensions.append(optional_extension)

# -- MyST (Markdown) configuration -------------------------------------------
# Enable dollar/inline math, colon-fenced directives (```{toctree}``` etc.),
# and auto-generated header anchors so cross-references resolve.
myst_enable_extensions = [
    'dollarmath',       # $...$ and $$...$$ math in Markdown
    'colon_fence',      # ::: fenced directives
    'deflist',
    'attrs_inline',
]
myst_heading_anchors = 3

# Number figures/tables so ``:numref:`` works for theory <-> screenshot links.
numfig = True
numfig_format = {'figure': 'Figure %s', 'table': 'Table %s'}
suppress_warnings.append('myst.header')

# Add any paths that contain templates here, relative to this directory.
templates_path = ['_templates']

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = [
    '_build',
    'Thumbs.db',
    '.DS_Store',
    '_old_manual',
    'README.md',
    # Planning papers stay in the repository and are not part of the built site.
    'development/prd_*.md',
    'development/*_prd.md',
    'development/*_plan.md',
    'development/*_todo.md',
    'development/review_*.md',
    'development/client_server_next_steps.md',
    'development/client_server_agent_entrypoint.md',
    'development/zmq_migration_review_notes.md',
    'development/measurement_data_analysis_database_scope.md',
]


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#
html_theme = 'sphinx_rtd_theme' if importlib.util.find_spec('sphinx_rtd_theme') else 'alabaster'

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builder finishes
# and put into the build directory. The builtin copy mechanism is used.
# html_static_path = ['_static']


def _no_signature_for_data(app, what, name, obj, options, signature, return_annotation):
    """Stop signature handlers from treating a module-level type alias as a call.

    numpydoc's handler sees a callable such as ``dict[str, Any]`` and returns
    ``dict``'s docstring signature; Sphinx 9 then indexes an empty signature
    list for a ``data`` object and raises. A non-``None``, non-string result
    ends the handler chain without a signature.
    """
    if what in ('data', 'attribute'):
        return (None, None)
    return None


def setup(app):
    """Register the documentation build's local Sphinx hooks."""
    app.connect('autodoc-process-signature', _no_signature_for_data, priority=100)
