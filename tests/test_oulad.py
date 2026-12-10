import csv
import io
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = {
    "courses.csv": "code_module,code_presentation,module_presentation_length\nAAA,2013J,268\n",
    "assessments.csv": (
        "code_module,code_presentation,id_assessment,assessment_type,date,weight\n"
        "AAA,2013J,1,TMA,7,100\n"
    ),
    "studentInfo.csv": (
        "code_module,code_presentation,id_student,gender,region,highest_education,"
        "imd_band,age_band,num_of_prev_attempts,studied_credits,disability,final_result\n"
        "AAA,2013J,1,F,Region,A,?,0-35,0,60,N,Pass\n"
        "AAA,2013J,2,M,Region,A,?,0-35,0,60,N,Withdrawn\n"
    ),
    "studentRegistration.csv": (
        "code_module,code_presentation,id_student,date_registration,date_unregistration\n"
        "AAA,2013J,1,-1,?\nAAA,2013J,2,-2,7\n"
    ),
    "studentAssessment.csv": (
        "id_assessment,id_student,date_submitted,is_banked,score\n1,1,7,0,75\n1,2,-1,1,90\n"
    ),
    "vle.csv": (
        "id_site,code_module,code_presentation,activity_type,week_from,week_to\n"
        "1,AAA,2013J,resource,?,?\n"
    ),
    "studentVle.csv": (
        "code_module,code_presentation,id_student,id_site,date,sum_click\nAAA,2013J,1,1,-1,2\n"
    ),
}


def run(*args, check=True):
    return subprocess.run(args, cwd=ROOT, check=check, capture_output=True,
                          encoding="utf-8", errors="replace", timeout=60)


class OuladTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = f"vuz_test_{uuid.uuid4().hex}"
        tablespace = os.environ.get("VUZ_TEST_TABLESPACE")
        options = ["--tablespace", tablespace] if tablespace else []
        run("createdb", "-w", *options, cls.database)
        cls.addClassCleanup(run, "dropdb", "-w", cls.database)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.archive = Path(directory.name) / "oulad.zip"

    def load(self, overrides=None, check=True):
        with zipfile.ZipFile(self.archive, "w") as archive:
            for name, contents in (FIXTURE | (overrides or {})).items():
                archive.writestr(name, contents)
        return run(sys.executable, "setup/import_oulad.py", str(self.archive),
                   "--database", self.database, check=check)

    def query(self, sql):
        result = run("psql", "-X", "-w", "--csv", "-q", "-v", "ON_ERROR_STOP=1",
                     "-d", self.database, "-c", sql)
        return list(csv.DictReader(io.StringIO(result.stdout)))

    def test_import_twice_and_reports(self):
        for _ in range(2):
            self.load()
            outcomes, = self.query("SELECT * FROM oulad.module_outcomes")
            self.assertEqual((outcomes["enrollments"], outcomes["withdrawn"], outcomes["pass_pct"]),
                             ("2", "1", "50.00"))
            scores, = self.query("SELECT * FROM oulad.assessment_scores")
            self.assertEqual((scores["scored_submissions"], scores["mean_score"],
                              scores["banked_scores"], scores["mean_banked_score"]),
                             ("1", "75.00", "1", "90.00"))
            activity, = self.query("SELECT * FROM oulad.weekly_activity")
            self.assertEqual((activity["week"], activity["active_students"], activity["clicks"]),
                             ("-1", "1", "2"))
        run("psql", "-X", "-w", "-v", "ON_ERROR_STOP=1", "-d", self.database,
            "-f", "queries/oulad.sql")

    def test_missing_score_remains_null(self):
        self.load({"studentAssessment.csv": FIXTURE["studentAssessment.csv"].replace(",75", ",?")})
        rows = self.query("SELECT score IS NULL AS missing FROM oulad.student_assessment "
                          "WHERE id_student = 1")
        self.assertEqual(rows, [{"missing": "t"}])

    def test_engagement_uses_day_28_cohort_and_keeps_zero_clicks(self):
        extra_students = "".join(
            f"AAA,2013J,{student},F,Region,A,?,0-35,0,60,N,Fail\n"
            for student in (3, 4)
        )
        self.load({
            "studentInfo.csv": FIXTURE["studentInfo.csv"] + extra_students,
            "studentRegistration.csv": FIXTURE["studentRegistration.csv"]
                + "AAA,2013J,3,0,?\nAAA,2013J,4,0,28\n",
            "studentVle.csv": FIXTURE["studentVle.csv"]
                + "AAA,2013J,1,1,0,9\nAAA,2013J,1,1,27,1\nAAA,2013J,1,1,28,100\n"
                + "AAA,2013J,2,1,0,99\nAAA,2013J,4,1,0,99\n",
        })
        self.assertEqual(self.query(
            "SELECT clicks_days_0_to_27 AS band, enrollments, passed "
            "FROM oulad.early_engagement ORDER BY activity_band"
        ), [
            {"band": "0", "enrollments": "1", "passed": "0"},
            {"band": "10-49", "enrollments": "1", "passed": "1"},
        ])

    def test_invalid_archive_preserves_previous_data(self):
        self.load()
        cases = (
            ("studentAssessment.csv", "date_submitted,is_banked", "is_banked,date_submitted",
             "unexpected CSV header"),
            ("studentAssessment.csv", ",0,75", ",2,75", "result_banked_flag"),
            ("studentAssessment.csv", ",0,75", ",0,101", "result_score_range"),
            ("studentAssessment.csv", "1,1,7", "1,99,7", "result_enrollment_fk"),
            ("studentVle.csv", "-1,2", "-1,0", "activity_positive_clicks"),
            ("studentVle.csv", "2013J,1,1,", "2013J,99,1,", "activity_enrollment_fk"),
            ("studentVle.csv", "2013J,1,1,", "2013J,1,99,", "activity_resource_fk"),
        )
        for filename, old, new, diagnostic in cases:
            with self.subTest(diagnostic=diagnostic):
                result = self.load({filename: FIXTURE[filename].replace(old, new)}, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stderr)
                self.assertEqual(self.query("SELECT clicks FROM oulad.weekly_activity"),
                                 [{"clicks": "2"}])
                self.assertEqual(self.query("SELECT score FROM oulad.student_assessment "
                                            "ORDER BY id_student"),
                                 [{"score": "75"}, {"score": "90"}])


if __name__ == "__main__":
    unittest.main()
