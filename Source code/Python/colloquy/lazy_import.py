"""A module imported on its first use, not when its importer is.

pandas and matplotlib.pyplot cost 1.1 s together, paid by every process
that imports `colloquy` (the server, every test run, every parallel
worker) for the sake of a few light-sensor result pages (test review,
2026-12-08). `pd = lazy("pandas")` reads like the import it replaces.
"""
import importlib


class _Lazy:
    def __init__(self, name):
        self._name = name
        self._module = None

    def __getattr__(self, attribute):
        if self._module is None:
            self._module = importlib.import_module(self._name)
        return getattr(self._module, attribute)


def lazy(name):
    return _Lazy(name)
