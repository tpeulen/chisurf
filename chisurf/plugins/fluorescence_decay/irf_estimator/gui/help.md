# IRF Estimation

Get the instrument response function (IRF) when you have no measurement of it that you can use directly: from a reference dye, from scattered light, from the photons between bursts, or from the fluorescence decay itself.

## What goes in

A decay from the [Input section](chisurf:tool/irf_estimator#Load%20Decay). [Load example](chisurf:example/irf_estimator) brings one with a known IRF.

## Steps

1. Choose the [Source](chisurf:tool/irf_estimator#source): what the decay is.
2. Check the time per channel (ns).
3. Press [Estimate IRF](chisurf:tool/irf_estimator#Estimate%20IRF).
4. Check the shape: one sharp peak. Look at the residuals.
5. **Save IRF**, or **Transfer to ChiSurf** to use it in a fit.

A measured IRF is always better. In the order of their quality: scatterer or reference dye measured on the same day, photons between bursts, estimate from the decay (*Blind*). Burst MLE and Burst IRF & Background take their IRF from the same code;
Burst MLE's **IRF tool** button opens this window with what its IRF came from.

## Source

* **Blind** — a fluorescence decay: fit the lifetimes of the part the IRF has
  stopped affecting, then take them out of the prompt (below).
* **Reference dye** — a dye with one lifetime (Rh110, Alexa647): each polarisation
  is the IRF convolved with (1 + 2r) e^(−t/τ) (VV) or (1 − r) e^(−t/τ) (VH); the
  IRF is recovered by Richardson–Lucy with that kernel. **Lifetime** 0 fits τ to
  the tail of VV + 2 VH (**Listed** when that fails); **ρ** 0 reads the rotation
  from VV and VH (it needs **VV | VH halves**). The two detectors may respond with
  a different width and delay. When G is known, the initial anisotropies r0 from
  0.30 to 0.10 are tried beside 0.38; one of them is used when it lowers χ²ᵣ by
  more than a tenth, and a line under **Results** says so.
* **Scattered light** — water or Ludox: the prompt above the floor is the IRF.
* **Non-burst** — the photons between the molecules: a Gaussian or skewed Gaussian
  fitted to the prompt's rising edge leaves the fluorescent tail behind.

**Reference fit** (a view beside **Plots**): with the Reference dye source the dye's decay is fitted with
the IRF just extracted from it and the model a burst fit uses -- one amplitude, a flat background per
polarisation, the time shifts free, the lifetime fixed to the dye database's, the rotation read from
it and G, l1, l2 as the detector has them (opened from Burst MLE; G fitted otherwise). Data and model
over the weighted residuals, χ²ᵣ in the title, G and the shifts under **Results**. For a dye of
one lifetime it must be about 1 (a little more for a bright bulk measurement); a wave at the rise is
the IRF, VV and VH pulling apart is G or l1/l2, the first nanosecond the rotation.

When the fit misses the decay by clearly more than photon noise, a line under **Results** says that the
dye is not described by one lifetime and one rotation. (χ²ᵣ alone does not show it: with few photons in
the bins it reaches 2 to 3 for a good dye too.) The IRF is then uncertain, and so are the lifetimes fitted with it. Check the G factor, and that
the dye is pure and free in solution; or measure the IRF with a scatterer on the same setup.

The window opens **Simple** (the source and **Estimate IRF**); **Advanced** shows every setting. Opened from
Burst MLE's **IRF tool**, each estimate you make goes back to Burst MLE and is fitted there.

The rest of this help is about the blind estimate.

The decay comes from the **Input** section, which lists the decays of the Datasets workspace: drop a
file on the ChiSurf window to add one, then pick it. **Load example** adds a seeded decay with a
known IRF to the workspace and estimates it.

## How it works

The measured decay is your molecule's decay convolved with the instrument
response. Late in the record the IRF has long since ended, so the tail is the
*pure* decay — fit it there and you know the decay without ever having seen the
IRF.

One to three lifetimes on a constant background are fitted to the tail, each
channel weighted by its counting noise. A further lifetime is taken only when
the counts ask for it. **Results** lists the lifetimes with their shares of
the amplitude, the rates and the background (**Offset**).

Knowing the decay and the measurement, the IRF is what connects them, and
**Richardson–Lucy** deconvolution recovers it iteratively. RL is used because it
keeps the result non-negative, which an IRF must be, and because it degrades
gracefully rather than exploding when the data are noisy.

**Load example** is a decay of 1.1 ns (70 %) and 3.9 ns (30 %) behind an IRF of
0.18 ns FWHM at 0.4 ns: compare what comes out.

## The settings

**Time/Channel (Δt)** must match the acquisition. Everything downstream is in
those units, and a wrong value produces a plausible IRF of the wrong width.

**Manual Background** 0 fits the background, from the channels before the rise
and the end of the tail. Type a value only when you measured it. The last
channels alone do not tell it: in a window shorter than about five lifetimes
they still hold fluorescence.

**Lifetimes (max.)** is the most lifetimes tried. Leave it at 3; the counts
decide how many are taken.

**RL Iterations** is a limit. More iterations sharpen the estimate *and* amplify
noise — left running, Richardson–Lucy converges to the noise. It stops by itself
when the prompt is described at its counting noise. Lower the limit when the IRF
comes out ragged.

**Regularization** is a running median over the finished IRF (1: none). Where it would
flatten a narrow IRF, a narrower median is taken.

**Use Range Selection** limits the channels used, from **First channel** to **Last channel**: leave
out a reflection or a scatter peak that is not part of the decay. Keep some channels before the rise.

**Several laser pulses** in one record, as with pulsed interleaved excitation, are found. The estimate
describes the highest one, and the status under the settings names the times of all pulses. For another
pulse limit the channels to it, or set the microtime window of the detector.

## Results

**The circularity is the thing to watch.** An IRF estimated from a decay and then
used to fit *that same decay* will produce an excellent fit no matter what,
because the IRF absorbed whatever the model could not describe. A good χ² here
is not evidence. If you must do it, at minimum fit a *different* measurement with
the recovered IRF.

**The tail fit is an assumption, not a measurement.** What the tail cannot show
goes into the IRF: a component as short as the IRF itself, or a decay that is no
sum of exponentials. The other way round, an IRF with a slow part (the diffusion
tail of an avalanche diode) is read as a decay component. Look at the residuals
above the plot; χ²ᵣ should be about 1.

**Does the result look like an instrument response?** One sharp peak with a fast
rise and a short tail. A recovered "IRF" with structure, a shoulder, or a width
comparable to the lifetime you are trying to measure is a failed deconvolution
that will still convolve happily.

**Compare against a real IRF when one exists.** Even an old scatter measurement
from the same instrument tells you whether the width and position are in the
right region. A blind estimate that disagrees with the instrument's known
response by a factor of two is telling you about your tail fit.

## Problems

- The estimated IRF is ragged: lower **RL Iterations** or raise **Regularization**.
- It has a second peak: a reflection. Cut it off with **Use Range Selection**.
- The status says that the data hold several pulses, and you need another than the highest: limit the channels to it with **Use Range Selection**.

If your lifetimes are all far longer than the pulse, consider fitting the tail
directly and skipping deconvolution altogether — a method that needs no IRF beats
one that invents one.

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [Extracting the instrument response](docs/concepts/irf_extraction.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](docs/concepts/tcspc_lifetime.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](docs/concepts/smfret_bursts.md)
- Guide: [IRF estimation](docs/guides/irf_estimation.md)
- Guide: [Fluorescence lifetime and anisotropy decay fitting](docs/guides/10_lifetime_anisotropy_fitting.md)
- Guide: [Background rates](docs/guides/15_background_rates.md)
- Literature: {cite}`gomezsanchez2024`
