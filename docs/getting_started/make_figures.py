#!/usr/bin/env python
"""Generate the figures of the introduction pages, headlessly.

An introduction shows the principle of a method in one picture: what is
measured, and which feature of the data carries the answer. The curves are
computed with the functions ChiSurf ships where one exists (the convolution of
a decay with the instrument response, the polarized decays, the correlation
model of the catalogue); the photon counts of the burst, PDA and imaging
pictures are drawn from the distributions the theory pages state, with a fixed
seed. The two diagrams (the map and the simulation loop) are drawings.

Run headlessly (no display needed)::

    python docs/getting_started/make_figures.py [name ...]
"""

from __future__ import annotations

import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch  # noqa: E402

FIG = pathlib.Path(__file__).parent / "figures"
FIG.mkdir(exist_ok=True)

BLUE, ORANGE, RED, GREEN, GREY = "#2b6cb0", "#b7791f", "#9b2c2c", "#2f855a", "0.45"

plt.rcParams.update(
    {
        "figure.dpi": 110,
        "font.size": 9,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
    }
)


def save(fig, name: str) -> None:
    """Write *fig* to ``docs/getting_started/figures/<name>``."""
    fig.tight_layout()
    fig.savefig(FIG / name, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def _box(ax, xy, text, color, width=2.5, height=0.62, size=8.0):
    """Draw a labelled rounded box centred on *xy*."""
    x, y = xy
    ax.add_patch(
        FancyBboxPatch(
            (x - width / 2, y - height / 2),
            width,
            height,
            boxstyle="round,pad=0.03,rounding_size=0.08",
            fc=color,
            ec="none",
            alpha=0.16,
        )
    )
    ax.add_patch(
        FancyBboxPatch(
            (x - width / 2, y - height / 2),
            width,
            height,
            boxstyle="round,pad=0.03,rounding_size=0.08",
            fc="none",
            ec=color,
            lw=1.0,
        )
    )
    ax.text(x, y, text, ha="center", va="center", fontsize=size)


def _arrow(ax, start, end, color=GREY):
    """Draw an arrow from *start* to *end*."""
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=9,
            lw=0.9,
            color=color,
            shrinkA=0,
            shrinkB=0,
        )
    )


# ── the map: from data to a path ────────────────────────────────────


def fig_path_map():
    """Which data leads to which tool and which result."""
    rows = [
        (
            "decay histogram\n(text, vendor file)",
            "fit window:\nTCSPC models",
            "lifetimes, fractions,\nrotation times, distances",
            BLUE,
        ),
        (
            "correlation curve\n(.cor, .asc, .fcs ...)",
            "fit window:\nFCS models",
            "number of molecules,\ndiffusion and reaction times",
            ORANGE,
        ),
        (
            "photon file, solution\n(.ptu .ht3 .spc .pto)",
            "Histogram-Microtime,\nFCS correlator",
            "a decay or a\ncorrelation curve to fit",
            GREY,
        ),
        (
            "photon file, single\nmolecules (PIE, ALEX)",
            "FRET check,\nBurst Analysis, ndX",
            "E, S, lifetime per burst;\nstates and their exchange",
            RED,
        ),
        (
            "photon file or TIFF\nwith an image",
            "Image Tools",
            "intensity, lifetime and\nphasor maps; transport",
            GREEN,
        ),
        (
            "structure (PDB, mmCIF)\nand distances",
            "ChiMOL,\nDocking & Screening",
            "accessible volumes,\nmodels that fit the data",
            "#6b46c1",
        ),
    ]
    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    ax.set_xlim(0, 9.6)
    ax.set_ylim(-0.2, len(rows) + 0.45)
    ax.axis("off")
    for column, title in zip((1.5, 4.8, 8.1), ("You have", "Open", "You get")):
        ax.text(
            column, len(rows) + 0.15, title, ha="center", va="center", fontsize=9, weight="bold"
        )
    for index, (data, tool, result, color) in enumerate(rows):
        y = len(rows) - 0.55 - index
        _box(ax, (1.5, y), data, color)
        _box(ax, (4.8, y), tool, color)
        _box(ax, (8.1, y), result, color, width=2.7)
        _arrow(ax, (2.85, y), (3.5, y), color)
        _arrow(ax, (6.1, y), (6.7, y), color)
    # a photon file of a solution measurement feeds the two fit rows above it
    _arrow(ax, (4.8, len(rows) - 2.15), (4.8, len(rows) - 1.9), GREY)
    save(fig, "path_map.png")


# ── decays ──────────────────────────────────────────────────────────


def fig_principle_decays():
    """A decay is the lifetime law blurred by the instrument response."""
    from chisurf.core.fluorescence.anisotropy.decay import vm_rt_to_vv_vh
    from chisurf.core.fluorescence.tcspc.convolve import convolve_lifetime_spectrum

    n, dt = 1024, 0.016  # channels, ns per channel
    t = np.arange(n) * dt
    irf = np.exp(-0.5 * ((t - 1.0) / 0.06) ** 2)
    irf /= irf.sum()

    def decay(spectrum):
        out = np.zeros(n)
        convolve_lifetime_spectrum(out, np.asarray(spectrum, float), irf, -1, t)
        return out

    fig, (left, right) = plt.subplots(1, 2, figsize=(7.6, 3.0))
    counts = 2.0e6
    for tau, color in ((4.0, BLUE), (1.0, ORANGE)):
        model = decay([1.0, tau])
        left.semilogy(
            t, counts * model / model.sum(), color=color, lw=1.8, label=f"$\\tau$ = {tau:.0f} ns"
        )
    left.semilogy(t, counts * 0.02 * irf, color=GREY, lw=1.0, ls="--", label="IRF (scaled)")
    left.set_ylim(30, 4e4)
    left.set_xlim(0, 14)
    left.set_xlabel("micro-time $t$ (ns)")
    left.set_ylabel("photons per channel")
    left.set_title("The slope of the decay is the lifetime", fontsize=9)
    left.legend(fontsize=8)

    ideal = np.exp(-t / 4.0)
    for rho, r_inf, color, name in (
        (0.5, 0.0, BLUE, "free dye"),
        (12.0, 0.0, ORANGE, "dye on a protein"),
    ):
        vv, vh = vm_rt_to_vv_vh(t, ideal, [0.38 - r_inf, rho], g_factor=1.0, l1=0.0, l2=0.0)
        right.plot(
            t, (vv - vh) / (vv + 2 * vh), color=color, lw=1.8, label=f"{name}, $\\rho$ = {rho:g} ns"
        )
    right.axhline(0.38, color=GREY, lw=0.8, ls=":")
    right.annotate(
        "$r_0$", xy=(11.5, 0.38), xytext=(0, 3), textcoords="offset points", fontsize=8, color=GREY
    )
    right.set_xlim(0, 12.5)
    right.set_ylim(0, 0.42)
    right.set_xlabel("time after excitation $t$ (ns)")
    right.set_ylabel("anisotropy $r(t)$")
    right.set_title("The loss of polarization is the rotation", fontsize=9)
    right.legend(fontsize=8)
    save(fig, "principle_decays.png")


# ── FCS ─────────────────────────────────────────────────────────────


def fig_principle_fcs():
    """Fluctuations of the count rate and the correlation curve they give."""
    import yaml

    catalogue = yaml.safe_load(
        (pathlib.Path(__file__).parents[2] / "chisurf/core/models/fcs/models.yaml").read_text(
            encoding="utf-8"
        )
    )
    equation = catalogue["3D Gauss"]["equation"]

    rng = np.random.default_rng(7)
    fig, (left, right) = plt.subplots(1, 2, figsize=(7.6, 3.0))

    # A trace of the molecule number in the focus: a birth-death process whose
    # correlation time is the diffusion time.
    steps, mean_n, tau_d, bin_ms = 400, 2.0, 0.5, 0.25
    keep = np.exp(-bin_ms / tau_d)
    number = np.empty(steps, int)
    number[0] = rng.poisson(mean_n)
    for i in range(1, steps):
        number[i] = rng.binomial(number[i - 1], keep) + rng.poisson(mean_n * (1 - keep))
    rate = rng.poisson(number * 30.0 * bin_ms) / bin_ms  # kHz, 30 kHz per molecule
    left.step(np.arange(steps) * bin_ms, rate, color=ORANGE, lw=0.9, where="post")
    left.axhline(mean_n * 30.0, color=GREY, lw=0.8, ls=":")
    left.set_xlabel("measurement time (ms)")
    left.set_ylabel("count rate (kHz)")
    left.set_title("Few molecules: the signal fluctuates", fontsize=9)

    lag = np.logspace(-3, 2, 400)  # ms
    for n_mol, color in ((2.0, ORANGE), (8.0, BLUE)):
        g = eval(
            equation,
            {"sqrt": np.sqrt, "abs": abs},
            {"x": lag, "N": n_mol, "td": tau_d, "s": 5.0, "b": 1.0},
        )  # noqa: S307
        right.semilogx(lag, g, color=color, lw=1.8, label=f"$N$ = {n_mol:g}")
    right.axhline(1.0, color=GREY, lw=0.8, ls=":")
    right.annotate(
        "",
        xy=(2.0e-3, 1.5),
        xytext=(2.0e-3, 1.0),
        arrowprops={"arrowstyle": "<->", "lw": 0.9, "color": ORANGE},
    )
    right.annotate(
        "$1/N$",
        xy=(2.0e-3, 1.25),
        xytext=(5, -3),
        textcoords="offset points",
        fontsize=8.5,
        color=ORANGE,
    )
    right.axvline(tau_d, color=GREY, lw=0.8, ls=":")
    right.annotate(
        "$\\tau_D$",
        xy=(tau_d, 1.40),
        xytext=(4, 0),
        textcoords="offset points",
        fontsize=8.5,
        color=GREY,
    )
    right.set_ylim(0.97, 1.56)
    right.set_xlabel("lag time $\\tau$ (ms)")
    right.set_ylabel("$G(\\tau)$")
    right.set_title("Amplitude: how many. Decay: how fast", fontsize=9)
    right.legend(fontsize=8)
    save(fig, "principle_fcs.png")


# ── bursts ──────────────────────────────────────────────────────────


def _simulated_bursts(rng, n_bursts=1500):
    """Counts per detector for donor-only, acceptor-only and two FRET species.

    Uncorrected counts: a donor-only molecule shows 5 % of its photons in the
    detector of the acceptor (cross-talk), an acceptor-only molecule is excited
    directly by the donor laser with 6 % of the acceptor laser's yield, and
    every detector has a background of 1.5 photons per burst.
    """
    species = rng.choice(4, size=n_bursts, p=(0.18, 0.12, 0.35, 0.35))
    efficiency = np.array([0.05, 0.0, 0.25, 0.75])[species]
    has_donor = species != 1
    has_acceptor = species != 0
    size = rng.gamma(4.0, 20.0, n_bursts) + 30.0  # photons after donor excitation
    donor_ex = rng.poisson(size * has_donor)
    red_green = rng.binomial(donor_ex, efficiency)
    green_green = donor_ex - red_green + rng.poisson(1.5, n_bursts)
    red_red = rng.poisson(size * has_acceptor + 1.5)
    red_green = red_green + rng.poisson(0.06 * size * (species == 1) + 1.5)
    return green_green, red_green, red_red


def fig_principle_bursts():
    """A trace with bursts, and the E-S histogram that sorts the molecules."""
    rng = np.random.default_rng(3)
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(7.6, 3.1), gridspec_kw={"width_ratios": [1.25, 1]}
    )

    time = np.arange(0, 600, 1.0)  # ms, 1 ms bins
    green = rng.poisson(1.2, time.size).astype(float)
    red = rng.poisson(0.8, time.size).astype(float)
    for centre, n_green, n_red in ((90, 55, 18), (210, 12, 60), (330, 70, 2), (470, 30, 34)):
        shape = np.exp(-0.5 * ((time - centre) / 1.6) ** 2)
        green += rng.poisson(n_green * shape)
        red += rng.poisson(n_red * shape)
    left.step(time, green, color=GREEN, lw=0.9, where="mid", label="G|G")
    left.step(time, -red, color=RED, lw=0.9, where="mid", label="R|G (downwards)")
    left.axhline(0, color="0.3", lw=0.6)
    left.set_xlabel("macro-time (ms)")
    left.set_ylabel("photons per ms")
    left.set_title("Each molecule crossing the focus gives a burst", fontsize=9)
    left.set_ylim(-68, 92)
    left.legend(fontsize=8, ncol=2, loc="upper right")

    gg, rg, rr = _simulated_bursts(rng)
    total = gg + rg
    keep = total + rr > 40
    e = rg[keep] / np.maximum(total[keep], 1)
    s = total[keep] / (total[keep] + rr[keep])
    right.hist2d(e, s, bins=(44, 44), range=((-0.05, 1.05), (-0.05, 1.05)), cmap="Blues", cmin=1)
    right.grid(False)
    for x, y, text in (
        (0.22, 0.95, "donor only"),
        (0.30, 0.17, "acceptor only"),
        (0.36, 0.68, "donor and acceptor"),
    ):
        right.text(x, y, text, fontsize=8, color="0.2")
    right.set_xlabel("proximity ratio (uncorrected $E$)")
    right.set_ylabel("stoichiometry $S$ (uncorrected)")
    right.set_title("$E$ and $S$ sort the bursts", fontsize=9)
    save(fig, "principle_bursts.png")


# ── PDA ─────────────────────────────────────────────────────────────


def fig_principle_pda():
    """Shot noise alone, and what is left for the molecule."""
    from math import comb

    rng = np.random.default_rng(11)
    sizes = np.clip(rng.gamma(3.0, 12.0, 40000).astype(int) + 20, 20, 200)  # photons per burst
    edges = np.linspace(0, 1, 41)
    centre = 0.5 * (edges[1:] + edges[:-1])

    def histogram(efficiency_of_burst):
        red = rng.binomial(sizes, efficiency_of_burst)
        return np.histogram(red / sizes, bins=edges)[0] / sizes.size

    one_state = histogram(np.full(sizes.size, 0.5))
    width = np.sqrt(0.25 / sizes).mean()
    distance = rng.normal(52.0, 5.0, sizes.size)  # ångström, with R0 = 52 Å
    broadened = histogram(1.0 / (1.0 + (distance / 52.0) ** 6))
    two_state = histogram(np.where(rng.random(sizes.size) < 0.5, 0.35, 0.65))

    fig, (left, right) = plt.subplots(1, 2, figsize=(7.6, 3.0), sharey=True)
    left.step(centre, one_state, color=BLUE, lw=1.6, where="mid", label="one distance")
    # the exact binomial for the median burst size, as a thin reference
    n_med = int(np.median(sizes))
    k = np.arange(n_med + 1)
    pmf = np.array([comb(n_med, int(i)) * 0.5**n_med for i in k])
    left.plot(
        k / n_med,
        pmf * n_med / 40.0,
        color=GREY,
        lw=0.9,
        ls="--",
        label=f"binomial, {n_med} photons",
    )
    left.set_xlabel("proximity ratio")
    left.set_ylabel("fraction of bursts")
    left.set_title(f"One distance is already {2 * width:.2f} wide ($2\\sigma$)", fontsize=9)
    left.set_ylim(0, 0.25)
    left.legend(fontsize=8, loc="upper left")

    right.step(centre, one_state, color=BLUE, lw=1.0, where="mid", label="one distance")
    right.step(
        centre,
        broadened,
        color=ORANGE,
        lw=1.6,
        where="mid",
        label="distance distribution, 5 Å wide",
    )
    right.step(
        centre, two_state, color=RED, lw=1.6, where="mid", label="two states, $E$ = 0.35 and 0.65"
    )
    right.set_xlabel("proximity ratio")
    right.set_title("Width beyond shot noise belongs to the molecule", fontsize=9)
    right.legend(fontsize=7.5, loc="upper left")
    save(fig, "principle_pda.png")


# ── imaging ─────────────────────────────────────────────────────────


def fig_principle_imaging():
    """One scan, three pictures: intensity, mean arrival time, phasor."""
    rng = np.random.default_rng(5)
    size = 64
    yy, xx = np.mgrid[:size, :size]
    cell = ((xx - 32) / 24.0) ** 2 + ((yy - 34) / 19.0) ** 2 < 1.0
    nucleus = ((xx - 38) / 9.0) ** 2 + ((yy - 30) / 8.0) ** 2 < 1.0
    brightness = np.where(cell, 220.0, 6.0) * np.where(nucleus, 0.6, 1.0)
    lifetime = np.where(nucleus, 1.6, 3.2)  # ns
    counts = rng.poisson(brightness)
    period, harmonic = 25.0, 1  # ns
    omega = 2 * np.pi * harmonic / period
    g = np.zeros((size, size))
    s = np.zeros((size, size))
    mean_time = np.full((size, size), np.nan)
    for iy in range(size):
        for ix in range(size):
            n = counts[iy, ix]
            if n == 0:
                continue
            arrival = rng.exponential(lifetime[iy, ix], n) % period
            g[iy, ix] = np.cos(omega * arrival).mean()
            s[iy, ix] = np.sin(omega * arrival).mean()
            mean_time[iy, ix] = arrival.mean()

    fig, axes = plt.subplots(1, 3, figsize=(7.6, 2.7))
    axes[0].imshow(counts, cmap="gray")
    axes[0].set_title("Intensity: photons per pixel", fontsize=9)
    shown = np.where(counts > 60, mean_time, np.nan)
    image = axes[1].imshow(shown, cmap="viridis", vmin=1.2, vmax=3.4)
    axes[1].set_title("Mean arrival time (ns)", fontsize=9)
    fig.colorbar(image, ax=axes[1], fraction=0.046, pad=0.03)
    for axis in axes[:2]:
        axis.set_xticks([])
        axis.set_yticks([])
        axis.grid(False)
        axis.set_frame_on(False)
    bright = counts > 60
    axes[2].plot(g[bright], s[bright], ".", ms=1.5, color=BLUE, alpha=0.5)
    angle = np.linspace(0, np.pi, 200)
    axes[2].plot(0.5 + 0.5 * np.cos(angle), 0.5 * np.sin(angle), color=GREY, lw=1.0)
    for tau in (1.6, 3.2):
        gt, st = 1 / (1 + (omega * tau) ** 2), omega * tau / (1 + (omega * tau) ** 2)
        axes[2].plot([gt], [st], "o", color=RED, ms=4)
        axes[2].annotate(
            f"{tau} ns",
            xy=(gt, st),
            xytext=(4, 5),
            textcoords="offset points",
            fontsize=8,
            color=RED,
        )
    axes[2].set_xlim(0, 1)
    axes[2].set_ylim(0, 0.6)
    axes[2].set_aspect("equal")
    axes[2].set_xlabel("$g$")
    axes[2].set_ylabel("$s$")
    axes[2].set_title("Phasor: one point per pixel", fontsize=9)
    save(fig, "principle_imaging.png")


# ── structure ───────────────────────────────────────────────────────


def fig_principle_structure():
    """Two dyes on linkers: what the measured distance is a distance between."""
    rng = np.random.default_rng(2)
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.9)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Ellipse((5.0, 1.5), 6.4, 2.2, fc="0.86", ec="0.55", lw=1.0))
    ax.text(5.0, 1.1, "biomolecule", ha="center", va="center", fontsize=9, color="0.3")
    clouds = []
    for (ax0, ay0), centre, color in (
        ((2.7, 2.35), (1.9, 3.45), GREEN),
        ((7.3, 2.35), (8.2, 3.4), RED),
    ):
        points = rng.normal(centre, (0.42, 0.33), (260, 2))
        points = points[points[:, 1] > 2.75]
        ax.plot(points[:, 0], points[:, 1], ".", ms=2.5, color=color, alpha=0.35)
        mean = points.mean(axis=0)
        clouds.append(mean)
        ax.plot([ax0, mean[0]], [ay0, mean[1]], color=color, lw=1.2)
        ax.add_patch(Circle((ax0, ay0), 0.07, fc="0.2", ec="none"))
        ax.plot(*mean, "o", ms=5, color=color, mec="white", mew=0.8)
    (x1, y1), (x2, y2) = clouds
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops={"arrowstyle": "<->", "lw": 1.0, "color": "0.2"},
    )
    ax.text(5.0, 3.62, "$R_{mp}$: between the mean dye positions", ha="center", fontsize=8.5)
    ax.annotate(
        "",
        xy=(7.3, 2.25),
        xytext=(2.7, 2.25),
        arrowprops={"arrowstyle": "<->", "lw": 0.9, "color": GREY, "ls": "--"},
    )
    ax.text(5.0, 1.93, "between the attachment atoms", ha="center", fontsize=8, color="0.3")
    ax.text(1.9, 4.55, "donor: accessible volume", ha="center", fontsize=8, color=GREEN)
    ax.text(8.2, 4.55, "acceptor: accessible volume", ha="center", fontsize=8, color=RED)
    ax.text(
        5.0,
        0.12,
        "measured: the efficiency averaged over all pairs of positions, $\\langle E\\rangle$",
        ha="center",
        fontsize=8.5,
    )
    save(fig, "principle_structure.png")


# ── simulation ──────────────────────────────────────────────────────


def fig_principle_simulation():
    """The loop: known truth, simulated photons, the same analysis, comparison."""
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    steps = (
        (1.2, "model with\nknown parameters", BLUE),
        (3.75, "simulated photons\n(same file type)", ORANGE),
        (6.3, "the same analysis\nas for a measurement", RED),
        (8.85, "result against\nthe known truth", GREEN),
    )
    for x, text, color in steps:
        _box(ax, (x, 1.9), text, color, width=2.15, height=0.95)
    for (x0, _t0, _c0), (x1, _t1, _c1) in zip(steps[:-1], steps[1:]):
        _arrow(ax, (x0 + 1.12, 1.9), (x1 - 1.12, 1.9))
    ax.add_patch(
        FancyArrowPatch(
            (8.85, 1.38),
            (1.2, 1.38),
            connectionstyle="arc3,rad=-0.10",
            arrowstyle="-|>",
            mutation_scale=9,
            lw=0.9,
            color=GREY,
        )
    )
    ax.text(
        5.0,
        0.12,
        "change the experiment (photons, time, background) until the result is good enough",
        ha="center",
        fontsize=8.5,
        color="0.3",
    )
    save(fig, "principle_simulation.png")


FIGURES = {
    "path_map": fig_path_map,
    "principle_decays": fig_principle_decays,
    "principle_fcs": fig_principle_fcs,
    "principle_bursts": fig_principle_bursts,
    "principle_pda": fig_principle_pda,
    "principle_imaging": fig_principle_imaging,
    "principle_structure": fig_principle_structure,
    "principle_simulation": fig_principle_simulation,
}


def main(names: list[str]) -> None:
    """Draw the named figures, or all of them."""
    for name in names or FIGURES:
        FIGURES[name]()


if __name__ == "__main__":
    main(sys.argv[1:])
