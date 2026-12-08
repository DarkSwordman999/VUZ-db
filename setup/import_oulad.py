"""Load the complete UCI OULAD archive into PostgreSQL using psql."""

import argparse
import csv
import io
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


FILES = {
    "courses": "courses.csv",
    "assessments": "assessments.csv",
    "student_info": "studentInfo.csv",
    "student_registration": "studentRegistration.csv",
    "student_assessment": "studentAssessment.csv",
    "vle": "vle.csv",
    "student_vle": "studentVle.csv",
}

HEADERS = {
    "courses.csv": "code_module,code_presentation,module_presentation_length",
    "assessments.csv": "code_module,code_presentation,id_assessment,assessment_type,date,weight",
    "studentInfo.csv": (
        "code_module,code_presentation,id_student,gender,region,highest_education,"
        "imd_band,age_band,num_of_prev_attempts,studied_credits,disability,final_result"
    ),
    "studentRegistration.csv": (
        "code_module,code_presentation,id_student,date_registration,date_unregistration"
    ),
    "studentAssessment.csv": "id_assessment,id_student,date_submitted,is_banked,score",
    "vle.csv": "id_site,code_module,code_presentation,activity_type,week_from,week_to",
    "studentVle.csv": "code_module,code_presentation,id_student,id_site,date,sum_click",
}


def stage_csv(source: zipfile.ZipFile, filename: str, target: Path) -> None:
    with source.open(filename) as raw:
        header_bytes = raw.readline()
        header = next(csv.reader([header_bytes.decode("utf-8-sig")], strict=True))
        expected = HEADERS[filename]
        if header != expected.split(","):
            raise ValueError(f"{filename}: unexpected CSV header. Expected: {expected}")
        if filename == "studentVle.csv":
            with target.open("wb") as stream:
                stream.write(header_bytes)
                shutil.copyfileobj(raw, stream)
            return
        rows = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
        with target.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            for row in rows:
                writer.writerow("" if value == "?" else value for value in row)


def load(archive: Path, database: str) -> None:
    setup = Path(__file__).parent
    schema = (setup / "oulad.sql").read_text(encoding="utf-8")
    constraints = (setup / "oulad_constraints.sql").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="vuz-oulad-") as directory:
        staging = Path(directory)
        statements = [schema]
        with zipfile.ZipFile(archive) as source:
            for table, filename in FILES.items():
                stage_csv(source, filename, staging / filename)
                target = "assessment_import" if table == "student_assessment" else table
                statements.append(f"\\copy {target} FROM '{filename}' WITH (FORMAT csv, HEADER true)")
        statements.append(constraints)
        statements.extend(f"ANALYZE {table};" for table in FILES)
        script = staging / "import.sql"
        script.write_text("\n".join(statements) + "\n", encoding="utf-8")
        subprocess.run(
            ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-1", "-d", database, "-f", script.name],
            cwd=staging,
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--database", default="vuz_oulad")
    args = parser.parse_args()
    try:
        load(args.archive, args.database)
    except (OSError, ValueError, KeyError, csv.Error, zipfile.BadZipFile,
            subprocess.CalledProcessError) as error:
        parser.exit(1, f"OULAD import failed: {error}\n")
