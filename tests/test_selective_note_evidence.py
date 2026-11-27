import subprocess
import sys


def test_selective_geometry_on_pdf_owner(tmp_path):
    # Keep PyMuPDF out of the pytest process that also hosts GUI tests.
    result = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "-q", "--basetemp", str(tmp_path / "owner"),
         "tests/m26_note_geometry_cases.py"],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
