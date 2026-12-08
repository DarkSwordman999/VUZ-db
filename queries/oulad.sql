SELECT * FROM oulad.module_outcomes ORDER BY code_module, code_presentation;
SELECT * FROM oulad.assessment_scores ORDER BY code_module, code_presentation, assessment_type;
SELECT * FROM oulad.weekly_activity
WHERE week BETWEEN 0 AND 3
ORDER BY code_module, code_presentation, week;
