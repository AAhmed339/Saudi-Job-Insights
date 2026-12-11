-- Named analytical queries (run with scripts/run_sql.py or any SQLite client).
-- Each query starts with a "-- name:" line.

-- name: latest_kpis
SELECT * FROM v_national_quarter ORDER BY period DESC LIMIT 1;

-- name: saudization_by_region_latest
SELECT name_en, workers, saudi_workers, saudization_pct, female_pct, size_rank
FROM v_region_quarter
WHERE period = (SELECT MAX(period) FROM fact_insured_region)
ORDER BY saudization_pct DESC;

-- name: fastest_growing_sectors_yoy
WITH latest AS (SELECT MAX(period) AS p FROM fact_insured_activity)
SELECT name_en, workers, yoy_growth_pct, saudization_pct
FROM v_activity_quarter, latest
WHERE period = latest.p AND workers > 10000 AND activity_code <> 'Z'  -- Z = other/not specified (reclassification noise)
ORDER BY yoy_growth_pct DESC
LIMIT 10;

-- name: region_hiring_rate_trailing_4q
-- Average hiring rate over the last four quarters for which new-participant data exist
WITH last4 AS (
    SELECT DISTINCT period FROM fact_new_region ORDER BY period DESC LIMIT 4
)
SELECT name_en, ROUND(AVG(hiring_rate_pct), 2) AS avg_hiring_rate_pct,
       ROUND(AVG(saudi_share_of_new_pct), 2) AS avg_saudi_share_of_new_pct
FROM v_region_hiring WHERE period IN (SELECT period FROM last4)
GROUP BY name_en ORDER BY avg_hiring_rate_pct DESC;

-- name: occupation_mix_saudi_vs_non_saudi_latest
WITH o AS (
    SELECT occupation_code, nationality, SUM(value) AS workers
    FROM fact_insured_occupation
    WHERE sex = 'Total' AND nationality IN ('Saudi', 'Non-Saudi')
      AND period = (SELECT MAX(period) FROM fact_insured_occupation)
    GROUP BY occupation_code, nationality
)
SELECT d.name_en, o.nationality, o.workers,
       ROUND(100.0 * o.workers / SUM(o.workers) OVER (PARTITION BY o.nationality), 2) AS share_within_nationality_pct
FROM o JOIN dim_occupation d USING (occupation_code)
ORDER BY o.nationality, o.workers DESC;

-- name: professionals_trend
-- ISCO group 2 (professionals: includes ICT, data and engineering professionals) as a proxy for skilled demand
SELECT f.period,
       SUM(CASE WHEN nationality = 'Total' THEN value END) AS professionals,
       SUM(CASE WHEN nationality = 'Saudi' THEN value END) AS saudi_professionals,
       ROUND(100.0 * SUM(CASE WHEN nationality = 'Saudi' THEN value END) / SUM(CASE WHEN nationality = 'Total' THEN value END), 2) AS saudization_pct
FROM fact_insured_occupation f
WHERE occupation_code = '2' AND sex = 'Total'
GROUP BY f.period ORDER BY f.period;

-- name: ict_sector_trend
SELECT period, workers, saudi_workers, saudization_pct, yoy_growth_pct
FROM v_activity_quarter WHERE activity_code = 'J' ORDER BY period;

-- name: unemployment_saudi_trend
SELECT period,
       MAX(CASE WHEN sex = 'Total'  THEN value END) AS saudi_total_pct,
       MAX(CASE WHEN sex = 'Male'   THEN value END) AS saudi_male_pct,
       MAX(CASE WHEN sex = 'Female' THEN value END) AS saudi_female_pct
FROM fact_unemployment_series WHERE nationality = 'Saudi'
GROUP BY period ORDER BY period;

-- name: wage_by_education_latest
SELECT member AS education, nationality, ROUND(value) AS avg_monthly_wage_sar
FROM fact_wage
WHERE breakdown = 'education' AND sex = 'Total' AND member <> 'Total'
  AND period = (SELECT MAX(period) FROM fact_wage)
ORDER BY nationality, value;

-- name: region_concentration_hhi
-- Herfindahl-Hirschman index of the workforce across regions (0-10000)
SELECT period, ROUND(SUM(share_of_national_pct * share_of_national_pct), 0) AS hhi
FROM v_region_quarter GROUP BY period ORDER BY period;

-- name: top_skills_saudi_postings
SELECT b.skill, s.category, COUNT(*) AS postings,
       DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS rnk
FROM bridge_posting_skill b
JOIN fact_posting p USING (posting_id)
JOIN dim_skill s USING (skill)
WHERE p.country = 'Saudi Arabia'
GROUP BY b.skill, s.category
ORDER BY postings DESC LIMIT 15;

-- name: postings_by_region
SELECT COALESCE(d.name_en, 'Not mapped') AS region, COUNT(*) AS postings,
       SUM(p.is_data_ai_bi) AS data_ai_bi_postings,
       ROUND(100.0 * AVG(p.has_skills_field), 1) AS pct_with_skills
FROM fact_posting p LEFT JOIN dim_region d USING (region_code)
WHERE p.country = 'Saudi Arabia'
GROUP BY region ORDER BY postings DESC;

-- name: salary_disclosure
SELECT country, COUNT(*) AS postings, SUM(has_salary) AS with_salary,
       ROUND(100.0 * (COUNT(*) - SUM(has_salary)) / COUNT(*), 1) AS pct_without_salary
FROM fact_posting GROUP BY country;
