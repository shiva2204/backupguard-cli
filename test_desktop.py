"""Desktop workflow tests using synthetic files and no display."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Event
import unittest

import backupguard as bg
import desktop


class DesktopTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.a, self.b = self.work / "a", self.work / "b"
        self.a.mkdir()
        (self.a / "file.txt").write_bytes(b"abc")
        shutil.copytree(self.a, self.b)
        self.stop = Event()
        self.updates = []

    def run_mode(self, mode, a, b):
        return desktop.run_check(mode, str(a), str(b), self.stop, self.updates.append)

    def test_snapshot_verify_and_diff(self):
        ref, other = self.work / "ref.json", self.work / "new.json"
        self.assertEqual(self.run_mode("snapshot", self.a, ref)[0], {"saved": 1})
        self.assertEqual(self.run_mode("verify", ref, self.b)[0]["status"], "match")
        (self.b / "file.txt").write_bytes(b"def")
        self.run_mode("snapshot", self.b, other)
        direct, _ = self.run_mode("compare", self.a, self.b)
        self.assertEqual(direct["counts"]["changed"], 1)
        self.assertEqual(self.run_mode("diff", ref, other)[0], direct)
        self.assertEqual(self.run_mode("verify", ref, self.b)[0], direct)

    def test_export(self):
        output, roots = self.run_mode("compare", self.a, self.b)
        for kind in ("json", "html"):
            path = self.work / ("report." + kind)
            desktop.export(output, roots, path, kind)
            self.assertTrue(path.stat().st_size > 0)
            with self.assertRaises(FileExistsError):
                desktop.export(output, roots, path, kind)
            with self.assertRaises(ValueError):
                desktop.export(output, roots, self.a / path.name, kind)
        with self.assertRaises(ValueError):
            desktop.export(output, roots, self.work / "report.txt", "html")

    def test_no_snapshot_overwrite(self):
        path = self.work / "existing.json"
        path.write_bytes(b"preserve")
        with self.assertRaises(FileExistsError):
            self.run_mode("snapshot", self.a, path)
        self.assertEqual(path.read_bytes(), b"preserve")

    def test_same_nested_and_blank_paths(self):
        for path in (self.a, self.work, ""):
            with self.assertRaises(ValueError):
                self.run_mode("compare", self.a, path)

    def test_reversed_nesting_and_same_manifest(self):
        with self.assertRaisesRegex(ValueError, "separate folders"):
            self.run_mode("compare", self.work, self.a)
        ref = self.work / "ref.json"
        self.run_mode("snapshot", self.a, ref)
        with self.assertRaisesRegex(ValueError, "different manifests"):
            self.run_mode("diff", ref, ref)

    def test_stop_during_snapshot(self):
        path = self.work / "never.json"
        with self.assertRaises(InterruptedError):
            desktop.run_check("snapshot", str(self.a), str(path), self.stop,
                              lambda _: self.stop.set())
        self.assertFalse(path.exists())

    def test_stop_between_blocks(self):
        path = self.a / "large"
        path.write_bytes(b"x" * (2 * bg.BLOCK))
        def cancel():
            raise InterruptedError()
        with self.assertRaises(InterruptedError):
            bg.file_record(path, path.stat(), cancel)

    def test_demo(self):
        sample, roots = desktop.example(self.stop, self.updates.append)
        self.assertEqual(sample["counts"], dict.fromkeys(bg.CATEGORIES, 1))
        self.assertEqual(roots, [])


if __name__ == "__main__":
    unittest.main()
