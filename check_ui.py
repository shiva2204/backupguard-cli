"""Capture the real Tk window under a dedicated virtual display in CI."""
from pathlib import Path
import time
import tkinter as tk
from PIL import ImageGrab

from desktop import App

root = tk.Tk()
root.geometry("+0+0")
app = App(root)
root.geometry("1060x720+0+0")


def capture(name):
    root.update()
    root.update_idletasks()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    image = ImageGrab.grab(bbox=(x, y, x+root.winfo_width(), y+root.winfo_height()))
    assert image.getbbox() and image.getextrema()[0][0] != image.getextrema()[0][1]
    image.save(Path(name + ".png"))


def finish():
    deadline = time.monotonic() + 20
    while app.busy and time.monotonic() < deadline:
        root.update()
        time.sleep(0.01)
    assert not app.busy


try:
    capture("workspace")
    app.demo.invoke()
    finish()
    assert len(app.table.get_children()) == 3 and app.result
    capture("sample")
    app.nav["verify"].invoke()
    assert app.result is None and app.exports[0].instate(["disabled"])
    app.go.invoke()
    finish()
    assert app.status["text"] == "Check incomplete"
    for key in app.nav:
        app.nav[key].invoke()
        assert app.mode == key
finally:
    root.destroy()
