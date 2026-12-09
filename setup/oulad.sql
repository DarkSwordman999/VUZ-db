CREATE SCHEMA IF NOT EXISTS oulad;
SET LOCAL search_path TO oulad, pg_catalog;

CREATE TABLE IF NOT EXISTS courses (
    code_module text,
    code_presentation text,
    module_presentation_length integer NOT NULL,
    PRIMARY KEY (code_module, code_presentation)
);

CREATE TABLE IF NOT EXISTS assessments (
    code_module text NOT NULL,
    code_presentation text NOT NULL,
    id_assessment integer PRIMARY KEY,
    assessment_type text NOT NULL,
    date integer,
    weight numeric NOT NULL,
    FOREIGN KEY (code_module, code_presentation) REFERENCES courses
);

CREATE TABLE IF NOT EXISTS student_info (
    code_module text,
    code_presentation text,
    id_student integer,
    gender text,
    region text,
    highest_education text,
    imd_band text,
    age_band text,
    num_of_prev_attempts integer,
    studied_credits integer,
    disability text,
    final_result text NOT NULL CHECK (final_result IN ('Pass', 'Distinction', 'Fail', 'Withdrawn')),
    PRIMARY KEY (code_module, code_presentation, id_student),
    FOREIGN KEY (code_module, code_presentation) REFERENCES courses
);

CREATE TABLE IF NOT EXISTS student_registration (
    code_module text,
    code_presentation text,
    id_student integer,
    date_registration integer,
    date_unregistration integer,
    PRIMARY KEY (code_module, code_presentation, id_student),
    FOREIGN KEY (code_module, code_presentation, id_student) REFERENCES student_info
);

CREATE TABLE IF NOT EXISTS student_assessment (
    id_assessment integer REFERENCES assessments,
    id_student integer,
    date_submitted integer,
    is_banked integer,
    score integer,
    PRIMARY KEY (id_assessment, id_student)
);

CREATE TABLE IF NOT EXISTS vle (
    id_site integer,
    code_module text,
    code_presentation text,
    activity_type text NOT NULL,
    week_from integer,
    week_to integer,
    PRIMARY KEY (code_module, code_presentation, id_site),
    FOREIGN KEY (code_module, code_presentation) REFERENCES courses
);

CREATE TABLE IF NOT EXISTS student_vle (
    code_module text NOT NULL,
    code_presentation text NOT NULL,
    id_student integer NOT NULL,
    id_site integer NOT NULL,
    date integer NOT NULL,
    sum_click integer NOT NULL
);

-- Relative dates may precede the module start and are intentionally signed.
TRUNCATE courses, assessments, student_info, student_registration,
         student_assessment, vle, student_vle;

CREATE UNIQUE INDEX IF NOT EXISTS assessment_module_key
    ON assessments (id_assessment, code_module, code_presentation);

ALTER TABLE student_assessment ADD COLUMN IF NOT EXISTS code_module text NOT NULL;
ALTER TABLE student_assessment ADD COLUMN IF NOT EXISTS code_presentation text NOT NULL;

CREATE TEMP TABLE assessment_import (
    id_assessment integer,
    id_student integer,
    date_submitted integer,
    is_banked integer,
    score integer
) ON COMMIT DROP;

ALTER TABLE student_vle
    DROP CONSTRAINT IF EXISTS activity_enrollment_fk,
    DROP CONSTRAINT IF EXISTS activity_resource_fk,
    DROP CONSTRAINT IF EXISTS activity_positive_clicks;

CREATE OR REPLACE VIEW module_outcomes AS
SELECT code_module, code_presentation, count(*) AS enrollments,
       count(*) FILTER (WHERE final_result IN ('Pass', 'Distinction')) AS passed,
       count(*) FILTER (WHERE final_result = 'Withdrawn') AS withdrawn,
       round(100.0 * count(*) FILTER (WHERE final_result IN ('Pass', 'Distinction')) / count(*), 2)
           AS pass_pct,
       count(*) FILTER (WHERE final_result = 'Pass') AS pass,
       count(*) FILTER (WHERE final_result = 'Distinction') AS distinction,
       count(*) FILTER (WHERE final_result = 'Fail') AS failed
FROM student_info
GROUP BY code_module, code_presentation;

CREATE OR REPLACE VIEW assessment_scores AS
SELECT a.code_module, a.code_presentation, a.assessment_type,
       count(s.score) FILTER (WHERE s.is_banked = 0) AS scored_submissions,
       round(avg(s.score) FILTER (WHERE s.is_banked = 0), 2) AS mean_score,
       count(s.score) FILTER (WHERE s.is_banked = 1) AS banked_scores,
       round(avg(s.score) FILTER (WHERE s.is_banked = 1), 2) AS mean_banked_score
FROM assessments AS a
JOIN student_assessment AS s USING (id_assessment)
GROUP BY a.code_module, a.code_presentation, a.assessment_type;

CREATE MATERIALIZED VIEW IF NOT EXISTS activity_by_week AS
SELECT code_module, code_presentation, floor(date / 7.0)::integer AS week,
       count(DISTINCT id_student) AS active_students, sum(sum_click) AS clicks
FROM student_vle
GROUP BY code_module, code_presentation, floor(date / 7.0)::integer
WITH NO DATA;

CREATE OR REPLACE VIEW weekly_activity AS SELECT * FROM activity_by_week;

CREATE MATERIALIZED VIEW IF NOT EXISTS early_engagement AS
WITH early_clicks AS (
    SELECT code_module, code_presentation, id_student, sum(sum_click) AS clicks
    FROM student_vle
    WHERE date >= 0 AND date < 28
    GROUP BY code_module, code_presentation, id_student
), cohort AS (
    SELECT s.code_module, s.code_presentation, s.final_result,
           CASE
               WHEN coalesce(e.clicks, 0) = 0 THEN 0
               WHEN e.clicks < 10 THEN 1
               WHEN e.clicks < 50 THEN 2
               ELSE 3
           END AS activity_band
    FROM student_info AS s
    JOIN student_registration AS r USING (code_module, code_presentation, id_student)
    JOIN courses AS c USING (code_module, code_presentation)
    LEFT JOIN early_clicks AS e USING (code_module, code_presentation, id_student)
    WHERE r.date_registration <= 0
      AND (r.date_unregistration IS NULL OR r.date_unregistration > 28)
      AND c.module_presentation_length > 28
)
SELECT code_module, code_presentation, activity_band,
       CASE activity_band WHEN 0 THEN '0' WHEN 1 THEN '1-9'
                          WHEN 2 THEN '10-49' ELSE '50+' END AS clicks_days_0_to_27,
       count(*) AS enrollments,
       count(*) FILTER (WHERE final_result IN ('Pass', 'Distinction')) AS passed,
       count(*) FILTER (WHERE final_result = 'Withdrawn') AS withdrawn,
       round(100.0 * count(*) FILTER (WHERE final_result IN ('Pass', 'Distinction')) / count(*), 2)
           AS pass_pct
FROM cohort
GROUP BY code_module, code_presentation, activity_band
WITH NO DATA;
