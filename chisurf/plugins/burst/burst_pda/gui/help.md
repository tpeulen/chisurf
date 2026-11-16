# Burst-wise PDA

Photon distribution analysis of a **selected burst population**: the doubly labelled bursts
inside the stoichiometry window, restricted to the ones the **Burst cleanup** kept.

1. **Select** the bursts with S inside *S from … to* (the accurate S the Accurate FRET step
   stored) and, with *Only the bursts the cleanup kept*, the keep mask of `<run>/cleanup`.
2. **Cut** every selected burst into abutting windows of exactly **T** from its first photon,
   keeping complete windows only, so the background per window is a constant (rate × T).
3. **Count** the green and red photons of the donor-excitation gate in each window
   (*Photons from … to*): the S1S2 matrix.
4. **Fit** 1, 2, 3 … Gaussian distance states (*States*) with the accurate-FRET corrections
   (α, β, γ, δ) fixed, the stored background rates, a free donor-only fraction, several starts.
5. **Save** the data and every fit as a ChiSurf session `<container>_pda.cs.pto` beside the
   measurement; ChiSurf reopens it for further fitting (global, dynamic).

The plot shows the proximity-ratio histogram of the windows and the model of every fit;
compare the reduced χ² between numbers of states.

Needs: a stored accurate-FRET calibration (Accurate FRET step, or `csc accurate-fret <run> --store`),
and a Förster radius (stored with it, or *R0*).

Headless: `csc burst-pda fit m.pto/<run>` (the ALEX Suite's `csc alex-suite pda` is the same).

## Further reading

- [Two-colour PDA](docs/concepts/pda2c.md)
- [Burst cleanup](docs/concepts/burst_cleanup.md)
- [Guide: SVA, burst cleanup and burst-wise PDA](docs/guides/117_burst_sva.md)
- [Guide: PDA](docs/guides/11_pda2c.md)
- Antonik et al. 2006, PDA: [10.1021/jp057257+](https://doi.org/10.1021/jp057257+)
