import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import studio


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.paths = [self.folder / name for name in ("clean.mkv", "gap.mkv")]
        for i, path in enumerate(self.paths):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=size=64x64:rate=25:duration=1", "-vf",
                            "select='not(between(n,10,12))'" if i else "null",
                            "-vsync", "0", "-c:v", "ffv1", str(path)], check=True)

    def run_cli(self, paths):
        result = subprocess.run([sys.executable, "studio.py", "--fps", "25", *paths],
                                capture_output=True, text=True, timeout=30)
        self.assertNotIn(str(self.folder), result.stdout)
        return result.returncode, json.loads(result.stdout)

    def test_continue_after_error(self):
        code, rows = self.run_cli([self.folder / "missing.mp4", *self.paths])
        self.assertEqual(code, 2)
        self.assertEqual([r["status"] for r in rows], ["Error", "OK", "Review"])
        self.assertEqual(rows[-1]["estimated_missing"], 3)

    def test_exit_codes(self):
        self.assertEqual(self.run_cli(self.paths[:1])[0], 0)
        self.assertEqual(self.run_cli(self.paths)[0], 1)

    @unittest.skipUnless(os.environ.get("DISPLAY"), "Requires display or xvfb-run")
    def test_desktop(self):
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args[1])
        dest = self.folder / "result.json"

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        def run():
            items = list(widgets(root))
            buttons = {b.cget("text"): b for b in items if isinstance(b, ttk.Button)}
            table = next(b for b in items if isinstance(b, ttk.Treeview))
            plot = next(b for b in items if isinstance(b, tk.Canvas))
            buttons["Select & scan"].invoke()
            def finish():
                if buttons["Export JSON"].instate(["disabled"]):
                    root.after(100, finish)
                    return
                table.selection_set("1")
                root.update()
                self.assertTrue(any(plot.type(i) == "rectangle" for i in plot.find_all()))
                buttons["Export JSON"].invoke()
                root.quit()
            finish()

        root.after(50, run)
        root.after(15000, root.quit)
        with patch("tkinter.Tk", return_value=root), \
                patch("tkinter.filedialog.askopenfilenames", return_value=self.paths), \
                patch("tkinter.filedialog.asksaveasfilename", return_value=str(dest)):
            studio.gui()
        self.assertFalse(errors, errors)
        self.assertEqual(json.loads(dest.read_text())[1]["estimated_missing"], 3)
