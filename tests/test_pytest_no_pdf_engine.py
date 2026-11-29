"""Verify the isolation guard in fresh pytest processes."""

import os
import subprocess
import sys
from textwrap import dedent

import pytest


def _run_probe(tmp_path, source):
    canary = tmp_path / "canary"
    module = tmp_path / "test_probe.py"
    module.write_text(dedent(source) + dedent(f"""

        def test_canary():
            from pathlib import Path
            Path({str(canary)!r}).touch()
        """), encoding="utf-8")
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "tests.pytest_no_pdf_engine",
         str(module)],
        env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    return result.returncode, result.stdout + result.stderr, canary.exists()


@pytest.mark.parametrize(("source", "origin", "module"), [
    ("""
    import pymupdf

    def test_first():
        pass
    """, "import pymupdf", "pymupdf"),
    ("""
    import pytest
    from importlib import import_module

    @pytest.fixture
    def engine():
        return import_module("fitz")

    def test_first(engine):
        pass
    """, 'return import_module("fitz")', "fitz"),
    ("""
    def load_indirectly():
        import pymupdf

    def test_first():
        load_indirectly()
    """, "in load_indirectly", "pymupdf"),
    ("""
    import pytest

    @pytest.fixture
    def resource():
        yield
        import pymupdf

    def test_first(resource):
        pass
    """, "in resource", "pymupdf"),
], ids=["collection", "fixture-setup-dynamic-alias", "call-indirect", "fixture-teardown"])
def test_first_engine_import_stops_group(tmp_path, source, origin, module):
    status, output, ran_canary = _run_probe(tmp_path, source)
    assert status == pytest.ExitCode.TESTS_FAILED, output
    message = f"PDF engine imported into the engine-free pytest process: {module}"
    assert output.count(message) == 1, output
    assert "First import stack" in output and "test_probe.py" in output and origin in output, output
    assert not ran_canary


def test_guard_allows_discovery_and_imports_in_child_processes(tmp_path):
    status, output, ran_canary = _run_probe(tmp_path, """
        from importlib import util
        import subprocess
        import sys

        def test_first():
            assert util.find_spec("pymupdf") is not None
            subprocess.run([sys.executable, "-c", "import pymupdf"], check=True)
            assert {"pymupdf", "fitz"}.isdisjoint(sys.modules)
        """)
    assert status == pytest.ExitCode.OK and ran_canary, output
