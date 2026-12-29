"""GUI-free simulation core: generate TCSPC photon streams with the tttrlib photon simulator."""

from .algorithms import build_engine, generate_spc132_uint32, tttrlib_available

__all__ = ["build_engine", "generate_spc132_uint32", "tttrlib_available"]
