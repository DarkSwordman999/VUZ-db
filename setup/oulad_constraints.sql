INSERT INTO student_assessment
    (id_assessment, id_student, date_submitted, is_banked, score, code_module, code_presentation)
SELECT i.id_assessment, i.id_student, i.date_submitted, i.is_banked, i.score,
       a.code_module, a.code_presentation
FROM assessment_import AS i
LEFT JOIN assessments AS a USING (id_assessment);

ALTER TABLE student_assessment
    ALTER COLUMN is_banked SET NOT NULL,
    DROP CONSTRAINT IF EXISTS result_assessment_fk,
    DROP CONSTRAINT IF EXISTS result_enrollment_fk,
    DROP CONSTRAINT IF EXISTS result_score_range,
    DROP CONSTRAINT IF EXISTS result_banked_flag;

ALTER TABLE student_assessment
    ADD CONSTRAINT result_assessment_fk
        FOREIGN KEY (id_assessment, code_module, code_presentation)
        REFERENCES assessments (id_assessment, code_module, code_presentation),
    ADD CONSTRAINT result_enrollment_fk
        FOREIGN KEY (code_module, code_presentation, id_student) REFERENCES student_info,
    ADD CONSTRAINT result_score_range CHECK (score BETWEEN 0 AND 100),
    ADD CONSTRAINT result_banked_flag CHECK (is_banked IN (0, 1));

ALTER TABLE student_vle
    ADD CONSTRAINT activity_enrollment_fk
        FOREIGN KEY (code_module, code_presentation, id_student) REFERENCES student_info,
    ADD CONSTRAINT activity_resource_fk
        FOREIGN KEY (code_module, code_presentation, id_site) REFERENCES vle,
    ADD CONSTRAINT activity_positive_clicks CHECK (sum_click > 0);

REFRESH MATERIALIZED VIEW activity_by_week;
REFRESH MATERIALIZED VIEW early_engagement;
