# Data

## Sources and licences

| Source | What it contains | Coverage | Licence / terms |
|---|---|---|---|
| **GASTAT: Register-based Labour Market Statistics** (stats.gov.sa) | Workers on the job registered in social insurance (GOSI) and civil service, by region, occupation (ISCO-08 major groups) and economic activity (ISIC Rev.4 sections), by nationality and sex. Also new participants, region × activity, region × occupation, and a quarterly time series. | 2021Q1–2026Q2 workbooks (22 files); series from 2017Q1 | GASTAT Use Policy §1.2.2 allows copying, reuse and adaptation for any purpose, including commercial, if GASTAT is named as the source and modifications are indicated. GASTAT logos and trademarks are not used. |
| **GASTAT: Labour Force Survey** (Labor Market Statistics) | Unemployment and participation rates by region, nationality and sex. Average monthly wages of paid employees by education and activity group. Quarterly unemployment time series. | latest workbook (2026Q2); series 2021Q1–2026Q2 | as above |
| **Gulf job postings sample**: Hugging Face `rowharbor/gulf-jobs-dubai-uae-saudi`, file `gulf-jobs-sample.csv`, pinned revision `bbdbf99e` | 775 public job ads posted 30 Nov to 6 Dec 2026: title, company, city, country, seniority, minimum experience, nationals-only flag, skills list | one week; 210 ads in Saudi Arabia | CC BY 4.0 |

**Modifications notice.** The figures in this repository were re-aggregated and harmonised by the author:
- label variants were mapped to fixed codes;
- duplicate members were summed;
- one mislabelled quarter and one missing quarter in the published time series were repaired (see "Quality" below).

They are **not official statistics**. Please cite GASTAT for the original data.

The raw workbooks are kept in `data/raw/` so the pipeline is reproducible offline. `data/raw/manifest.json` records the publication page, file URL, SHA-256 and retrieval time of each file.

### Not used, and why
- **open.data.gov.sa**: not reachable from the build environment (connection reset).
- **Undocumented website APIs**: deliberately not used; only public pages and published files are read, with a delay between requests.
- **Commercial job-board feeds**: paid, so not used.
- **Personal data**: none. Every source is aggregated or a public job ad.

## Data dictionary (warehouse: `data/processed/saudi_jobs.db`, CSV copies in `data/processed/powerbi/`)

| Table | Grain | Columns |
|---|---|---|
| `dim_period` | quarter | `period` (e.g. 2026Q2), `year`, `quarter`, `period_index` (2017Q1 = 1), `period_start` |
| `dim_region` | 13 administrative regions | `region_code` (RIY, MAK, MAD, QAS, EAS, ASI, TAB, HAI, NOR, JAZ, NAJ, BAH, JOU), `name_en`, `name_ar` |
| `dim_occupation` | ISCO-08 major group | `occupation_code` 1–9, 0 = other / not specified, `name_en`, `name_ar` |
| `dim_activity` | ISIC Rev.4 section | `activity_code` A–U, Z = other / not specified, `name_en`, `name_ar` |
| `dim_skill` | canonical skill | `skill`, `category` |
| `fact_insured_region` / `_occupation` / `_activity` | period × member × nationality × sex | `value` = workers on the job (count) |
| `fact_new_region` / `fact_new_occupation` | period × member × nationality × sex | `value` = new participants in the quarter |
| `fact_region_activity` / `fact_region_occupation` | period × region × member | `value` = workers (total) |
| `fact_insured_series` | period × nationality × sex | `value` = workers; `source` = `time_series_table` or `region_table_total` |
| `fact_unemployment_series` | period × nationality × sex | `value` = unemployment rate, % |
| `fact_lfs_region` | period × region × measure × nationality × sex | `measure` ∈ unemployment_rate, participation_rate; `value` in % |
| `fact_wage` | period × breakdown × member × nationality × sex | `breakdown` ∈ education, activity_group; `value` = SAR/month |
| `fact_posting` | job ad | `title`, `company`, `city`, `country`, `region_code` (mapped from city), `seniority`, `experience_min`, `nationals_only`, `role_family`, `is_data_ai_bi`, `has_skills_field`, `has_salary` (always false: the source has no salary field), `date_posted`, `url` |
| `bridge_posting_skill` | ad × skill | `posting_id`, `skill` |

`nationality` ∈ Saudi, Non-Saudi, Total; `sex` ∈ Male, Female, Total.

## Quality checks (run on every build; see `warehouse.validate`)

1. For every member and quarter: Saudi + Non-Saudi = Total, and Male + Female = Total.
2. Members add up to the published total row (tolerance 0.1%).
3. The national total agrees across the region, occupation and activity breakdowns (tolerance 0.5%).
4. The time series agrees with the region-table totals (tolerance 0.5%).
5. Values are non-negative; foreign keys and primary keys are enforced by SQLite.

Result of the latest build: **all checks passed**. Two repairs were applied automatically and logged in `reports/metrics.json`:
- In the 2026Q2 workbook, the time-series row printed as "2024 Q2" sits between 2025Q1 and 2025Q3. Its value equals the published 2025Q2 total, so it is read as 2025Q2.
- 2026Q1 is missing from the time-series sheet, so it is filled from the 2026Q1 region-table total.

### Known limitations
- **Methodology change in 2023.** From 2023, GASTAT counts subscribers instead of subscriptions (footnote in the workbook), so there is a level shift in the series.
- **Survey method changes.** The Labour Force Survey changed collection mode (CATI → CAPI/CATI → CAPI in 2025Q1 → mixed), so treat small quarter-to-quarter moves with care.
- **Activity reclassification.** "Other / not specified" activity rose 162% year on year in 2026Q2. Sector growth rates in 2025–2026 are therefore affected by reclassification and are shown with a warning.
- **Coverage gaps.** Some tables start later because older workbooks do not publish them:
  - new participants by occupation: from 2021Q2;
  - new participants by region: from 2022Q3;
  - region × occupation: from 2021Q3;
  - region × activity: from 2021Q3, with 2021Q4 missing.
- **Postings sample.** One week of ads; skills are filled for 22% of Saudi ads; city is mapped to a region for 77%; there is no salary field.

## Labels

- `data/labels/role_labels.csv`: 100 randomly sampled titles (seed 42), hand-labelled by the author. Used for error analysis while writing the rules, so treat it as a development set.
- `data/labels/role_labels_test.csv`: 80 further titles (seed 7), labelled blind before scoring and never used to change the rules. This is the reported held-out score.
