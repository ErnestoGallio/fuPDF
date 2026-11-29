"""Resolve opt-in editorial test inputs without importing the PDF engine."""

import os
from pathlib import Path

import pytest


def require_corpus_files(*names: str) -> tuple[Path, ...]:
    configured = os.environ.get("FUPDF_TEST_CORPUS")
    root = Path(configured).resolve() if configured else None
    paths = tuple(root / name for name in names) if root is not None else ()
    missing = tuple(path.name for path in paths if not path.is_file()) if root is not None else names
    if not missing:
        return paths

    configuration = "not set" if root is None else "configured directory"
    reason = f"FUPDF_TEST_CORPUS ({configuration}): missing {', '.join(missing)}"
    if os.environ.get("FUPDF_TEST_CORPUS_STRICT") == "1":
        pytest.fail(reason, pytrace=False)
    pytest.skip(reason)
