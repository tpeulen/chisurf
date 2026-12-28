# Subsystems

* [Core](core.md) - Domain objects, fitting, data, models, math, settings, actions, and the API facade.
* [Data model](data-model.md) - `Base`/`Data`/`DataCurve`, data groups, experiment readers, and dataset flow.
* [Data IO](data-io.md) - File loading, TTTR/photon readers, format registry, and slow-storage staging.
* [Image IO](image-io.md) - The one seam for reading and writing image files, and the axis labels that say whether a stack's pages are frames or colours.
* [Burst companion files](burst-companions.md) - The one contract every burst-analysis plugin follows when writing results beside the bursts, so a folder merges into one table without misaligning.
* [Excitation windows](excitation-windows.md) - PIE pulses and µs-ALEX alternation found in the data; one check of a setup's windows that Record, the setup editor and burst selection call before using them.
* [Fluorescence domain](fluorescence-domain.md) - Shared fluorescence math and algorithms used by models and plugins.
* [Fitting engine](fitting.md) - Fit/FitGroup, weighted residuals, global analysis, error analysis, and sampling.
* [Graph objective](graph-objective.md) - The seam in `minimizer.py` that builds the whole fitting objective in C++ when a model can be expressed as an Expression → ChiSquared → Minimizer pipeline, and falls back to a Python-residual director when it cannot.
* [Hidden Markov models](hidden-markov-models.md) - The in-tree Gaussian HMM (fused compiled E-step, data-driven initialisation, SQUAREM acceleration) and the shared analysis seam every state-reporting tool calls.
* [Machine learning estimators](machine-learning.md) - chisurf.core.ml: the in-tree GaussianMixture/KMeans/HDBSCAN/PCA/StandardScaler/MLPRegressor, and the compiled k-d tree and Borůvka MST the density clustering runs on.
* [Fitting models](models.md) - TCSPC/FCS/PDA/PCH/DEER/RICS/structure models and data-described editors.
* [MLE lifetime fitting (decay MLE)](mle-lifetime-fitting.md) - The tttrlib Fit23/24/25/26 Poisson-MLE engine and the dt/period/background/gamma input contract shared by burst and imaging fits.
* [Parameters](parameters.md) - Scalar parameters, bounds, links, dependency graph, and fit degrees of freedom.
* [Graph layer (chinet.graph)](graph.md) - In-tree graph containers, algorithms, layouts and GraphML I/O shared by the factor graph, the node editor and the global-parameter view.
* [GUI & AutoForm](gui-autoform.md) - The Qt application and the data-driven AutoForm UI framework.
* [Qt retirement (shell)](qt-retirement.md) - Parity ledger for moving the main window from Qt to one emtk surface: every Qt capability the shell uses, its emtk equivalent or gap, the allow-list by area, and the ordered slices.
* [Fit window](fit-window.md) - A fit window's content (plot pages, tabs and regions, data table, report, Code face) is one emtk surface in the Qt MDI frame.
* [Columnar store](columnar-store.md) - The typed, masked, dictionary-encoded table container underneath ChiSurf's tables, and the seam that converts to and from a data frame without pretending the two mean the same thing by "missing".
* [Plotting (emtk.implot; chiplot retired)](chiplot.md) - How ChiSurf draws plots -- immediate mode with emtk.implot, fit-window pages through native.py -- the rules every plot follows, and the record of the retired chiplot layer.
* [Tables (chitable)](gui-tables.md) - The shared model/view table family: sources, vectorised filtering, value colouring, column hiding and export.
* [Porting a widget into chimol's chrome](chimol-ui-ports.md) - How the in-viewport control families were transcribed from Dear ImGui, ImGuiColorTextEdit and imgui_club, the scaffolder that makes the data half of the next port mechanical, and the Qt host that puts any of them in a form.
* [Game engine (chigame)](chigame.md) - The shared 2-D game engine on WebGPU: scene, orthographic camera, instanced sprite/SDF batcher, a nine-action abstract controller, synthesised audio, and the AssetPack seam that makes the whole look and soundtrack swappable.
* [Ribbon and hubs](ribbon.md) - How a plugin's manifest address becomes a ribbon tab, group and button, how hubs (meta tools) host other plugins, and the guards that keep every tool in exactly one place.
* [Toolbar action vocabulary](gui-action-vocabulary.md) - One icon, colour, tooltip and position per semantic action, including the run/restart/pause/stop transport controls.
* [Fonts and magnification](fonts.md) - One font configuration (emtk.fonts) for every role -- interface, code, documentation prose and headings, formulas, captions -- plus zoom, oversampling and fallback chains; Settings → Fonts stores it in gui.fonts and applies it live.
* [Light and dark theme](theme.md) - emtk.theme sets every palette name (windows, docks, tables, plots, code, host surface) for a dark or a light look; Settings → Dark/Light theme switches live and stores gui.theme; a guard keeps literal colours out of the windows.
* [Tool windows, layout and first steps](tool-window-layout.md) - The order every tool window follows, the helpers that draw it, tools as steps of a workflow, greyed controls that say why, and the rules the sweep checks.
* [emtk UI action vocabulary](ui-vocabulary.md) - One icon, label, tooltip and widget kind for Help, Guide, Sound, Restart, Run, Save, Open, Browse, Export, Copy, Reset, Cancel, Close and Load example in every emtk app, drawn by one helper and guarded.
* [Help buttons and guided tours](gui-help-and-guides.md) - The `?` and **Guide** pair every modern plugin carries, the one mixin that attaches them to any tool, and the shrinking allow-list that enforces it.
* [The documentation browser](documentation-browser.md) - The in-application help window: a tree read from the documentation's own toctrees, ranked full-text search, and a renderer that typesets the formulas and resolves the cross-references instead of showing their markup.
* [Internationalisation](i18n.md) - The Qt-free translation seam, emtk catalogue bootstrap, string-extraction kit, and view.json/manifest localization.
* [Retiring numba](numba-retirement.md) - Why numba is leaving the shipped package, the five routes a kernel can take out of it, the profile that shows it is already off the fitting hot path, and the shrinking allow-list that tracks the work.
* [Retiring matplotlib](matplotlib-retirement.md) - What matplotlib was doing in the tree (colours, static figures, two plots, LaTeX images), where each use goes -- emtk.colormaps, emtk.figure, chiplot, an emtk math typesetter -- and the shrinking allow-list that tracks it.
* [Operation history](history.md) - Append-only action history, headless replay, and MMFDB event-log projection.
* [Macros, CLI & scripting](macros-cli.md) - Macros, `csc`, GUI scripts, and the in-tree chinsole console.
* [LLM agent](llm-agent.md) - The plain-language assistant: described, safety-tiered tools, the observe-act loop, and its head-less CLI.
* [Project persistence](project-persistence.md) - `.csp` archive format, UID-keyed project state, and UI-state capture.
* [Regions of interest](roi.md) - One ROI geometry for gating and imaging alike: point membership plus pixel rasterisation, boolean composition, JSON persistence, and the segmentation bridge.
* [Pipelines](pipeline.md) - Typed DAGs of transformer invocations persisted and replayed through MMFDB provenance.
* [Compiled Modules](compiled-modules.md) - The C++ extensions in `modules/` that must be built before tests.
* [The photon container](photon-container.md) - One measurement as one `.pto`: the instrument file verbatim and immutable, results as artifacts beside it, provenance from the mmCIF dictionaries.
* [IMP module conventions](imp-module-conventions.md) — how an out-of-tree module (IMP.bff) plugs into IMP's build, the generated files it does not own, and the SWIG/cereal/deprecation conventions it must follow.
