---
type: Subsystem
title: LLM agent
description: The plain-language assistant that operates ChiSurf through a described, safety-tiered tool catalogue.
resource: chisurf/core/agent/
tags: [agent, llm, tools, automation, assistant]
timestamp: '2026-11-04T00:00:00Z'
---

# Where to pick this up

00. Measure: **grilling, steering and memory (2026-11-04) are proven by scripted
    models only.** `test/agent/test_grilling.py`, `test_steering.py`,
    `test_memory.py` and the panel's `TestInputWhileTheAgentWorks` drive the real
    loop and panel; none ran on LFM3. Next: run the live suite with grilling on
    and count rounds per analysis prompt — the trap is that the live tests send an
    analysis prompt and expect tools to run, so with `grill=True` a model that
    obeys the rule stops at `needs_input`; either answer the questions in the test
    or run those with `AgentConfig(grill=False)`, and say which. The
    `grill-the-user` skill adds ~450 tokens to every analysis prompt (the local
    model's prompt budget — see item 0). Open: `interrupt` waits for the model
    call in flight to return (`AgentSession.cancel` is checked between calls, the
    HTTP request is not aborted), so on the local model an interrupt can take as
    long as one generation; aborting the request in `llm.py` is the fix. The
    automatic recovery lesson (`recovery_lesson`) is deliberately narrow — the
    same tool failing then succeeding with changed arguments — and its value is
    unmeasured: read what it stores (`mnemosyne recall "agent tool"` against the
    real store) after a week of use before widening it.

0. Measure: **the on-device model is the default, so the live suite runs on it.**
   Start the server with ChiSurf's own command
   (`python -c "from chisurf.core.agent import local_model as m; print(m.server_command())"`)
   and run `CHISURF_AGENT_TEST_LIVE=1 CHISURF_AGENT_TEST_PROVIDER=local
   CHISURF_AGENT_TEST_BASE_URL=http://127.0.0.1:8080/v1 pytest
   test/agent/test_live_llm.py -m live_llm` — 8/8, ~17 min on an M1 Pro (each
   turn re-reads a ~12 k-token prompt; `-np 1` keeps it cached). Trap: a server
   started with several slots (`llama-server` default 4) splits the context and
   loses the prompt cache between tests — 21 s of prompt processing per turn.
   Shell end-to-end (LFM3 driving the real emtk shell offscreen, worker-thread
   agent + frame-thread draws, `emtk.export.png_bytes` screenshots): "fit it
   with the IRF and show me the fit" answered 3/3 in 91–143 s, "open the FCS
   tool" and "write a script and open it in the code editor" first time.
   Done 2026-11-04: `create_fit` refuses IRFs; tool focus sends ~20 of 46
   tools. Open: the system prompt (~3–4k tokens, mostly the active skill's
   procedure) is now the largest fixed block — a compact skill rendering for
   the local model is the next lever. Trap seen in the shell run: LFM3 garbles
   very long absolute paths when copying them into `write_file` (it dropped a
   path segment, then wrote to a relative path under the working directory);
   give short paths in prompts that are tests.

1. Measure: **The battery is the measurement, and it is not in the test suite.** Ten
   questions against a live provider, scored on *whether a page was opened and
   which one* — that is what found the fabricated citation and the answer built
   out of search excerpts, and neither was visible to a scripted model. It
   currently reads 10/10 grounded on Mistral `mistral-small-latest`, median 5 s.
   It cannot go in `pytest` (a key, a network and a few cents per run), so it
   has to be run deliberately after any change to the prompt, the skill or the
   ranking. Re-run it the same way: ask the ten questions through
   `ask.ask(..., provider="mistral")` and count `answer.pages`. A single
   question is `csc help ask "what does the gamma factor correct for?"`, which
   should name `docs/concepts/accurate_fret.md`.
2. Measure: **Retrieval is judged by which page comes back, and that is the only way to
   judge it.** `test/agent/test_documentation_tools.py` is the harness: add a
   `(query, expected_document)` row whenever a question routes wrongly, then
   fix the ranking. Two traps already paid for — a *listing* page (the figure,
   table and code registers, the plugin catalogue) names every subject in the
   documentation and wins a term-frequency search while answering nothing, and
   an unfiltered natural-language query ranks by how chatty a page is unless
   the question words are dropped. Both are guarded; a third of the same kind
   is likely.
3. Open: **The synonym map in `doc_index.py` is a stub with 17 entries.** It exists
   because the interface's spelling and the documentation's are not the same
   word (`chi2r` vs *reduced chi-square*), and every entry was added from a
   query that missed. It is worth growing from real questions rather than from
   imagination — the parameter glossary
   (`docs/reference/parameters.md`) is the obvious source, since it already
   pairs a control's label with its meaning.
4. Open: **`browse_documentation` truncates at 60 entries with nowhere to go.** It
   sets `truncated: true`, so the omission is not silent, but there is no
   second page and no way to ask for the rest — a tag like `plugins` (168
   pages) shows the first 60 sorted by kind and title, which is an arbitrary
   third of them. Either page the listing or have the tool refuse and demand a
   narrower filter.

# What it is

`chisurf/core/agent/` is the harness that lets a language model operate
ChiSurf on a scientist's behalf: *"load every decay in this folder, fit them
with a lifetime model and give me the numbers"*. It is Qt-free, so the same
code backs the GUI assistant panel, the `python -m chisurf.core.agent`
command line, and the tests.

The design principle is that **the model is only as good as what it is told**.
Every operation is published with a prose description and a JSON Schema for
its arguments, and every failure is answered with a message that names the
fix. Nothing is left to be guessed.

# Parts

* `spec.py` — `ToolSpec` (name, description, JSON Schema, safety tier),
  `ToolRegistry`, and the argument validation that turns a malformed call into
  a readable error rather than a `TypeError`.
* `skills.py` + `skills_builtin/` — the procedures (see below).
* `context.py` — `AgentContext`: working directory, code-execution policy,
  confirmation and event callbacks, and the resolution of loose references
  ("the second fit", a file name, an index) to real session objects.
* `doc_index.py` — the map of the documentation, built from the
  Open-Knowledge-Format header every page carries (see below).
* `tools/` — the catalogue: `data.py` (find files, load them, describe
  experiments/readers/models), `documentation.py` (browse, search and read the
  documentation by kind and subject), `fitting.py` (create, run, inspect, edit,
  export), `decay.py` (the knobs that decide whether a decay fit means
  anything: IRF, component count, quality report, plot, and the one-call
  expert protocol), `scripting.py` (`run_python` in the live session,
  read/write files), `_dto.py` (compact summaries sized for a context window).
* `llm.py` — an OpenAI-compatible chat client with **native tool calling**,
  retries with backoff, and errors that say what to do (bad key, unknown
  model, rate limit).
* `prompt.py` — the system prompt (ChiSurf's object model, the load → fit →
  run → report workflow, how to judge a reduced chi-square) plus a
  text-protocol fallback for models without tool calling.
* `runtime.py` — `AgentSession`: the observe-act loop, budgets, and
  `AgentResult`.
* `cli.py` — the head-less driver.

# How a request is answered

1. The system prompt is refreshed with the live session state, so the model
   starts knowing which datasets and fits exist.
2. The tool schemas are sent with the request; the model answers with
   structured tool calls, possibly several at once.
3. Each call is validated, safety-checked (and confirmed with the user when it
   is `dangerous`), executed, and its result fed back as a tool message.
4. The loop ends when the model answers in prose, or when a budget (steps,
   tool calls, wall clock, consecutive failures) is spent.

A turn the model batched several calls into is answered **whole** even when the
run stops half-way through it: the calls that were never executed get a
`not run — the request stopped` result of their own. The conversation survives
across questions, and a provider rejects an assistant turn whose tool-call ids
are not all answered — so a cancelled or budget-capped run would otherwise
poison every later question in the session rather than just its own.

A **failing tool does not end the run** — its error goes back to the model,
which corrects itself. Only *repeated identical* failures stop the loop; that
is the difference between an assistant that recovers and one that gives up.

# Grilling, steering and memory

* **Grilling is the default** (`AgentConfig.grill`, the panel's *Grill first*):
  for a request that starts an analysis (`wants_grilling`: analysis words, not a
  question like "what is loaded?"), the runtime loads the `grill-the-user` skill
  and the prompt's rule tells the model to interview the user with `ask_user`
  about files, gates, model and components, correction factors, background and
  output, with options and a recommended default. Up to three rounds per request
  thread (`clarification_rounds`); off restores one round, only when ambiguous.
* **Steering** (`AgentSession.steer` / `take_steering`): a lock-guarded list
  drained into the conversation as user turns before each model call. The panel
  uses it for the *steer* busy mode; *interrupt* (default) cancels and re-sends
  from the event loop once the worker reports finished, *queue* waits for the
  run. ACP falls back to queue for steering.
* **Memory** (`chisurf/core/agent/memory.py`): the user's shared Mnemosyne store,
  the database its MCP server uses — never a ChiSurf-private one. Recall before
  each request into the system prompt; `memory_recall` / `memory_remember`
  tools (in the focus core); one automatic lesson after a recovery. Optional
  throughout: no package or a failing store means no memory, nothing else
  changes. Tests run against a hermetic store: the root `conftest.py` points
  `MNEMOSYNE_DATA_DIR` into the throw-away settings folder and turns embeddings
  off (no model download).

# Misformatted actions are recovered, not punished

A model that knows what it wants and expresses it wrongly should not lose a
turn. Three shapes, all seen live, are handled before the loop sees them:

* **A call narrated instead of made** — the name left in the message text with
  the arguments beside it (`…list_plugins{"query": "kappa"}`), or the whole
  payload as `{'run_python': {'code': …}}`. When native tool calling produced
  nothing, the text is scanned for a **known** tool name followed by a JSON
  object (matched by brace depth, so trailing prose is fine, and read as JSON
  or as Python quoting). Only registered names are ever routed, so prose that
  merely contains JSON stays prose.
* **A near-miss name** — `list_plugin`, `functions.run_python`, `Run_Fit`.
  Routed when the name reduces to the same identifier after dropping case,
  separators, a namespace prefix and a trailing plural, and only when that
  reduction is unambiguous. Anything looser could run the wrong operation,
  which is worse than an error.
* **Reasoning in the answer** — `thinking`/`reasoning` content chunks, and
  inline `<think>…</think>` (an unclosed tag takes the rest with it, which is
  what a truncated response looks like). It is scratch work, often longer than
  the answer, and it carries abandoned conclusions that read as findings.

A rejected call is dropped from the **echoed message** as well as from the
parsed calls. The provider's own assistant turn is what goes back on the next
request, so a `tool_calls` entry the parser refused to dispatch would leave an
id that no `tool` message answers — the same poisoned conversation the
"answered whole" rule above exists to prevent, only arriving from the other
side.

The measure of it: the request that first exposed these took **eight** tool
calls with an `unknown tool 'To compute a distance from a FRET efficiency, I
will use…'` among them, and now takes **three** with none.

# Skills: tools say *what*, skills say *how*

`set_irf` is a tool. "Attach the IRF, then add lifetime components until
chi-square stops improving, and never report a chi-square from a fit you have
not judged" is a **procedure** — the knowledge a spectroscopist has and a
general-purpose model does not.

That knowledge cannot live in the system prompt: every experiment type would
add a section that is dead weight for every other request, and the prompt
would grow without bound as ChiSurf covers more methods. Skills are separate
`SKILL.md` documents with their own frontmatter (`name`, `description`,
`triggers`, `experiments`, `tools`); an unloaded skill costs one catalogue
line.

**Loading is automatic and deterministic.** Before the model sees a question
it is scored against every skill's triggers — with multi-word triggers
tolerating real phrasing, so "fit all 20 files" matches `all files` — plus a
weak signal from the experiment types already loaded. The top matches are
injected into the system prompt for that turn and stay active for the rest of
the conversation, so a follow-up does not silently lose the procedure. This
happens *before* the first model call, which makes routing testable without a
model in the loop. `load_skill` remains for what the matcher cannot see.

The built-in library: `fit-decay`, `fret-from-decays`, `global-fitting`,
`fit-correlation`, `fit-series`, `batch-fitting`, `diagnose-fit`,
`estimate-uncertainty`, `explore-data`, `report-results`,
`write-analysis-script`, `use-the-computer`, `program-chisurf`, and the smFRET
family `burst-search`, `burst-selection`, `sub-ensemble-decay`,
`fret-from-bursts`.

# Reaching the plugins

ChiSurf's ~100 plugins are most of what it can do, and a plugin the assistant
cannot find or call may as well not exist. `list_plugins` therefore reports,
per manifest, the **ways the plugin can be driven without its window**: the RPC
methods it registers (with their summaries), its command line, and its
`api`/`core` packages. The method names are part of the search text, because
they are often the only term a user would think of — "kappa" matches nothing in
the calculator's description and everything in `kappa2_dist.compute`.

Guardrails keep the advertisement honest
(`test/agent/test_plugin_entry_points.py`): every manifest must be valid, carry
an id and a description, name entry-point modules **and callables** that import,
declare RPC method names unique across the tree, and — the strongest of them —
**every declared RPC method must actually be registered** by the plugin's
services entry point, checked by running its registration against a recording
dispatcher. All 102 manifests pass: 41 service registrations, 49 command lines,
100 GUI entry points.

Discovery is only half of it, because a manifest usually leaves
`params_schema` empty: the assistant learns a method's *name* and not its
arguments. The route from there is the API index, and it had two dead ends,
both found by watching a model walk them. Names are `snake_case` and `_` is a
word character, so a query stayed one unsplittable term — searching
`compute_from_efficiency` for
`fret_calculator.fret.compute_from_efficiency` returned **nothing**, because
the real function is `compute_fret_from_efficiency`. The search now also
matches the words of a query, below the weight of a whole-phrase hit. And
`read_api_source` on a *module* — the natural next move after finding a plugin
— failed, because the index holds only the definitions inside one; it now lists
them. The `use-a-plugin` skill ties this together: find it, read the function
that implements it, call it, and check it against a case whose answer is known.

# Skills compose

A skill declares in its `uses:` frontmatter the smaller procedures it is built
out of, and `SkillLibrary.compose` pulls those in **transitively** when it is
loaded (cycle-safe, each skill once). Dependencies are resolved *after* the
match cut, so decomposing a procedure never costs it a slot.

This is what lets a multi-method analysis exist without a monolith.
`fret-from-bursts` is only the part that is genuinely its own — why the
donor-only population is not optional, species- versus intensity-weighted
lifetimes, and the check that the lifetime efficiency must agree with the
proximity ratio it was selected on. The work is in `burst-search` (bursts,
photon-index and detector-role verification), `burst-selection` (proximity
ratio, populations), `sub-ensemble-decay` (pooled micro-time histogram, IRF
from non-burst photons) and `fret-from-decays`.

The parts are independently routable — "show me the PR histogram" loads
`burst-selection` and the burst search it needs, nothing else — and a lab can
write its own protocol skill that `uses:` the shipped ones rather than copying
them. The whole chain runs on `run_python` plus the ordinary fitting tools: no
tool was added for any of it.

**Skills are written against the software, not from memory.** Every claim in
one is checked against a real fit first — the `fit-correlation` skill was
wrong on its first draft (it implied components and an IRF that correlation
models do not have), and `fret-from-decays` quotes the numbers the sample
data actually produces. A skill that misdescribes the program is worse than
no skill: the model follows it confidently into a wall.
Discovery layers built-in → plugin (`agent_skills/` beside a `manifest.json`)
→ user (`<settings>/agent_skills/`), later overriding earlier, so a lab can
replace `fit-decay` with its own protocol without touching the code.

# Capability comes from skills, not from more tools

The tool catalogue is the set of *primitives*; new capability is added as a
**SKILL file**, not as more Python. `estimate-uncertainty` is the worked
example: confidence intervals and model comparison arrived with no new tool
at all, as a procedure that drives `run_python` against
`Fit.adaptive_chi2_scan` and an F-test. Asked for "a proper confidence
interval, not the fit's own error bar", the assistant ran the recipe and
reported the support-plane interval while naming the covariance error as the
optimistic lower bound it is.

This keeps the tool surface small enough to describe honestly, and puts
domain judgement where it can be read and corrected by a scientist rather
than compiled. A skill that carries code is held to it: every ```python block
in every skill is compiled by the test suite, because a recipe a model copies
must not teach a syntax error.

Two things follow from the skills-first rule. New abilities are cheap — a
series/global-fit capability arrived as `fit-series` with no new tool at all,
composing `link_parameters` and a `run_python` comparison recipe. And
verifying a skill against the program is where defects surface: writing that
one showed every FCS fit reporting its *defaults* as results, because
`GeneralFCSModel` exposed all three of its diffusion presets to the optimiser
while computing with one.

# The assistant's own knowledge base

`chisurf/core/agent/knowledge_base/` is an OKF bundle carried **by the
assistant**, and deliberately not the repository's `okf/`:

| bundle | answers | audience |
| --- | --- | --- |
| `okf/` | how ChiSurf is *built* | someone changing the code |
| `knowledge_base/` | what the measurements and the session objects *mean* | the assistant, while operating the program |

Six concepts so far — the session model, TCSPC decays, FRET from lifetimes,
correlation spectroscopy, measurement files, uncertainty and model choice —
each with OKF frontmatter and each checkable against the program. Skills link
into it instead of repeating background, which is what keeps a skill a
procedure. It is searched with the repository documentation through the
`documentation` tool group and ranked slightly above it, since it is written
for this purpose and is deliberately concise.

# Answering *out of* the documentation

Driving the program and explaining it are different jobs, and for a while they
shared one badly-shaped tool. `search_docs` ranked ~570 markdown files by term
frequency, which put the figure register — a page that names every subject in
the documentation and explains none — at the top of most queries, and put a
developer note about a migration next to the guide a user actually wanted.

The fix was to give the corpus a header and rank on it.
`chisurf/core/agent/doc_index.py` reads the Open-Knowledge-Format front matter
every page now carries (`docs/`, `okf/` and the assistant's own bundle) and
builds a cached index over it. Four things it can do that a text search cannot:

* **route by kind before reading.** A `Concept` explains, a `Guide` instructs,
  a `Plugin Reference` enumerates controls, a `Development Note` is about the
  code. "What does X mean" and "how do I X" are different pages and the header
  says which is which.
* **cross the directories by tag.** The FRET concept, the FRET guides and the
  FRET plugin pages share a tag and nothing else.
* **hold a corpus map in one tool result.** ~570 one-line descriptions is a
  listing the model can *choose* from rather than guess at.
* **keep a user's question out of the developer pages.** `user_only` is the
  boundary between using ChiSurf and changing it.

Three ranking rules earn their keep, each from a query that went wrong:
question words (`what`, `does`, `how`, `mean`) are dropped or the two chattiest
guides win every query; **listing pages** — more than half their lines a table
row — are scored down to 0.3, or the registers win everything; and a small
synonym map bridges the interface's spelling and the documentation's
(`chi2r` → *reduced chi-square*, `irf` → *instrument response*).

The `documentation` tool group is `browse_documentation` (the map),
`search_documentation` and `read_documentation` (a page, or one `section` of
it, plus the pages related by tag). `scope` picks the corpus: `user` (default),
`code` (`okf/`), or `all`. `knowledge.search_prose` now delegates here, so
there is **one** implementation of "find the right page" — the codebase group's
own `search_docs`/`read_doc` were deleted rather than left to compete with it.

The `answer-from-docs` skill carries the procedure and, more importantly, the
rule: **a claim about ChiSurf comes from a page, and the answer says which**.
A model's own knowledge of the fluorescence literature is not knowledge of
*this program*, and a plausible wrong menu path sends the user looking for a
control that is not there.

## The documentation assistant

`chisurf/plugins/core/help/api/ask.py` is that agent with everything else taken
away: a registry holding the three documentation tools and nothing more, capped
at the read tier, eight steps. It cannot load data, fit, run Python or write a
file — enforced by the registry, not by the prompt, so a question phrased as an
instruction cannot talk it into doing so.

The pages it cites are **collected from the tool invocations**, not from the
model's own footnotes, which it will happily invent. An answer with no read
behind it is reported as such rather than dressed up as sourced — the help
browser's panel says so in orange.

Three things a run against a real provider (Mistral, `mistral-small-latest`)
changed, none of which a scripted model would have shown:

**A citation must be a real page.** Asked what the code editor's assistant
does, it answered from nothing and closed with "— *Python scripting in
ChiSurf* (`docs/guides/10_python_scripting.md`)", a page that has never
existed. A fabricated citation is worse than no citation, because the citation
is what a reader checks the answer *by*. Every path in an answer is now
resolved against the index (`ask.verify_citations`); one that does not exist is
struck from the text and reported on `Answer.fabricated`, and the panel says so
in red. The check is decisive in a way prompting is not — a page either exists
or it does not.

**Reading is not optional.** Asked whether ChiSurf can simulate a photon
stream, it answered from the *search excerpts* and invented an API call to go
with it, with the two pages that would have answered it properly one call away.
A run that produced no `read_documentation` is now sent back once with the
omission named (`ask.READ_FIRST`); both turns count as one answer, so what was
read and searched accumulates over them. Once, not in a loop: a model that will
not read after being told to will not on the third ask, and the user is
waiting.

**The answer carries the links.** Naming a page and leaving the reader to find
it does half the job, so the prose is rendered as Markdown and the model is
asked to link each page where it uses it, `#heading` included. Bare paths are
linked afterwards anyway (`ask_panel.linkify_pages`), because a model does not
reliably write the syntax; only paths that resolve become links. A section link
lands on the heading because the panel's slug is the id the renderer emits —
asserted over a real page in `test_ask_panel.py`, since when it is not the
viewer silently stays where it was.

**The answer is rendered, not printed.** It goes through the help browser's own
Markdown renderer with the browser's math renderer attached, so `$$\Delta G =
\ldots$$` is typeset and lists, tables and code come out as themselves. The
renderer is sized to *the panel*, not to the reading column beside it — a
formula typeset for the column is clipped at the panel's right edge with no
scrollbar to reveal it. The transcript scrolls to the newest *question* rather
than to the bottom, because an answer with an equation and a list of terms is
taller than the panel and the bottom hides the question.

**A misspelled rare name has to be recoverable.** Asked "rhem weller?", the
assistant tried both words as *tags* (two failed calls), searched `Rhem`, got
"nothing matches", and told the user their term did not exist — while a whole
section of `quenching_mechanisms.md` is named after Rehm–Weller. Three fixes,
all in retrieval rather than in prompting: `doc_index.near_spellings` corrects
against the corpus's own vocabulary **before** scoring (a query with one good
word and one typo would never reach a retry-on-empty); the distance is
**Damerau**, so a transposition is one edit and not two (under plain
Levenshtein "rhem" is nearer *them* than *Rehm*), with ties broken toward the
**rarer** word; and a search that corrected something says so, so the answer can
tell the user which spelling it used. The tool errors were rewritten to be
recoverable too — an unknown tag now suggests the near ones and says that a
word from the question is a search, not a tag.

Measured over ten straightforward questions: **10/10 answered from a page that
was actually opened** (8/10 before). Over thirteen deliberately awkward ones —
bare nouns, acronyms, misspellings, and a thing ChiSurf cannot do — 13/13 on
`mistral-large-latest`, which is now the default model. The small model reached
13/13 too but is the one that invented the correction; the difference the size
buys is *whether it goes and reads*.

Three surfaces, one implementation: the **Ask** panel in the help browser
(`gui/ask_panel.py`, a third column beside the page, on a worker thread), the
`help.docs.ask` RPC method, and `csc help ask "…"`. Documented for users in
`docs/guides/70_ask_the_documentation.md`.

# Making the answer *correct*, not just produced

Getting a model to call the right tools is the easy half. On a real TCSPC
decay the reduced chi-square runs 8.5 (no IRF) → 12.8 (IRF, one lifetime) →
1.37 (two) → 1.03 (three): an agent that stops at the first number produces a
confident, wrong answer. Two mechanisms prevent that, and both live in the
**tool results** rather than the system prompt, because that is what the
model is actually reading when it decides to stop:

* `assess_fit` attaches a verdict — `good` / `acceptable` / `poor`, the
  reason, and a concrete `next_step` naming the single most likely fix — to
  every result that carries a chi-square (`run_fit`, `fit_report`,
  `auto_fit_decay`). Before this, a model reported `chi2r = 12.8` as a
  finished result; after it, the same model attaches the IRF, grows the model
  to three components and lands at 1.03 unprompted.
* `load_data` flags datasets whose names look like instrument-response
  measurements (`irf`, `prompt`, `lamp`) so they are used as references
  rather than fitted as samples.
* A dataset that holds several curves reports `n_curves` and, where the
  reader knows it, what kind each curve is; a fit over such a group reports
  `n_members` and the spread of reduced chi-square across members, and is
  judged by its **worst** member. One file is not always one measurement — a
  cross-correlation measurement archive holds four repeats each of two
  autocorrelations and two cross-correlations — and reporting the selected
  member's chi-square as *the* result silently answers for one curve out of
  sixteen.

`auto_fit_decay` packages the same protocol into one call — attach the IRF,
add components until chi-square stops improving materially (2 %), stop early
once the fit matches the noise — and returns the whole trace so the model can
show its work. It turns roughly ten model turns into one.

# Providers and data residency

Every request carries the user's wording, file and dataset names, fitted
parameters and tool results to whichever provider is configured — so the
choice of provider is a data-processing decision, not a performance one.
ChiSurf's users are largely European labs working with unpublished
measurements, so the provider table is ordered by **where the data is
processed**, and a fresh install starts on `local` — the on-device model (see
below) — with Mistral (EU) next. A saved choice is never overridden: changing
the shipped default moves new installs only.

## The on-device default: LFM3 through llama.cpp

The default model is Liquid AI's LFM3-1.7B (`LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`,
1.1 GB) served by llama.cpp's `llama-server` on `127.0.0.1:8080`; the
conda-forge `llama.cpp` package (≥ build 11960, the first that loads LFM3) is
the toolchain. `chisurf/core/agent/local_model.py` owns it: it finds the
binary (the environment's own before `PATH`), builds the command line and, on
the first refused connection, starts the server and waits for `/health`
(`LLMSettings.managed_server`, loopback addresses only; stopped at exit). A
server the user runs — `llama-server`, Ollama, LM Studio — is used as it is.

Three things the model needs that a hosted one does not, all measured on it:

- **`--jinja` is mandatory.** LFM3 writes tool calls in its own XML
  (`<tool_call><function=name><parameter=x>…`); llama-server's template parser
  turns that into structured `tool_calls` only with `--jinja`.
- **Its sampling is not the hosted default**: temperature 0.1, `top_k` 50,
  `repeat_penalty` 1.1 (Liquid AI's agent setting). `top_k`/`repeat_penalty`
  travel in `LLMSettings.extra_body`, which only the local provider fills —
  hosted APIs reject unknown fields.
- **It reasons before every turn** (`reasoning_content`, ~1 k tokens), so
  `max_tokens` is 8192 and the client timeout 600 s. **Keep reasoning on**:
  measured 2026-11-03 on an M1 Pro (Q4_K_M, ~550 tok/s prompt, ~58 tok/s
  generation), `test/agent/test_live_llm.py` scored 8/8 in 17 min with
  reasoning, 4/8 in 5 min without (`reasoning: false` →
  `chat_template_kwargs.enable_thinking=false`; three runs hit the step budget
  looping, one repeated a failing `list_files`). The pre-change harness
  (temperature 0.3, no top-k, `max_tokens` 4096) scored 6/8: both misses were
  folder/decay fits where the model stopped after one `auto_fit_decay`.
- **On the GPU.** The managed command passes `-ngl 999 -fa on`. M1 Pro,
  `llama-bench` Q4_K_M: prompt 744–869 tok/s on Metal vs 158–178 on the CPU;
  generation 85 tok/s with flash attention (64 without, 38–53 on the CPU). The
  conda-forge osx-arm64 build is named `cpu_accelerate` but ships
  `libggml-metal` and lists `MTL0` — the name does not mean CPU-only.
- **Tool focus** (`tool_focus.py`, `LLMSettings.focus_tools`, on for the
  local provider): the request is sent a core set (load, fit, report,
  script, the window) plus its active skills' `tools:`, the tools of topics
  its wording names, and whatever the model asks for with `find_tools`. The
  set only grows within a conversation, because the tool list heads the prompt
  and any change re-processes it all; a known tool called without having been
  offered still runs and joins. Measured with llama-server's tokenizer: a
  decay-fit request 11.7k → 7.0k tokens (20 of 46 tools), a burst request
  10.9k → 7.5k, a documentation question 12.4k → 8.5k. `test_tool_focus.py`
  pins that every named tool exists. Live suite on the same GPU server,
  2026-11-04: focus on 8/8 in 12:53, off 7/8 in 14:32 (the decay fit ran out
  of steps) — one run per arm.
- **An IRF is never fitted by accident.** `create_fit` refuses a dataset named
  like an IRF unless `allow_irf=true`, and a blanket "fit everything" skips
  them (`skipped_irfs`). The guard found three tests (`test_tools.py`,
  `test_runtime.py`, `test_project_roundtrip.py`) that had been fitting
  `215-268 D0 irf.dat`: the folder sorts it before `215-268 D0.dat`, so index
  0 is the reference.
- **One call per intention.** A 1.7B model drops the tail of a multi-step
  loop, so `auto_fit_decay(datasets="all")` fits every loaded sample with the
  IRF named like it (`x.dat` ↔ `x irf.dat`, `_matching_irf`) in a single call.

# Driving the window

Inside the desktop shell the agent drives the application the user is looking
at (`chisurf/core/agent/tools/gui.py`): `list_windows`, `open_window`,
`show_fit`, `open_in_code_editor`, plus a `GuiFollower` that, on the runtime's
`tool.completed` events, refreshes the shell's data view and brings the fit a
fit tool created or changed to the front, and opens a file `write_file` wrote
in the code editor. The tools reach the window only through a `GuiHost` in
`context.extras["gui"]`; `chisurf/emtk/agent_gui.py` is the shell's host and
queues every call onto the frame thread (drained at the top of the shell's
`draw`, 15 s timeout so a stalled window never hangs the agent). Without a
host the tools are not registered, so a headless agent (CLI, MCP, tests) is
never offered a window. Only an in-process agent can drive the window, which is
why the agent panel starts on the configured provider rather than on ACP.

# The three doors, and the agent-facing front door (2026-11-19)

Every surface runs the same tool registry, so an agent picks whichever fits:

- **In-app panel** — the `agent` plugin (`chisurf/plugins/core/agent/`), Tools
  menu; drives the live window (section above).
- **CLI** — `csc agent …`, `python -m chisurf.core.agent …`, installed console
  script `chisurf-agent`. Default `--safety` is `write` (load/fit/export
  unattended; `dangerous` — `run_python`, shell — stays opt-in and confirmed per
  call unless `-y`). Catalogue flags: `--list-tools`, `--list-skills`,
  `--list-examples`, `--list-providers`; `--help` shows the MCP config snippet.
- **MCP server** — `python -m chisurf.core.agent.mcp_server`, newline-delimited
  JSON-RPC over stdio, stdlib only; serves the read/write tiers plus two
  resources: `chisurf://agent-md` (the repo-root `AGENT.md`) and
  `chisurf://examples` (the prompt catalogue). `initialize` returns
  `instructions` directing a foreign model to `list_files`/`describe_session`
  first and to route spectroscopic choices through `ask_user`.

`AGENT.md` at the repo root is the machine-readable front door all three point
at: the Claude Desktop `mcpServers` config block, the CLI spellings, the
safety tiers, the file→reader table, and the ask-don't-guess rule. New
built-in skills for this lane: `noob-first-analysis` (cold-start chain) and
`connect-from-chat-client` (MCP registration). Tool results that end a
workflow step carry a `next` hint (`load_data`, `run_fit`, the burst chain);
keep adding them when a tool's result leaves the next call unstated.

Two shell-only failures found by driving the real shell offscreen with LFM3
(measured 2026-11-03), both fixed:

- the agent's model tools ran beside the shell's undo/autosave capture, which
  re-evaluates every live model on the server thread — "prediction changed
  after reconstruction" in the status line. The runtime now runs
  `MODEL_TOOLS` (spec.py) under `PERTURBATION_LOCK`;
- a decay tool that failed on its IRF argument had already created the fit; the
  duplicate name made every later by-name reference ambiguous and the model
  burned its step budget. The IRF is now resolved first, and a named IRF file
  beside the decay is loaded (`_irf_index`, used by `auto_fit_decay` and
  `set_irf`). Note the shell's session always holds a "Global Dataset" at
  index 0, so dataset indices there start at 1.

Keys are read from the environment under any of the usual spellings
(`MISTRAL_API_KEY`, `MISTRAL_KEY`, `MISTRAL_API_TOKEN`, `MISTRAL_TOKEN`, and
likewise per provider) — a key that exists but is looked for under the wrong
name is indistinguishable, to the user, from a provider that does not work.

The conversation is echoed back to the provider each turn, and providers
validate *input* more strictly than they format *output*: several emit
`content: null` beside `tool_calls` and reject that same null on the way in.
Assistant turns are therefore normalised to the fields every provider accepts
before being re-sent, and `test/agent/test_provider_dialects.py` replays each
provider's reply shape through the loop to keep that true.

# Programming ChiSurf, not just driving it

Operating the program through tools needs no knowledge of the codebase;
writing against it does, and that is exactly what a general-purpose model
lacks. Left to guess it invents an API — plausible names, plausible
arguments, none of them real.

`knowledge.py` answers that from two sources, because they answer different
questions. An **AST index of the source tree** (every public class, function
and method with signature, docstring, file and line, cached under the
settings directory and rebuilt when the tree changes) says *what exists and
what does it take*; it is derived from the code, so it cannot be stale. The
**prose** — OKF concepts and the guides — says *why it is like that and what
the right way is*, which signatures never carry. Changelogs are excluded from
the prose search: they mention everything and answer nothing, and by raw hit
count they win every query.

The `codebase` tool group exposes the index as `search_api`,
`read_api_source`, `list_plugins` and `check_python`; the prose is reached
through the `documentation` group with `scope="code"` (below). All read-tier —
looking something up is free, guessing is expensive. The `program-chisurf`
skill carries the conventions: core stays Qt-free, state goes through the
action layer, every function takes a NumPy-style docstring, a material change
updates its OKF concept.

Having the agent write code is also a good way to find defects in the tools
it writes against: an agent-authored script failed because `auto_fit_decay`
reported `fit` where `create_fit` reports `fit_indices`. Inconsistent result
shapes are invisible in interactive use and fatal in generated code; both now
report both.

# Safety tiers

| Tier | Contains | GUI mode |
| --- | --- | --- |
| `read` | listing files, experiments, datasets, fits, curves, `fit_report` | — |
| `write` | loading data, creating/running/auto-fitting, IRF and component changes, parameters, plots, exports | *ChiSurf tools* |
| `dangerous` | `run_python`, `write_file`, `run_command` | *Full control* (asks per call) |

`run_command` runs any program on the machine, unsandboxed and as the user.
That is deliberate — analysis routinely needs a vendor converter, an archive
tool or somebody else's script, and a sandbox that blocked those would defeat
the purpose. The protection is the confirmation callback: the user sees the
exact command and can refuse it. A short list of indiscriminately destructive
patterns (`rm -rf /`, `mkfs`, `shutdown`, fork bombs) is refused outright,
because a dialog is a poor last line of defence against those and no
legitimate use of them belongs in a fitting assistant.

*Cancel* and `AgentContext.code_timeout_s` stop running code at the next Python instruction
(`tools/scripting.py`); a long call into a compiled library ends when it returns. There is no limit
unless one is set. A default limit would be a change of behaviour and is the owner's decision.

A tool call written into the text runs only where the model makes it: not in a sentence that explains,
offers, asks about or declines a call. Its answer needs a request with the same id in the conversation,
otherwise providers reject every later request.

A result longer than `max_result_chars` says that it was cut. A tool with a long list therefore sends
all names first and the descriptions only of what matches a query (`list_plugins`).

Destructive operations (clearing the session, removing fits or datasets) are
deliberately **not** in the catalogue.

# Head-less operation

Readers and model classes are registered by the GUI main window, so anything
without it used to see an empty registry.
[`chisurf/core/experiments/bootstrap.py`](/subsystems/data-io.md) performs the
same registration from `experiment_configs.yaml` without building controller
widgets, skipping `QWidget` classes when no `QApplication` exists. The CLI
creates an off-screen `QApplication` by default (`--no-qt` opts out), because
some readers build widgets deep inside `get_data` and Qt aborts the process
rather than raising when none exists.

# Where the sharp edges are

* A newly created fit has the range `(0, 0)` and an empty parameter list;
  `create_fit` therefore applies the reader's `autofitrange` and calls
  `update()` before returning. Without that, the optimiser fails with
  "N must not exceed M" and `get_fit` reports no parameters.
* `create_fit` does **not** optimise. Its result withholds `chi2r` and carries
  a `next_step` telling the model to call `run_fit`, because a model handed a
  starting-value chi-square will report it as a result.
* `Fit.chi2r` is a live property, not a cached number; the agent computes it
  rather than reading the RPC services' cached-only helper.
* Relative paths that repeat the working directory are de-duplicated, and
  "no such directory" errors list what the working directory actually holds.
* `chisurf.macros.model.change_irf` used to attach the IRF and then poke
  `convolve.lineEdit` unconditionally — a *widget* attribute — so it raised
  for every Qt-free model. The presentation write is now guarded.

# Example prompts are the tests

`chisurf/core/agent/examples/prompts.yaml` is one catalogue serving three
consumers: the table in the user guide, the starter menu in the assistant
panel, and the live end-to-end tests. Writing them once is what stops the
three drifting — a documented example that is never exercised rots, and a
test nobody reads teaches nobody.

Each entry carries the sample data it needs, the tools that **must** be used,
the skills its wording must pull in, and the files it should leave behind.
The offline half (catalogue completeness, tools and skills that exist,
routing, buildable scenarios) always runs; the live half is **allowed not to
run** — no key, no network or an exhausted account is a skip, because a
documentation example must never break a build on a machine with no model
configured. What it will not do is pass quietly when the assistant does the
wrong thing.

They pay for themselves: the first live run found three natural phrasings
that reached no skill ("fit **every decay**", "keep it **the same in both**",
"the **zip file**"), and the `save-the-work` example uncovered three separate
defects between the request and a file on disk.

# Testing

`test/agent/` covers the tools against real sample data, the loop against a
scripted model (`ScriptedLLM`), and the client against fake HTTP responses.
`test/agent/test_live_llm.py` runs the whole harness against a real provider;
it is marked `live_llm` and skips unless an API key is configured. The GUI
panel has widget tests in
`chisurf/plugins/core/code_editor/test/test_agent_panel_widget.py`.

The documentation side is tested where retrieval can actually be judged:
`test/agent/test_documentation_tools.py` asserts *which page comes back* for a
question (23 tests, including that the registers never win a search and that a
user's question is never answered from a developer note), and
`chisurf/plugins/core/help/test/test_ask.py` +
`test_ask_panel.py` drive the assistant end to end against a scripted model —
that it holds only the three read-only tools, and that it cites the pages it
read rather than the ones it mentioned.

See also: [API facade](/architecture/api-facade.md),
[Actions](/subsystems/core.md), [Fitting engine](/subsystems/fitting.md).
