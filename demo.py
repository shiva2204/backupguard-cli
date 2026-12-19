"""Produce a sample report using only fictional data in a temporary folder."""
from pathlib import Path
from tempfile import TemporaryDirectory

import backupguard


def main():
    with TemporaryDirectory() as temp:
        base = Path(temp)
        original, copy = base / "original", base / "copy"
        for directory in (original, copy):
            directory.mkdir()
            (directory / "guide.txt").write_bytes(b"Example guide")
            (directory / "summary.csv").write_bytes(b"orders\n12\n")
        (original / "schedule.txt").write_bytes(b"Friday")
        (copy / "summary.csv").write_bytes(b"orders\n13\n")
        (copy / "notes.txt").write_bytes(b"New")
        status = backupguard.main([
            "compare", str(original), str(copy), "--html", "example-report.html",
            "--json", "example-report.json",
        ])
        if status != 1:
            return 2
        print("Expected differences detected. Open example-report.html in your browser.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
