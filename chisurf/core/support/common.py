"""
common.py

Common data for all scripts in the SuRF-toolbox. In the common
library all kinds of constants are defined. For instance colors
in plots but also constants as the Avogadros number.
"""

from chisurf.core.settings import structure_data

quencher = structure_data.get("Quencher", {})
"""Definition of quenching amino-acids and quenching atoms of quencher"""

MAX_BONDS = structure_data.get("MAX_BONDS", {})
"""Dictionary of maximum number of bonds per atom type"""

_periodic_table = structure_data.get("Periodic Table", {})
atom_weights = dict((key, _periodic_table[key]["Atomic weight"]) for key in _periodic_table.keys())
"""Atomic weights (IUPAC 2021 standard atomic weights, CIAAW; www.qmul.ac.uk/iupac/AtWt)"""

PKA_DICT = structure_data.get("PKA_DICT", {})
"""Dictionary of pKa values and un-protonated charge state."""

CHARGE_DICT = structure_data.get("CHARGE_DICT", {})
"""Default charges of amino acids"""

TITR_ATOM = structure_data.get("TITR_ATOM", {})
"""Atom on which to place charge in amino-acid"""

TITR_ATOM_COARSE = structure_data.get("TITR_ATOM_COARSE", {})
"""Atom on which to place charge in amino-acid (Coarse grained default
position C-Beta)"""

MW_DICT = structure_data.get("MW_DICT", {})
"""Dictionary of amino acid molecular weights.  The the molecular weight of
water should be subtracted for each peptide bond to calculate a protein
molecular weight."""

VDW_DICT = dict((key, _periodic_table[key]["vdW radius"]) for key in _periodic_table.keys())
"""Dictionary of van der Waal radii
CR - coarse grained Carbon/Calpha
"""
