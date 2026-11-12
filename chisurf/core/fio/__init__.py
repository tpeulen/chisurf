"""Moved to :mod:`chisurf.plugins.core.formats` (PRD-159).

An import alias: ``chisurf.core.fio.X`` is the module ``chisurf.plugins.core.formats.X`` (the same
object), so code written before the move keeps importing. Removed in PRD-159's last step.
"""

import importlib
import importlib.abc
import importlib.util
import sys

_OLD, _NEW = __name__, "chisurf.plugins.core.formats"


class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name.startswith(_OLD + "."):
            return importlib.util.spec_from_loader(name, self)
        return None

    def create_module(self, spec):
        return importlib.import_module(_NEW + spec.name[len(_OLD):])

    def exec_module(self, module):
        pass


if not any(isinstance(f, _Alias) for f in sys.meta_path):
    sys.meta_path.insert(0, _Alias())
sys.modules[__name__] = importlib.import_module(_NEW)
