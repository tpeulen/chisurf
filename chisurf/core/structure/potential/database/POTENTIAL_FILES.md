# Potentials of the protein models

The tables that the potentials of `chisurf/core/structure/potential/potentials.py` read. Each class takes a file of
its own as well (`potential=` or `filename=`), in the same shape and order.

| File | Potential | Shape |
|------|-----------|-------|
| `unres.npy` | UNRES (united residue) pair energies over the distance | (20, 20, 400) |
| `mj.npy` | Miyazawa-Jernigan contact energies | (20, 20) |
| `hb.npy` | hydrogen bonds of the backbone | (4, 800) |
| `rama_ala_pro_gly.npy` | Ramachandran maps of Ala, Pro and Gly on a grid of 1° | (5, 129600) |

The rows and columns of `unres.npy` and `mj.npy` are residue types in the order of
`chisurf.core.structure.protein.res2id`: Cys Met Phe Ile Leu Val Trp Tyr Ala Gly Thr Ser Gln Asn
Glu Asp His Arg Lys Pro. Both tables are symmetric.

## Where the tables come from

| File | Content |
|------|---------|
| `centroid_interaction.csv` | UNRES pair energies in kcal/mol (Liwo et al. 1997, GBV): diagonal and lower triangle; the upper triangle and row 21 are their standard deviations |
| `centroid_shapes.csv` | UNRES sigma (column 0) and r0 (column 2) in Å |
| `unres_1996.xlsx` | the same two tables as a workbook |
| `cont-eng.dat` | Miyazawa-Jernigan (1996) contact energies with residue names (AAindex MIYS960101), the source of `mj.npy` |
| `mj.csv`, `mj.gnumeric` | `mj.npy` as text and as a workbook |
| `hb.csv`, `rama_ala_pro_gly.csv` | `hb.npy` and `rama_ala_pro_gly.npy` as text |
| `README` | the papers on the force field |

`build_tools/dev_utils/make_unres_lookup.py` makes `unres.npy` from `centroid_interaction.csv` and
`centroid_shapes.csv`.
