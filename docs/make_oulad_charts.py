"""Build the README charts from an imported OULAD database (requires matplotlib)."""

import argparse
import csv
from io import StringIO
from pathlib import Path
import subprocess

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


OUTCOMES = """
SELECT code_module, sum(enrollments), sum(pass), sum(distinction), sum(failed), sum(withdrawn)
FROM oulad.module_outcomes
GROUP BY code_module
ORDER BY code_module
"""
ACTIVITY = """
WITH modules AS (
    SELECT code_module, sum(enrollments) AS enrollments
    FROM oulad.module_outcomes
    GROUP BY code_module
)
SELECT m.code_module, w.week,
       100.0 * coalesce(sum(a.active_students), 0) / m.enrollments
FROM modules m
CROSS JOIN generate_series(0, 15) AS w(week)
LEFT JOIN oulad.weekly_activity a
  ON a.code_module = m.code_module AND a.week = w.week
GROUP BY m.code_module, w.week, m.enrollments
ORDER BY m.code_module, w.week
"""
SCORES = """
SELECT a.assessment_type, count(s.score), avg(s.score)
FROM oulad.student_assessment s
JOIN oulad.assessments a USING (id_assessment)
WHERE s.is_banked = 0 AND s.score IS NOT NULL
GROUP BY a.assessment_type
ORDER BY avg(s.score) DESC
"""

DOCS = Path(__file__).resolve().parent
BACKGROUND = "#f6f8fc"
INK = "#143049"


def query(database, sql):
    result = subprocess.run(
        ["psql", "-X", "-w", "-d", database, "-v", "ON_ERROR_STOP=1",
         "--csv", "-t", "-c", sql],
        check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8",
    )
    return list(csv.reader(StringIO(result.stdout)))


def figure(title, size):
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    fig.patch.set_facecolor(BACKGROUND)
    ax.set_facecolor(BACKGROUND)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=5, colors=INK)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", fontsize=15, color=INK, fontweight="bold", pad=12)
    return fig, ax


def save(fig, filename):
    fig.savefig(DOCS / filename, dpi=150)
    plt.close(fig)


def plot_outcomes(rows):
    fig, ax = figure("Чем завершилось обучение", (8.5, 3.9))
    modules = [row[0] for row in rows]
    totals = [int(row[1]) for row in rows]
    offsets = [0.0] * len(rows)
    series = [
        ("Зачёт", "#275f84"), ("С отличием", "#3b887e"),
        ("Не сдали", "#bc6a48"), ("Прекратили обучение", "#697b92"),
    ]
    for index, (label, color) in enumerate(series, start=2):
        shares = [100 * int(row[index]) / total for row, total in zip(rows, totals)]
        ax.barh(modules, shares, left=offsets, height=0.62, label=label, color=color)
        offsets = [left + share for left, share in zip(offsets, shares)]
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_xlabel("Доля зачислений по модулю · все запуски")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), frameon=False, ncol=4, fontsize=9)
    ax.set_title("Чем завершилось обучение", loc="left", fontsize=15,
                 color=INK, fontweight="bold", pad=36)
    save(fig, "oulad-module-outcomes.png")


def plot_activity(rows):
    fig, ax = figure("Активность на учебной платформе", (8.5, 3.9))
    modules = sorted({row[0] for row in rows})
    shares = {(module, int(week)): float(value) for module, week, value in rows}
    weeks = list(range(16))
    matrix = [[shares[module, week] for week in weeks] for module in modules]
    image = ax.imshow(matrix, aspect="auto", cmap="Blues", vmin=0, vmax=100)
    ax.set_xticks(weeks)
    ax.set_yticks(range(len(modules)), modules)
    ax.set_xlabel("Неделя от начала обучения")
    scale = fig.colorbar(image, ax=ax, pad=0.025, format=PercentFormatter(100))
    scale.set_label("Активные зачисления")
    save(fig, "oulad-weekly-activity.png")


def plot_scores(rows):
    fig, ax = figure("Средний балл по типу задания", (8.5, 3.55))
    labels = [kind for kind, _, _ in rows]
    counts = [int(count) for _, count, _ in rows]
    scores = [float(score) for _, _, score in rows]
    bars = ax.barh(labels, scores, height=0.52, color=["#275f84", "#3b7c9e", "#6a92ad"])
    for bar, count, score in zip(bars, counts, scores):
        y = bar.get_y() + bar.get_height() / 2
        ax.text(2.5, y, f"{count:,} оценок".replace(",", " "), va="center", color="white")
        ax.text(score + 1.5, y, f"{score:.1f}".replace(".", ","), va="center",
                color=INK, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Балл из 100 · новые сдачи с выставленной оценкой")
    ax.grid(axis="x", alpha=0.23)
    save(fig, "oulad-assessment-scores.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", help="PostgreSQL database with the imported OULAD data")
    args = parser.parse_args()
    plot_outcomes(query(args.database, OUTCOMES))
    plot_activity(query(args.database, ACTIVITY))
    plot_scores(query(args.database, SCORES))


if __name__ == "__main__":
    main()
