"""SHEP FrameCheck 1.0: batch command and optional desktop viewer."""
import argparse
import json
from pathlib import Path
from queue import Empty, Queue
import sys
from threading import Thread

from framecheck import rate, scan


def batch(paths, fps):
    for path in paths:
        row = {"file": Path(path).name}
        try:
            row.update(scan(path, fps))
            warn = any(row[k] for k in ("unknown_timestamps", "non_increasing", "gaps"))
            row["status"] = "Review" if warn else "OK"
        except (OSError, ValueError, ZeroDivisionError) as exc:
            row.update(status="Error", error=getattr(exc, "strerror", None) or str(exc))
        yield row


def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("SHEP FrameCheck 1.0")
    root.geometry("920x610")
    root.minsize(760, 520)
    panel = ttk.Frame(root, padding=20)
    panel.pack(fill="both", expand=True)
    bar = ttk.Frame(panel)
    bar.pack(fill="x", pady=(0, 16))
    ttk.Label(bar, text="SHEP  /  FrameCheck", font=("Helvetica", 18, "bold")).pack(side="left")
    rows, events = [], Queue()
    fps = tk.StringVar(value="25")
    note = tk.StringVar(value="Choose recordings with the same expected frame rate.")
    table = ttk.Treeview(panel, columns=("name", "status", "frames", "gaps", "missing"),
                         show="headings", selectmode="browse", height=8)
    for key, label, width in zip(table["columns"],
                                 ("Recording", "Status", "Frames", "Gaps", "Est. missing"),
                                 (290, 90, 90, 70, 110)):
        table.heading(key, text=label)
        table.column(key, width=width, minwidth=55)
    scroll = ttk.Scrollbar(panel, command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(in_=panel, side="right", fill="y")
    table.pack(fill="both", expand=True)
    ttk.Label(panel, textvariable=note).pack(anchor="w", pady=10)
    plot = tk.Canvas(panel, height=188, bg="#112338", highlightthickness=0)
    plot.pack(fill="x")

    def draw(event=None):
        plot.delete("all")
        selected = table.selection()
        if not selected:
            return
        row = rows[int(selected[0])]
        def label(x, y, text):
            plot.create_text(x, y, text=text, fill="#dfebf6", anchor="w")
        if "error" in row:
            label(16, 30, row["error"])
            return
        label(16, 20, f'FPS {row["fps"]}    Unknown timestamps {row["unknown_timestamps"]}'
              f'    Non-increasing {row["non_increasing"]}')
        gaps = row["first_gaps"]
        if not gaps:
            label(16, 90, "No timestamp gaps detected")
            return
        label(16, 48, f'Estimated missing frames per gap  /  first {len(gaps)} in scan order')
        peak = max(g["estimated_missing"] for g in gaps)
        spacing = (plot.winfo_width() - 32) / len(gaps)
        for i, gap in enumerate(gaps):
            x = 16 + i * spacing
            size = gap["estimated_missing"]
            top = 145 - 64 * size / peak
            plot.create_rectangle(x, top, x + min(54, spacing - 4), 145,
                                  fill="#f6b566", outline="")
            label(x, top - 10, str(size))
            if spacing >= 95:
                label(x, 165, f'{gap["after_s"]:.3f}s')
            else:
                label(x, 165, str(i + 1))

    def poll():
        try:
            while True:
                row = events.get_nowait()
                if row is None:
                    start.config(state="normal")
                    export.config(state="normal" if rows else "disabled")
                    note.set(f"{len(rows)} processed. Select a recording for details.")
                    return
                key = str(len(rows))
                rows.append(row)
                table.insert("", "end", iid=key, values=[row.get(k, "-") for k in
                             ("file", "status", "timestamped_frames", "gaps", "estimated_missing")])
                if key == "0":
                    table.selection_set(key)
                note.set(f"Scanning... {len(rows)} processed")
        except Empty:
            root.after(100, poll)

    def choose():
        try:
            target = rate(fps.get())
        except argparse.ArgumentTypeError as exc:
            messagebox.showerror("Invalid FPS", str(exc))
            return
        paths = filedialog.askopenfilenames(title="Select trusted local recordings")
        if not paths:
            return
        table.delete(*table.get_children())
        rows.clear()
        plot.delete("all")
        start.config(state="disabled")
        export.config(state="disabled")
        note.set(f"Scanning {len(paths)} recording(s) at {target} fps...")
        def worker():
            try:
                for row in batch(paths, target):
                    events.put(row)
            finally:
                events.put(None)
        Thread(target=worker, daemon=True).start()
        poll()

    def save():
        name = filedialog.asksaveasfilename(defaultextension=".json",
                                            filetypes=[("JSON", "*.json")])
        if name:
            try:
                if Path(name).suffix.lower() != ".json":
                    raise ValueError("Choose a .json filename")
                Path(name).write_text(json.dumps(rows, indent=2), encoding="utf-8")
            except (OSError, ValueError) as exc:
                messagebox.showerror("Export failed", str(exc))

    export = ttk.Button(bar, text="Export JSON", command=save, state="disabled")
    export.pack(side="right")
    start = ttk.Button(bar, text="Select & scan", command=choose)
    start.pack(side="right", padx=10)
    ttk.Entry(bar, textvariable=fps, width=12).pack(side="right")
    ttk.Label(bar, text="Expected FPS  ").pack(side="right")
    table.bind("<<TreeviewSelect>>", draw)
    plot.bind("<Configure>", draw)
    root.mainloop()


def main():
    if len(sys.argv) == 1:
        gui()
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fps", type=rate, required=True)
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    rows = list(batch(args.files, args.fps))
    print(json.dumps(rows, indent=2))
    return max({"OK": 0, "Review": 1, "Error": 2}[r["status"]] for r in rows)


if __name__ == "__main__":
    sys.exit(main())
