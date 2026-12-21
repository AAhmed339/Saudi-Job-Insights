# Saudi Job Insights

**Labour-market business intelligence for Saudi Arabia, built from official GASTAT statistics, with a job-postings sample for skills.**

[![CI](https://github.com/AAhmed339/Saudi-Job-Insights/actions/workflows/ci.yml/badge.svg)](https://github.com/AAhmed339/Saudi-Job-Insights/actions/workflows/ci.yml)
· Python 3.12 · SQLite star schema · Streamlit (Arabic RTL / English) · Power BI kit (DAX + Power Query) · Personal portfolio project

Built on:
- 22 quarterly register workbooks (2021Q1–2026Q2), with a time series back to 2017;
- the latest Labour Force Survey;
- 775 public job ads.

The pipeline downloads the data from the public website, reconciles it, loads it into a star schema and serves it through SQL, an interactive app and a Power BI build kit. A scheduled refresh checks for new quarters.

<!-- media:start -->
**Documentation:** English · [العربية](README.ar.md)

![Demo of the app](assets/demo/saudi-job-insights-demo.gif)

Full 1080p walkthrough (MP4): [assets/demo/saudi-job-insights-demo.mp4](assets/demo/saudi-job-insights-demo.mp4)

**Live app:** [saudi-job-insights.streamlit.app](https://saudi-job-insights.streamlit.app) (Streamlit Community Cloud, no sign-in needed). The free tier sleeps after a period without visits; the first load then takes up to a minute.
<!-- media:end -->

## Business problem and objectives

Saudi labour-market figures are published as dozens of quarterly spreadsheets whose layout changes between releases. Comparing Saudization, unemployment and hiring across regions, occupations and time means rebuilding the same tables by hand each quarter, and published series sometimes contain errors.

This project aims to:
- turn every GASTAT release into one validated, queryable warehouse that refreshes itself when a new quarter appears;
- give decision makers a bilingual view of Saudization, women's participation, unemployment, wages and regional concentration;
- forecast Saudi employment with a model chosen by backtest, not by assumption;
- read job ads for the skills and role families employers ask for, and state plainly what that small sample cannot show.

## Main features

- Automatic discovery and download of new GASTAT quarters, with SHA-256 manifest and reconciliation checks.
- SQLite star schema, 5 analytical views and 13 named SQL queries; Power BI CSV exports and build kit.
- Streamlit app with 7 pages in Arabic (RTL) and English, region picker, CSV export of the regional profile, live title classifier and an in-app SQL runner.
- Trend tests, bootstrap intervals and a 5-model forecast backtest.

## Key findings (2026Q2; GASTAT data re-aggregated by the author)

| Metric | Value |
|---|---|
| Workers on the job (social insurance + civil service) | **13.99 M** (+8.7% YoY) |
| Saudi workers | **3.17 M** (+7.0% YoY). Saudization **22.6%** |
| Women among Saudi workers | **40.6%**. Rising every quarter since 2017 (Kendall τ = 0.96; Theil-Sen slope +0.36 pp per quarter, 95% CI 0.32–0.38) |
| Saudi unemployment (LFS) | **6.5%** (−5.7 pp since 2021Q1). Female **9.6%**, male 4.8% |
| New participants in the quarter | 487,339. Saudis are 33.6% of them, above their 22.6% share of the stock |
| Regional concentration | Riyadh holds 52% of all workers. HHI rose from 2,545 (2021Q1) to 3,265 |
| Highest Saudization | Eastern Province 26.4%, Makkah 24.5%. Lowest: Hail 14.1% |
| Wages (LFS) | Saudi average 11,424 SAR vs non-Saudi 4,090 SAR (2.8×). The gap narrows with education (1.2–1.4× at bachelor's and above) |
| Professionals (ISCO 2) | 1.98 M workers, of whom 55.1% are Saudi |

Findings with caveats:
- **Unemployment and hiring by region.** Regions with higher Saudi unemployment show a slightly lower hiring rate (Spearman ρ = −0.29), but with only 13 regions the 95% bootstrap CI (−0.87 to 0.47) includes zero, so this is inconclusive.
- **Sector growth.** ICT grew +47% YoY, but this coincides with a large activity reclassification ("Other / not specified" +162%), so sector growth rates for 2025–2026 are flagged.
- **Postings sample (Saudi ads).** Engineering is the largest role family (27%). Data/AI/BI ads make up only 0.5% (95% CI 0.1–2.6%) of this one-week sample, so this is a weak signal. 10.9% of ads are nationals-only, against 8.4% in the UAE (Cohen's h = 0.09, negligible). Role mix differs between Saudi Arabia and the UAE (χ² = 52.2, dof = 13, p < 0.001, Cramér's V = 0.29).
- **Salary.** The postings source has no salary field, so 100% of ads carry no salary and disclosure cannot be measured from it. Official LFS wages are used for pay analysis instead.

## Statistical and modelling methods

- **Admin data are a full count, not a sample.** Group differences are therefore reported as ratios and effect sizes, not p-values. Inference is used only for trends, the 13-region cross-section and the postings sample.
- **Trends:** Mann-Kendall (Kendall τ against time) with Theil-Sen slopes and 95% CIs.
- **Regional association:** Spearman correlation with a bootstrap CI (5,000 resamples, seed 42).
- **Postings:** Wilson CIs, Cohen's h, and χ² with Cramér's V (small categories pooled; minimum expected count 5).
- **Forecasting Saudi workers 4 quarters ahead:**
  - five models: naive, seasonal naive, drift, trend + quarter dummies, and Holt;
  - a rolling-origin backtest with 17 origins and horizons 1–4 (65 forecasts per model).

  | Model | MAPE |
  |---|---|
  | drift (selected) | **1.71%** |
  | Holt | 1.94% |
  | naive | 4.21% |
  | trend + season | 4.23% |
  | seasonal naive | 7.33% |

  Intervals are empirical (10th–90th percentile of backtest errors). The backtest shows that drift tends to under-forecast, which the interval reflects.
- **NLP on postings:**
  - Skill extraction uses a synonym dictionary of 51 canonical skills in 15 categories, covering the skills field and job titles.
  - Role families come from an ordered bilingual (EN/AR) rule classifier with 17 families and a data/AI/BI flag.
  - Classifier scores, on hand-labelled titles:

    | Set | n | Accuracy | Macro-F1 |
    |---|---|---|---|
    | Blind test set, labelled before scoring | 80 | **71%** | **0.68** |
    | Majority-class baseline | 80 | 15% | – |
    | First rule set, development titles | 100 | 68% | 0.59 |
    | After error analysis, development titles (optimistic) | 100 | 92% | – |

    Errors are listed in `reports/metrics.json`.

## Architecture

```mermaid
flowchart LR
  A[stats.gov.sa public search pages] -->|discover quarters| B[sources.py<br/>download + SHA-256 manifest]
  H[Hugging Face postings CSV<br/>pinned revision] --> B
  B --> C[parse.py<br/>title-based table detection<br/>merged headers, label repair]
  C --> D[warehouse.py<br/>validate + SQLite star schema]
  S[skills.py<br/>skills + role families] --> D
  D --> E[sql/ views + named queries]
  D --> F[analysis.py<br/>KPIs, trend tests, forecast]
  D --> G[CSV exports → Power BI kit]
  E & F --> I[Streamlit app EN/AR]
  R[GitHub Actions monthly refresh] --> B
```

Each table is found by its **title text**, not by sheet number, because sheet numbering changes between quarters. This keeps parsing working across all 22 workbooks.

<!-- gallery:start -->
## Screenshots

Real captures of the running app at 1920 px width, taken with Playwright.

### English interface

<table>
<tr><td width="50%"><img src="assets/screenshots/en/01_overview.png" alt="Overview: workforce, Saudization, unemployment"><br><sub>Overview: workforce, Saudization, unemployment</sub></td><td width="50%"><img src="assets/screenshots/en/02_regions.png" alt="Regions: workforce and Saudization by region"><br><sub>Regions: workforce and Saudization by region</sub></td></tr>
<tr><td width="50%"><img src="assets/screenshots/en/03_occupations.png" alt="Occupations and economic activities"><br><sub>Occupations and economic activities</sub></td><td width="50%"><img src="assets/screenshots/en/04_wages.png" alt="Wages and pay gaps"><br><sub>Wages and pay gaps</sub></td></tr>
<tr><td width="50%"><img src="assets/screenshots/en/05_trends.png" alt="Quarterly trends and forecast"><br><sub>Quarterly trends and forecast</sub></td><td width="50%"><img src="assets/screenshots/en/06_skills.png" alt="Skills demand from the labelled job-postings sample"><br><sub>Skills demand from the labelled job-postings sample</sub></td></tr>
<tr><td width="50%"><img src="assets/screenshots/en/06_skills_classifier.png" alt="Role classifier applied to a typed job title"><br><sub>Role classifier applied to a typed job title</sub></td><td width="50%"><img src="assets/screenshots/en/07_data_sql.png" alt="Data sources, quality checks and SQL runner"><br><sub>Data sources, quality checks and SQL runner</sub></td></tr>
</table>

### Arabic interface (RTL)

<table>
<tr><td width="50%"><img src="assets/screenshots/ar/01_overview.png" alt="Overview: workforce, Saudization, unemployment"><br><sub>Overview: workforce, Saudization, unemployment</sub></td><td width="50%"><img src="assets/screenshots/ar/02_regions.png" alt="Regions: workforce and Saudization by region"><br><sub>Regions: workforce and Saudization by region</sub></td></tr>
<tr><td width="50%"><img src="assets/screenshots/ar/03_occupations.png" alt="Occupations and economic activities"><br><sub>Occupations and economic activities</sub></td><td width="50%"><img src="assets/screenshots/ar/04_wages.png" alt="Wages and pay gaps"><br><sub>Wages and pay gaps</sub></td></tr>
<tr><td width="50%"><img src="assets/screenshots/ar/05_trends.png" alt="Quarterly trends and forecast"><br><sub>Quarterly trends and forecast</sub></td><td width="50%"><img src="assets/screenshots/ar/06_skills.png" alt="Skills demand from the labelled job-postings sample"><br><sub>Skills demand from the labelled job-postings sample</sub></td></tr>
<tr><td width="50%"><img src="assets/screenshots/ar/06_skills_classifier.png" alt="Role classifier applied to a typed job title"><br><sub>Role classifier applied to a typed job title</sub></td><td width="50%"><img src="assets/screenshots/ar/07_data_sql.png" alt="Data sources, quality checks and SQL runner"><br><sub>Data sources, quality checks and SQL runner</sub></td></tr>
</table>

<p><img src="assets/screenshots/ar/mobile_home.png" width="260" alt="Mobile"><br><sub>Mobile view (Arabic)</sub></p>

<!-- gallery:end -->

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/run_pipeline.py          # build DB + metrics + exports from data/raw (offline)
streamlit run app/streamlit_app.py      # app (add ?lang=ar for Arabic)
python scripts/run_sql.py               # run all named SQL queries
python scripts/refresh_data.py          # check the website for new quarters, download, rebuild
pytest -q && ruff check .
```

No API keys are needed. `.env.example` lists the optional settings.

## Deployment

The app runs on Streamlit Community Cloud (free). Choose New app, then this repository, branch `main`, main file `app/streamlit_app.py`, and Python 3.12. On first start it builds the SQLite warehouse from the committed GASTAT workbooks in `data/raw/`. No secrets are needed.

## Tech stack

Python 3.12 · pandas · NumPy · SciPy · scikit-learn · SQLite (CTEs, window functions, views) · Streamlit · Plotly · openpyxl · pytest · ruff · GitHub Actions (CI and monthly refresh) · Power BI (build kit)

## Repository map

| Path | Contents |
|---|---|
| `src/saudijobs/` | `sources` (discovery and download), `parse`, `taxonomy` (EN/AR codes), `warehouse`, `skills` (NLP), `analysis` |
| `sql/` | `01_schema.sql` (star schema with keys and checks), `02_views.sql` (LAG, RANK and SUM OVER windows), `03_analysis.sql` (13 named queries with CTEs) |
| `dashboards/powerbi/` | DAX measures, Power Query M and the model/page design. **This is a build kit, not a .pbix** (see its README) |
| `app/` | Streamlit app with 7 pages: overview, regions, occupations & sectors, wages, trends & forecast, skills & postings, data & refresh |
| `reports/` | `metrics.json` (every number above) and figures |
| `data/` | raw files with manifest, processed exports, labels. See [data/README.md](data/README.md) for sources, licences, the dictionary and quality checks |
| `docs/` | [Arabic learning guide and interview Q&A](docs/GUIDE_AR.md) |

## Limitations

- **Coverage.** Register data cover workers in GOSI and civil-service records. Domestic workers and the informal sector are not included.
- **Breaks in the series.** There is a methodology change in 2023 and several LFS collection-mode changes.
- **Activity reclassification.** It affects sector growth in 2025–2026.
- **Postings.** The postings data are a one-week sample. They are useful as a skill signal, not as a measure of demand volume.
- **Role classifier.** It is rule-based, with 71% held-out accuracy, so family-level shares carry classification error.

## Licence and attribution

- **Code:** MIT.
- **Statistical data:** © General Authority for Statistics (GASTAT), reused under its use policy and modified as described in `data/README.md`. These are not official statistics.
- **Postings:** rowharbor/gulf-jobs-dubai-uae-saudi, CC BY 4.0.
- This is a personal portfolio project and is independent of any employer and of any other repository.

## Author

**Ahmed Aljabri**: Data Analytics · Business Intelligence · Artificial Intelligence

GitHub: [AAhmed339](https://github.com/AAhmed339) · Portfolio: [aahmed339.github.io](https://aahmed339.github.io)

