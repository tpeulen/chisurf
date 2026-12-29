"""Execution seams: how core computations meet their environment.

The model layer must run headless (CLI, server, tests) and behind a window.
The modules here are the narrow seams that make both work without core ever
importing a widget toolkit: the terminal progress bar for headless
long-runners (``progress``) and the memoization fingerprinting that lets
workflow steps skip recomputation (``analysis_cache``).
"""
