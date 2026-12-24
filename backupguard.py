"""BackupGuard: compare file contents in quiet, local directory trees."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import stat
import sys

VERSION = "0.2.1"
FORMAT = "backupguard/1"
BLOCK = 1024 * 1024
CATEGORIES = ("missing", "changed", "added", "unchanged")


def checked_stat(path):
    info = path.lstat()
    reparse = getattr(info, "st_file_attributes", 0) & 0x400
    if stat.S_ISLNK(info.st_mode) or reparse:
        raise ValueError(f"Links and reparse points are unsupported: {path}")
    return info


def folder(path):
    if not stat.S_ISDIR(checked_stat(path).st_mode):
        raise ValueError(f"Expected a directory: {path}")
    return path.resolve(strict=True)


def comparison_folders(first, second):
    """Only independent directories can demonstrate that a copy exists."""
    a, b = folder(first), folder(second)
    if a.samefile(b):
        raise ValueError("Choose two different folders.")
    if a in b.parents or b in a.parents:
        raise ValueError("Choose separate folders. One is inside the other.")
    return [a, b]


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def file_record(path, before, checkpoint=None):
    digest = hashlib.sha256()
    count = 0
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(opened, before):
            raise ValueError(f"File replaced during scan: {path}")
        while chunk := stream.read(BLOCK):
            if checkpoint:
                checkpoint()
            digest.update(chunk)
            count += len(chunk)
        after = os.fstat(stream.fileno())
    if (count != before.st_size or identity(opened) != identity(after)
            or identity(before) != identity(checked_stat(path))):
        raise ValueError(f"File changed during scan: {path}")
    return {"bytes": count, "sha256": digest.hexdigest()}


def valid_name(name):
    # A manifest key is used only for dictionary lookups, never to open files.
    if (not isinstance(name, str) or not name or "\\" in name or "\x00" in name
            or re.match(r"^[A-Za-z]:", name)
            or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise ValueError(f"Invalid relative path: {name!r}")
    name.encode("utf-8")


def scan(root, checkpoint=None):
    records = {}
    pending = [root]
    while pending:
        directory = pending.pop()
        if checkpoint:
            checkpoint()
        initial = checked_stat(directory)
        if not stat.S_ISDIR(initial.st_mode):
            raise ValueError(f"Expected a directory: {directory}")
        for path in sorted(directory.iterdir()):
            if checkpoint:
                checkpoint()
            info = checked_stat(path)
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif stat.S_ISREG(info.st_mode):
                key = path.relative_to(root).as_posix()
                valid_name(key)
                records[key] = file_record(path, info, checkpoint)
            else:
                raise ValueError(f"Unsupported special file: {path}")
        if identity(initial) != identity(checked_stat(directory)):
            raise ValueError(f"Directory changed during scan: {directory}")
    return records


def unique_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        data[key] = value
    return data


def load_manifest(path):
    if not stat.S_ISREG(checked_stat(path).st_mode):
        raise ValueError(f"Expected a regular manifest: {path}")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if (not isinstance(data, dict) or set(data) != {"format", "files"}
            or data["format"] != FORMAT or not isinstance(data["files"], dict)):
        raise ValueError("Invalid manifest format")
    for name, entry in data["files"].items():
        valid_name(name)
        if (not isinstance(entry, dict) or set(entry) != {"bytes", "sha256"}
                or type(entry["bytes"]) is not int or entry["bytes"] < 0
                or not isinstance(entry["sha256"], str)
                or not re.fullmatch("[a-f0-9]{64}", entry["sha256"])):
            raise ValueError(f"Invalid manifest entry: {name!r}")
    return data["files"]


def compare(expected, actual):
    differences = []
    counts = dict.fromkeys(CATEGORIES, 0)
    for name in sorted(expected.keys() | actual.keys()):
        if name not in actual:
            status = "missing"
        elif name not in expected:
            status = "added"
        elif expected[name] != actual[name]:
            status = "changed"
        else:
            status = "unchanged"
        counts[status] += 1
        if status != "unchanged":
            differences.append({"status": status, "path": name,
                                "before": expected.get(name), "after": actual.get(name)})
    return {"status": "differences" if differences else "match",
            "counts": counts, "differences": differences}


def output_path(path, roots):
    parent = path.parent.resolve(strict=True)
    target = parent / path.name
    for root in roots:
        if target.is_relative_to(root) or any(root.samefile(p) for p in [parent, *parent.parents]):
            raise ValueError("Write manifests and reports outside the scanned folders")
    if os.path.lexists(target):
        raise FileExistsError(f"Choose a new output name: {target}")
    return target


def write_new(path, contents):
    # Exclusive creation also protects a path that appeared after validation.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(contents + "\n")


def encode(data):
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True)


def html_report(result):
    counts = result["counts"]
    title = "Differences found" if result["differences"] else "All file records match"
    cards = "".join(f"<div>{label.title()}<strong>{counts[label]:,}</strong></div>"
                    for label in CATEGORIES)
    rows = []
    for item in result["differences"]:
        name = html.escape(json.dumps(item["path"], ensure_ascii=False)[1:-1])
        sizes = [f"{item[k]['bytes']:,}" if item[k] else "—" for k in ("before", "after")]
        label = item["status"].title()
        if item["status"] == "changed" and sizes[0] == sizes[1]:
            label += '<small>Same size, different SHA-256</small>'
        rows.append(f'<tr><td>{label}</td><td><code><bdi>{name}</bdi></code></td>'
                    f'<td>{sizes[0]}</td><td>{sizes[1]}</td></tr>')
    details = "".join(rows) or '<tr><td colspan="4" style="text-align:left">No differences to display.</td></tr>'
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>BackupGuard | {title}</title>
<style>
body{{max-width:980px;margin:5vh auto;padding:0 4%;color:#142d40;font:16px/1.5 system-ui}}
header{{font-weight:700;letter-spacing:.12em;color:#006659}}h1{{margin:.4em 0}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px}}
div{{background:#eef5f7;padding:14px;border-top:3px solid #147e79}}
strong{{display:block;font-size:2em}}article{{overflow:auto;margin:28px 0}}
table{{width:100%;border-collapse:collapse;text-align:left}}th,td{{padding:10px;border-bottom:1px solid #cad8dd}}
th{{background:#173a50;color:white}}code{{overflow-wrap:anywhere;white-space:pre-wrap}}
p,small{{color:#445b69}}small{{display:block}}tr{{break-inside:avoid}}
td:first-child{{font-weight:600}}small{{font-weight:400}}
th:nth-last-child(-n+2),td:nth-last-child(-n+2){{text-align:right;font-variant-numeric:tabular-nums}}
@media(max-width:620px){{th,td{{padding:6px}}body{{font-size:14px}}}}
</style><body><header>BACKUPGUARD &nbsp; / &nbsp; SHA-256</header><h1>{title}</h1>
<section>{cards}</section><article><table><thead><tr><th>Status</th><th>Relative path</th>
<th>Expected bytes</th><th>Observed bytes</th></tr></thead><tbody>{details}</tbody></table></article>
<p>Changed files may have the same size. Compare the JSON report for full digests.
Keep this report private if file names are sensitive.</p></body></html>"""


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=f"BackupGuard {VERSION}")
    commands = cli.add_subparsers(dest="command", required=True)
    create = commands.add_parser("snapshot", help="record a trusted directory")
    create.add_argument("folder", type=Path)
    create.add_argument("manifest", type=Path)
    for cmd, first, second, help_text in [
        ("verify", "manifest", "folder", "check a folder against a snapshot"),
        ("compare", "original", "copy", "compare two folders directly"),
        ("diff", "before", "after", "compare two saved manifests offline"),
    ]:
        sub = commands.add_parser(cmd, help=help_text)
        sub.add_argument("first", type=Path, metavar=first.upper())
        sub.add_argument("second", type=Path, metavar=second.upper())
        sub.add_argument("--json", type=Path, metavar="FILE", help="save machine-readable results")
        sub.add_argument("--html", type=Path, metavar="FILE", help="save a standalone HTML report")
    return cli


def run(args):
    if args.command == "snapshot":
        root = folder(args.folder)
        target = output_path(args.manifest, [root])
        records = scan(root)
        write_new(target, encode({"format": FORMAT, "files": records}))
        print(f"Recorded {len(records)} files.")
        return 0

    roots = []
    if args.command == "compare":
        roots = comparison_folders(args.first, args.second)
    elif args.command == "verify":
        roots.append(folder(args.second))
    elif args.first.samefile(args.second):
        raise ValueError("Choose two different manifests.")
    reports = [output_path(p, roots) if p else None for p in (args.json, args.html)]
    if reports[0] and reports[0] == reports[1]:
        raise ValueError("Choose different JSON and HTML output paths")
    expected = scan(roots[0]) if args.command == "compare" else load_manifest(args.first)
    observed = load_manifest(args.second) if args.command == "diff" else scan(roots[-1])
    result = compare(expected, observed)
    if reports[0]:
        write_new(reports[0], encode(result))
    if reports[1]:
        write_new(reports[1], html_report(result))
    print(result["status"].upper(), " ".join(f"{k}={v}" for k, v in result["counts"].items()))
    for item in result["differences"]:
        print(item["status"].upper(), json.dumps(item["path"]))
    return int(bool(result["differences"]))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"BackupGuard error: {ascii(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
