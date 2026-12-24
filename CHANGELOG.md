# Changes

## 0.2.1 · Source update

- Both interfaces reject identical and nested comparison folders before scanning. The command line previously returned a match for a folder compared with itself.
- Comparing a manifest with itself now returns exit code 2. Independent manifests with identical contents still match.
- HTML reports identify edits that change a file’s digest while preserving its byte count. JSON and manifest formats are unchanged.

Run `python -m unittest -v` and `python demo.py` in a clean checkout. The demo should show one file in each category. Run it before sharing any reports, using only the fictional example.

## 0.2.0

Added a desktop interface, cancellable checks, a built-in sample and local report exports.
