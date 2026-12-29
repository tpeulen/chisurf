---
okf_version: "0.2"
type: Index
title: ChiSurf documentation
description: ChiSurf analyses photon-counting fluorescence measurements — decays (TCSPC), correlation curves (FCS), single-molecule bursts (smFRET) and scanned images — by fitting models with physical parameters; this is the entry to its documentation.
tags: [fitting, global-analysis, photons, tcspc, correlation, fcs, fret, smfret]
---

# ChiSurf documentation

**ChiSurf** analyses fluorescence measurements in which single photons are
counted: fluorescence decays (TCSPC), correlation curves (FCS), single-molecule
bursts (smFRET), and scanned images. It fits models with physical parameters,
to one data set or to several at once.

New to ChiSurf? {ref}`Install it <first-hour-install>`, look at
{ref}`the main window <getting-started-main-window>`, make a
{ref}`first fit <first-hour-first-fit>` with an example whose answer is known,
and then find the path for your own data in {ref}`intro-data-to-path`.

The documentation is written to be read from the beginning:

1. **Getting started** says what ChiSurf is for, which measurement answers
   which question, takes you through a first hour with the program, and
   introduces each method. Start with {ref}`intro-what-chisurf-is`.
2. **Fundamentals** explains the photophysics, the instrument and the counting
   statistics that every method assumes, and holds the table of
   {ref}`symbols and units <symbols-and-units>`.
3. **Concepts** gives the theory of each analysis: the model from its
   assumptions to the fitted equation, with references.
4. **Guides** show the work step by step in the program.
5. **Fitting interface & worked examples** is the manual of the fit window:
   data, models, parameters, fitting, uncertainties, saving.
6. **Reference** lists file formats, settings, every tool with every
   parameter, and the Python interface.
7. **Literature** lists every cited work with its DOI.

A word you do not know is in the {ref}`glossary`.

Every page also carries a short machine-readable header naming what kind of
page it is and what it is about, so the built-in assistant can find the right
one before it answers. The header is metadata: it never appears in the rendered
page. See [Asking the documentation](guides/70_ask_the_documentation.md).

```{toctree}
:maxdepth: 2
:caption: Getting started

getting_started/index
```

```{toctree}
:maxdepth: 2
:caption: Fundamentals (photophysics)

fundamentals/index
```

```{toctree}
:maxdepth: 2
:caption: Concepts (theory)

concepts/index
```

```{toctree}
:maxdepth: 2
:caption: Guides (how-to in ChiSurf)

guides/index
```

```{toctree}
:maxdepth: 2
:caption: Fitting interface & worked examples

manual/index
```

```{toctree}
:maxdepth: 2
:caption: Reference

reference/index
```

```{toctree}
:maxdepth: 1
:caption: Literature

references/index
```

```{toctree}
:maxdepth: 1
:caption: Development

development/index
```

```{toctree}
:maxdepth: 1
:caption: Licensing

licensing
```

## Indices and tables

* {ref}`genindex`
* {ref}`modindex`
* {ref}`search`
