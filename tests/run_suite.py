"""Run the full suite from the repository's virtual environment."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
ENGINE = "tests/pdf_engine"
GROUPS = (
    ("GUI and engine-free", ["-p", "tests.pytest_no_pdf_engine", "tests", f"--ignore={ENGINE}"]),
    ("PDF engine", [ENGINE]),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect-only", action="store_true", help="list both groups without running tests")
    args = parser.parse_args()

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join((str(ROOT / "src"), str(ROOT)))
    env.pop("PYTEST_ADDOPTS", None)
    options = ["--collect-only", "-q"] if args.collect_only else ["-q", "--tb=short"]
    totals = Counter()
    execution_errors = 0
    unsuccessful = False
    with TemporaryDirectory(prefix="fupdf-suite-") as directory:
        for index, (label, selection) in enumerate(GROUPS):
            print(f"\n== {label} ==", flush=True)
            result_path = Path(directory) / f"{index}.xml"
            report = [] if args.collect_only else [f"--junitxml={result_path}"]
            result = subprocess.run(
                [sys.executable, "-m", "pytest", *options, *report, *selection],
                cwd=ROOT, env=env, check=False,
            )
            unsuccessful |= result.returncode != 0
            if args.collect_only:
                continue
            try:
                suite = ElementTree.parse(result_path).getroot().find("testsuite")
                if suite is None:
                    raise ValueError("missing testsuite element")
                counts = {name: int(suite.attrib[name]) for name in ("failures", "errors", "skipped")}
                # Pytest can report a failed test and a teardown error for the
                # same item. Count successful entries directly.
                problems = {"failure", "error", "skipped"}
                counts["passed"] = sum(problems.isdisjoint(child.tag for child in case)
                                       for case in suite.findall("testcase"))
            except (OSError, ElementTree.ParseError, KeyError, ValueError) as error:
                print(f"No usable pytest report for {label}: {error}", file=sys.stderr)
                execution_errors += 1
                unsuccessful = True
                continue
            totals.update(counts)
            if result.returncode and not (counts["failures"] or counts["errors"]):
                execution_errors += 1
            unsuccessful |= bool(counts["failures"] or counts["errors"])

    if not args.collect_only:
        print(f"\nTotal reported: {totals['passed']} passed, {totals['failures']} failed, "
              f"{totals['skipped']} skipped, {totals['errors'] + execution_errors} errors", flush=True)
    return int(unsuccessful)


if __name__ == "__main__":
    raise SystemExit(main())
