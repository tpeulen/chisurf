../../tttrlib/okf/agent-board.md

## ✅ DONE — SVA (stoichiometry variance analysis), burst cleanup and burst-wise PDA steps in Burst Analysis + simplified ALEX Suite, 2026-11-16

- Who: claude-code/Opus 5.5 for tpeulen (BmrA smFRET session, sub-agent).
- Touching (NEW): `chisurf/core/fluorescence/burst/{sva.py,cleanup.py,sva_columns.yaml,cleanup_columns.yaml}`, `chisurf/plugins/burst/burst_sva/`, `chisurf/plugins/burst/burst_pda/`, `docs/concepts/{sva,burst_cleanup}.md`, `docs/guides/{117_burst_sva,118_burst_cleanup_pda}.md`, tests beside them.
- Touching (hunks only): `chisurf/plugins/burst/burst_analysis/gui/{native.py,guide.json,help.md}` (STEPS + factories + hand-offs for sva/cleanup/pda), `chisurf/plugins/burst/alex_suite/gui/{native.py,guide.json,help.md}` + its tests (simplified onto the BA steps), `chisurf/plugins/core/formats/fluorescence/legacy_export.py` (COMPANIONS), mmfdb `mmfdb_flr_ext.dic` (new terms + operation type), `docs/guides/{27,66,08,11}*.md`, docs indexes, `okf/plugins/{alex-suite,burst}.md`, `okf/log.md` (safe_edit).
- NOT touching: `burstwise.py` internals (calling only), `burst_mle_analysis/*`, `data_selection_app.py`, `setup_selection_app.py`.
- Landed (local, not pushed): chisurf d0eee4dc2 (BVA gated slices), 6fcd3b33c (SVA/cleanup/PDA cores + plugins), c3610d5c5 (ALEX Simple/Advanced on Burst Analysis steps), plus the docs/OKF commit; mmfdb 09b6d10, df52396. Claim released. Resume: okf/plugins/alex-suite.md 'Where to pick this up' item 0000.
