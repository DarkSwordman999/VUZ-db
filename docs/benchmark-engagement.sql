\set ON_ERROR_STOP on
BEGIN;

-- Use the exact deployed query definition without storing the result.
SELECT 'CREATE TEMP VIEW engagement_live AS ' ||
       pg_get_viewdef('oulad.early_engagement'::regclass)
\gexec

\echo === Direct aggregation ===
SELECT 'EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM engagement_live ' ||
       'ORDER BY code_module, code_presentation, activity_band'
FROM generate_series(1, 6)
\gexec

\echo === Materialized read ===
SELECT 'EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM oulad.early_engagement ' ||
       'ORDER BY code_module, code_presentation, activity_band'
FROM generate_series(1, 6)
\gexec

WITH differences AS (
    (SELECT * FROM engagement_live EXCEPT ALL SELECT * FROM oulad.early_engagement)
    UNION ALL
    (SELECT * FROM oulad.early_engagement EXCEPT ALL SELECT * FROM engagement_live)
)
SELECT count(*) AS different_rows FROM differences
\gset
SELECT :different_rows = 0 AS identical
\gset
\echo different_rows: :different_rows
\if :identical
\else
    \echo Report contents differ. Refresh the materialized view before benchmarking.
    SELECT 1 / 0;
\endif

\echo === Refresh cost (psql wall time) ===
\timing on
REFRESH MATERIALIZED VIEW oulad.early_engagement;
REFRESH MATERIALIZED VIEW oulad.early_engagement;
REFRESH MATERIALIZED VIEW oulad.early_engagement;
\timing off
ROLLBACK;
