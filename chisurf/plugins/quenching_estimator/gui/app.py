"""The native QuEst window of this plugin: the QuEst card (:mod:`.card`) plus attachment-site picking.

The card is the project
form of ``quest.view.json``, the quenching table, the three result plots, a 3D trace of the structure and the project JSON.
The import is inside the factory so that importing this module pulls in neither IMP nor quest.

This window adds to the card's *3D Structure* tab what the Qt tool's molecule widget had: choose Donor or Acceptor, then
pick the attachment residue from the residue list of the loaded structure or by clicking the residue in 3D in ChiMOL.

The ``?`` and **Guide** buttons are drawn by the card itself: ``CardShell`` builds an ``EmTkHelpWindow`` and an
``EmTkGuidedTour`` from this folder's ``help.md`` and ``guide.json`` (the card's resource folder is this one), so the
plugin window and its Qt host show one help page and walk one tour. **Load example** gives the
tour T4 lysozyme to work on (``demo.py``).

The window has two pages, switched in the strip at its top: **Forward model** (the card above) and **Analysis**
(:mod:`.analysis_card`: the inverse analysis of measured site lifetimes, with its own ``?`` help and tour). The pages
share the window; a run on one page keeps running while the other is shown.
"""

from __future__ import annotations

_SITE_ATOMS = ("CB", "CA")


def pick_site(session, target: str, chain: str, residue: int, insertion_code: str = "") -> str:
    """Make ``chain:residue`` the *target* (``"donor"`` or ``"acceptor"``) attachment site; returns the status text.

    The atom is CB (CA for glycine), as the Qt widget's pick used CB. Choosing the acceptor switches FRET on.
    *insertion_code* is the residue's PDB insertion code (52A); the site carries it only when there is one.
    """
    from chisurf.core.structure.insertion_code import parse_residue, residue_label, residue_mask

    residue, insertion_code = parse_residue(residue, insertion_code)
    model = session.model
    atoms = session.structure.atoms if session.structure is not None else None
    atom = "CB"
    if atoms is not None:
        here = (atoms["chain"] == str(chain)) & residue_mask(atoms, residue, insertion_code)
        names = set(atoms["atom_name"][here])
        atom = next((a for a in _SITE_ATOMS if a in names), "CB")
    site = {"chain": str(chain), "residue": int(residue), "atom": atom}
    if insertion_code:
        site["insertion_code"] = insertion_code
    if target == "acceptor":
        fret = model.project.setdefault("fret", {})
        fret["enabled"] = True
        dyes = fret.setdefault("dyes", [])
        if len(dyes) < 2:
            # A placeholder acceptor, not a dye: its AV is IMP.bff's declared AV1 default (it copied QuEst's old
            # 21.5/0.5/3.5). Imported here, as everything IMP in this module.
            from chisurf.core.structure.av import av_defaults

            av = av_defaults()
            placeholder = {k: av[k] for k in ("linker_length", "linker_width", "radius1")}
        while len(dyes) < 2:
            dyes.append(
                {
                    "name": "acceptor",
                    "D": 7.5,
                    "attachment": dict(site),
                    "av_parameter": dict(placeholder),
                }
            )
        dyes[1]["attachment"] = dict(site)
    else:
        model.attachment_chain, model.attachment_residue, model.attachment_atom = (
            site["chain"],
            site["residue"],
            site["atom"],
        )
        attachment = model.project.setdefault("attachment", {})
        if insertion_code:
            attachment["insertion_code"] = insertion_code
        else:
            attachment.pop("insertion_code", None)
        dyes = model.project.get("fret", {}).get("dyes", [])
        if dyes:
            dyes[0]["attachment"] = dict(site)
    text = f"Selected {target}: {chain}:{residue_label(residue, insertion_code)}"
    session.say(text)
    return text


def residues(session) -> list[tuple]:
    """``(chain, residue number, residue name)`` of the loaded structure, in file order, one per residue.

    A residue with a PDB insertion code (52A) is its own entry, with the code as a fourth element:
    ``(chain, 52, name, "A")``.
    """
    from chisurf.core.structure.insertion_code import insertion_codes

    if session.backbone() is None or session.structure is None:
        return []
    atoms = session.structure.atoms
    codes = insertion_codes(atoms)
    seen, out = set(), []
    for chain, number, name, code in zip(atoms["chain"], atoms["res_id"], atoms["res_name"], codes):
        key = (str(chain), int(number), str(code))
        if key not in seen and str(name).strip() not in ("HOH", "WAT"):
            seen.add(key)
            row = (str(chain), int(number), str(name).strip())
            out.append(row + (str(code),) if code else row)
    return out


def make_app():
    """Build the QuEst window (the card, as an app of its own, with site picking)."""
    from emtk import im
    from emtk.i18n import tr

    from chisurf.plugins.quenching_estimator.gui.analysis_card import AnalysisCard
    from chisurf.plugins.quenching_estimator.gui.card import QuestCard

    class QuEstWindow(QuestCard):
        """The card plus attachment-site picking by residue, and the Analysis page beside it."""

        pick_target = "donor"
        #: ``(key, caption, tooltip)`` of the window's pages.
        PAGES = (
            (
                "forward",
                "Forward model",
                "Simulate the decay of a dye at one site from the structure.",
            ),
            (
                "analysis",
                "Analysis",
                "Fit the quenching chemistry and stickiness of the dyes to measured lifetimes on many sites.",
            ),
        )

        def __init__(self) -> None:
            self.page = "forward"
            super().__init__()
            self.analysis = AnalysisCard(page_bar=self.draw_pages)
            self.analysis.set_frame_request_callback(self.request_frame)

        # ── pages ─────────────────────────────────────────────────────────

        def draw_pages(self, card) -> None:
            """The page switch, drawn in the strip above the docks of whichever page is shown."""
            captions = {tr(caption): key for key, caption, _ in self.PAGES}
            pressed = card.tab_row(
                list(captions),
                tr(dict((k, c) for k, c, _ in self.PAGES)[self.page]),
                {tr(caption): tr(tip) for _, caption, tip in self.PAGES},
            )
            if pressed is not None and captions.get(pressed, self.page) != self.page:
                self.show_page(captions[pressed])

        def show_page(self, page: str) -> None:
            """Show the ``forward`` or the ``analysis`` page."""
            self.page = page
            self.used(f"page_{page}")
            self.analysis.used(f"page_{page}")
            self.request_frame()

        def toolbar_height(self) -> float:
            return 34.0

        def draw_toolbar(self, box) -> None:
            self.draw_pages(self)

        def render(self) -> None:
            if self.page == "analysis":
                self.analysis.render()
            else:
                super().render()

        def before_frame(self) -> None:
            super().before_frame()
            if self.page != "analysis" and self.analysis.model.poll():
                self.analysis.status = self.analysis.model.status

        def animating(self) -> bool:
            # Not analysis.animating(): the card is drawn in this app's frame, so its own request
            # for a frame is never served and would keep the window redrawing for good.
            return super().animating() or bool(self.analysis.model.busy)

        def next_frame_in(self):
            times = [
                t for t in (super().next_frame_in(), self.analysis.next_frame_in()) if t is not None
            ]
            return min(times) if times else None

        def export_settings(self) -> dict:
            return {
                **super().export_settings(),
                "page": self.page,
                "analysis": self.analysis.export_settings(),
            }

        def restore_settings(self, settings: dict) -> None:
            super().restore_settings(settings)
            if isinstance(settings, dict):
                self.analysis.restore_settings(settings.get("analysis") or {})
                if settings.get("page") in ("forward", "analysis"):
                    self.page = settings["page"]

        def close(self) -> None:
            self.analysis.close()
            super().close()

        def pick(self, chain: str, residue: int, insertion_code: str = "") -> None:
            self.status = pick_site(self.session, self.pick_target, chain, residue, insertion_code)
            self.used("pick_site")
            self.sync()

        def _on_atom_selection_changed(self, atom_indices: list[int]) -> None:
            if not atom_indices:
                return
            idx = atom_indices[0]
            try:
                viewer = getattr(self.chimol, "viewer", None)
                atoms = getattr(viewer, "_atoms", None) if viewer is not None else None
                if atoms is None and self.session.structure is not None:
                    atoms = self.session.structure.atoms
                if atoms is not None:
                    from chisurf.core.structure.insertion_code import insertion_codes

                    chain = str(atoms["chain"][idx])
                    residue = int(atoms["res_id"][idx])
                    self.pick(chain, residue, str(insertion_codes(atoms[idx : idx + 1])[0]))
            except Exception:
                pass

        def _draw_structure(self) -> None:
            for target, caption in (("donor", "Donor"), ("acceptor", "Acceptor")):
                if im.radio_button(tr(caption) + f"##pick.{target}", self.pick_target == target):
                    self.pick_target = target
                im.set_item_tooltip(
                    tr(
                        f"Choose the {caption.lower()} attachment site: pick its residue in the list below."
                    )
                )
                self.remember(f"pick_{target}")
                im.same_line()
            im.new_line()
            rows = residues(self.session)
            model = self.session.model
            if rows and model is not None:
                project = model.project
                att = project.get("attachment", {})
                dyes = project.get("fret", {}).get("dyes", [])
                acc = dyes[1].get("attachment", {}) if len(dyes) > 1 else {}
                current = att if self.pick_target == "donor" else acc
                im.begin_child("##quest_residues", (-1, 130))
                for chain, number, name, *rest in rows:
                    # 52A: a residue with an insertion code is shown and picked as such
                    code = rest[0] if rest else ""
                    label = f"{number}{code}"
                    on = (
                        str(current.get("chain")) == chain
                        and current.get("residue") == number
                        and (current.get("insertion_code") or "") == code
                    )
                    if im.selectable(f"{chain}:{label} {name}##res.{chain}.{label}", on):
                        self.pick(chain, number, code)
                    im.set_item_tooltip(tr("Use this residue as the attachment site."))
                    self.item_rects[f"res.{chain}.{label}"] = im.get_item_rect()
                im.end_child()
            super()._draw_structure()

    from chisurf.emtk.i18n import install

    install()
    return QuEstWindow()


def _paths(payload: dict, key: str) -> list[str]:
    from chisurf.core.plugin.workspace_input import read_address

    values = payload.get(key) or []
    values = values if isinstance(values, list) else [values]
    return [str(read_address(str(v))) for v in values if v]


def receive_structure(app, payload: dict) -> bool:
    """Hand-off receiver (``structure``): the structure of the forward model (Load PDB once)."""
    paths = _paths(payload, "structure")
    if not paths:
        raise ValueError("no structure picked")
    if hasattr(app, "show_page"):
        app.show_page("forward")
    if not app.session.load_structure(paths[0]):
        raise ValueError(app.session.message or f"cannot read {paths[0]}")
    app.used("load_pdb")
    app.sync()
    return True


def receive_project(app, payload: dict) -> bool:
    """Hand-off receiver (``project``): a QuEst project JSON fills the forward model's form."""
    paths = _paths(payload, "project")
    if not paths:
        raise ValueError("no project picked")
    if hasattr(app, "show_page"):
        app.show_page("forward")
    card = getattr(app, "forward", app)
    if not card.session.load_project(paths[0]):
        raise ValueError(card.session.message or f"cannot read {paths[0]}")
    card.used("load_project")
    card.sync()
    return True


def receive_tables(app, payload: dict) -> bool:
    """Hand-off receiver (``tables``): the analysis reads the folder that holds the three picked
    measurement tables."""
    import os

    from chisurf.plugins.quenching_estimator.gui.analysis_card import DATA_FILES

    paths = _paths(payload, "tables")
    for folder in dict.fromkeys(os.path.dirname(p) for p in paths):
        if all(os.path.isfile(os.path.join(folder, n)) for n in DATA_FILES):
            if hasattr(app, "show_page"):
                app.show_page("analysis")
            analysis = getattr(app, "analysis", app)
            return bool(analysis.model.open_folder(folder))
    raise ValueError("the picked tables are not the three measurement tables of one folder")
