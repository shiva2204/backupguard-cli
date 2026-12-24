"""Run the CLI on temporary data, including a same-size edit and a multi-block file."""

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

program = Path(__file__).resolve().parent / "backupguard.py"


def run(code, *args):
    job = subprocess.run(
        [sys.executable, "-B", program, *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if job.returncode != code:
        raise AssertionError(job.stderr or job.stdout)


class IntegrationTests(unittest.TestCase):
    def test_1003_file_round_trip(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        tmp = directory.name
        root = Path(tmp)
        source = root / "one"
        for i in range(1000):
            name = source / f"group {i % 20}" / f"{i:04d}.csv"
            name.parent.mkdir(exist_ok=True, parents=True)
            name.write_bytes(f"number\n{i:04d}".encode())
        (source / "empty").touch()
        (source / ".data").write_bytes(b"a" * 2097153)
        (source / "తెలుగు.txt").write_text("sample", encoding="utf8")
        copy = root / "two"
        shutil.copytree(source, copy)
        baseline = root / "before.json"
        run(0, "snapshot", source, baseline)
        run(0, "verify", baseline, copy)
        run(0, "compare", source, copy)
        (copy / "group 0" / "0000.csv").write_bytes(b"number\n1111")
        (copy / "empty").unlink()
        (copy / "extra").touch()
        reports = []
        after = root / "after.json"
        run(0, "snapshot", copy, after)
        for mode, left, right in [
            ("compare", source, copy),
            ("verify", baseline, copy),
            ("diff", baseline, after),
        ]:
            out = root / (mode + ".json")
            run(1, mode, left, right, "--json", out)
            reports.append(json.loads(out.read_text()))
        self.assertEqual(reports[0], reports[1])
        self.assertEqual(reports[0], reports[2])
        self.assertEqual(
            reports[0]["counts"], {"added": 1, "missing": 1, "changed": 1, "unchanged": 1001}
        )
        run(2, "compare", source, source)
        run(2, "compare", source, source / "group 0")
        run(2, "diff", baseline, baseline)
        run(0, "verify", baseline, source)
