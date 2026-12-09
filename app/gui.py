"""Read-only desktop reports for the OULAD PostgreSQL schema."""

import argparse
import csv
import io
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


REPORTS = (
    ("Результаты модулей",
     "SELECT * FROM oulad.module_outcomes ORDER BY code_module, code_presentation"),
    ("Баллы за задания",
     "SELECT * FROM oulad.assessment_scores ORDER BY code_module, code_presentation, assessment_type"),
    ("Активность по неделям",
     "SELECT * FROM oulad.weekly_activity ORDER BY code_module, code_presentation, week"),
    ("Первые четыре недели",
     "SELECT * FROM oulad.early_engagement ORDER BY code_module, code_presentation, activity_band"),
)


def fetch_report(database, query):
    result = subprocess.run(
        ["psql", "-X", "-w", "-q", "--csv", "-v", "ON_ERROR_STOP=1",
         "--dbname", database, "-c", query],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=30,
    )
    reader = csv.reader(io.StringIO(result.stdout))
    return next(reader), list(reader)


def add_tab(notebook, title, query, database):
    tab = ttk.Frame(notebook, padding=8)
    notebook.add(tab, text=title)
    tab.columnconfigure(0, weight=1)
    tab.rowconfigure(1, weight=1)
    table = ttk.Treeview(tab, show="headings")
    table.grid(row=1, column=0, sticky="nsew")
    vertical = ttk.Scrollbar(tab, orient="vertical", command=table.yview)
    vertical.grid(row=1, column=1, sticky="ns")
    horizontal = ttk.Scrollbar(tab, orient="horizontal", command=table.xview)
    horizontal.grid(row=2, column=0, sticky="ew")
    table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    current_report = None
    status = tk.StringVar(value="Нажмите «Загрузить»")

    def refresh():
        nonlocal current_report
        try:
            columns, rows = fetch_report(database, query)
        except subprocess.CalledProcessError as error:
            messagebox.showerror("PostgreSQL", error.stderr.strip() or str(error), parent=tab)
            return
        except (OSError, subprocess.TimeoutExpired, StopIteration) as error:
            messagebox.showerror("Загрузка отчёта", str(error), parent=tab)
            return
        table.delete(*table.get_children())
        table.configure(columns=columns)
        for column in columns:
            table.heading(column, text=column)
            table.column(column, width=max(100, 8 * len(column)), anchor="center")
        for row in rows:
            table.insert("", "end", values=row)
        current_report = columns, rows
        status.set(f"Строк: {len(rows)}")
        export_button.state(["!disabled"])

    def export():
        if current_report is None:
            return
        path = filedialog.asksaveasfilename(
            parent=tab, defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if path:
            columns, rows = current_report
            try:
                with open(path, "w", newline="", encoding="utf-8-sig") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(columns)
                    writer.writerows(rows)
            except OSError as error:
                messagebox.showerror("Экспорт CSV", str(error), parent=tab)

    toolbar = ttk.Frame(tab)
    toolbar.grid(row=0, column=0, pady=(0, 8), sticky="ew")
    ttk.Button(toolbar, text="Загрузить", command=refresh).pack(side="left")
    export_button = ttk.Button(toolbar, text="Экспорт CSV", command=export, state="disabled")
    export_button.pack(side="left", padx=8)
    ttk.Label(toolbar, textvariable=status).pack(side="left")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="vuz_oulad", help="PostgreSQL database name")
    args = parser.parse_args()
    root = tk.Tk()
    root.title("VUZ-db — аналитика OULAD")
    root.geometry("1000x600")
    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=8, pady=8)
    for title, query in REPORTS:
        add_tab(notebook, title, query, args.database)
    root.mainloop()


if __name__ == "__main__":
    main()
