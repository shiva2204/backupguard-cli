"""Tests use temporary folders and synthetic data only."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import backupguard as bg


class GuardTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.source = self.base / "original"
        self.source.mkdir()
        self.data = self.source / "orders.csv"
        self.data.write_bytes(b"abc")
        (self.source / "test folder").mkdir()
        (self.source / "test folder" / "empty file").touch()
        self.copy = self.base / "copy"
        shutil.copytree(self.source, self.copy)
        self.manifest = self.base / "baseline.json"

    def cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            actual = bg.main([str(a) for a in args])
        self.assertEqual(actual, code, out.getvalue() + err.getvalue())
        if code == 2:
            self.assertIn("error", err.getvalue())
            self.assertNotIn("MATCH", out.getvalue())
        return out.getvalue()

    def snapshot(self):
        self.cli("snapshot", self.source, self.manifest)

    def test_known_digest_and_empty_file(self):
        self.snapshot()
        files = bg.load_manifest(self.manifest)
        self.assertEqual(files["orders.csv"]["sha256"],
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertEqual(files["test folder/empty file"]["bytes"], 0)
        self.assertNotIn(str(self.source), self.manifest.read_text())

    def test_unicode_hidden_and_multiple_blocks(self):
        name = ".వివరాలు"
        payload = b"0123" * bg.BLOCK + b"x"
        (self.source / name).write_bytes(payload)
        self.snapshot()
        records = bg.load_manifest(self.manifest)
        self.assertEqual(records[name]["sha256"], hashlib.sha256(payload).hexdigest())
        self.cli("verify", self.manifest, self.source)

    def test_deterministic_across_locations(self):
        self.snapshot()
        other = self.base / "second.json"
        self.cli("snapshot", self.copy, other)
        self.assertEqual(self.manifest.read_bytes(), other.read_bytes())
        self.cli("diff", self.manifest, other)
        self.cli("compare", self.source, self.copy)
        self.cli("verify", self.manifest, self.copy)

    def test_missing_added_and_same_size_edit(self):
        self.snapshot()
        (self.copy / "orders.csv").write_bytes(b"xyz")
        (self.copy / "test folder" / "empty file").unlink()
        (self.copy / "new.txt").touch()
        report = self.base / "report.json"
        page = self.base / "report.html"
        self.cli("verify", self.manifest, self.copy, "--json", report, "--html", page, code=1)
        result = json.loads(report.read_text())
        self.assertEqual(result["counts"], {"added": 1, "missing": 1, "changed": 1, "unchanged": 0})
        self.assertIn("Differences found", page.read_text(encoding="utf-8"))
        a = self.cli("compare", self.source, self.copy, code=1)
        second = self.base / "new.json"
        self.cli("snapshot", self.copy, second)
        self.assertEqual(a, self.cli("diff", self.manifest, second, code=1))
        self.assertEqual(self.data.read_bytes(), b"abc")

    def test_same_folder_rejected_before_reading(self):
        alias = self.source / "test folder" / ".."
        with patch.object(bg, "scan") as scan:
            for other in (self.source, alias):
                self.cli("compare", self.source, other, "--json", self.manifest, code=2)
            scan.assert_not_called()
        self.assertFalse(self.manifest.exists())

    def test_nested_folders_rejected_both_ways(self):
        outer = self.base / "outer"
        inner = outer / "inner"
        inner.mkdir(parents=True)
        for a, b in ((outer, inner), (inner, outer)):
            self.cli("compare", a, b, "--html", self.manifest, code=2)
        self.assertFalse(self.manifest.exists())

    def test_same_manifest_rejected(self):
        self.snapshot()
        self.cli("diff", self.manifest, self.manifest, code=2)
        self.cli("verify", self.manifest, self.copy)

    def test_same_size_hint_is_specific(self):
        original = bg.scan(self.source)
        for payload, count in [(b"abc", 0), (b"def", 1), (b"longer", 0)]:
            with self.subTest(payload=payload):
                (self.copy / "orders.csv").write_bytes(payload)
                report = bg.html_report(bg.compare(original, bg.scan(self.copy)))
                self.assertEqual(report.count("Same size, different SHA-256"), count)

    def test_empty_folders(self):
        a, b = self.base / "a", self.base / "b"
        a.mkdir()
        b.mkdir()
        self.assertIn("unchanged=0", self.cli("compare", a, b))

    def test_escaped_report_and_no_payload(self):
        path = '<script>alert("x")</script>&'
        report = bg.html_report(bg.compare({path: {"bytes": 1}}, {}))
        self.assertNotIn("<script>", report)
        self.assertIn("&lt;script&gt;", report)
        self.assertIn("All file records match", bg.html_report(bg.compare({}, {})))

    def test_no_overwrites(self):
        self.snapshot()
        previous = self.manifest.read_bytes()
        self.cli("snapshot", self.source, self.manifest, code=2)
        self.cli("compare", self.source, self.copy, "--html", self.manifest, code=2)
        self.assertEqual(self.manifest.read_bytes(), previous)

    def test_no_writes_inside_scanned_roots(self):
        path = self.source / "test folder" / "bad.json"
        self.cli("snapshot", self.source, path, code=2)
        self.cli("compare", self.copy, self.source, "--json", path, code=2)
        self.assertFalse(path.exists())

    def test_report_collision(self):
        self.cli("compare", self.source, self.copy, "--json", self.manifest,
                 "--html", self.manifest, code=2)
        self.assertFalse(self.manifest.exists())

    def test_malformed_and_duplicate_json(self):
        for raw in ("{", "null", "[]", '{"format":"bad","files":{}}',
                    '{"format":"backupguard/1","files":{},"files":{}}'):
            with self.subTest(raw=raw):
                self.manifest.write_text(raw)
                self.cli("verify", self.manifest, self.source, code=2)

    def test_invalid_records(self):
        good = {"bytes": 3, "sha256": "a" * 64}
        for name, item in [("/abs", good), ("../x", good), ("C:/test", good),
                           ("x//y", good), ("x\\y", good), ("x", dict(good, bytes=True)),
                           ("x", dict(good, bytes=-1)), ("x", dict(good, sha256="z" * 64))]:
            with self.subTest(name=name, item=item):
                data = {"format": bg.FORMAT, "files": {name: item}}
                self.manifest.write_text(json.dumps(data))
                self.cli("verify", self.manifest, self.source, code=2)

    def test_missing_input(self):
        self.cli("verify", self.manifest, self.copy, code=2)
        self.cli("snapshot", self.base / "absent", self.manifest, code=2)
        self.cli("snapshot", self.data, self.manifest, code=2)
        self.assertFalse(self.manifest.exists())

    def test_unreadable_file(self):
        with patch.object(bg, "file_record", side_effect=PermissionError("denied")):
            self.cli("snapshot", self.source, self.manifest, code=2)
        self.assertFalse(self.manifest.exists())

    def test_mutation_during_read(self):
        before = self.data.stat()
        self.data.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            bg.file_record(self.data, before)

    def test_links_are_rejected(self):
        link = self.copy / "pointer"
        try:
            link.symlink_to(self.data)
        except (NotImplementedError, OSError):
            self.skipTest("Creating symlinks is unavailable")
        self.cli("snapshot", self.copy, self.manifest, code=2)
        self.assertFalse(self.manifest.exists())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX only")
    def test_special_file_is_rejected(self):
        os.mkfifo(self.source / "pipe")
        self.cli("snapshot", self.source, self.manifest, code=2)
        self.assertFalse(self.manifest.exists())

    def test_command_line_exit_codes(self):
        command = [sys.executable, bg.__file__, "compare", self.source, self.copy]
        for expected in (0, 1, 2):
            if expected == 1:
                self.data.write_bytes(b"def")
            if expected == 2:
                command[-1] = self.base / "missing"
            result = subprocess.run(command, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, expected, result.stderr)


if __name__ == "__main__":
    unittest.main()
