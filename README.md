# BackupGuard

[![Tests](https://github.com/shiva2204/backupguard-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/shiva2204/backupguard-cli/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-24577d)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-147e79)](LICENSE)

Check whether a backup matches the files you meant to copy. BackupGuard compares relative paths, byte counts and SHA-256 digests. It flags same-size edits as well as missing and extra files. The Python CLI runs locally using the standard library.

## Desktop app

[Download the latest release](https://github.com/shiva2204/backupguard-cli/releases/latest) · [Give feedback](https://github.com/shiva2204/backupguard-cli/issues/new?title=Desktop+feedback+%E2%80%94+&body=Please+use+fictional+examples.+Do+not+attach+private+paths%2C+reports%2C+manifests+or+credentials.%0A%0AOperating+system+and+CPU%0ABackupGuard+version+and+installation+method%0AWhat+I+tried%0AWhat+I+expected%0AWhat+happened%0AOne+change+that+would+help%0A) · [Command line](#command-line-demo)

![BackupGuard desktop showing a fictional check with one file in each category](sample.png)

| Platform | How to launch |
| --- | --- |
| Windows x64 | Extract the entire Windows ZIP. Keep the internal folder next to **BackupGuard.exe** and open the executable. |
| macOS, Apple silicon | Extract the macOS ZIP and open **BackupGuard.app**. |
| Linux, Intel Mac or Python users | Extract the source ZIP. Use Python 3.12 or newer with Tk installed. In the extracted folder run `python3 desktop.py` or `py -3.12 desktop.py` on Windows. |

These are portable builds. The Windows build has no publisher signature. The Mac app is not Apple-notarized or signed with a Developer ID. If your system blocks a build, leave its security settings intact and use the Python source option after review. Run `python3 -m tkinter` to check whether Tk is available.

### First check

1. Open the [workspace](workspace.png) and click **Try sample data**. The demo uses only temporary fictional files. It reads none of your selected folders.
2. Look for one missing, one added, one changed and one unchanged file. The changed file has the same number of bytes in both copies.
3. Click **Save HTML** or **Save JSON** and choose a new filename. Avoid sensitive paths in public examples.
4. Select **Compare folders** and browse for separate original and backup folders. Use **Create snapshot** to write a reference manifest for later verification. Select **Verify backup** to check a folder against it, or **Compare snapshots** for an offline comparison.

Keep the selected data still during a check. **Stop** requests cancellation at a checkpoint. A pending filesystem operation may take time to return. The results table lists up to 1,000 differences, and exports contain all differences.

### Help improve BackupGuard

[Share your experience or report a bug](https://github.com/shiva2204/backupguard-cli/issues/new?title=Desktop+feedback+%E2%80%94+&body=Please+use+fictional+examples.+Do+not+attach+private+paths%2C+reports%2C+manifests+or+credentials.%0A%0AOperating+system+and+CPU%0ABackupGuard+version+and+installation+method%0AWhat+I+tried%0AWhat+I+expected%0AWhat+happened%0AOne+change+that+would+help%0A). Which step was unclear? Could you tell why the sample changed? Include your platform and the app version, and use fictional filenames. Public issues are visible to everyone. No telemetry or automatic feedback is sent.

## Command-line demo

[Download the source ZIP](https://github.com/shiva2204/backupguard-cli/archive/refs/heads/main.zip), extract it and open a terminal in the extracted folder. Use Python 3.12 or newer. On macOS or Linux, replace `python` with `python3` if needed.

```sh
python demo.py
```

Open **example-report.html** in a browser or inspect **example-report.json**. The demo uses temporary folders. It creates two new reports in your current directory. To run it again, move both reports elsewhere first.

| Example file | Finding | Explanation |
| --- | --- | --- |
| `summary.csv` | Changed | The order count changed from 12 to 13. Both files have the same length. |
| `schedule.txt` | Missing | Only the original contains it. |
| `notes.txt` | Added | Only the copy contains it. |
| `guide.txt` | Unchanged | Its relative path, size and digest match. |

## Choose a workflow

Run commands from the extracted project directory. Replace the example paths with your own. Use a quiet folder or a read-only filesystem snapshot. Put new manifests and reports outside the folders being checked.

### Compare two folders now

```sh
python backupguard.py compare "original" "backup" --html comparison.html
```

The first folder is the reference. Reversing the arguments swaps the meaning of added and missing.

### Verify a backup later

```sh
python backupguard.py snapshot "original" baseline.json
python backupguard.py verify baseline.json "backup" --json result.json --html result.html
```

Make the baseline while you trust the original. Keep it separately in a protected location. Verification reads the backup again and compares it to the saved records. You can omit both report flags to print only the terminal summary and differences.

### Compare two saved inventories offline

```sh
python backupguard.py snapshot "backup" observed.json
python backupguard.py diff baseline.json observed.json
```

The diff command reads only the two manifests. It cannot detect changes made to files after those snapshots.

## Automation

| Exit code | Meaning |
| --- | --- |
| 0 | Snapshot created or all file records match |
| 1 | At least one file is missing, changed or added |
| 2 | Invalid input, incomplete scan or output failure |

Treat exit code 2 as an incomplete check. Discard any partial output and correct the cause before rerunning with new output names. The demo itself exits 0 when it detects the expected changes.

## Scope and limits

- Reads regular files, including hidden files, in 1 MiB blocks. Memory use grows with the number of paths. Each hard-linked path counts separately.
- Compares exact relative paths. A rename appears as missing plus added. Empty directories, permissions, timestamps, ownership, extended attributes and alternate streams are outside the comparison. Two empty trees match.
- Refuses encountered symlinks, Windows reparse points and special files. Use simple UTF-8 names without backslashes. Do not scan untrusted, actively changing trees, device mount hierarchies or folders with drive aliases. This is a best-effort scan, not an atomic snapshot.
- Never repairs, syncs or deletes the scanned files. Outputs are created exclusively. Reports and manifests reveal filenames, sizes or hashes. Keep them private.
- SHA-256 detects changes relative to a trusted reference. Someone who can replace both the backup and its manifest can hide changes. A match cannot establish application consistency or prove that a restore will work. Test restores separately.

## Tests and contributions

```sh
python -m unittest -v
```

The suite uses temporary synthetic trees. The separate Desktop workflow exercises the real interface under a Linux virtual display and opens the bundled app on Windows and macOS for a demo self-test. GitHub Actions runs it on Ubuntu, macOS and Windows with Python 3.12 and 3.14. Platform-specific tests may be skipped.

[Report an issue](https://github.com/shiva2204/backupguard-cli/issues) with the OS, Python version, commands, expected exit code and a minimal fictional example. Please omit real backup names, manifests, reports and credentials. For fixes, include a regression test and explain the behavior change.

[MIT license](LICENSE)
