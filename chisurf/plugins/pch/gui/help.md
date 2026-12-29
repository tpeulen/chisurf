# PCH

Determine how bright the molecules are and how many of them are in the detection volume, from how often a time bin contains 0, 1, 2, … photons (photon counting histogram).

## What goes in

A photon stream (TTTR) from the **Input** section, of a solution at rest with about 0.1 to 10 molecules in the focus. [Load example](chisurf:example/pch) brings one with a known answer.

## Steps

1. Pick the [stream](chisurf:tool/pch#file_loaded) and press **Use selected**.
2. Enter the [Channels](chisurf:tool/pch#channels) to count, for example `0, 2`. Empty means all.
3. Set the [Bin time](chisurf:tool/pch#bin_time_us) in µs. It must be short compared with the diffusion time.
4. Press [Compute PCH](chisurf:tool/pch#computed). The count rate and the histogram P(k) appear.
5. Drag the two lines to choose the [range of k](chisurf:tool/pch#region) for the fit.
6. Set the number of [Components](chisurf:tool/pch#n_components) and start values, and press [Fit Model](chisurf:tool/pch#fitted).
7. [Save Results](chisurf:tool/pch#save) writes numbers and pictures.

## Results

- **ε**: brightness of one molecule in counts per bin. Divided by the bin time it is the count rate per molecule.
- **⟨N⟩**: mean number of molecules in the detection volume.
- **fraction** of each species.

0.157 · ε · ⟨N⟩, summed over the species, is the mean number of counts per bin: ⟨N⟩ counts the molecules in the volume 4πw³ of the Gaussian focus. Check this against the count rate. A dimer has twice the brightness of the monomer. χ²ᵣ near 1 means that the model describes the histogram; look at the fit on the logarithmic scale too, where the rare bright bins show.

## Problems

- One species does not describe the histogram: bright aggregates give a tail at large k. Look at the count rate for spikes before you add a second species.
- ε depends on the bin time: the bin is not short compared with the diffusion time, or the molecules blink.
- Dead time and afterpulsing of the detector change P(k) at high count rates. Compare with a dilute dye on the same setup.

On the command line: `csc pch analyze data.ptu --components 2 --bin-time 50`.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](docs/getting_started/intro_fcs.md)
- Theory: [Photon-counting histogram (PCH) and FIDA](docs/concepts/pch_fida.md)
- Guide: [FIDA — photon-counting histograms](docs/guides/04_fida_pch.md)
