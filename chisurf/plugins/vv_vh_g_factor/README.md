# VV/VH G-Factor Calculator

The G-factor and the mixing factors l1 and l2 of a polarised setup, from reference decays, and the
anisotropy r(t), r(SS) and r(inf) of samples measured with it.

- What the tool does and how to use it: [gui/help.md](gui/help.md).
- Worked example: `docs/guides/91_vv_vh_g_factor.md`.
- Calculations: `core/calculations.py`; on the command line `csc vv-vh-g-factor --help`; as services
  `vv_vh_g_factor.*` (see `manifest.json`).

The files are text files with the VV decay followed by the VH decay.
