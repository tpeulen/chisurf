# VV/VH Anisotropy Decay

Compute the anisotropy r(t) from a parallel (VV) and a perpendicular (VH) decay, and the value r∞ it ends at.

**Deprecated.** For new work determine G with the [VV/VH G-Factor Calculator](chisurf:tool/vv_vh_g_factor) and fit both decays together with a polarization model; the [Anisotropy Wizard](chisurf:tool/tr_anisotropy) sets this up. A fit of both decays includes the instrument response and the photon statistics; the curve r(t) computed here does not.

## What goes in

A text file with the VV decay followed by the VH decay, or two curves named VV and VH, from the **Input** section. [Load example](chisurf:example/vv_vh_anisotropy) brings one.

## Steps

1. Pick the decay in the [Input section](chisurf:tool/vv_vh_anisotropy#workspace_input_rows).
2. Set the [G-factor](chisurf:tool/vv_vh_anisotropy#g_factor). **Flip VV↔VH** exchanges the channels of a file with the other order.
3. Tick **Apply backgrounds** and enter [BG VV and BG VH](chisurf:tool/vv_vh_anisotropy#bg_vv) in counts per channel. **Shift VH (channels)** moves the VH decay.
4. Drag the two green lines of the [anisotropy plot](chisurf:tool/vv_vh_anisotropy#anisotropy) to the range over which r∞ is averaged.
5. [Save outputs…](chisurf:tool/vv_vh_anisotropy#request_save) writes the shifted decays, r(t) and r∞. [Batch files…](chisurf:tool/vv_vh_anisotropy#open_batch) does the same for many files with these settings.

## Results

r(t) = (VV − G·VH) / (VV + 2·G·VH). It starts below 0.4 for a dye whose absorption and emission are parallel, and falls to 0 for free rotation. A value **r∞** above 0 means that the rotation is restricted, or that G or the background is wrong.

## Problems

- r(t) rises at the end of the decay: too few photons, or a wrong background. End the range earlier.
- r(t) is above 0.4: G is wrong, or scattered light contributes.
- Points where VV + 2·G·VH is zero or negative are left out.

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [Time-resolved fluorescence anisotropy](docs/concepts/anisotropy.md)
- Guide: [The decay tools, Lazy Lifetime Analysis and synthetic decays](docs/guides/76_decay_analysis_tools.md)
- Guide: [Fluorescence lifetime and anisotropy decay fitting](docs/guides/10_lifetime_anisotropy_fitting.md)
