"""BackupGuard Desktop. Local Tk interface for the backupguard module."""
import json
from pathlib import Path
from queue import Empty, Queue
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, ttk

import backupguard as bg


# Each operation defines its heading, guidance and two path inputs.
MODES = {
    "compare": ("Compare folders", "Check a backup against the original files.",
                ("Original folder", "folder"), ("Backup folder", "folder")),
    "snapshot": ("Create snapshot", "Record file names, sizes and SHA-256 hashes for a future check.",
                 ("Trusted folder", "folder"), ("New manifest", "save")),
    "verify": ("Verify backup", "Compare a folder with a previously saved manifest.",
               ("Trusted manifest", "open"), ("Backup folder", "folder")),
    "diff": ("Compare snapshots", "Find differences between two saved manifests without scanning files.",
             ("Earlier manifest", "open"), ("Later manifest", "open")),
}


def run_check(mode, first, second, stop, notify):
    """Return the result and protected roots. Only snapshot writes a file."""
    def checkpoint():
        if stop.is_set():
            raise InterruptedError("Check stopped. No result was issued.")

    if mode not in MODES or not first.strip() or not second.strip():
        raise ValueError("Choose both locations before starting.")
    a, b = Path(first), Path(second)
    roots = []
    checkpoint()
    if mode == "snapshot":
        root = bg.folder(a)
        target = bg.output_path(b, [root])
        notify("Reading files")
        files = bg.scan(root, checkpoint)
        output = bg.encode({"format": bg.FORMAT, "files": files})
        checkpoint()
        bg.write_new(target, output)
        return {"saved": len(files)}, [root]

    if a.samefile(b):
        raise ValueError("Choose two different locations.")
    if mode == "compare":
        roots = [bg.folder(a), bg.folder(b)]
        if any(x in y.parents for x, y in (roots, roots[::-1])):
            raise ValueError("Choose separate folders. One is inside the other.")
        notify("Reading original files")
        before = bg.scan(roots[0], checkpoint)
    else:
        notify("Reading the reference manifest")
        before = bg.load_manifest(a)
    checkpoint()
    if mode == "diff":
        notify("Reading the second manifest")
        after = bg.load_manifest(b)
    else:
        if mode == "verify":
            roots.append(bg.folder(b))
        notify("Reading backup files")
        after = bg.scan(roots[-1], checkpoint)
    result = bg.compare(before, after)
    checkpoint()
    return result, roots


def example(stop, notify):
    with TemporaryDirectory() as temp:
        a, b = Path(temp) / "original", Path(temp) / "backup"
        for location in (a, b):
            location.mkdir()
            (location / "guide.txt").write_bytes(b"Example guide")
            (location / "summary.csv").write_bytes(b"orders\n12\n")
        (a / "schedule.txt").write_bytes(b"Friday")
        (b / "summary.csv").write_bytes(b"orders\n13\n")
        (b / "notes.txt").write_bytes(b"New")
        result, _ = run_check("compare", str(a), str(b), stop, notify)
        return result, []


def export(result, roots, path, kind):
    if kind not in ("html", "json") or path.suffix.lower() != "." + kind:
        raise ValueError(f"Choose a new .{kind} filename.")
    output = bg.output_path(path, roots)
    bg.write_new(output, bg.html_report(result) if kind == "html" else bg.encode(result))


NAV = "#102c3c"
INK = "#132f41"
MUTED = "#4c6472"
BG = "#f3f6f8"
TEAL = "#00695e"
WHITE = "#ffffff"
FONT = {"darwin": "Helvetica Neue", "win32": "Segoe UI"}.get(sys.platform, "DejaVu Sans")


def font(size, bold=False):
    return FONT, -size, "bold" if bold else "normal"


def label(parent, text, size=14, color=INK, bold=False, **options):
    return tk.Label(parent, text=text, font=font(size, bold), fg=color,
                    bg=parent["bg"], anchor="w", bd=0, **options)


class App:
    def __init__(self, root):
        self.root = root
        root.title(f"BackupGuard   /   {bg.VERSION}")
        root.geometry("1060x720")
        root.minsize(940, 660)
        root.configure(bg=BG)
        self.busy = False
        self.stop = Event()
        self.mail = Queue()
        style = ttk.Style(root)
        style.theme_use("clam")
        for name, fill, fg, active in [
                ("Solid", TEAL, WHITE, "#005447"), ("Soft", "#e5edf0", INK, "#d9e6eb"),
                ("Nav", NAV, "#d2e3eb", "#1d4052"), ("Selected", "#205363", WHITE, "#205363"),
                ("Demo", "#beefe3", NAV, "#9de4d3")]:
            key = name + ".TButton"
            side = name in ("Nav", "Selected")
            style.configure(key, font=font(14, True), padding=(13, 11 if side else 9),
                            background=fill, foreground=fg, relief="flat", borderwidth=0,
                            anchor="w" if side else "center")
            style.map(key, background=[("active", active)], foreground=[("disabled", "#8195a1")])
        style.configure("Treeview", font=font(14), rowheight=31, background=WHITE,
                        fieldbackground=WHITE, foreground=INK, borderwidth=0)
        style.configure("Treeview.Heading", font=font(13, True), relief="flat",
                        background="#e6eef1", foreground=INK, padding=6)
        style.map("Treeview", background=[("selected", "#cde8e5")], foreground=[("selected", INK)])
        style.configure("TProgressbar", troughcolor=BG, background=TEAL, borderwidth=0)
        side = tk.Frame(root, bg=NAV, width=224)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = tk.Frame(side, bg=NAV)
        brand.pack(fill="x", padx=16, pady=(30, 38))
        icon = tk.Canvas(brand, width=36, height=40, bg=NAV, highlightthickness=0)
        icon.pack(side="left")
        icon.create_polygon(17, 2, 32, 8, 30, 25, 17, 37, 4, 25, 2, 8, fill="#74decb")
        icon.create_line(9, 18, 15, 24, 25, 12, fill=NAV, width=3)
        label(brand, "BackupGuard", 19, WHITE, True).pack(side="left", padx=6)
        label(side, "WORKSPACE", 11, "#9ab7c6", True).pack(anchor="w", padx=25, pady=(0, 10))
        self.nav = {}
        for mode, data in MODES.items():
            button = ttk.Button(side, text=data[0], style="Nav.TButton",
                                command=lambda key=mode: self.select(key))
            button.pack(fill="x", padx=11, pady=2)
            self.nav[mode] = button
        label(side, f"SHA-256    /    v{bg.VERSION}", 12, "#a8c5d1").pack(side="bottom", padx=22, pady=22)
        self.demo = ttk.Button(side, text="Try sample data", style="Demo.TButton", command=lambda: self.start(True))
        self.demo.pack(side="bottom", fill="x", padx=16)
        label(side, "No backup needed", 13, "#bfd4df").pack(side="bottom", pady=(0, 10))

        area = tk.Frame(root, bg=BG)
        area.pack(fill="both", expand=True, padx=28, pady=(24, 15))
        self.title = label(area, "", 29, INK, True)
        self.title.pack(fill="x")
        self.subtitle = label(area, "", 14, MUTED)
        self.subtitle.pack(fill="x", pady=(4, 18))
        controls = tk.Frame(area, bg=WHITE, padx=18, pady=12)
        controls.pack(fill="x")
        controls.columnconfigure(1, weight=1)
        self.fields, self.controls, self.names = [], [], []
        self.inputs = [tk.StringVar(root), tk.StringVar(root)]
        for i, var in enumerate(self.inputs):
            name = label(controls, "", 13, INK, True, width=17)
            name.grid(row=i, column=0, sticky="w")
            self.names.append(name)
            entry = ttk.Entry(controls, textvariable=var, font=font(14))
            entry.grid(row=i, column=1, sticky="ew", padx=(0, 10), ipady=6)
            var.trace_add("write", self.clear)
            button = ttk.Button(controls, text="Browse", style="Soft.TButton",
                                command=lambda index=i: self.choose(index))
            button.grid(row=i, column=2, pady=4)
            self.fields.append(entry)
            self.controls.extend([entry, button])
        self.go = ttk.Button(controls, style="Solid.TButton", command=self.start)
        self.go.grid(row=2, column=2, sticky="ew", pady=(8, 0))
        self.hint = label(controls, "", 13, MUTED)
        self.hint.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.progress = ttk.Progressbar(area, mode="indeterminate", length=240)
        self.progress.pack(fill="x", pady=(7, 4))
        line = tk.Frame(area, bg=BG)
        line.pack(fill="x", pady=(5, 12))
        self.exports = []
        for kind in ("json", "html"):
            button = ttk.Button(line, text="Save " + kind.upper(), style="Soft.TButton",
                                command=lambda k=kind: self.save(k))
            button.pack(side="right", padx=(7, 0))
            self.exports.append(button)
        self.status = label(line, "", 18, INK, True)
        self.status.pack(side="left", fill="x", expand=True)
        strip = tk.Frame(area, bg=BG)
        strip.pack(fill="x")
        self.stats = {}
        for i, (key, color) in enumerate(zip(bg.CATEGORIES, ["#b23a47", "#a75909", "#245ea6", TEAL])):
            strip.columnconfigure(i, weight=1, uniform="stats")
            card = tk.Frame(strip, bg=WHITE)
            card.grid(row=0, column=i, padx=(0, 10 if i < 3 else 0), sticky="ew")
            tk.Frame(card, bg=color, height=3).pack(fill="x")
            label(card, key.title(), 13, MUTED, True).pack(fill="x", padx=13, pady=(8, 0))
            number = label(card, "—", 24, color, True)
            number.pack(fill="x", padx=13, pady=(0, 8))
            self.stats[key] = number
        self.note = label(area, "", 13, MUTED, wraplength=640, justify="left")
        self.note.pack(side="bottom", fill="x", pady=(9, 0))
        pane = tk.Frame(area, bg=WHITE)
        pane.pack(fill="both", expand=True, pady=(16, 0))
        self.table = ttk.Treeview(pane, columns=("status", "path", "before", "after"), show="headings", height=4)
        scroll = ttk.Scrollbar(pane, orient="vertical", command=self.table.yview)
        scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scroll.set)
        for key, title, size in [("status", "Status", 110), ("path", "Relative path", 235),
                                 ("before", "Expected bytes", 134), ("after", "Observed bytes", 134)]:
            self.table.heading(key, text=title, anchor="w")
            self.table.column(key, width=size, stretch=key == "path", anchor="w")
        self.table.tag_configure("alt", background="#f5f9fa")
        self.table.pack(fill="both", expand=True)
        self.controls.extend([self.demo, *self.nav.values()])
        self.select("compare")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def select(self, mode):
        if self.busy:
            return
        self.mode = mode
        for key, btn in self.nav.items():
            btn.configure(style=("Selected" if key == mode else "Nav") + ".TButton")
        self.title.configure(text=MODES[mode][0])
        self.subtitle.configure(text=MODES[mode][1])
        for i in (0, 1):
            self.names[i].configure(text=MODES[mode][i + 2][0])
            self.inputs[i].set("")
        self.go.configure(text={"compare": "Compare", "verify": "Verify", "snapshot": "Create", "diff": "Compare"}[mode])
        hint = "Save the new manifest outside the folder." if mode == "snapshot" else "Files are read locally. Your originals stay unchanged."
        self.hint.configure(text=hint)

    def clear(self, *_):
        self.result, self.roots = None, []
        self.table.delete(*self.table.get_children())
        self.status.configure(text="Ready to check", fg=INK)
        self.note.configure(text="Choose both locations or try the sample data.")
        for btn in self.exports:
            btn.state(["disabled"])
        for n in self.stats.values():
            n.configure(text="—")

    def choose(self, index):
        title, kind = MODES[self.mode][2 + index]
        if kind == "folder":
            chosen = filedialog.askdirectory(title=title, mustexist=True)
        elif kind == "save":
            chosen = filedialog.asksaveasfilename(title=title, defaultextension=".json")
        else:
            chosen = filedialog.askopenfilename(title=title)
        if chosen:
            self.inputs[index].set(chosen)

    def start(self, demo=False):
        if self.busy:
            self.stop.set()
            self.status.configure(text="Stopping…")
            return
        if demo:
            self.select("compare")
        self.clear()
        self.busy = True
        self.stop.clear()
        for w in self.controls:
            w.state(["disabled"])
        self.go.configure(text="Stop")
        self.progress.start(14)
        self.status.configure(text="Checking files…")
        self.note.configure(text="Wait for the check to finish before changing any files.")
        params = (self.mode, self.inputs[0].get(), self.inputs[1].get())

        def worker():
            try:
                notify = lambda msg: self.mail.put(("progress", msg))
                value = example(self.stop, notify) if demo else run_check(*params, self.stop, notify)
                self.mail.put(("demo" if demo else "done", value))
            except Exception as exc:
                self.mail.put(("error", str(exc)))

        Thread(target=worker, daemon=False).start()
        self.root.after(60, self.poll)

    def poll(self):
        try:
            kind, value = self.mail.get_nowait()
        except Empty:
            self.root.after(60, self.poll)
            return
        if kind == "progress":
            self.status.configure(text=value + "…")
            self.root.after(12, self.poll)
            return
        self.progress.stop()
        self.busy = False
        for w in self.controls:
            w.state(["!disabled"])
        self.go.configure(text={"compare": "Compare", "verify": "Verify", "snapshot": "Create", "diff": "Compare"}[self.mode])
        if kind == "error":
            self.status.configure(text="Check incomplete", fg="#b23a47")
            self.note.configure(text=value[:280])
            return
        result, self.roots = value
        if "saved" in result:
            self.status.configure(text=f"Recorded {result['saved']:,} files", fg=TEAL)
            self.note.configure(text="Manifest saved. Protect it separately from your backup.")
            return
        self.result = result
        text = "Differences found" if result["differences"] else "File records match"
        self.status.configure(text=("Demo  /  " if kind == "demo" else "") + text)
        for key, count in result["counts"].items():
            self.stats[key].configure(text=f"{count:,}")
        for i, item in enumerate(result["differences"][:1000]):
            sizes = [f"{item[k]['bytes']:,}" if item[k] else "—" for k in ("before", "after")]
            name = json.dumps(item["path"], ensure_ascii=False)[1:-1]
            self.table.insert("", "end", values=(item["status"].title(), name, *sizes),
                              tags=("alt",) if i % 2 else ())
        self.note.configure(text="The table shows up to 1,000 differences. Export for the full list.")
        if kind == "demo":
            self.note.configure(text="Sample data only. The order count changed from 12 to 13 without changing the file size.")
        for btn in self.exports:
            btn.state(["!disabled"])

    def save(self, kind):
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(title="Choose a new report name", defaultextension="." + kind)
        if path:
            try:
                export(self.result, self.roots, Path(path), kind)
                self.note.configure(text="Saved " + Path(path).name + ". Keep reports private.")
            except (OSError, ValueError) as exc:
                self.note.configure(text="Report not saved. " + str(exc)[:220])

    def close(self):
        if self.busy:
            self.stop.set()
            self.root.after(100, self.close)
        else:
            self.root.destroy()


def main():
    root = tk.Tk()
    app = App(root)
    if sys.argv[1:] == ["--self-test"]:
        import time
        deadline = time.monotonic() + 25
        app.demo.invoke()
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(0.02)
        passed = app.result and app.result["counts"] == dict.fromkeys(bg.CATEGORIES, 1)
        root.destroy()
        return 0 if passed else 1
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
