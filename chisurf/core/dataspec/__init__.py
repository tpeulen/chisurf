"""UI-agnostic description of an editor (a declarative dataset → editor spec).

This package is the chisurf-native, guidata-like vocabulary for declaring *how
a structured, typed object wants to be edited* — without importing or
referencing any GUI toolkit. It is the contract that enforces the
strict split between data/computation (``chisurf/core``) and presentation
(``chisurf/gui``):

* An object returns a :class:`ModelView` describing its editor. It is plain,
  picklable data — dataclasses of strings, numbers and dicts.
* Anything that needs a real widget (a bespoke panel, a plot) is referenced by
  a *string key* and a *target attribute name*, never by a widget class. The
  GUI side owns a registry that maps those keys to concrete widgets.

Because this package is pure data, an entire editor can be inspected and
asserted in a headless test with no GUI toolkit::

    spec = model.view_spec()
    assert any(s.target == "lifetimes" for s in spec.sections)

It was lifted out of ``chisurf.core.models.view_spec`` so editors for
models, settings, metadata and tool panels can all be declared the same way;
``chisurf.core.models.view_spec`` remains as a backwards-compatible shim. The
model editor (:mod:`chisurf.emtk.model_editor`) is the renderer that consumes
these descriptors.
"""

from __future__ import annotations

import dataclasses
import json
import pathlib

from chisurf import typing
from chisurf.core.support.i18n import tr


@dataclasses.dataclass(frozen=True)
class Section:
    """Base type for every section in a :class:`ModelView`.

    A section describes one block of the editor. Subclasses carry the
    information the GUI needs to build that block. The ``target`` field, when
    set, names an attribute on the bound object (resolved with ``getattr``)
    so the descriptor itself stays free of object references.
    """

    #: Attribute name on the model resolved by the renderer (e.g. ``"lifetimes"``).
    target: typing.Optional[str] = None
    #: Optional title shown for the section. Falls back to the group name.
    title: typing.Optional[str] = None
    #: Whether the section is initially visible (e.g. nuisances may be hidden).
    visible: bool = True
    #: Human-readable description of the control. By default the renderer maps
    #: this to the widget's tooltip, so every section type can carry inline help
    #: straight from the ``.view.json``.
    description: str = ""
    #: Only meaningful for a direct child of a :class:`DockAreaSection`: panels
    #: sharing a ``dock_group`` open as tabs in one split instead of each taking
    #: a column of its own. They stay separate docks -- draggable, closable and
    #: individually restorable -- this only decides the initial arrangement.
    dock_group: str = ""
    #: Only meaningful for a direct child of a :class:`DockAreaSection`: the
    #: panel is built and registered but starts hidden, so it is one click away
    #: in the dock's restore menu without taking room by default.
    start_hidden: bool = False
    #: Condition that hides the section entirely: ``{target, attr,
    #: equals|not_equals}``. AutoForm honours it on panels; emtk on any section.
    hidden_when: typing.Optional[typing.Mapping[str, typing.Any]] = None
    # -- line layout, read by ``emtk.view_form`` (AutoForm lays out with Qt's
    # -- own size policies and ignores these) ---------------------------------
    #: Fixed width of the control, in pixels.
    width: typing.Optional[float] = None
    #: Share of a line's spare width; ``0`` keeps the natural width.
    weight: typing.Optional[float] = None
    #: Never narrower than this many pixels.
    min_width: typing.Optional[float] = None
    #: Never narrower than this many characters.
    min_chars: typing.Optional[int] = None
    #: A line too crowded for every control wraps before this one.
    wrap_before: bool = False
    #: ``False``: a wrapped line starts at the left edge, not under the first control.
    wrap_indent: typing.Optional[bool] = None
    #: ``"start"``: a long text shows its end (a path); ``"end"`` its start.
    elide: typing.Optional[str] = None
    #: ``False`` on a slider: the slider alone, its value written on it.
    field: typing.Optional[bool] = None
    #: A choice's list gets a filter field at its top.
    filter: typing.Optional[bool] = None


@dataclasses.dataclass(frozen=True)
class ParameterGroupTableSection(Section):
    """A compact table of parameters from one :class:`FittingParameterGroup`.

    Instead of rendering each parameter as a standalone row of widgets (the
    :class:`ParameterGroupSection` approach), this renders all parameters in a
    single ``QTableView`` with columns for the name, value, fixed flag, bounds
    and error estimate. Each column is editable where it makes sense (value,
    fixed, bounds) and boolean columns use a click-to-toggle checkbox delegate.

    The list of visible columns is controlled via the ``columns`` attribute;
    when empty all columns are shown.  Column identifiers are:

    * ``"name"`` – parameter label (read-only)
    * ``"value"`` – current value (editable float)
    * ``"fixed"`` – fix/release checkbox (editable)
    * ``"bounds_lo"`` – lower bound (editable when bounds are enabled)
    * ``"bounds_hi"`` – upper bound (editable when bounds are enabled)
    * ``"bounds_on"`` – enable/disable bounds checkbox (editable)
    * ``"error"`` – error estimate (read-only)
    """

    #: Optional group method returning parameters to *exclude* from this table
    #: (same semantics as :attr:`ParameterGroupSection.exclude_source`).
    exclude_source: typing.Optional[str] = None
    #: Optional method returning the parameters to show, in order, instead of
    #: taking ``parameters_all``.
    #:
    #: For a model that carries its own parameters rather than delegating to a
    #: nested group -- a chain model's contour and persistence lengths, a
    #: maximum-entropy model's grid settings -- ``parameters_all`` is everything
    #: including the nuisance groups, so there is no target that means "just
    #: these". Naming them explicitly is what lets such a set be a table instead
    #: of a column of standalone parameter rows.
    parameters_source: typing.Optional[str] = None
    #: Parameters packed side by side per row (``1`` = one per row).
    #:
    #: For a group whose parameters come in fixed tuples -- PDDEM's per-fluorophore
    #: A/B pairs -- a flat one-per-row list hides the pairing that is the whole
    #: structure of the group. With ``row_width: 2`` the ordering supplied by
    #: :attr:`parameters_source` is read row-major, so A and B sit next to each
    #: other.
    row_width: int = 1
    #: Whether the section header can fold/unfold the table.
    collapsible: bool = True
    #: Initial fold state (``True`` = start collapsed).
    collapsed: bool = False
    #: Optional condition that folds the section: ``{target, attr, equals}``.
    collapsed_when: typing.Optional[typing.Mapping[str, typing.Any]] = None
    #: Visible column subset. When empty all columns are shown.
    columns: typing.Tuple[str, ...] = ()
    #: Column captions for each slot when :attr:`row_width` exceeds one.
    slot_labels: typing.Tuple[str, ...] = ()
    #: Row captions when :attr:`row_width` exceeds one. Without them the first
    #: column numbers the rows, which names nothing when the rows are *quantities*
    #: rather than interchangeable components.
    row_labels: typing.Tuple[str, ...] = ()
    #: Method on the target returning the row captions, for labels the model owns.
    row_labels_source: typing.Optional[str] = None


@dataclasses.dataclass(frozen=True)
class ParameterGroupSection(Section):
    """A static grid of the parameters of one :class:`FittingParameterGroup`.

    The renderer resolves ``target`` to a parameter group on the model and
    lays out every parameter using the existing parameter-widget factory. Most
    per-parameter metadata (label, bounds, fixed, units) already lives on the
    parameters. Priors are the one thing a model author may want to *declare* in
    the ``.view.json`` (a default Bayesian/MAP prior), so :attr:`priors` maps a
    parameter name to a prior-state dict applied to that parameter when the
    section is built.
    """

    #: Number of columns in the grid, or ``None`` for the configured default.
    n_col: typing.Optional[int] = None
    #: Optional group method returning parameters to *exclude* from this grid
    #: (e.g. ``"_rotation_parameters"`` so anisotropy's fixed params render here
    #: while the variable rotation components render in a dynamic group).
    exclude_source: typing.Optional[str] = None
    #: Whether the section header can fold/unfold its parameters.
    collapsible: bool = True
    #: Initial fold state (``True`` = start collapsed).
    collapsed: bool = False
    #: Optional condition that folds the section: ``{target, attr, equals}``.
    collapsed_when: typing.Optional[typing.Mapping[str, typing.Any]] = None
    #: Optional per-parameter priors declared in the view spec, keyed by
    #: parameter name and valued by a prior-state dict
    #: (e.g. ``{"tau1": {"kind": "normal", "mu": 2.0, "sigma": 0.3}}``). A
    #: ``UniformPrior`` spec folds onto the parameter's bounds; ``None`` clears
    #: any prior. Invalid specs are ignored with a warning. See
    #: :mod:`chisurf.core.fitting.priors`.
    priors: typing.Optional[typing.Mapping[str, typing.Any]] = None


@dataclasses.dataclass(frozen=True)
class DynamicGroupSection(Section):
    """A variable-length list of parameter rows with add/remove controls.

    Used by models whose component count is user-controlled (lifetimes,
    Gaussian distance distributions, FRET rates, ...). The renderer drives the
    add/remove buttons through the *model's own* ``append``/``pop`` methods, so
    the structural definition of "what a row is" stays exclusively in the
    model.
    """

    #: Labels of the controls; purely cosmetic.
    add_label: str = "add"
    remove_label: str = "del"
    #: Number of parameters that make up one logical row (e.g. 2 for an
    #: amplitude/lifetime pair). The renderer lays ``parameters_all`` out in a
    #: grid this many columns wide so paired parameters share a row.
    row_width: int = 1
    #: Minimum number of rows that must remain.
    min_rows: int = 1
    #: Optional keys of registered extra controls rendered in the header
    #: (e.g. ``("lifetime_link",)`` for the link/read menus).
    header_keys: typing.Tuple[str, ...] = ()
    #: Group method called to add a component (default ``"append"``; anisotropy
    #: uses ``"add_rotation"``).
    append_method: str = "append"
    #: Group method called to remove the last component (default ``"pop"``;
    #: anisotropy uses ``"remove_rotation"``).
    remove_method: str = "pop"
    #: Optional group method returning *only* the parameters that make up the
    #: rows (default: all of ``parameters_all``). Lets a group with fixed plus
    #: variable parameters expose only the variable ones here.
    rows_source: typing.Optional[str] = None
    #: Whether the section wraps its rows in a wrapper CollapsibleBox.
    #: Set False when the section sits inside a PanelSection that already provides
    #: the fold chrome (e.g. the Lifetimes and Anisotropy panels).
    collapsible: bool = True
    #: Initial fold state (``True`` = start collapsed).
    collapsed: bool = False
    #: Optional condition that folds the section: ``{target, attr, equals}``.
    collapsed_when: typing.Optional[typing.Mapping[str, typing.Any]] = None
    #: When set, each ``row_width`` group of params is rendered in its own
    #: CollapsibleBox titled ``"{component_title} {n}"``.  Requires
    #: ``collapsible=False`` (the outer box is suppressed; components provide
    #: the per-item fold chrome instead).
    component_title: typing.Optional[str] = None
    #: Row-rendering style. ``"grid"`` (default) lays each parameter out as a
    #: standalone spin-box row, ``row_width`` per line. ``"table"`` renders the
    #: components as a single ``QTableView`` where each ``row_width`` group of
    #: parameters is one row and its columns repeat side by side (an amplitude
    #: block then a lifetime block), so paired parameters stay adjacent while
    #: sharing the compact Value/Fixed/Lo/Hi/Bounds/Error columns of the other
    #: parameter tables. ``"list"`` renders the same parameters **one per row**
    #: in a :class:`ParameterGroupTableSection`-style table — the vertical
    #: alternative for a narrow host, where a wide component (six numbers for a
    #: 2-D Gaussian) would otherwise need a dozen columns; the row still knows
    #: which component it belongs to, ``row_width`` rows at a time. Ignored when
    #: ``component_title`` is set.
    style: str = "grid"
    #: ``style:"table"`` only. Visible per-slot column subset, from the same
    #: identifiers :class:`ParameterGroupTableSection` uses (``value``,
    #: ``fixed``, ``bounds_lo``, ``bounds_hi``, ``bounds_on``, ``error``); empty
    #: shows all of them. A host whose parameters no fit optimises leaves out
    #: ``error`` rather than carrying one empty column per slot.
    columns: typing.Tuple[str, ...] = ()
    #: ``style:"table"`` only. Column titles for the slots. A slot is otherwise
    #: named after its parameter in the first component, which a group that
    #: starts empty does not have.
    slot_labels: typing.Tuple[str, ...] = ()
    #: Whether an edit is also sent to the fitting backend. ``False`` for a group
    #: that is not part of any fit (nDXplorer's constants and Gaussians), whose
    #: edits the backend could only answer "fit not found".
    remote: bool = True


@dataclasses.dataclass(frozen=True)
class CurveInputSection(Section):
    """A data-curve picker bound to the model via an action (e.g. the IRF).

    Some groups need a *curve* input, not a scalar parameter: convolution needs
    an IRF, generic needs a background curve, corrections needs a linearization
    table. They all share one shape — an experimental-data selector whose
    selection dispatches an action carrying the chosen curve's index and name,
    plus an optional "unload" action. Encoding that shape here (rather than a
    bespoke widget) keeps these inputs authorable in the ``.view.json`` while the
    GUI owns the single generic selector widget.

    The renderer dispatches ``select_action`` with payload
    ``{index_key: <idx>, name_key: <name>, "fit_index": <i>}`` on selection and
    ``unload_action`` (if set) on unload.
    """

    #: Label shown next to the selector (e.g. ``"IRF"``).
    label: str = "Curve"
    #: Action dispatched when a curve is selected. Required to be useful.
    select_action: str = ""
    #: Action dispatched when the curve is unloaded. Optional.
    unload_action: str = ""
    #: Payload key carrying the selected curve's dataset index.
    index_key: str = "idx"
    #: Payload key carrying the selected curve's name.
    name_key: str = "name"
    #: Optional attribute (on the target group) holding the current curve, read
    #: to display its name; e.g. ``"irf"``.
    name_attr: typing.Optional[str] = None
    #: Fixed payload merged into both dispatches (e.g. ``{"slot": "response"}``),
    #: so one action can serve every curve input a model declares.
    action_fixed: typing.Mapping[str, typing.Any] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class PanelSection(Section):
    """A foldable group box that contains an ordered list of child sections.

    This is how the editor is organised into the familiar collapsible blocks
    (Convolution, Generic, Corrections, Lifetimes, Anisotropy). Children are
    rendered in declaration order, so authoring the special controls (a curve
    input, a choice) *before* the ``parameter_group`` places them at the top of
    the panel — matching the hand-written widgets.

    ``collapsed`` sets the initial fold state; ``collapsed_when`` folds the panel
    when a model attribute has a given value (e.g. fold anisotropy under magic
    angle): ``{"target": "anisotropy", "attr": "polarization_type",
    "equals": "vm"}``. Use ``"not_equals"`` instead of ``"equals"`` to fold a
    panel *unless* the attribute has the given value (e.g. a diffusion-mode
    selector where each mode's panel should be the only one expanded); pair
    with a ``choice`` section that sets ``rebuild_on_change`` so switching the
    mode live re-folds every panel bound to it. ``hidden_when`` (same
    ``{target, attr, equals|not_equals}`` shape) goes further: the whole panel
    — header included — is removed from the layout via ``setVisible(False)``
    instead of just folding its body. Use it when an "irrelevant" panel should
    disappear entirely rather than sit there collapsed (e.g. only the active
    diffusion-mode panel should even be visible).
    """

    #: Whether the panel header can fold/unfold its contents.
    collapsible: bool = True
    #: Initial fold state (``True`` = start collapsed).
    collapsed: bool = False
    #: Optional condition that folds the panel: ``{target, attr, equals|not_equals}``.
    collapsed_when: typing.Optional[typing.Mapping[str, typing.Any]] = None
    #: How many label/field pairs to pack per row for the panel's simple fields
    #: (value/choice/toggle). ``None`` uses the renderer default; ``1`` gives a
    #: single-column form layout that saves horizontal space in narrow docks.
    n_col: typing.Optional[int] = None
    #: Ordered child sections rendered inside the panel.
    sections: typing.Tuple[Section, ...] = ()


@dataclasses.dataclass(frozen=True)
class ChoiceSection(Section):
    """A one-of-N selector (combo/radio) bound to a model attribute or action.

    Covers the bespoke enum controls the hand-written widgets carried: the
    convolution type (``per``/``exp``/``full``), the linearization smoothing
    window, the polarization type. Either it binds directly to ``attr`` on the
    ``target`` group (``setattr`` then a model update), or it dispatches
    ``set_action`` with ``{**action_fixed, value_key: <choice>, "fit_index": i}``.
    Options are listed inline, or sourced from a named list via
    ``options_source`` (e.g. ``"window_function_types"``). A model-backed
    ``options_source`` may return either a flat list of values or a list of
    ``(value, label)`` pairs — the pair form lets a dynamic combo display a
    human-readable label while committing the raw value (e.g. a foreign-key
    dropdown showing ``"3 — Alexa 488"`` but storing ``3``).
    """

    label: str = "Choice"
    #: Attribute on the target group to get/set (direct-binding mode).
    attr: typing.Optional[str] = None
    #: Inline option values (the values written to the model attribute).
    options: typing.Tuple[str, ...] = ()
    #: Optional display labels; when set, labels[i] is shown but options[i] is committed.
    labels: typing.Tuple[str, ...] = ()
    #: Named source for options resolved GUI-side (e.g. ``"window_function_types"``).
    options_source: typing.Optional[str] = None
    #: Action dispatched on change instead of ``setattr`` (action-binding mode).
    set_action: str = ""
    #: Fixed payload merged into the dispatch (e.g. ``{"correction_type": "..."}``).
    action_fixed: typing.Mapping[str, typing.Any] = dataclasses.field(default_factory=dict)
    #: Payload key carrying the chosen value.
    value_key: str = "value"
    #: Render hint: ``"combo"`` or ``"radio"``.
    style: str = "combo"
    #: For combo style: allow free-typing in addition to picking (editable combo).
    #: Typed text that is not among ``options`` is committed verbatim. Ignored for
    #: ``"radio"`` style.
    editable: bool = False
    #: Optional model *method* invoked with the chosen value on change (for tool
    #: view-models that are not in the action registry). Complements ``attr``.
    call: str = ""
    #: Optional model methods backing an add/remove button pair next to a combo
    #: (managed/dynamic combos). ``remove`` is called with the current value.
    add_action: str = ""
    add_label: str = "+"
    remove_action: str = ""
    remove_label: str = "−"
    #: When ``True``, changing the selection schedules a deferred full rebuild
    #: of the hosting AutoForm (like a tool-specific host's combo-driven
    #: ``rebuild()``, generalized here) so sibling panels whose
    #: ``collapsed_when``/``not_equals`` is bound to this same attribute
    #: re-fold immediately. Opt-in and scoped to this section only — unlike a
    #: plain ``call``, it never fires for ``value``/``toggle`` edits, so it is
    #: safe for a discrete mode selector without risking a rebuild mid-drag on
    #: a spin box or slider elsewhere in the form.
    rebuild_on_change: bool = False


@dataclasses.dataclass(frozen=True)
class ToggleSection(Section):
    """A boolean checkbox bound to a model attribute or action.

    Covers ``do_convolution`` and the on/off correction flags. Like
    :class:`ChoiceSection` it either sets ``attr`` on the ``target`` group or
    dispatches ``set_action`` with the boolean under ``value_key``.
    """

    label: str = "Enabled"
    attr: typing.Optional[str] = None
    #: Optional model *method* invoked with the new value on change (tool view-models).
    call: str = ""
    set_action: str = ""
    action_fixed: typing.Mapping[str, typing.Any] = dataclasses.field(default_factory=dict)
    value_key: str = "value"


@dataclasses.dataclass(frozen=True)
class ValueSection(Section):
    """A single scalar field (int / float / string) bound to the object.

    The generic typed-field primitive (the ``IntItem`` / ``FloatItem`` /
    ``StringItem``), selected via ``kind``. Like :class:`ChoiceSection`
    and :class:`ToggleSection` it either writes ``attr`` on the ``target`` group
    (``setattr``) or dispatches ``set_action`` with the value under
    ``value_key``. The numeric bounds/step/decimals/suffix only apply to the
    ``int``/``float`` kinds; ``placeholder`` applies to ``str``/``text``. The
    ``text`` kind renders a multi-line editor and ``date`` an ISO-date editor.
    """

    label: str = "Value"
    #: One of ``"int"``, ``"float"``, ``"str"``, ``"text"`` (multi-line),
    #: ``"expression"`` (a one-line equation in Python syntax, coloured by whether
    #: it parses and shown beside its typeset form), ``"date"``
    #: (ISO ``yyyy-MM-dd``), ``"file"`` (line edit + browse button) or
    #: ``"directory"`` (the same, browsing for a folder).
    kind: str = "str"
    #: Attribute on the target group to get/set (direct-binding mode).
    attr: typing.Optional[str] = None
    #: Optional model *method* invoked with the new value on change (tool view-models);
    #: for ``kind="file"`` it is called with the chosen path after picking.
    call: str = ""
    #: Action dispatched on change instead of ``setattr`` (action-binding mode).
    set_action: str = ""
    #: Fixed payload merged into the dispatch.
    action_fixed: typing.Mapping[str, typing.Any] = dataclasses.field(default_factory=dict)
    #: Payload key carrying the new value.
    value_key: str = "value"
    #: Numeric constraints (int/float kinds).
    minimum: typing.Optional[float] = None
    maximum: typing.Optional[float] = None
    step: typing.Optional[float] = None
    decimals: int = 3
    suffix: str = ""
    #: Placeholder text (str kind).
    placeholder: str = ""
    #: Render the field as read-only (display/output field).
    read_only: bool = False
    #: Let the field grow to fill spare vertical space (``text`` kind only, e.g.
    #: a JSON/log preview that should fill its panel instead of staying compact).
    expand: bool = False
    #: Presentation of the numeric editor: ``""`` a plain spin box,
    #: ``"scientific"`` a spin box in exponent notation, ``"slider"`` a spin box
    #: paired with a slider. Without this field the renderer's ``getattr`` fell
    #: back to ``""`` for every value section, so neither style was reachable.
    style: str = ""
    #: ``"slider"`` pairs the spin box with a slider. ``scale = "log"`` then maps
    #: the slider travel logarithmically, which is the only usable mapping when
    #: the range spans decades -- a linear slider over 0.01…100 spends 99 % of
    #: its travel above 1, where nothing interesting happens.
    scale: str = ""


@dataclasses.dataclass(frozen=True)
class ToggleRowSection(Section):
    """Multiple boolean checkboxes rendered on a single horizontal line.

    Replaces a run of individual :class:`ToggleSection` items when they share
    a line (e.g. Pile-up / DNL / Reverse in the corrections panel).
    Each entry in ``items`` is a mapping with keys ``target``, ``attr``, ``label``.
    """

    items: typing.Tuple[typing.Mapping[str, str], ...] = ()


@dataclasses.dataclass(frozen=True)
class ButtonRowSection(Section):
    """A horizontal row of action buttons, each invoking a model method.

    Each entry in ``buttons`` is a mapping with keys ``label``, ``action`` (the
    model method called with no arguments on click) and optional ``description``.
    Lets tool toolbars (load / clear / export …) be authored in JSON instead of a
    custom widget.

    When ``menu`` is non-empty the row collapses into a single popup
    ``QToolButton`` labelled ``menu`` (e.g. ``"🛠️ Tools"``); the buttons become its
    menu actions. Emoji in the labels act as inline icons, keeping toolbars
    space-efficient.
    """

    buttons: typing.Tuple[typing.Mapping[str, str], ...] = ()
    menu: str = ""


@dataclasses.dataclass(frozen=True)
class TableSection(Section):
    """A record table driven by a model-provided row source.

    This is the generic table primitive for admin/list panels. The view spec
    declares columns as ``{"key": ..., "label": ...}`` mappings; the renderer
    asks ``source`` on the bound model for rows (a list of mappings or objects).
    ``activated_call`` optionally names a model method that receives the row dict
    when the user double-clicks a row.
    """

    #: Model attribute or zero-argument method returning row mappings/objects.
    source: str = ""
    #: Ordered column declarations. Each mapping supports ``key``, ``label``,
    #: optional ``width`` and optional ``description``.
    columns: typing.Tuple[typing.Mapping[str, typing.Any], ...] = ()
    #: Optional model method called with the row dict on double-click.
    activated_call: str = ""
    #: Optional model attribute updated with the selected row dict.
    selected_attr: str = ""
    #: Optional model method called with the row dict whenever the selection
    #: changes (``{}`` when it is cleared). A master list driving a detail panel
    #: is the commonest table idiom there is, and ``selected_attr`` covers it only
    #: for a model willing to expose a property setter that reacts.
    selected_call: str = ""
    #: Minimum table height in pixels.
    height: int = 0
    #: Let the table fill the spare vertical space of its panel/dock instead of
    #: staying at ``height`` with empty space below it.
    expand: bool = False
    #: Allow cell editing.  Changes are sent to ``update_call`` as
    #: ``(row_index, column_key, value)``.
    editable: bool = False
    #: Optional model method receiving ``(row_index, column_key, value)``.
    update_call: str = ""


@dataclasses.dataclass(frozen=True)
class CustomSection(Section):
    """A bespoke, hand-written widget referenced by string ``key``.

    This is the escape hatch that keeps unlimited customization possible while
    preserving the boundary: the model only emits a key and a target attribute;
    the concrete widget is registered on the GUI side under that key. The
    optional ``options`` dict is passed through to the widget unchanged.
    """

    #: Registry key resolved on the GUI side. Required for custom sections.
    key: str = ""
    #: Free-form options forwarded to the custom widget constructor.
    options: typing.Mapping[str, typing.Any] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class PlotSection(Section):
    """An inline plot embedded in the editor, declared entirely in the spec.

    The model exposes a method named ``source`` that returns the data to plot
    as a list of *series* mappings, each with keys ``x``, ``y`` and optionally
    ``name``, ``color``, ``width`` and ``style`` (``"solid"``/``"dash"``/
    ``"dot"``). The renderer calls ``getattr(model, source)()`` and can be asked
    to re-read it via ``AutoForm.refresh_plots()`` when the model changes.
    """

    #: Name of the model method returning the list of series mappings.
    source: str = ""
    x_label: str = ""
    y_label: str = ""
    #: Optional model method returning ``{"x_label", "y_label", "log_x", "log_y"}``
    #: (any subset), re-read on every refresh. For a plot whose axes depend on the
    #: data rather than on the spec: a browser showing an FCS lag axis in
    #: milliseconds on a log scale, then a decay axis in nanoseconds on a linear
    #: one, cannot state either in JSON, and an axis labelled ``x`` in both is how
    #: the two get confused.
    axes_source: str = ""
    #: Maximum plot height in pixels (0 = unconstrained).
    height: int = 0
    log_x: bool = False
    log_y: bool = False
    legend: bool = True
    #: Right-click context menu (per-axis log/linear, autoscale, export).
    context_menu: bool = True
    #: Fixed axis ranges ``[min, max]``; empty means autoscale. Use them when the
    #: quantity has a natural domain (an efficiency lives in 0…1) that a few
    #: divide-by-almost-zero outliers would otherwise blow up.
    x_range: typing.Tuple[float, ...] = ()
    y_range: typing.Tuple[float, ...] = ()
    #: Draw the y axis downward. Set it whenever the plot is in *image*
    #: coordinates: rows run top-to-bottom in an image, so a plot of positions
    #: drawn beside the image it came from is mirrored without this, and the
    #: two views silently disagree about where anything is.
    invert_y: bool = False


@dataclasses.dataclass(frozen=True)
class DockAreaSection(Section):
    """A rearrangeable/floatable dock area hosting child sections as panels.

    Each child section (typically a :class:`PlotSection` or a panel) becomes a
    drag-and-drop dock tab in a ChiSurf ``DockArea`` — the same mechanism the fit
    windows use for their plots, but declared entirely in the ``.view.json``.
    """

    #: Child sections, each rendered as one dock panel.
    sections: typing.Tuple[Section, ...] = ()
    #: Optional minimum height (pixels) for the dock area (0 = unconstrained).
    height: int = 0
    #: Initial arrangement of the panels. ``""`` (default) stacks them as tabs;
    #: ``"horizontal"`` places them left-to-right, ``"vertical"`` top-to-bottom.
    #: The user can still drag panels into any tab/split afterwards.
    split: str = ""
    #: Relative initial size of each split *group*, one entry per group (or per
    #: child when no child declares a ``dock_group``). Without it every group
    #: gets an equal share, which turns six panels into six unreadable slivers;
    #: the numbers are weights, not pixels.
    sizes: typing.Tuple[int, ...] = ()
    #: When set, the dock arrangement (splits/tabs/sizes) is remembered across
    #: sessions under this plugin-unique settings key (typically the plugin's
    #: ``state_namespace``).
    persist: str = ""


@dataclasses.dataclass(frozen=True)
class InfoSection(Section):
    """A read-only rich-text (HTML/Markdown) display block.

    The declarative counterpart of the hand-written ``QTextBrowser`` panels used
    for help text and live status (settings health, optional-dependency checks).
    The content is either the static ``text`` field, or — when ``source`` is set
    — the string returned by that zero-argument model method, re-read whenever the
    form refreshes (so status panels stay live). ``is_markdown`` renders the
    content as Markdown instead of HTML.
    """

    #: Static content shown when ``source`` is empty. HTML unless ``is_markdown``.
    text: str = ""
    #: Optional model *method* (no args) returning the content string; when set it
    #: overrides ``text`` and is re-read on every ``refresh``.
    source: str = ""
    #: Render ``text``/``source`` as Markdown rather than HTML.
    is_markdown: bool = False
    #: Optional minimum height in pixels (0 = let the content size the block).
    height: int = 0
    #: Optional maximum height in pixels (0 = unbounded). Set it for a short live
    #: status line so it cannot expand into the panel's spare space.
    max_height: int = 0
    #: Draw the whole text over as many lines as it needs. Without it the form shows the first
    #: sentence on one line and the rest where the pointer rests.
    wrap: bool = False


@dataclasses.dataclass(frozen=True)
class WizardStepSection(Section):
    """One step (page) of a :class:`WizardSection`.

    Renders its ordered ``sections`` as the step body (bound to the same model as
    the surrounding form, exactly like a :class:`PanelSection`). ``title`` names
    the step in the navigation list; ``subtitle`` is shown above the body. A step
    can be marked ``optional`` (never blocks navigation) and can declare a
    ``complete_when`` condition — ``{"target", "attr", "equals"}``, the same shape
    as :attr:`PanelSection.collapsed_when` — used to show a ✓ and (when the wizard
    is ``linear``) to gate the *Next* button.
    """

    #: Sub-heading shown above the step body.
    subtitle: str = ""
    #: Optional emoji/icon shown next to the step in the navigation list.
    icon: str = ""
    #: Ordered child sections making up the step body.
    sections: typing.Tuple[Section, ...] = ()
    #: When ``True`` the step never blocks navigation even in a linear wizard.
    optional: bool = False
    #: Condition marking the step complete: ``{target, attr, equals}``.
    complete_when: typing.Optional[typing.Mapping[str, typing.Any]] = None


@dataclasses.dataclass(frozen=True)
class WizardSection(Section):
    """A directed, two-column stepper hosting an ordered list of steps.

    The declarative wizard primitive: a left navigation list of :class:`steps
    <WizardStepSection>` plus a right content pane and a Back/Next/Finish bar —
    the same two-column arrangement as the Settings tool, but guided. Each step's
    body is authored as ordinary sections, so an entire multi-page wizard is
    described in a ``.view.json`` with no Qt. Reusable for any wizard, not just
    onboarding.

    When ``linear`` is set, *Next* is disabled until the current step is complete
    (its ``complete_when`` holds, or it is ``optional``); prior steps stay
    clickable so the user can revisit them.
    """

    #: Ordered steps of the wizard.
    steps: typing.Tuple[WizardStepSection, ...] = ()
    #: Width (pixels) of the left navigation column.
    nav_width: int = 200
    #: Gate *Next* on step completion when ``True``.
    linear: bool = False
    #: When set, the last-viewed step index is remembered across sessions under
    #: this settings key (typically the plugin's ``state_namespace``).
    persist: str = ""


@dataclasses.dataclass(frozen=True)
class PlotSpec:
    """A plot referenced by string ``key`` plus toolkit-agnostic ``options``.

    Replaces direct references to plot classes (e.g. ``cs.gui.plots.LinePlot``)
    that would otherwise leak the GUI into the model. The GUI registry maps
    ``key`` -> plot class.
    """

    #: Registry key, e.g. ``"line"``, ``"residual"``, ``"distribution"``.
    key: str
    #: Options forwarded to the plot, e.g. axis scales and labels.
    options: typing.Mapping[str, typing.Any] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class ModelView:
    """Complete, UI-agnostic description of an editor.

    Returned by :meth:`chisurf.core.models.model.Model.view_spec`. Contains the
    ordered list of editor sections and the ordered list of plots.
    """

    sections: typing.Tuple[Section, ...] = ()
    plots: typing.Tuple[PlotSpec, ...] = ()

    def flat_sections(self) -> typing.List[Section]:
        """Return all sections in depth-first order, recursing into containers.

        Allows callers to find any section type regardless of nesting depth.
        Every container is walked — panels, dock areas and wizard steps alike —
        because a caller asking "which sections does this view have?" is asking
        about the view, not about how it happens to be arranged. Recursing into
        panels only made a whole tool invisible to introspection the moment its
        layout was wrapped in a ``dock_area``, which is how most tools are laid
        out; the checks that walk a spec (bound targets, documented controls)
        then passed by finding nothing at all.
        """
        result: typing.List[Section] = []
        seen: typing.Set[int] = set()

        def _walk(secs):
            for s in secs:
                if id(s) in seen:
                    continue
                seen.add(id(s))
                result.append(s)
                # a wizard holds its pages as ``steps``, every other container ``sections``
                _walk(getattr(s, "sections", None) or getattr(s, "steps", None) or ())

        _walk(self.sections)
        return result

    def section_targets(self) -> typing.List[str]:
        """Return the resolved target attribute names of all sections (including nested).

        Convenience accessor for headless tests and introspection.
        """
        return [s.target for s in self.flat_sections() if s.target is not None]


#: Maps the ``"type"`` field of a JSON section to its dataclass.
_SECTION_TYPES = {
    "panel": PanelSection,
    "parameter_group_table": ParameterGroupTableSection,
    "parameter_group": ParameterGroupSection,
    "dynamic_group": DynamicGroupSection,
    "curve_input": CurveInputSection,
    "choice": ChoiceSection,
    "toggle": ToggleSection,
    "toggle_row": ToggleRowSection,
    "button_row": ButtonRowSection,
    "table": TableSection,
    "value": ValueSection,
    "custom": CustomSection,
    "plot": PlotSection,
    "dock_area": DockAreaSection,
    "info": InfoSection,
    "wizard": WizardSection,
    "wizard_step": WizardStepSection,
}


#: Scalar section fields holding user-facing text that is localized on parse.
_TEXT_KEYS = (
    "title",
    "description",
    "label",
    "suffix",
    "placeholder",
    "add_label",
    "remove_label",
    "component_title",
    "subtitle",
    "text",
    "x_label",
    "y_label",
    "menu",
)

#: Keys carrying user-facing text inside the per-item dicts of ``items`` /
#: ``buttons`` / ``columns`` (toggle_row / button_row / table sections).
_ITEM_TEXT_KEYS = ("label", "description", "title")


def _tr_item(item: typing.Mapping[str, typing.Any]) -> dict:
    """Return a copy of a nested item dict with its text keys localized."""
    out = dict(item)
    for k in _ITEM_TEXT_KEYS:
        v = out.get(k)
        if isinstance(v, str) and v:
            out[k] = tr(v)
    return out


def _section_from_dict(d: typing.Mapping[str, typing.Any]) -> Section:
    """Build a :class:`Section` from a JSON dict, validating its ``type``.

    User-facing text (section titles, labels, descriptions, button captions,
    table headers, …) is localized here via :func:`chisurf.core.support.i18n.tr` — the
    single seam every ``view.json`` spec passes through. With no translation
    backend installed (headless/server) this is the identity function.
    """
    kind = d.get("type", "parameter_group")
    cls = _SECTION_TYPES.get(kind)
    if cls is None:
        raise ValueError(f"unknown section type {kind!r}; expected one of {sorted(_SECTION_TYPES)}")
    fields = {f.name for f in dataclasses.fields(cls)}
    kwargs = {k: v for k, v in d.items() if k in fields}
    # Localize scalar text fields in place.
    for k in _TEXT_KEYS:
        v = kwargs.get(k)
        if isinstance(v, str) and v:
            kwargs[k] = tr(v)
    # tuples for frozen/hashable dataclasses
    if "header_keys" in kwargs and kwargs["header_keys"] is not None:
        kwargs["header_keys"] = tuple(kwargs["header_keys"])
    if "options" in kwargs and kwargs["options"] is not None:
        # CustomSection.options is a free-form Mapping forwarded to the widget; every other
        # section (ChoiceSection) uses a tuple of choices.
        if cls is CustomSection:
            kwargs["options"] = dict(kwargs["options"])
        else:
            kwargs["options"] = tuple(kwargs["options"])
    for key in ("x_range", "y_range"):
        if kwargs.get(key) is not None:
            kwargs[key] = tuple(float(v) for v in kwargs[key])
    if "labels" in kwargs and kwargs["labels"] is not None:
        # Choice option display strings — localize each.
        kwargs["labels"] = tuple(tr(x) if isinstance(x, str) and x else x for x in kwargs["labels"])
    if "columns" in kwargs and kwargs["columns"] is not None:
        if cls is TableSection:
            kwargs["columns"] = tuple(_tr_item(c) for c in kwargs["columns"])
        else:
            kwargs["columns"] = tuple(kwargs["columns"])
    # panels nest child sections — parse them recursively
    if "sections" in kwargs and kwargs["sections"] is not None:
        kwargs["sections"] = tuple(_section_from_dict(s) for s in kwargs["sections"])
    # wizard steps nest like panels; a step dict need not spell out its type.
    if "steps" in kwargs and kwargs["steps"] is not None:
        kwargs["steps"] = tuple(
            _section_from_dict({"type": "wizard_step", **dict(s)}) for s in kwargs["steps"]
        )
    # ToggleRowSection items / ButtonRowSection buttons must be tuples of plain
    # dicts; localize their user-facing label/description/title text.
    if "items" in kwargs and kwargs["items"] is not None:
        kwargs["items"] = tuple(_tr_item(item) for item in kwargs["items"])
    if "buttons" in kwargs and kwargs["buttons"] is not None:
        kwargs["buttons"] = tuple(_tr_item(b) for b in kwargs["buttons"])
    return cls(**kwargs)


@dataclasses.dataclass
class ParameterGroupView:
    """Adapter that makes a ``FittingParameterGroup`` renderable with no JSON.

    The design calls for "a ``FittingParameterGroup`` *is* a ``DataSet`` view
    automatically". This is that adapter: wrap any parameter group and the
    result exposes a :meth:`view_spec` describing a single
    :class:`ParameterGroupSection`, so ``AutoForm(ParameterGroupView(group))``
    renders the group's parameters (with their bounds/fixed/link metadata)
    without authoring a ``.view.json``.

    The group is duck-typed (only ``parameters_all``/``name`` are read), so this
    stays free of any GUI or fitting-internals import and the module remains
    Qt-free.

    Parameters
    ----------
    group : object
        A ``FittingParameterGroup`` (or anything the renderer's
        ``ParameterGroupSection`` path accepts).
    title : str or None
        Header text; defaults to the group's ``name``.
    n_col : int or None
        Grid column count, or ``None`` for the configured default.
    collapsible, collapsed : bool
        Foldable-section behaviour, mirroring :class:`ParameterGroupSection`.
    """

    group: typing.Any
    title: typing.Optional[str] = None
    n_col: typing.Optional[int] = None
    collapsible: bool = True
    collapsed: bool = False

    def view_spec(self) -> ModelView:
        """Return a one-section :class:`ModelView` over the wrapped group."""
        title = self.title if self.title is not None else getattr(self.group, "name", "")
        return ModelView(
            sections=(
                ParameterGroupSection(
                    target="group",
                    title=title,
                    n_col=self.n_col,
                    collapsible=self.collapsible,
                    collapsed=self.collapsed,
                ),
            )
        )


class _SettingsGroup:
    """Bind one dict level so AutoForm can get/set its keys as attributes.

    AutoForm reads and writes a section's bound value through ``getattr`` /
    ``setattr`` on the object resolved from the section's ``target``. This wraps
    the *live* dict level so edits mutate it in place; an optional ``on_change``
    callback fires after every write. Keys that are never bound to an editor are
    simply left untouched, so non-scalar values (callables, lists, colours)
    round-trip exactly.
    """

    def __init__(self, data: dict, on_change: typing.Optional[typing.Callable] = None):
        object.__setattr__(self, "_data", data)
        object.__setattr__(self, "_on_change", on_change)

    def __getattr__(self, name):
        data = object.__getattribute__(self, "_data")
        try:
            return data[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def __setattr__(self, name, value):
        data = object.__getattribute__(self, "_data")
        data[name] = value
        on_change = object.__getattribute__(self, "_on_change")
        if on_change is not None:
            on_change()


class SettingsView:
    """Render an arbitrary (possibly nested) settings ``dict`` through AutoForm.

    Dict-backed counterpart of :class:`ParameterGroupView`: it derives a
    :class:`ModelView` from the dict's *structure* — nested dicts become
    collapsible :class:`PanelSection` blocks, and scalar leaves become typed
    :class:`ValueSection` / :class:`ToggleSection` fields — and resolves each
    section's ``target`` to a :class:`_SettingsGroup` wrapping the corresponding
    live dict level. Non-scalar values (callables, lists, colours, ``None``) are
    shown read-only and left untouched, so the backing dict round-trips exactly.

    Because the result exposes a :meth:`view_spec` and resolves targets via
    ``getattr``, ``AutoForm(SettingsView(my_dict))`` renders a full settings
    editor with no authored ``.view.json``. This keeps the module Qt-free.

    Parameters
    ----------
    data : dict
        The settings dict to edit (mutated in place as the user edits).
    title : str or None
        Optional title (currently informational only).
    on_change : callable or None
        Invoked with no arguments after any value changes.
    """

    def __init__(
        self,
        data: dict,
        *,
        title: typing.Optional[str] = None,
        on_change: typing.Optional[typing.Callable] = None,
    ):
        self._data = data
        self._title = title
        self._on_change = on_change
        self._groups: typing.Dict[str, _SettingsGroup] = {}
        self._counter = 0
        self._view = ModelView(sections=tuple(self._sections_for(data, top=True)))

    # AutoForm resolves a section's target via ``getattr(model, target)``.
    def __getattr__(self, name):
        groups = object.__getattribute__(self, "_groups")
        if name in groups:
            return groups[name]
        raise AttributeError(name)

    def view_spec(self) -> ModelView:
        return self._view

    def to_dict(self) -> dict:
        return self._data

    # -- builder ------------------------------------------------------------
    def _new_group(self, data: dict) -> str:
        gid = f"_g{self._counter}"
        self._counter += 1
        self._groups[gid] = _SettingsGroup(data, self._on_change)
        return gid

    def _sections_for(self, data: dict, top: bool = False) -> typing.List[Section]:
        gid = self._new_group(data)
        out: typing.List[Section] = []
        for key, value in data.items():
            if isinstance(value, dict):
                out.append(
                    PanelSection(
                        title=str(key),
                        collapsible=True,
                        collapsed=False,
                        sections=tuple(self._sections_for(value)),
                    )
                )
            else:
                out.append(self._leaf_section(gid, str(key), value))
        return out

    @staticmethod
    def _leaf_section(gid: str, key: str, value: typing.Any) -> Section:
        # bool is a subclass of int — test it first.
        if isinstance(value, bool):
            return ToggleSection(target=gid, attr=key, label=key)
        if isinstance(value, int):
            return ValueSection(target=gid, attr=key, label=key, kind="int")
        if isinstance(value, float):
            return ValueSection(target=gid, attr=key, label=key, kind="float", decimals=6)
        if isinstance(value, str):
            return ValueSection(target=gid, attr=key, label=key, kind="str")
        # callables, lists, None, colours, … : display read-only, leave untouched.
        return ValueSection(target=gid, attr=key, label=key, kind="str", read_only=True)


def load_view_spec(data: typing.Union[str, pathlib.Path, typing.Mapping]) -> ModelView:
    """Build a :class:`ModelView` from JSON data, a file path, or a dict.

    This is the loader behind the user-editable ``<model>.view.json`` files that
    accompany each computational model. It stays free of any GUI toolkit: the
    result is the same plain-data :class:`ModelView` the GUI renderer consumes.

    Parameters
    ----------
    data : str or pathlib.Path or mapping
        A path to a ``.view.json`` file, or an already-parsed mapping.

    Returns
    -------
    ModelView
        The parsed, validated editor description.
    """
    if isinstance(data, (str, pathlib.Path)):
        with open(data, encoding="utf-8") as fh:
            data = json.load(fh)
    if not isinstance(data, typing.Mapping):
        raise TypeError(f"view spec must be a mapping, got {type(data).__name__}")

    sections = tuple(_section_from_dict(s) for s in data.get("sections", ()))
    plots = tuple(
        PlotSpec(key=p["key"], options=dict(p.get("options", {}))) for p in data.get("plots", ())
    )
    return ModelView(sections=sections, plots=plots)


@dataclasses.dataclass(frozen=True)
class FittingParameterSection(Section):
    """A single FittingParameter control: value spinbox + fix/link/bounds row.

    The AutoForm renderer resolves ``target`` to a ``FittingParameter`` attribute
    on the model, then builds a ``FittingParameterWidget`` for it.
    Per-parameter display options mirror ``FittingParameterWidget`` kwargs.
    """

    #: Display label; falls back to the parameter's own name when empty.
    label: str = ""
    #: Hide the name label (useful when the name is shown in a surrounding grid).
    hide_label: bool = False
    #: Hide the error estimate field.
    hide_error: bool = False
    #: Disable bounds controls entirely.
    hide_bounds: bool = False
    #: Hide the link checkbox.
    hide_link: bool = False
    #: Whether the fix checkbox is shown.
    fixable: bool = True
    #: Significant digits shown in the value spinbox.
    decimals: int = 4
    #: Unit suffix appended to the displayed value.
    suffix: str = ""


def __getattr__(name: str):
    """Load :class:`~chisurf.core.dataspec.rpc.RpcMethodView` on first access.

    ``rpc`` builds on the section types above, so importing it from this module's body would be
    an import cycle (``dataspec`` -> ``rpc`` -> ``dataspec``).
    """
    if name == "RpcMethodView":
        from .rpc import RpcMethodView

        return RpcMethodView
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "RpcMethodView",
    "Section",
    "ParameterGroupTableSection",
    "ParameterGroupSection",
    "DynamicGroupSection",
    "CurveInputSection",
    "PanelSection",
    "ChoiceSection",
    "ToggleSection",
    "ValueSection",
    "TableSection",
    "CustomSection",
    "InfoSection",
    "WizardSection",
    "WizardStepSection",
    "FittingParameterSection",
    "PlotSpec",
    "ModelView",
    "ParameterGroupView",
    "load_view_spec",
]
