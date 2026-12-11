"""KPIs, statistics and forecasting on the warehouse.

Register data are full administrative counts, not samples, so differences between groups are
reported as effect sizes / ratios rather than significance tests. Inference is used where a
sample is involved (job-postings sample, small cross-section of 13 regions) or for trends.
"""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from . import config


def q(con: sqlite3.Connection, sql: str, params: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, con, params=params)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, c - h), min(1.0, c + h)


def cohens_h(p1: float, p2: float) -> float:
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))


def cramers_v(table: np.ndarray) -> tuple[float, float, float, int]:
    chi2, p, dof, _ = stats.chi2_contingency(table)
    n = table.sum()
    v = math.sqrt(chi2 / (n * (min(table.shape) - 1)))
    return v, chi2, p, dof


# ---------------------------------------------------------------- KPIs
def kpis(con: sqlite3.Connection) -> dict:
    nat = q(con, "SELECT * FROM v_national_quarter ORDER BY period")
    last = nat.iloc[-1]
    une = q(con, "SELECT period, nationality, sex, value FROM fact_unemployment_series")
    u = une.pivot_table(index="period", columns=["nationality", "sex"], values="value").sort_index()
    new = q(con, """SELECT period, SUM(CASE WHEN nationality='Total' THEN value END) AS new_total,
                           SUM(CASE WHEN nationality='Saudi' THEN value END) AS new_saudi
                    FROM fact_new_region WHERE sex='Total' GROUP BY period ORDER BY period""")
    nl = new.iloc[-1]
    ict = q(con, "SELECT period, workers, saudization_pct, yoy_growth_pct FROM v_activity_quarter WHERE activity_code='J' ORDER BY period").iloc[-1]
    prof = q(con, """SELECT period, SUM(CASE WHEN nationality='Total' THEN value END) AS workers,
                            SUM(CASE WHEN nationality='Saudi' THEN value END) AS saudi
                     FROM fact_insured_occupation WHERE occupation_code='2' AND sex='Total' GROUP BY period ORDER BY period""").iloc[-1]
    wage = q(con, """SELECT nationality, value FROM fact_wage WHERE breakdown='education' AND member='Total' AND sex='Total'
                     AND period=(SELECT MAX(period) FROM fact_wage)""").set_index("nationality").value
    hhi = q(con, "SELECT period, SUM(share_of_national_pct*share_of_national_pct) AS hhi FROM v_region_quarter GROUP BY period ORDER BY period").iloc[-1]
    return {
        "period": last.period,
        "workers": int(last.workers), "saudi_workers": int(last.saudi_workers),
        "saudization_pct": round(float(last.saudization_pct), 2),
        "female_share_of_saudi_workers_pct": round(float(last.female_share_of_saudis_pct), 2),
        "workers_yoy_pct": round(float(last.yoy_growth_pct), 2), "saudi_workers_yoy_pct": round(float(last.saudi_yoy_growth_pct), 2),
        "saudi_unemployment_pct": round(float(u[("Saudi", "Total")].iloc[-1]), 2),
        "saudi_female_unemployment_pct": round(float(u[("Saudi", "Female")].iloc[-1]), 2),
        "saudi_male_unemployment_pct": round(float(u[("Saudi", "Male")].iloc[-1]), 2),
        "saudi_unemployment_change_pp_since_2021Q1": round(float(u[("Saudi", "Total")].iloc[-1] - u[("Saudi", "Total")].iloc[0]), 2),
        "new_participants": int(nl.new_total), "new_participants_period": nl.period,
        "saudi_share_of_new_participants_pct": round(100 * nl.new_saudi / nl.new_total, 2),
        "hiring_rate_pct": round(100 * nl.new_total / float(nat.set_index("period").workers.get(nl.period, np.nan)), 2),
        "ict_sector_workers": int(ict.workers), "ict_sector_yoy_pct": round(float(ict.yoy_growth_pct), 2),
        "ict_sector_saudization_pct": round(float(ict.saudization_pct), 2),
        "professionals": int(prof.workers), "professionals_saudization_pct": round(100 * prof.saudi / prof.workers, 2),
        "avg_wage_saudi_sar": round(float(wage.get("Saudi", np.nan))), "avg_wage_non_saudi_sar": round(float(wage.get("Non-Saudi", np.nan))),
        "avg_wage_ratio_saudi_to_non_saudi": round(float(wage.get("Saudi", np.nan) / wage.get("Non-Saudi", np.nan)), 2),
        "regional_concentration_hhi": round(float(hhi.hhi)),
    }


# ---------------------------------------------------------------- trends
def trend_test(y: pd.Series) -> dict:
    """Mann-Kendall-style test (Kendall tau vs time) and Theil-Sen slope with 95% CI, per quarter."""
    y = y.dropna()
    t = np.arange(len(y))
    tau, p = stats.kendalltau(t, y.values)
    slope, intercept, lo, hi = stats.theilslopes(y.values, t, 0.95)
    return {"n": int(len(y)), "start": y.index[0], "end": y.index[-1], "kendall_tau": round(float(tau), 3), "p_value": float(f"{p:.3g}"),
            "theil_sen_slope_per_quarter": round(float(slope), 4), "slope_ci95": [round(float(lo), 4), round(float(hi), 4)]}


def trends(con: sqlite3.Connection) -> dict:
    nat = q(con, "SELECT period, saudization_pct, female_share_of_saudis_pct FROM v_national_quarter ORDER BY period").set_index("period")
    une = q(con, "SELECT period, sex, value FROM fact_unemployment_series WHERE nationality='Saudi'").pivot(index="period", columns="sex", values="value").sort_index()
    return {
        "saudization_pct": trend_test(nat.saudization_pct),
        "female_share_of_saudi_workers_pct": trend_test(nat.female_share_of_saudis_pct),
        "saudi_unemployment_pct": trend_test(une.Total),
        "saudi_female_unemployment_pct": trend_test(une.Female),
    }


# ---------------------------------------------------------------- regions
def regional(con: sqlite3.Connection, n_boot: int = 5000) -> tuple[pd.DataFrame, dict]:
    hire = q(con, """WITH last4 AS (SELECT DISTINCT period FROM fact_new_region ORDER BY period DESC LIMIT 4)
                     SELECT region_code, AVG(hiring_rate_pct) AS hiring_rate_pct, AVG(saudi_share_of_new_pct) AS saudi_share_of_new_pct
                     FROM v_region_hiring WHERE period IN (SELECT period FROM last4) GROUP BY region_code""")
    une = q(con, """SELECT region_code, value AS saudi_unemployment_pct FROM fact_lfs_region
                    WHERE measure='unemployment_rate' AND nationality='Saudi' AND sex='Total'
                    AND period=(SELECT MAX(period) FROM fact_lfs_region)""")
    reg = q(con, "SELECT region_code, name_en, name_ar, workers, saudization_pct, female_pct FROM v_region_quarter WHERE period=(SELECT MAX(period) FROM fact_insured_region)")
    df = reg.merge(hire, on="region_code").merge(une, on="region_code")
    x, y = df.saudi_unemployment_pct.values, df.hiring_rate_pct.values
    rho, p = stats.spearmanr(x, y)
    rng = np.random.default_rng(config.SEED)
    boots = []
    for _ in range(n_boot):
        i = rng.integers(0, len(x), len(x))
        if len(set(i)) > 2:
            r = stats.spearmanr(x[i], y[i])[0]
            if not np.isnan(r):
                boots.append(r)
    rho2, p2 = stats.spearmanr(df.saudi_unemployment_pct, df.saudization_pct)
    res = {
        "n_regions": int(len(df)),
        "spearman_unemployment_vs_hiring_rate": {"rho": round(float(rho), 3), "p_value": round(float(p), 3),
                                                 "bootstrap_ci95": [round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3)]},
        "spearman_unemployment_vs_saudization": {"rho": round(float(rho2), 3), "p_value": round(float(p2), 3)},
        "note": "13 regions only: wide intervals, descriptive association, not causal.",
    }
    return df.sort_values("workers", ascending=False), res


def wage_gaps(con: sqlite3.Connection) -> pd.DataFrame:
    w = q(con, """SELECT breakdown, member, nationality, sex, value FROM fact_wage
                  WHERE period=(SELECT MAX(period) FROM fact_wage)""")
    t = w[w.sex == "Total"].pivot_table(index=["breakdown", "member"], columns="nationality", values="value").reset_index()
    t["saudi_to_non_saudi_ratio"] = (t["Saudi"] / t["Non-Saudi"]).round(2)
    s = w[(w.nationality == "Saudi")].pivot_table(index=["breakdown", "member"], columns="sex", values="value").reset_index()
    s["saudi_female_to_male_ratio"] = (s["Female"] / s["Male"]).round(2)
    return t.merge(s[["breakdown", "member", "saudi_female_to_male_ratio"]], on=["breakdown", "member"], how="left")


# ---------------------------------------------------------------- postings
def postings(con: sqlite3.Connection) -> dict:
    p = q(con, "SELECT * FROM fact_posting")
    sa = p[p.country == "Saudi Arabia"]
    ae = p[p.country.isin(["United Arab Emirates", "UAE"])]
    out = {"n_total": int(len(p)), "n_saudi": int(len(sa)), "n_uae": int(len(ae)),
           "date_range": [str(p.date_posted.min()), str(p.date_posted.max())],
           "countries": p.country.value_counts().to_dict()}
    k = int(sa.is_data_ai_bi.sum())
    pr, lo, hi = wilson(k, len(sa))
    out["saudi_data_ai_bi_share"] = {"k": k, "n": int(len(sa)), "p": round(pr, 4), "wilson_ci95": [round(lo, 4), round(hi, 4)]}
    ks, ka = int(sa.nationals_only.sum()), int(ae.nationals_only.sum())
    ps, ps_lo, ps_hi = wilson(ks, len(sa))
    pa, pa_lo, pa_hi = wilson(ka, len(ae))
    out["nationals_only_share"] = {"saudi": {"k": ks, "n": int(len(sa)), "p": round(ps, 4), "ci95": [round(ps_lo, 4), round(ps_hi, 4)]},
                                   "uae": {"k": ka, "n": int(len(ae)), "p": round(pa, 4), "ci95": [round(pa_lo, 4), round(pa_hi, 4)]},
                                   "cohens_h": round(cohens_h(ps, pa), 3)}
    both = pd.concat([sa.assign(c="SA"), ae.assign(c="AE")])
    top = both.role_family.value_counts()
    keep = top[top >= 15].index
    both["rf"] = both.role_family.where(both.role_family.isin(keep), "Other (pooled)")
    tab = pd.crosstab(both.rf, both.c)
    v, chi2, pv, dof = cramers_v(tab.values)
    out["role_mix_saudi_vs_uae"] = {"chi2": round(chi2, 2), "dof": int(dof), "p_value": float(f"{pv:.3g}"), "cramers_v": round(v, 3),
                                    "min_expected": round(float(stats.contingency.expected_freq(tab.values).min()), 1)}
    out["field_completeness_saudi"] = {"skills_field": round(float(sa.has_skills_field.mean()), 3),
                                       "experience_min": round(float(sa.experience_min.notna().mean()), 3),
                                       "salary": 0.0, "region_mapped": round(float(sa.region_code.notna().mean()), 3)}
    out["pct_without_salary"] = {"value": 100.0, "note": "The source schema has no salary field; disclosure cannot be measured from this sample. Official LFS wages are used instead."}
    exp = sa.experience_min.dropna()
    out["saudi_experience_min_years"] = {"n": int(len(exp)), "median": float(exp.median()), "iqr": [float(exp.quantile(.25)), float(exp.quantile(.75))]}
    return out


def classifier_eval(labels_path: Path) -> dict:
    from sklearn.metrics import accuracy_score, classification_report, f1_score

    from .skills import role_family
    lab = pd.read_csv(labels_path)
    pred = lab.title.map(role_family)
    maj = lab.label.value_counts().index[0]
    rep = classification_report(lab.label, pred, output_dict=True, zero_division=0)
    return {"n": int(len(lab)), "accuracy": round(accuracy_score(lab.label, pred), 3),
            "macro_f1": round(f1_score(lab.label, pred, average="macro", zero_division=0), 3),
            "majority_baseline_accuracy": round(float((lab.label == maj).mean()), 3),
            "per_class": {k: {m: round(v[m], 3) for m in ("precision", "recall", "f1-score", "support")}
                          for k, v in rep.items() if isinstance(v, dict) and k not in ("macro avg", "weighted avg")},
            "errors": [{"title": ti, "label": lb, "pred": p} for ti, lb, p in zip(lab.title, lab.label, pred) if lb != p]}


# ---------------------------------------------------------------- forecasting
def _seasonal_naive(y, h):
    return np.array([y[len(y) - 4 + (i % 4)] for i in range(h)])


def _drift(y, h):
    slope = (y[-1] - y[0]) / (len(y) - 1)
    return y[-1] + slope * np.arange(1, h + 1)


def _trend_season(y, h, window=16):
    yy = y[-window:]
    n = len(yy)
    t = np.arange(n)
    qd = np.eye(4)[(np.arange(len(y)) % 4)[-window:]]
    X = np.column_stack([t, qd])
    beta = np.linalg.lstsq(X, yy, rcond=None)[0]
    tf = np.arange(n, n + h)
    qf = np.eye(4)[(np.arange(len(y), len(y) + h) % 4)]
    return np.column_stack([tf, qf]) @ beta


def _holt(y, h, alphas=np.linspace(0.1, 0.9, 9), betas=np.linspace(0.05, 0.5, 10)):
    best = None
    for a in alphas:
        for b in betas:
            lvl, tr, sse = y[0], y[1] - y[0], 0.0
            for v in y[1:]:
                f = lvl + tr
                sse += (v - f) ** 2
                nl = a * v + (1 - a) * (lvl + tr)
                tr = b * (nl - lvl) + (1 - b) * tr
                lvl = nl
            if best is None or sse < best[0]:
                best = (sse, lvl, tr)
    _, lvl, tr = best
    return lvl + tr * np.arange(1, h + 1)


MODELS = {"naive": lambda y, h: np.repeat(y[-1], h), "seasonal_naive": _seasonal_naive, "drift": _drift,
          "trend_season_16q": _trend_season, "holt": _holt}


def backtest(y: np.ndarray, h: int = 4, first_origin: int = 20) -> pd.DataFrame:
    rows = []
    for origin in range(first_origin, len(y) - 1):
        hh = min(h, len(y) - origin)
        for name, f in MODELS.items():
            fc = f(y[:origin], hh)
            for i in range(hh):
                rows.append((name, origin, i + 1, y[origin + i], fc[i]))
    bt = pd.DataFrame(rows, columns=["model", "origin", "h", "actual", "forecast"])
    bt["ape"] = (bt.forecast - bt.actual).abs() / bt.actual * 100
    bt["pe"] = (bt.actual - bt.forecast) / bt.forecast
    return bt


def forecast(con: sqlite3.Connection, h: int = 4) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    s = q(con, "SELECT period, value FROM fact_insured_series WHERE nationality='Saudi' AND sex='Total' ORDER BY period")
    y = s.value.values.astype(float)
    bt = backtest(y, h)
    mape = bt.groupby("model").ape.mean().sort_values()
    by_h = bt.pivot_table(index="model", columns="h", values="ape").round(2)
    best = mape.index[0]
    fc = MODELS[best](y, h)
    periods = pd.period_range(pd.Period(s.period.iloc[-1], "Q") + 1, periods=h, freq="Q").astype(str)
    lo, hi = [], []
    for i in range(1, h + 1):
        pe = bt[(bt.model == best) & (bt.h == i)].pe
        lo.append(fc[i - 1] * (1 + pe.quantile(0.1)))
        hi.append(fc[i - 1] * (1 + pe.quantile(0.9)))
    out = pd.DataFrame({"period": periods, "forecast": fc.round(), "lower_80": np.round(lo), "upper_80": np.round(hi)})
    info = {"series": "Saudi workers in register (insured series)", "n_obs": int(len(y)), "first": s.period.iloc[0], "last": s.period.iloc[-1],
            "backtest": f"rolling origin from observation 21, horizons 1-{h}", "n_backtest_forecasts": int(len(bt) // len(MODELS)),
            "mape_by_model": mape.round(3).to_dict(), "mape_by_model_h": {m: by_h.loc[m].to_dict() for m in by_h.index},
            "best_model": best, "interval": "empirical 10th-90th percentile of backtest percentage errors at each horizon",
            "caveat": "2023 methodology change (subscriptions -> subscribers) and policy shocks are not modelled."}
    return out, info, bt
