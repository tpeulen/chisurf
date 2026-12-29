"""Nodes of IMP.bff's graph whose evaluation is a Python function.

The function's signature gives the input ports, one per parameter with the
parameter's default. A call with those defaults gives the output ports: a dict
return names them, anything else gets a single ``out_00``.

:class:`IMP.bff.GraphNode` is a SWIG director: a Python subclass overrides
``evaluate()``, and every C++ path into it -- a reactive port write, a linked
follower's ``update()``, a session-registered node -- crosses into Python.

The import of IMP.bff is guarded the way :mod:`chisurf.core.parameter`
guards it: this module imports cleanly in an environment without IMP and
the first use says what is missing.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING

try:
    import IMP.bff as _bff

    if not hasattr(_bff, "GraphPort"):
        raise ImportError("IMP.bff is present but carries no Port runtime")
except ImportError as _exc:  # pragma: no cover - env without IMP
    _bff = None
    _bff_import_error = _exc


__all__ = ["PythonNode", "function_to_node"]


class _PythonNodeUnavailable:
    """Base of :class:`PythonNode` when IMP.bff is missing: constructing it says so."""

    def __init__(self, *args, **kwargs):
        raise ImportError(
            f"chisurf.core.nodes requires IMP.bff, but importing it failed: {_bff_import_error}"
        )


# One class definition, two possible bases: a checker sees the bff base, and an
# environment without IMP gets a class that raises on construction instead of
# a module that fails to import.
if TYPE_CHECKING:
    from IMP.bff import GraphNode as _GraphNodeBase
elif _bff is not None:
    _GraphNodeBase = _bff.GraphNode
else:  # pragma: no cover - env without IMP
    _GraphNodeBase = _PythonNodeUnavailable


class PythonNode(_GraphNodeBase):
    """A bff :class:`~IMP.bff.GraphNode` whose callback is a Python function.

    Use :meth:`set_python_callback_function` (or
    :func:`function_to_node`) to adopt a callable; ``evaluate()`` then
    runs it with the input-port values and writes the outputs: a dict
    return is written port by port, a
    tuple/list return goes to ``out_00``, ``out_01``, ..., anything
    else to ``out_00``, and a ``TypeError`` falls back to the
    ports-maps convention ``func(inputs, outputs)``.
    """

    def __init__(self, func=None, name=""):
        super().__init__(name)
        self._callback = None
        if func is not None:
            self.set_python_callback_function(func)

    def set_python_callback_function(self, func):
        """Adopt ``func`` as this node's callback, inferring its ports.

        An input port is made per function parameter (defaulting to the
        parameter's default, 0.0 without one). The function is then
        called with those defaults: a dict return names the output
        ports, anything else gets a single ``out_00`` output port. A
        function that raises on its defaults still gets its output
        port, ``out_00``, so a model can be built
        even when its function needs live inputs to run.
        """
        self._callback = func
        # Ports from the signature; 0.0 for a parameter without a default.
        sig = inspect.signature(func)
        for pname, param in sig.parameters.items():
            default = 0.0
            if param.default is not inspect.Parameter.empty:
                default = param.default
            self.add_input_port(pname, _bff.GraphPort(value=default, name=pname))

        # Evaluate with default arguments to see whether the function
        # returns a dictionary of named output ports.
        default_args = {}
        for pname, param in sig.parameters.items():
            if param.default is not inspect.Parameter.empty:
                default_args[pname] = param.default
            else:
                default_args[pname] = 0.0
        try:
            res = func(**default_args)
        except Exception:
            res = None

        if isinstance(res, dict):
            for k in res.keys():
                self.add_output_port(k, _bff.GraphPort(value=0.0, name=k, is_output=True))
        else:
            self.add_output_port(
                "out_00",
                _bff.GraphPort(value=0.0, name="out_00", is_output=True),
            )

    def evaluate(self):
        """Run the callback over the input ports."""
        if self._callback is None:
            # A node without a callback does nothing and stays invalid.
            return
        args = {k: p.value for k, p in self.inputs.items()}
        outs = self.outputs
        try:
            res = self._callback(**args)
        except TypeError:
            # A function that takes the port maps.
            self._callback(self.inputs, self.outputs)
        else:
            if isinstance(res, dict):
                for k, val in res.items():
                    if k in outs:
                        outs[k].value = val
            elif isinstance(res, (tuple, list)) and len(res) > 1:
                for i, val in enumerate(res):
                    oname = "out_%02d" % i
                    if oname in outs:
                        outs[oname].value = val
            else:
                if "out_00" in outs:
                    outs["out_00"].value = res
        # Every other node sharing one of our output ports now reads
        # a stale result (Node::evaluate's tail, done here because a
        # director subclass replaces the C++ body outright). Compared by
        # uid: the proxy SWIG hands back for the same C++
        # node is not guaranteed to be the same Python object.
        for p in outs.values():
            n = p.get_node()
            if n is not None and n.get_uid() != self.get_uid():
                n.set_valid(False)
        self.set_valid(True)


def function_to_node(func, name=""):
    """Return a :class:`PythonNode` running ``func``.

    Parameters
    ----------
    func : callable
        The Python callable the node evaluates. Its signature names the
        input ports; a dict return value names the output ports.
    name : str, optional
        The node's name.

    Returns
    -------
    PythonNode
    """
    return PythonNode(func, name=name)
