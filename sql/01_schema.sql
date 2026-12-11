-- Saudi-Job-Insights star schema (SQLite). Built by scripts/run_pipeline.py.
-- Values are counts of workers (register), rates in % (LFS) or SAR per month (wages).
PRAGMA foreign_keys = ON;

CREATE TABLE dim_period (
    period        TEXT PRIMARY KEY,           -- e.g. 2026Q2
    year          INTEGER NOT NULL,
    quarter       INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    period_index  INTEGER NOT NULL,           -- 2017Q1 = 1
    period_start  TEXT NOT NULL
);
CREATE TABLE dim_region     (region_code TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_ar TEXT NOT NULL);
CREATE TABLE dim_occupation (occupation_code TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_ar TEXT NOT NULL);
CREATE TABLE dim_activity   (activity_code TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_ar TEXT NOT NULL);
CREATE TABLE dim_skill      (skill TEXT PRIMARY KEY, category TEXT NOT NULL);

-- Register-based statistics (GOSI + civil service), workers on the job / new participants
CREATE TABLE fact_insured_region (
    period TEXT NOT NULL REFERENCES dim_period, region_code TEXT NOT NULL REFERENCES dim_region,
    nationality TEXT NOT NULL CHECK (nationality IN ('Saudi','Non-Saudi','Total')),
    sex TEXT NOT NULL CHECK (sex IN ('Male','Female','Total')), value REAL NOT NULL CHECK (value >= 0),
    PRIMARY KEY (period, region_code, nationality, sex));
CREATE TABLE fact_insured_occupation (
    period TEXT NOT NULL REFERENCES dim_period, occupation_code TEXT NOT NULL REFERENCES dim_occupation,
    nationality TEXT NOT NULL, sex TEXT NOT NULL, value REAL NOT NULL CHECK (value >= 0),
    PRIMARY KEY (period, occupation_code, nationality, sex));
CREATE TABLE fact_insured_activity (
    period TEXT NOT NULL REFERENCES dim_period, activity_code TEXT NOT NULL REFERENCES dim_activity,
    nationality TEXT NOT NULL, sex TEXT NOT NULL, value REAL NOT NULL CHECK (value >= 0),
    PRIMARY KEY (period, activity_code, nationality, sex));
CREATE TABLE fact_new_region (
    period TEXT NOT NULL REFERENCES dim_period, region_code TEXT NOT NULL REFERENCES dim_region,
    nationality TEXT NOT NULL, sex TEXT NOT NULL, value REAL NOT NULL CHECK (value >= 0),
    PRIMARY KEY (period, region_code, nationality, sex));
CREATE TABLE fact_new_occupation (
    period TEXT NOT NULL REFERENCES dim_period, occupation_code TEXT NOT NULL REFERENCES dim_occupation,
    nationality TEXT NOT NULL, sex TEXT NOT NULL, value REAL NOT NULL CHECK (value >= 0),
    PRIMARY KEY (period, occupation_code, nationality, sex));
CREATE TABLE fact_region_activity (
    period TEXT NOT NULL REFERENCES dim_period, region_code TEXT NOT NULL REFERENCES dim_region,
    activity_code TEXT NOT NULL REFERENCES dim_activity, value REAL NOT NULL,
    PRIMARY KEY (period, region_code, activity_code));
CREATE TABLE fact_region_occupation (
    period TEXT NOT NULL REFERENCES dim_period, region_code TEXT NOT NULL REFERENCES dim_region,
    occupation_code TEXT NOT NULL REFERENCES dim_occupation, value REAL NOT NULL,
    PRIMARY KEY (period, region_code, occupation_code));
CREATE TABLE fact_insured_series (
    period TEXT NOT NULL REFERENCES dim_period, nationality TEXT NOT NULL, sex TEXT NOT NULL,
    value REAL NOT NULL, source TEXT NOT NULL,   -- time_series_table | region_table_total
    PRIMARY KEY (period, nationality, sex));

-- Labour Force Survey (household survey estimates)
CREATE TABLE fact_unemployment_series (
    period TEXT NOT NULL REFERENCES dim_period, nationality TEXT NOT NULL, sex TEXT NOT NULL,
    value REAL NOT NULL, PRIMARY KEY (period, nationality, sex));
CREATE TABLE fact_lfs_region (
    period TEXT NOT NULL REFERENCES dim_period, region_code TEXT NOT NULL REFERENCES dim_region,
    measure TEXT NOT NULL CHECK (measure IN ('unemployment_rate','participation_rate')),
    nationality TEXT NOT NULL, sex TEXT NOT NULL, value REAL NOT NULL,
    PRIMARY KEY (period, region_code, measure, nationality, sex));
CREATE TABLE fact_wage (
    period TEXT NOT NULL REFERENCES dim_period, breakdown TEXT NOT NULL, member TEXT NOT NULL,
    nationality TEXT NOT NULL, sex TEXT NOT NULL, value REAL NOT NULL,
    PRIMARY KEY (period, breakdown, member, nationality, sex));

-- Online job postings sample (one week, CC BY 4.0)
CREATE TABLE fact_posting (
    posting_id INTEGER PRIMARY KEY, company TEXT, title TEXT NOT NULL, city TEXT, country TEXT,
    region_code TEXT REFERENCES dim_region, seniority TEXT, experience_min REAL, department TEXT,
    employment_type TEXT, work_arrangement TEXT, nationals_only INTEGER NOT NULL, role_family TEXT NOT NULL,
    is_data_ai_bi INTEGER NOT NULL, has_skills_field INTEGER NOT NULL, has_salary INTEGER NOT NULL,
    date_posted TEXT, url TEXT);
CREATE TABLE bridge_posting_skill (
    posting_id INTEGER NOT NULL REFERENCES fact_posting, skill TEXT NOT NULL REFERENCES dim_skill,
    PRIMARY KEY (posting_id, skill));

CREATE INDEX ix_ir_region ON fact_insured_region(region_code);
CREATE INDEX ix_ia_activity ON fact_insured_activity(activity_code);
CREATE INDEX ix_post_country ON fact_posting(country, role_family);
