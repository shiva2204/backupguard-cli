# BackupGuard

[![Tests](https://github.com/shiva2204/backupguard-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/shiva2204/backupguard-cli/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-24577d)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-147e79)](LICENSE)

Check whether a backup matches the files you meant to copy. BackupGuard compares relative paths, byte counts and SHA-256 digests. It flags same-size edits as well as missing and extra files. The Python CLI runs locally using the standard library.

## Spot a change that file size misses

The sample changes the order count in `summary.csv` from **12** to **13**. Both files are 10 bytes long. The HTML report now marks the row **Same size, different SHA-256** so you can see why it failed without opening the JSON.

![Sample comparison showing a changed CSV, a missing schedule and an extra note](report-preview.png)

[Run the sample locally](#command-line-demo) · [Read the changes](CHANGELOG.md)

## Try BackupGuard

**Desktop downloads below are v0.2.0.** Use the [source demo](#command-line-demo) for the new report and input checks.

**Two-minute desktop test** · [Downloads](https://github.com/shiva2204/backupguard-cli/releases/tag/v0.2.0) · [Feedback form](https://github.com/shiva2204/backupguard-cli/issues/new?template=desktop-feedback.yml) · [Command line](#command-line-demo)

Use only the built-in sample. No personal backup is needed. If your device blocks the download or launch, keep its protections enabled and tell us which step stopped you.

1. **Open the app.** Pick your platform below. On Windows, extract the whole folder before launching. On Apple silicon, choose the Mac ZIP ending in **r2**.
2. **Click Try sample data.** Can you identify which file changed even though its size stayed the same?
3. **Click Save HTML.** Choose a new filename, open the report in a browser and compare it with the results on screen.
4. **Tell us what happened.** [Open the public feedback form](https://github.com/shiva2204/backupguard-cli/issues/new?template=desktop-feedback.yml), add a short title, check both dropdowns and describe one thing you noticed. If someone sent you this test and you prefer a private reply, message them directly with your platform, how far you got and one thing you would change. Leave out real files, paths, screenshots and personal details.

| Platform | Download and launch |
| --- | --- |
| Windows x64 | [Windows ZIP](https://github.com/shiva2204/backupguard-cli/releases/download/v0.2.0/BackupGuard-Windows-x64.zip) · Keep the internal folder next to **BackupGuard.exe** and open the executable. |
| Mac with Apple silicon | [macOS arm64 ZIP, revision 2](https://github.com/shiva2204/backupguard-cli/releases/download/v0.2.0/BackupGuard-macOS-arm64-r2.zip) · Extract the ZIP and open **BackupGuard.app**. |
| Linux, Intel Mac or Python users | [Source ZIP](https://github.com/shiva2204/backupguard-cli/archive/refs/tags/v0.2.0.zip) · Extract it. With Python 3.12+ and Tk, run `python3 desktop.py` or `py -3.12 desktop.py` on Windows. |

The Windows package has no publisher signature. The Mac package is not signed with an Apple Developer ID or notarized. If you use the source option, review it first. Run `python3 -m tkinter` to check for Tk.

<details>
<summary>Check your sample results</summary>

You should see one missing, one added, one changed and one unchanged file. The order count in `summary.csv` changed from 12 to 13. The byte count stayed at 10.

![BackupGuard sample results with four categories](sample.png)

</details>

## Desktop app

[View the workspace](workspace.png). Choose **Compare folders** for separate original and backup folders. **Create snapshot** saves a reference manifest. **Verify backup** checks a folder against one saved manifest. **Compare snapshots** compares two manifests offline.

Keep the selected data still during a check. **Stop** requests cancellation at a checkpoint. A pending filesystem operation may take time to return. The results table lists up to 1,000 differences, and exports contain all differences.

### Help improve BackupGuard

[Share your experience or report a bug](https://github.com/shiva2204/backupguard-cli/issues/new?template=desktop-feedback.yml). Which step was unclear? Could you tell why the sample changed? Include your platform and the app version, and use fictional filenames. Public issues are visible to everyone. No telemetry or automatic feedback is sent.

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

Use two separate folders. Comparing a folder with itself or a folder nested inside it exits with code 2 before scanning. The first folder is the reference. Reversing the arguments swaps the meaning of added and missing.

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

Choose two different manifest files. The diff command reads only the two manifests. It cannot detect changes made to files after those snapshots.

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
