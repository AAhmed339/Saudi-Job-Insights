-- Analytical views (window functions: LAG, RANK, SUM OVER)

-- National headline per quarter: workers, Saudis, Saudization, QoQ / YoY growth
CREATE VIEW v_national_quarter AS
WITH base AS (
    SELECT s.period, p.period_index,
           MAX(CASE WHEN s.nationality = 'Total'  AND s.sex = 'Total'  THEN s.value END) AS workers,
           MAX(CASE WHEN s.nationality = 'Saudi'  AND s.sex = 'Total'  THEN s.value END) AS saudi_workers,
           MAX(CASE WHEN s.nationality = 'Saudi'  AND s.sex = 'Female' THEN s.value END) AS saudi_female_workers
    FROM fact_insured_series s JOIN dim_period p USING (period)
    GROUP BY s.period, p.period_index
)
SELECT period, workers, saudi_workers, saudi_female_workers,
       ROUND(100.0 * saudi_workers / workers, 2)                                   AS saudization_pct,
       ROUND(100.0 * saudi_female_workers / saudi_workers, 2)                      AS female_share_of_saudis_pct,
       ROUND(100.0 * (workers / LAG(workers, 1) OVER w - 1), 2)                    AS qoq_growth_pct,
       ROUND(100.0 * (workers / LAG(workers, 4) OVER w - 1), 2)                    AS yoy_growth_pct,
       ROUND(100.0 * (saudi_workers / LAG(saudi_workers, 4) OVER w - 1), 2)        AS saudi_yoy_growth_pct
FROM base
WINDOW w AS (ORDER BY period_index);

-- Region profile per quarter with Saudization, share of national workforce and rank
CREATE VIEW v_region_quarter AS
WITH r AS (
    SELECT period, region_code,
           SUM(CASE WHEN nationality = 'Total' AND sex = 'Total' THEN value END) AS workers,
           SUM(CASE WHEN nationality = 'Saudi' AND sex = 'Total' THEN value END) AS saudi_workers,
           SUM(CASE WHEN nationality = 'Total' AND sex = 'Female' THEN value END) AS female_workers
    FROM fact_insured_region GROUP BY period, region_code
)
SELECT r.period, r.region_code, d.name_en, d.name_ar, r.workers, r.saudi_workers,
       ROUND(100.0 * r.saudi_workers / r.workers, 2)                              AS saudization_pct,
       ROUND(100.0 * r.female_workers / r.workers, 2)                             AS female_pct,
       ROUND(100.0 * r.workers / SUM(r.workers) OVER (PARTITION BY r.period), 2)  AS share_of_national_pct,
       RANK() OVER (PARTITION BY r.period ORDER BY r.workers DESC)                 AS size_rank
FROM r JOIN dim_region d USING (region_code);

-- Hiring flow: new participants vs stock (hiring rate) by region
CREATE VIEW v_region_hiring AS
WITH n AS (
    SELECT period, region_code,
           SUM(CASE WHEN nationality = 'Total' AND sex = 'Total' THEN value END) AS new_workers,
           SUM(CASE WHEN nationality = 'Saudi' AND sex = 'Total' THEN value END) AS new_saudi
    FROM fact_new_region GROUP BY period, region_code
)
SELECT n.period, n.region_code, v.name_en, v.name_ar, n.new_workers, n.new_saudi, v.workers,
       ROUND(100.0 * n.new_workers / v.workers, 2)  AS hiring_rate_pct,
       ROUND(100.0 * n.new_saudi / n.new_workers, 2) AS saudi_share_of_new_pct
FROM n JOIN v_region_quarter v USING (period, region_code);

-- Activity (sector) profile with YoY change
CREATE VIEW v_activity_quarter AS
WITH a AS (
    SELECT f.period, p.period_index, f.activity_code,
           SUM(CASE WHEN nationality = 'Total' AND sex = 'Total' THEN value END) AS workers,
           SUM(CASE WHEN nationality = 'Saudi' AND sex = 'Total' THEN value END) AS saudi_workers
    FROM fact_insured_activity f JOIN dim_period p USING (period)
    GROUP BY f.period, p.period_index, f.activity_code
)
SELECT a.period, a.activity_code, d.name_en, d.name_ar, a.workers, a.saudi_workers,
       ROUND(100.0 * a.saudi_workers / a.workers, 2) AS saudization_pct,
       ROUND(100.0 * (a.workers * 1.0 / LAG(a.workers, 4) OVER (PARTITION BY a.activity_code ORDER BY a.period_index) - 1), 2) AS yoy_growth_pct
FROM a JOIN dim_activity d USING (activity_code);

-- Postings by role family and country
CREATE VIEW v_posting_roles AS
SELECT country, role_family, COUNT(*) AS postings,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY country), 2) AS share_pct,
       SUM(nationals_only) AS nationals_only
FROM fact_posting GROUP BY country, role_family;
