"""Trace PDF engine imports and stop the engine-free pytest process."""

import sys
from traceback import format_stack

import pytest


_ENGINE_ROOTS = {"pymupdf", "fitz"}


class _EngineGuard:
    def __init__(self) -> None:
        self.stacks: dict[str, str] = {}

    def find_spec(self, fullname: str, path=None, target=None) -> None:
        if fullname in _ENGINE_ROOTS:
            # An availability check can also request a spec. Retain the last
            # lookup until Python loads the package and stops consulting finders.
            self.stacks.pop(fullname, None)
            self.stacks[fullname] = "".join(format_stack()[:-1])

    def _check(self, checkpoint: str) -> None:
        loaded = _ENGINE_ROOTS.intersection(name.partition(".")[0] for name in tuple(sys.modules))
        if loaded:
            # The legacy fitz package starts loading before its pymupdf import
            # finishes, so completion order in sys.modules is not import order.
            root = next((name for name in self.stacks if name in loaded), min(loaded))
            stack = self.stacks.get(root)
            details = (f"First import stack (oldest call first):\n{stack}" if stack else
                       "No import stack captured. The module was already loaded or bypassed import finders.")
            pytest.exit(
                f"PDF engine imported into the engine-free pytest process: {root}\n"
                f"Detected {checkpoint}.\n{details}",
                returncode=pytest.ExitCode.TESTS_FAILED,
            )

    def pytest_sessionstart(self) -> None:
        self._check("before collection")

    def pytest_collection_finish(self) -> None:
        self._check("during collection")

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item: pytest.Item):
        self._check(f"before {item.nodeid}")
        try:
            return (yield)
        finally:
            # Let this item's fixture teardown complete before stopping the run.
            self._check(f"while running {item.nodeid}")

    def pytest_unconfigure(self) -> None:
        sys.meta_path.remove(self)


@pytest.hookimpl(tryfirst=True)
def pytest_load_initial_conftests(early_config: pytest.Config) -> None:
    guard = _EngineGuard()
    sys.meta_path.insert(0, guard)
    early_config.pluginmanager.register(guard)
