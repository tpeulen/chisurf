# VV/VH detector calibration

Pick the fast-rotating reference in the **Reference standard** input (the Datasets workspace lists the VV/VH files dropped on the ChiSurf window) to determine G from tail matching; the slow reference and the batch decays come from their own inputs the same way. Tail/background bounds and fractional VH shifts use TAC-bin units. Core calculations remain the canonical VV/VH backend.

**Load example** loads simulated references whose answer is known: G = 1.2, l1 = 0.020 and l2 = 0.045 (a fast dye, a slow protein with ρ 16 ns and r0 0.38, τ 4 ns, and two batch decays that also serve as slow references). Tail matching should return G within its SD of 1.2 and, with l1 and l2 linked, a common value near their mean of 0.033.

## Slow-reference mixing
A slow protein reference provides a lifetime estimate (the mean time after the maximum of the decay, corrected for the end of the window) and the Perrin steady-state anisotropy. Only linked l1 = l2 can be determined from one steady-state observable; the errors of l1 and l2 come from the counts and the error of G; invalid automatic estimates outside [0, 0.5] are shown but not applied. Manual G, lifetime, steady anisotropy and linked-mixing overrides are explicit controls.

## Outputs
Export calibration JSON or apply a frozen current calibration to a batch of VV/VH decays and save the resulting anisotropy table. Archive uses the existing MMFDB calibration/provenance RPC, preserving corrected traces and the reference source.

## Further reading

- [Time-resolved fluorescence anisotropy](docs/concepts/anisotropy.md)
- [Fluorescence lifetime and anisotropy decay fitting](docs/guides/10_lifetime_anisotropy_fitting.md)
- [The G-factor of a polarised setup](docs/guides/91_vv_vh_g_factor.md)
