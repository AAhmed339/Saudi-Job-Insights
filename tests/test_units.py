import numpy as np
import openpyxl
import pandas as pd
import pytest

from saudijobs import analysis, parse, skills, sources, taxonomy


def test_taxonomy_matching():
    assert taxonomy.region_code("Riyadh") == "RIY"
    assert taxonomy.region_code("Eastern Region") == "EAS"
    assert taxonomy.region_code("Al-Jouf") == "JOU"
    assert taxonomy.occupation_code("Professionals") == "2"
    assert taxonomy.activity_code("Information and communication") == "J"
    assert taxonomy.activity_code("Other activities") == "Z"


def test_period_and_title_classification():
    assert sources.period_from_title("Register-based Labour Market Statistics- Q1, 2021") == "2021Q1"
    assert sources.period_from_title("Labor Market Statistics Q2 2026") == "2026Q2"
    assert sources.classify_title("Register-based Labour Market Statistics- Q1, 2021") == "register"
    assert sources.classify_title("Labor Market Statistics Q2 2026") == "lfs"


def test_get_rejects_non_https():
    with pytest.raises(ValueError):
        sources._get("http://example.com")


def _workbook(tmp_path, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    p = tmp_path / "t.xlsx"
    wb.save(p)
    return p


def test_time_series_repairs_mislabelled_rows(tmp_path):
    parse.REPAIRS.clear()
    rows = [["Participants on the job in social insurance by nationality, sex - time series"],
            ["Year", "Saudi", None, None],
            [None, "Male", "Female", "Total"],
            ["2024 Q4", 1, 1, 2], ["2025 Q1** ", 2, 2, 4], ["2024 Q2", 3, 3, 6], ["2025 Q3", 4, 4, 8],
            ["* note 2025 Q1 : method change", None, None, None]]
    df = parse.parse_time_series(_workbook(tmp_path, rows))
    assert sorted(df.period.unique()) == ["2024Q4", "2025Q1", "2025Q2", "2025Q3"]
    assert len(parse.REPAIRS) == 1


def test_role_family_and_skills():
    assert skills.role_family("Senior Data Analyst") == "Data & BI"
    assert skills.role_family("Machine Learning Engineer") == "AI & Machine Learning"
    assert skills.role_family("Data Center Director") == "Software & IT"
    assert skills.role_family("Staff Nurse") == "Healthcare"
    assert skills.role_family("محاسب أول") == "Finance & Accounting"
    assert skills.role_family("xyz") == "Other"
    assert skills.extract_skills("MS Excel; PySpark; T-SQL; unknown tool", "Power BI Developer") == ["Excel", "Spark", "SQL", "Power BI"]
    assert skills.city_region("Al-Qassim") == "QAS" and skills.city_region("Dubai") is None


def test_prepare_postings_flags():
    df = pd.DataFrame({"company": ["a", "b"], "title": ["Data Analyst", "Chef"], "city": ["Riyadh", "Dubai"],
                       "country": ["Saudi Arabia", "United Arab Emirates"], "seniority": [None, None],
                       "experienceYearsMin": [3, None], "department": [None, None], "employmentType": [None, None],
                       "workArrangement": [None, None], "nationalsOnly": [True, False], "skills": ["SQL; Python", None],
                       "datePosted": ["2026-12-01", "2026-12-02"], "url": ["u1", "u2"]})
    p, b = skills.prepare_postings(df)
    assert p.is_data_ai_bi.tolist() == [True, False]
    assert p.region_code.tolist()[0] == "RIY"
    assert not p.has_salary.any()
    assert set(b[b.posting_id == 1].skill) == {"SQL", "Python"}


def test_wilson_and_effect_sizes():
    p, lo, hi = analysis.wilson(1, 210)
    assert lo < p < hi and lo > 0
    assert analysis.cohens_h(0.5, 0.5) == 0
    v, *_ = analysis.cramers_v(np.array([[10, 10], [10, 10]]))
    assert v == pytest.approx(0, abs=1e-9)


def test_trend_test_detects_monotonic_trend():
    y = pd.Series(np.arange(20) * 0.5 + 1, index=[f"p{i}" for i in range(20)])
    r = analysis.trend_test(y)
    assert r["kendall_tau"] == 1 and r["theil_sen_slope_per_quarter"] == pytest.approx(0.5)


def test_forecast_models_and_backtest():
    y = np.arange(1, 31, dtype=float) * 10
    for name, f in analysis.MODELS.items():
        assert len(f(y, 4)) == 4, name
    bt = analysis.backtest(y, 4, first_origin=20)
    assert bt.groupby("model").ape.mean()["drift"] == pytest.approx(0, abs=1e-9)
