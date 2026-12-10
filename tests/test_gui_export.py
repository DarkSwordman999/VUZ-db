import csv
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from app.gui import add_tab


class CsvExportTests(unittest.TestCase):
    def test_export_button_saves_the_loaded_report(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        notebook = ttk.Notebook(root)
        add_tab(notebook, "Тест", "SELECT 1", "test_db")
        tab = notebook.nametowidget(notebook.tabs()[0])
        toolbar = next(widget for widget in tab.winfo_children() if isinstance(widget, ttk.Frame))
        buttons = {widget.cget("text"): widget for widget in toolbar.winfo_children()
                   if isinstance(widget, ttk.Button)}
        export = buttons["Экспорт CSV"]
        self.assertTrue(export.instate(["disabled"]))

        columns = ["Модуль", "Комментарий"]
        rows = [["AAA", 'Баллы, "зачёт"'], ["BBB", "строка 1\nстрока 2"]]
        with patch("app.gui.fetch_report", return_value=(columns, rows)) as fetch:
            buttons["Загрузить"].invoke()
        fetch.assert_called_once_with("test_db", "SELECT 1")
        self.assertFalse(export.instate(["disabled"]))

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "отчёт.csv"
            with patch("app.gui.filedialog.asksaveasfilename", return_value=str(destination)):
                export.invoke()
            self.assertTrue(destination.read_bytes().startswith(b"\xef\xbb\xbf"))
            with destination.open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(list(csv.reader(stream)), [columns, *rows])
