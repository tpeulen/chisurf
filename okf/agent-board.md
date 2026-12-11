../../tttrlib/okf/agent-board.md

- **T-20261211-LIN2 · [tttrlib+chisurf] two-stage TAC correction from a reference dye (owner request)** — DONE 2026-12-11 (open items in okf/usecases/tttr-lut-calibration.md 2c); files released.
  Stage 1 smooth LUT (stretch to the period), stage 2 linearization table that multiplies the model; both into the setup settings (`channel_luts`, new `channel_dnl`).
  Touching: tttrlib `ReferenceDecayLinearization.{h,cpp}` + its test; chisurf `tttr_lut_tools/api/{reference,settings}.py`, its gui view_model/model + tests, `core/setup_channel_definition.py` (default key only), `core/experiments/tcspc/tttr_reader.py` (attach the table to decays), docs concept/guide 37, OKF usecase.
