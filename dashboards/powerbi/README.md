# Power BI build kit

> **This folder is a build kit, not a finished .pbix.** No PBIX/PBIP file is included because Power BI Desktop
> (Windows-only) was not available where this project was built, and a fake or empty file would be misleading.
> Everything needed to build the report in about 30 minutes is here, and every number can be checked
> against `reports/metrics.json` and the Streamlit app.

| File | Purpose |
|---|---|
| `../../data/processed/powerbi/*.csv` | Star-schema tables (UTF-8 with BOM, Arabic names included) produced by `scripts/run_pipeline.py` |
| `power_query.m` | Power Query (M) for every table, with a `DataFolder` parameter (local folder or raw GitHub URL) |
| `measures.dax` | ~40 DAX measures: Saudization, YoY with `REMOVEFILTERS`, ranks, HHI, hiring rate, unemployment, wage ratio, postings KPIs |

## Model

Star schema. All relationships are single-direction, many-to-one, from fact to dimension.

```
dim_period[period]          1 ── * fact_insured_region / _occupation / _activity, fact_new_region / _occupation,
                                    fact_region_activity, fact_region_occupation, fact_insured_series,
                                    fact_unemployment_series, fact_lfs_region, fact_wage
dim_region[region_code]     1 ── * fact_insured_region, fact_new_region, fact_region_activity, fact_region_occupation, fact_lfs_region, fact_posting
dim_occupation[occupation_code] 1 ── * fact_insured_occupation, fact_new_occupation, fact_region_occupation
dim_activity[activity_code] 1 ── * fact_insured_activity, fact_region_activity
fact_posting[posting_id]    1 ── * bridge_posting_skill
dim_skill[skill]            1 ── * bridge_posting_skill
```

Settings:
- Mark `dim_period` as the period table and sort `period` by `period_index`.
- Sort `name_ar` / `name_en` by the code columns.
- Set format strings: `%` measures as percentage with 1 decimal; SAR measures as `#,0`.
- For Arabic visuals, use a field parameter or a `Language` disconnected table to switch between `name_en` and `name_ar`.

## Report pages (design)

| Page | Visuals |
|---|---|
| 1. Executive overview | Cards: Workers (Latest), Saudi Workers, Saudization %, Workers YoY %, Saudi Unemployment %, Saudi Share of New %. Combo chart: Workers (columns) + Saudization % (line) by `quarter_label`. Line: Saudi unemployment by sex. |
| 2. Regions | Filled map or bar by `dim_region[name_en]` coloured by Saudization %. Table: Workers, Saudization %, Female Share %, Hiring Rate %, Regional Saudi Unemployment %, Region Rank. Scatter: Regional Saudi Unemployment % vs Hiring Rate % (size = Workers). |
| 3. Sectors & occupations | Matrix: `dim_activity` × latest period with Activity Workers, Activity Saudization %, Activity YoY % (conditional formatting). 100% stacked bar: Occupation Workers by nationality. Heatmap matrix: region × activity from `fact_region_activity`. |
| 4. Wages | Clustered bar: Avg Wage SAR by `fact_wage[member]` (breakdown = education) and nationality. Card: Wage Ratio Saudi to Non-Saudi. |
| 5. Skills (postings sample) | Bar: Skill Mentions by skill (top 15 with Skill Rank ≤ 15). Bar: Postings by role_family and country. Cards: Data AI BI Share %, Nationals Only Share %, Postings Without Salary %. A text box states that this is a one-week sample. |

Slicers: period (`quarter_label`), region, nationality, sex.

## Refresh

- **Local:** run `python scripts/refresh_data.py`, then select Refresh in Power BI Desktop.
- **Power BI Service:** point `DataFolder` at the raw GitHub URL. The scheduled GitHub Actions workflow keeps the CSVs current.
