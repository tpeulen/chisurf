"""Every entry of the FCS catalogue gives back known parameters in the units it states.

A curve is computed from physical quantities in SI units (lag in seconds), written as a correlator writes
it (lag in milliseconds) and loaded through the FCS reader. The entry is selected and fitted, first from
its own start values. Each parameter must come out in the unit its description names. The curve does not come from
the catalogue's equation: that would agree with itself in any unit, which is how 18 entries that read
seconds went unnoticed.
"""

from __future__ import annotations

import itertools
import pathlib
import re

import numpy as np
import pytest
import yaml

pytest.importorskip("IMP.bff")

import chisurf
from chisurf.core.experiments.bootstrap import ensure_experiments_registered
from chisurf.server.services.fits import fit_create
from chisurf.server.session import SessionState
from test.fitting.test_fcs_pam_ab import CASES as PAM

CATALOGUE = yaml.safe_load(
    (pathlib.Path(chisurf.__file__).parent / "core/models/fcs/models.yaml").read_text()
)
MS = 1.0e-3  # s


# --- the physics, lag t in seconds, times in ms -------------------------------
def disc(t, td):
    """Free diffusion in a membrane."""
    return 1.0 / (1.0 + t / (td * MS))


def ball(t, td, s):
    """Free diffusion through a 3D Gaussian focus, s = w_z/w_r."""
    return disc(t, td) / np.sqrt(1.0 + t / (td * MS) / s**2)


def decays(t, *terms):
    """Sum of amplitude * exp(-t/tau) over (amplitude, tau in ms)."""
    return sum(a * np.exp(-t / (tau * MS)) for a, tau in terms)


def dark(t, *terms):
    """Added bunching terms, 1 at lag zero."""
    return 1.0 - sum(a for a, _ in terms) + decays(t, *terms)


def numbered(p, amplitude, time, numbers):
    return [(p[f"{amplitude}{i}"], p[f"{time}{i}"]) for i in numbers]


def dips(p, amplitude, time, last):
    """Five anti-correlation terms whose amplitudes add up to 1."""
    terms = numbered(p, amplitude, time, range(1, last))
    return [*terms, (1.0 - sum(a for a, _ in terms), p[f"{time}{last}"])]


def stretched(t, a, tau, b):
    return a * np.exp(-((t / (tau * MS)) ** b))


def anisotropy(t, p):
    slow = p["trc1"] * p["trc2trc1"]
    return 1.0 + p["aroc"] * decays(t, (1 / (1 + p["C"]), p["trc1"]), (p["C"] / (1 + p["C"]), slow))


def two(t, p, shape=disc, **kw):
    return p["a1"] * shape(t, p["td1"], **kw) + (1 - p["a1"]) * shape(t, p["td2"], **kw)


def antibunching(t, p):
    return 1.0 - decays(t, (p["aab"], p["tab"]))


# --- entry -> (N * (G - b), truth); times in ms, lags as ChiSurf's curves -----
OWN = {
    "3D Gauss": (lambda t, p: ball(t, p["td"], p["s"]), dict(N=2, td=0.3, s=5)),
    "3D Gauss, 1 bunching": (
        lambda t, p: ball(t, p["td"], p["s"]) * dark(t, (p["ba"], p["bt"])),
        dict(N=2, td=0.3, s=5, ba=0.2, bt=0.004),
    ),
    "3D Gauss, 2 diffusion terms, 1 global bunching": (
        lambda t, p: two(t, p, ball, s=p["s"]) * dark(t, (p["ba"], p["bt"])),
        dict(N=3, td1=0.06, td2=1.5, a1=0.4, s=5, ba=0.2, bt=0.004),
    ),
    "3D Gauss, 2 diffusion terms, 2 global bunching": (
        lambda t, p: two(t, p, ball, s=p["s"]) * dark(t, *numbered(p, "ba", "bt", (1, 2))),
        dict(N=3, td1=0.15, td2=1.5, a1=0.4, s=5, ba1=0.15, bt1=0.001, ba2=0.1, bt2=0.015),
    ),
    "3D Gauss, 2 bunching": (
        lambda t, p: ball(t, p["td"], p["s"]) * dark(t, *numbered(p, "ba", "bt", (1, 2))),
        dict(N=3, td=0.8, s=5, ba1=0.1, bt1=0.0015, ba2=0.1, bt2=0.03),
    ),
    "3D Gauss, 3 bunching": (
        lambda t, p: ball(t, p["td"], p["s"]) * dark(t, *numbered(p, "ba", "bt", (1, 2, 3))),
        dict(N=2, td=1.5, s=5, ba1=0.1, bt1=0.001, ba2=0.1, bt2=0.012, ba3=0.12, bt3=0.15),
    ),
    "3D Gauss, 7 bunching": (
        lambda t, p: (
            ball(t, p["td"], p["s"])
            * dark(t, *numbered(p, "ba", "bt", range(1, 6)))
            * dark(t, (p["ba6"], p["bt6"]))
            * dark(t, (p["ba7"], p["bt7"]))
        ),
        dict(N=2, td=0.7, s=5),
    ),
    "3D Gauss, 1 bunching + 1 anti-bunching": (
        lambda t, p: (
            ball(t, p["td"], p["s"])
            * dark(t, (p["ba"], p["bt"]))
            * (1 - decays(t, (p["aba"], p["abt"])))
        ),
        dict(N=2, td=0.8, s=5, ba=0.1, bt=0.003, aba=0.2, abt=0.05),
    ),
    "3D Gauss, 2 bunching + 1 anti-bunching": (
        lambda t, p: (
            ball(t, p["td"], p["s"])
            * dark(t, *numbered(p, "ba", "bt", (1, 2)))
            * (1 - decays(t, (p["aba"], p["abt"])))
        ),
        dict(N=2, td=1.0, s=5, ba1=0.1, bt1=0.0015, ba2=0.1, bt2=0.015, aba=0.2, abt=0.15),
    ),
    "3D Gauss, 1 bunching + 1+5 anti-bunching": (
        lambda t, p: (
            ball(t, p["td"], p["s"])
            * dark(t, (p["ba1"], p["bt1"]))
            * (1 - decays(t, (p["aba"], p["abt"])))
            * (1 - p["abf"] * decays(t, *dips(p, "aba", "abt", 5)))
        ),
        dict(N=2, td=0.7, s=5),
    ),
    "2 comp 3D Gauss, 3 individual bunch": (
        lambda t, p: sum(
            w
            * ball(t, p[f"td{k}"], p["s"])
            * dark(t, *((p[f"ba{i}{k}"], p[f"bt{i}{k}"]) for i in (1, 2, 3)))
            for k, w in ((1, p["a1"]), (2, 1 - p["a1"]))
        ),
        dict(N=2, s=5),
    ),
    "3D Gauss, 1 exp. bunch, 1 stretched exp. bunch": (
        lambda t, p: (
            p["a1"]
            * ball(t, p["td1"], p["s"])
            * (
                1
                - p["ba1"]
                - p["ba2"]
                + decays(t, (p["ba1"], p["bt1"]))
                + stretched(t, p["ba2"], p["bt2"], p["bs2"])
            )
        ),
        dict(N=2, td1=1.0, s=5, ba1=0.1, bt1=0.0015, ba2=0.2, bt2=0.05, bs2=0.8),
    ),
    "2 comp 3D Gauss, ind. 1 exp. + 1 stretched exp.": (
        lambda t, p: sum(
            w
            * ball(t, p[f"td{k}"], p["s"])
            * (
                1
                - p[f"ba1{k}"]
                - p[f"ba2{k}"]
                + decays(t, (p[f"ba1{k}"], p[f"bt1{k}"]))
                + stretched(t, p[f"ba2{k}"], p[f"bt2{k}"], p[f"bs2{k}"])
            )
            for k, w in ((1, p["a1"]), (2, 1 - p["a1"]))
        ),
        dict(N=2, s=5),
    ),
    "Autocorrelation with biexponential anisotropy term": (
        lambda t, p: (
            ball(t, p["td1"], p["s"])
            * antibunching(t, p)
            * anisotropy(t, p)
            * dark(t, *numbered(p, "ab", "tb", (1, 2, 3, 4)))
        ),
        dict(N=2, td1=0.8, s=5),
    ),
    "Simple 2D diffusion": (lambda t, p: disc(t, p["td"]), dict(N=2, td=3)),
    "2x 2D diffusion": (lambda t, p: two(t, p), dict(N=3, td1=8, td2=0.3, a1=0.4)),
    "Abnormal diffusion": (
        lambda t, p: 1.0 / (1.0 + (t / (p["td"] * MS)) ** p["a"]),
        dict(N=2, td=3, a=0.8),
    ),
    "Simple 2D diffusion & 1x relaxation": (
        lambda t, p: disc(t, p["td"]) * dark(t, (p["aR"], p["tR"])),
        dict(N=2, td=1.5, aR=0.3, tR=0.02),
    ),
    "2x 2D diffusion & 1x relaxation": (
        lambda t, p: two(t, p) * dark(t, (p["aR"], p["tR"])),
        dict(N=2, td1=60, td2=2, a1=0.4, aR=0.3, tR=0.01),
    ),
    "2x 2D diffusion & 3x relaxation": (
        lambda t, p: two(t, p) * dark(t, *numbered(p, "ba", "bt", (1, 2, 3))),
        dict(N=2, td1=60, td2=2),
    ),
    "2x 2D diffusion & 1x anticorrelation": (
        lambda t, p: two(t, p) * (1 - decays(t, (p["aR"], p["tR"]))),
        dict(N=2, td1=3, td2=60, a1=0.4, aR=0.3, tR=0.01),
    ),
    "2x 2D diffusion & 3x anticorrelation": (
        lambda t, p: (
            two(t, p)
            * (
                1
                - p["af"]
                * decays(
                    t,
                    (p["aR1"], p["tR1"]),
                    (p["aR2"], p["tR2"]),
                    (1 - p["aR1"] - p["aR2"], p["tR3"]),
                )
            )
        ),
        dict(N=2, td1=8, td2=150),
    ),
    "2x 2D diffusion & 1x anticorrelation, 1x relaxation": (
        lambda t, p: (
            two(t, p) * (1 - decays(t, (p["aRa"], p["tRa"]))) * dark(t, (p["aR"], p["tR"]))
        ),
        dict(N=2, td1=8, td2=150),
    ),
    "2x 2D diffusion, 4x relaxation and photon antibunching": (
        lambda t, p: (
            two(t, p) * dark(t, *numbered(p, "ba", "bt", range(1, 5))) * antibunching(t, p)
        ),
        dict(N=2),
    ),
    "1x 2D diffusion & 5x relaxation & photon antibunching": (
        lambda t, p: (
            disc(t, p["td"]) * dark(t, *numbered(p, "ba", "bt", range(1, 6))) * antibunching(t, p)
        ),
        dict(N=2),
    ),
    "1x 3D diffusion & 5x relaxation & photon antibunching": (
        lambda t, p: (
            ball(t, p["td3"], p["s"])
            * dark(t, *numbered(p, "ba", "bt", range(1, 6)))
            * antibunching(t, p)
        ),
        dict(N3=2, td3=2, s=4),
    ),
    "1x 2D diffusion, 1x 3D diffusion & 5x relaxation & photon antibunching": (
        lambda t, p: (
            (p["a2"] * disc(t, p["td2"]) + (1 - p["a2"]) * ball(t, p["td3"], p["s"]))
            * dark(t, *numbered(p, "ba", "bt", range(1, 6)))
            * antibunching(t, p)
        ),
        dict(N=2),
    ),
    "2x 2D diffusion, 1x 3D diffusion & 4x relaxation & photon antibunching": (
        lambda t, p: (
            (
                p["a21"] * disc(t, p["td21"])
                + p["a22"] * disc(t, p["td22"])
                + (1 - p["a21"] - p["a22"]) * ball(t, p["td3"], p["s"])
            )
            * dark(t, *numbered(p, "ba", "bt", range(1, 5)))
            * antibunching(t, p)
        ),
        dict(N=2),
    ),
    "1x 2D diffusion, 2x 3D diffusion & 4x relaxation & photon antibunching": (
        lambda t, p: (
            (
                p["a2"] * disc(t, p["td2"])
                + p["a31"] * ball(t, p["td31"], p["s"])
                + (1 - p["a2"] - p["a31"]) * ball(t, p["td32"], p["s"])
            )
            * dark(t, *numbered(p, "ba", "bt", range(1, 5)))
            * antibunching(t, p)
        ),
        dict(N=2),
    ),
    "2x2D Gauss, 1 bunching + 5 anti-correlation": (
        lambda t, p: (
            two(t, p)
            * dark(t, (p["ba1"], p["bt1"]))
            * (1 - p["abf"] * decays(t, *dips(p, "aba", "abt", 5)))
        ),
        dict(N=2),
    ),
    "1x2D Gauss, 1x3D Gauss, 1 bunching + 5 anti-correlation": (
        lambda t, p: (
            (p["a2"] * disc(t, p["td2"]) + (1 - p["a2"]) * ball(t, p["td3"], p["s"]))
            * dark(t, (p["ba1"], p["bt1"]))
            * (1 - p["abf"] * decays(t, *dips(p, "aba", "abt", 5)))
        ),
        dict(N=2),
    ),
}

#: Entries ported from PAM: PAM's own function, lag in seconds, computes the curve.
#: Truth in the units of the descriptions (us, ns, um^2/s, um/s, um, kHz, 1/s).
FROM_PAM = {
    "3D diffusion (D, triplet)": dict(N=2, D=90, Trip=0.2, tau_T=4),
    "3D diffusion, 2 components (D, triplet)": dict(
        N_1=2, N_2=0.8, D_1=300, D_2=8, Trip=0.2, tau_T=4
    ),
    "3D diffusion, 2 triplet (D)": dict(N=2, D=90, Trip=0.2, tau_T=2, Trip_2=0.15, tau_T2=25),
    "3D diffusion (tauD, triplet)": dict(N=2, tau_D=500, p=5, Trip=0.2, tau_T=4),
    "3D anomalous diffusion (tauD, triplet)": dict(
        N=2, tau_D=500, p=5, alpha=0.8, Trip=0.2, tau_T=4
    ),
    "3D diffusion + flow (D, triplet)": dict(N=2, D=90, v_flow=900, Trip=0.2, tau_T=4),
    "3D diffusion + background (D, triplet)": dict(N=2, D=90, Trip=0.2, tau_T=4),
    "3D diffusion + afterpulsing (D, triplet)": dict(N=2, D=90, Trip=0.2, tau_T=10),
    "3D diffusion + bleaching (tauD)": dict(N=2, tau_D=1500, p=5, AB=0.3, tau_B=100),
    "Two-focus 3D diffusion (D, triplet)": dict(N=2, D=90, w_r=0.3),
    "FRET-FCCS, 2-state (D)": dict(N_1=2, D=30, k_12=3000, k_21=5000),
    "ns-FCS antibunching + bunching + triplet": dict(N=2),
    "Scanning FCS (D, triplet)": dict(N=2, D=9, w_r=0.3, Trip=0.2, tau_T=4),
    "3D diffusion + background (tauD, triplet)": dict(N=2, tau_D=500, p=5, Trip=0.2, tau_T=4),
    "SCCF anomalous diffusion, 1 relaxation": dict(N=2, tau_D=1500, alpha=0.9, A=0.3, tau_T=30),
    "SCCF anomalous diffusion, 2 relaxation": dict(N=2, tau_D=1500, alpha=0.9),
    "SCCF anomalous diffusion, 3 relaxation": dict(N=2, tau_D=1500, alpha=0.9),
    "Full FCS (antibunching + 2 summed bunching + triplet)": dict(N=2, tau_D=500),
    "Full FCS (antibunching + 3 product bunching)": dict(N=2, tau_D=500),
}


def truth_of(key: str) -> dict:
    """The stated truth; what it leaves out lies 20 % beside the start value, or at it when held."""
    entry = CATALOGUE[key]
    stated = OWN[key][1] if key in OWN else FROM_PAM[key]
    names = [name for name in entry["initial"] if name not in entry.get("fixed", ())]
    beside = {
        name: entry["initial"][name] * (1.2 if i % 2 else 0.8) for i, name in enumerate(names)
    }
    return {**entry["initial"], **beside, "b" if key in OWN else entry["baseline"]: 1.002, **stated}


#: So many relaxation terms that one curve does not determine them: the curve must fit, not the numbers.
UNDETERMINED = frozenset(
    {
        "3D Gauss, 7 bunching",
        "3D Gauss, 1 bunching + 1+5 anti-bunching",
        "2 comp 3D Gauss, 3 individual bunch",
        "2 comp 3D Gauss, ind. 1 exp. + 1 stretched exp.",
        "1x 2D diffusion, 1x 3D diffusion & 5x relaxation & photon antibunching",
        "2x 2D diffusion, 1x 3D diffusion & 4x relaxation & photon antibunching",
        "1x 2D diffusion, 2x 3D diffusion & 4x relaxation & photon antibunching",
        "2x2D Gauss, 1 bunching + 5 anti-correlation",
        "1x2D Gauss, 1x3D Gauss, 1 bunching + 5 anti-correlation",
    }
)


def curve_of(key: str, lag_ms: np.ndarray, p: dict) -> np.ndarray:
    seconds = lag_ms * MS
    if key in OWN:
        return p["b"] + OWN[key][0](seconds, p) / p.get("N", p.get("N3"))
    lag = lag_ms * 1.0e6 if key.startswith("ns-FCS") else seconds  # PAM's unit of its ns-FCS: ns
    return PAM[key][0](lag, **p)


@pytest.fixture(scope="module")
def reader():
    ensure_experiments_registered()
    return chisurf.experiment["FCS"].readers[0]


def test_every_entry_has_a_truth():
    assert set(OWN) | set(FROM_PAM) == set(CATALOGUE)


@pytest.mark.parametrize("key", list(CATALOGUE))
def test_the_equation_is_the_stated_physics_in_the_stated_units(key):
    truth = truth_of(key)
    lag = np.geomspace(3e-7, 3e3, 200)
    scope = {name: getattr(np, name) for name in ("exp", "sqrt", "sin", "abs")}
    ours = eval(CATALOGUE[key]["equation"], scope, {**truth, "x": lag})
    physics = curve_of(key, lag, truth)
    np.testing.assert_allclose(ours, physics, rtol=1e-9)


def truths_of(key, truth, lag):
    """*truth* and every exchange of its numbered terms that gives the same curve."""
    clean = curve_of(key, lag, truth)
    families = {}
    for name in truth:  # a1, a2 or Trip, Trip_2
        found = re.fullmatch(r"(.*?)_?(\d?)", name)
        families.setdefault(found[1], {})[found[2] or "1"] = name
    families = {prefix: names for prefix, names in families.items() if len(names) > 1}
    chosen = [
        c for n in range(1, len(families) + 1) for c in itertools.combinations(sorted(families), n)
    ]
    truths = [truth]
    for known in truths:  # grows while it is read: exchanges of exchanges
        for prefixes in chosen:
            shared = sorted(set.intersection(*(set(families[p]) for p in prefixes)))
            for i, j in itertools.combinations(shared, 2):
                other = dict(known)
                for one, two in ((families[p][i], families[p][j]) for p in prefixes):
                    other[one], other[two] = known[two], known[one]
                if other not in truths and np.allclose(curve_of(key, lag, other), clean, rtol=1e-9):
                    truths.append(other)
    return truths


@pytest.mark.parametrize("key", list(CATALOGUE))
def test_a_fit_finds_the_truth(key, reader, tmp_path):
    """From the start values of the entry, or from others within a factor of three of them.

    One start finds the best solution of the larger entries in about half of the cases, whatever
    the minimiser: a test of one start would be a test of luck.
    """
    entry, truth = CATALOGUE[key], truth_of(key)
    fast = key.startswith(("ns-FCS", "Full FCS")) or min(entry["initial"].values()) < 1e-4
    lag = np.geomspace(3e-7 if fast else 1e-5, 3e3, 400)
    clean = curve_of(key, lag, truth)
    noise = 1e-5 * np.ptp(clean)
    rng = np.random.default_rng(11)
    path = tmp_path / "curve.cor"
    # Kristine's layout: lag [ms], G, (count rates), standard deviation
    columns = [
        lag,
        clean + rng.normal(0, noise, lag.size),
        np.zeros(lag.size),
        np.full(lag.size, noise),
    ]
    columns[2][:2] = 100.0, 10.0
    np.savetxt(path, np.transpose(columns), delimiter="\t", fmt="%.10g")

    state = SessionState()
    state.add_dataset(reader.read(filename=str(path)))
    assert fit_create(state, dataset_index=0, model_name="Parse-Model")["ok"]
    fit = state.fits[-1]
    fit = getattr(fit, "selected_fit", fit)
    model = fit.model
    model.model_name = key
    parameters = {p.canonical_id: p for p in model.parameters_all if p.canonical_id in truth}
    started = {name: p.value for name, p in parameters.items()}
    assert started == pytest.approx({n: entry["initial"][n] for n in started})
    assert {n for n, p in parameters.items() if p.fixed} == set(entry.get("fixed", ()))
    free = [p for n, p in parameters.items() if not p.fixed]
    for attempt in range(25):
        if attempt:
            for p in free:
                low, high = p.bounds if p.bounds_on else (-np.inf, np.inf)
                value = entry["initial"][p.canonical_id] * 3.0 ** rng.uniform(-1, 1)
                p.value = min(max(value, low), high)
        fit.run()
        if fit.chi2r < 1.5:
            break

    if key in UNDETERMINED:
        residual = np.asarray(model.y)[:-1] - clean[:-1]
        assert np.sqrt(np.mean(residual**2)) < 0.005 * np.ptp(clean)
        return
    fitted = {name: p.value for name, p in parameters.items()}
    if "k_12" in fitted:  # one curve leaves two solutions for the rates, with the same sum
        assert fitted.pop("k_12") + fitted.pop("k_21") == pytest.approx(8000.0, rel=0.02)
    # The sign of a value the equation takes as abs() or squared means nothing.
    even = {n for n in parameters if f"abs({n})" in entry["equation"]} | {"v_flow"}
    wrong = [
        {
            name: (true[name], value)
            for name, value in fitted.items()
            if not parameters[name].fixed
            and abs((abs(value) if name in even else value) - true[name]) > 0.02 * abs(true[name])
        }
        for true in truths_of(key, truth, lag)
    ]
    assert not min(wrong, key=len), f"chi2r {fit.chi2r:.3g}; (truth, fitted): {wrong[0]}"
    assert fit.chi2r < 1.5
