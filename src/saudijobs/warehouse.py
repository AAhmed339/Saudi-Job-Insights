"""Build the SQLite star schema from cached raw files (GASTAT workbooks + postings sample).

Dimensions: dim_period, dim_region, dim_occupation, dim_activity, dim_skill.
Facts (grain in brackets):
  fact_insured_region / _occupation / _activity   [period x member x nationality x sex]  workers in register
  fact_new_region / _occupation                   [period x member x nationality x sex]  new participants
  fact_region_activity / fact_region_occupation   [period x region x member]             totals (cross-tabs)
  fact_insured_series                             [period x nationality x sex]           2017Q1 onward
  fact_unemployment_series                        [period x nationality x sex]           LFS rate, %
  fact_lfs_region                                 [period x region x nationality x sex x measure]
  fact_wage                                       [period x breakdown x member x nationality x sex]  SAR/month
  fact_posting, bridge_posting_skill               [posting], [posting x skill]
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

from . import config, parse, skills, taxonomy


def _periods(raw: Path, kind: str) -> list[tuple[str, Path]]:
    out = []
    for p in sorted(raw.glob(f"{kind}_20*.xlsx")):
        m = re.search(r"(20\d\dQ[1-4])", p.name)
        if m:
            out.append((m.group(1), p))
    return out


def _dim_period(periods: list[str]) -> pd.DataFrame:
    d = pd.DataFrame({"period": sorted(set(periods))})
    d["year"] = d.period.str[:4].astype(int)
    d["quarter"] = d.period.str[-1].astype(int)
    d["period_index"] = (d.year - 2017) * 4 + d.quarter
    d["period_start"] = pd.PeriodIndex(d.period, freq="Q").start_time.date
    return d


def _natsex(df: pd.DataFrame, key: str) -> pd.DataFrame:
    df = df[df.code.notna()].rename(columns={"code": key})
    # several source labels can map to one member (e.g. "Other occupation" + "Not specified" -> 0): sum them
    return df.groupby(["period", key, "nationality", "sex"], as_index=False, sort=False).value.sum()


def load_tables(raw: Path = config.RAW) -> dict[str, pd.DataFrame]:
    reg, lfs = _periods(raw, "register"), _periods(raw, "lfs")
    parts: dict[str, list[pd.DataFrame]] = {}
    for period, path in reg:
        for name, df in parse.parse_workbook(path, parse.REGISTER_SPECS, period).items():
            parts.setdefault(name, []).append(df)
    for period, path in lfs:
        for name, df in parse.parse_workbook(path, parse.LFS_SPECS, period).items():
            parts.setdefault(name, []).append(df)
    cat = {k: pd.concat(v, ignore_index=True) for k, v in parts.items()}
    t: dict[str, pd.DataFrame] = {}
    t["fact_insured_region"] = _natsex(cat["stock_region"], "region_code")
    t["fact_insured_occupation"] = _natsex(cat["stock_occupation"], "occupation_code")
    t["fact_insured_activity"] = _natsex(cat["stock_activity"], "activity_code")
    t["fact_new_region"] = _natsex(cat["new_region"], "region_code")
    t["fact_new_occupation"] = _natsex(cat["new_occupation"], "occupation_code")
    ra = cat["stock_region_activity"]
    t["fact_region_activity"] = ra[ra.activity_code.notna() & ra.region_code.notna()].groupby(["period", "region_code", "activity_code"], as_index=False, sort=False).value.sum()
    ro = cat["stock_region_occupation"]
    t["fact_region_occupation"] = ro[ro.region_code.notna() & ro.occupation_code.notna()].groupby(["period", "region_code", "occupation_code"], as_index=False, sort=False).value.sum()
    if reg:
        ser = parse.parse_time_series(reg[-1][1], parse.INSURED_SERIES)
        ser["source"] = "time_series_table"
        # quarters missing from the series sheet are filled from that quarter's published region-table total
        tot = t["fact_insured_region"]
        tot = tot[tot.region_code == "TOTAL"].drop(columns="region_code")
        fill = tot[~tot.period.isin(ser.period)].assign(source="region_table_total")
        for p in sorted(fill.period.unique()):
            parse.REPAIRS.append(f"insured series: {p} missing from time-series sheet, filled from region-table total")
        t["fact_insured_series"] = pd.concat([ser, fill], ignore_index=True).sort_values(["period", "nationality", "sex"])
    if lfs:
        t["fact_unemployment_series"] = parse.parse_time_series(lfs[-1][1], parse.UNEMPLOYMENT_SERIES)
        lr = []
        for name, measure in (("lfs_unemployment_region", "unemployment_rate"), ("lfs_participation_region", "participation_rate")):
            if name in cat:
                d = _natsex(cat[name], "region_code")
                d.insert(2, "measure", measure)
                lr.append(d)
        t["fact_lfs_region"] = pd.concat(lr, ignore_index=True)
        w = []
        for name, breakdown in (("lfs_wage_activity_group", "activity_group"), ("lfs_wage_education", "education")):
            if name in cat:
                d = cat[name].rename(columns={"label": "member"})
                d = d[d.member.notna()]
                d.insert(1, "breakdown", breakdown)
                w.append(d[["period", "breakdown", "member", "nationality", "sex", "value"]])
        t["fact_wage"] = pd.concat(w, ignore_index=True)
    post = sorted(raw.glob("postings_*.csv"))
    if post:
        p, b = skills.prepare_postings(pd.read_csv(post[-1]))
        t["fact_posting"], t["bridge_posting_skill"] = p, b[["posting_id", "skill"]]
        t["dim_skill"] = pd.DataFrame(sorted(skills.SKILL_CATEGORY.items()), columns=["skill", "category"])
    for k in [k for k in t if k.startswith("fact_") and k != "fact_posting"]:
        t[k] = t[k].drop_duplicates()
    periods = [p for k, v in t.items() if "period" in v.columns for p in v.period.unique()]
    t["dim_period"] = _dim_period(periods)
    t["dim_region"] = pd.DataFrame([(k, *v) for k, v in taxonomy.REGIONS.items()], columns=["region_code", "name_en", "name_ar"])
    t["dim_occupation"] = pd.DataFrame([(k, *v) for k, v in taxonomy.OCCUPATIONS.items()], columns=["occupation_code", "name_en", "name_ar"])
    t["dim_activity"] = pd.DataFrame([(k, *v) for k, v in taxonomy.ACTIVITIES.items()], columns=["activity_code", "name_en", "name_ar"])
    return t


def validate(t: dict[str, pd.DataFrame], tol: float = 0.5) -> list[str]:
    """Reconciliation checks; returns a list of failures (empty = pass)."""
    fails = []
    for name in ("fact_insured_region", "fact_insured_occupation", "fact_insured_activity", "fact_new_region", "fact_new_occupation"):
        d = t[name]
        key = d.columns[1]
        g = d.pivot_table(index=["period", key, "sex"], columns="nationality", values="value", aggfunc="sum")
        if {"Saudi", "Non-Saudi", "Total"} <= set(g.columns):
            bad = (g.Saudi + g["Non-Saudi"] - g.Total).abs().dropna()
            if (bad > tol).any():
                fails.append(f"{name}: Saudi+Non-Saudi != Total in {int((bad > tol).sum())} rows")
        g = d.pivot_table(index=["period", key, "nationality"], columns="sex", values="value", aggfunc="sum")
        if {"Male", "Female", "Total"} <= set(g.columns):
            bad = (g.Male + g.Female - g.Total).abs().dropna()
            if (bad > tol).any():
                fails.append(f"{name}: Male+Female != Total in {int((bad > tol).sum())} rows")
        if (d.value < 0).any():
            fails.append(f"{name}: negative values")
        members, total = d[d[key] != "TOTAL"], d[d[key] == "TOTAL"]
        if len(total):
            g = members.groupby(["period", "nationality", "sex"]).value.sum()
            pub = total.set_index(["period", "nationality", "sex"]).value
            rel = ((g - pub).abs() / pub.where(pub > 0)).dropna()
            if (rel > 0.001).any():
                fails.append(f"{name}: members do not sum to published total in {int((rel > 0.001).sum())} rows")
    # each breakdown gives the same national total
    tot = {}
    for name in ("fact_insured_region", "fact_insured_occupation", "fact_insured_activity"):
        d = t[name]
        d = d[d[d.columns[1]] != "TOTAL"]
        tot[name] = d[(d.nationality == "Total") & (d.sex == "Total")].groupby("period").value.sum()
    a, b, c = tot.values()
    for x, y, label in ((a, b, "region vs occupation"), (a, c, "region vs activity")):
        rel = ((x - y).abs() / x).dropna()
        if (rel > 0.005).any():
            fails.append(f"totals differ ({label}) in {list(rel[rel > 0.005].index)}")
    s = t.get("fact_insured_series")
    if s is not None and len(s):
        ts = s[(s.nationality == "Total") & (s.sex == "Total")].set_index("period").value
        common = ts.index.intersection(a.index)
        rel = ((ts[common] - a[common]).abs() / a[common])
        if (rel > 0.005).any():
            fails.append(f"time series differs from region totals in {list(rel[rel > 0.005].index)}")
    return fails


def write_sqlite(t: dict[str, pd.DataFrame], db: Path = config.DB_PATH) -> Path:
    db.parent.mkdir(parents=True, exist_ok=True)
    if db.exists():
        db.unlink()
    schema = (config.ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8")
    views = (config.ROOT / "sql" / "02_views.sql").read_text(encoding="utf-8")
    with sqlite3.connect(db) as con:
        con.executescript(schema)
        order = sorted(t, key=lambda k: (0 if k.startswith("dim_") else 2 if k.startswith("bridge_") else 1, k))
        for name in order:
            df = t[name].copy()
            for c in [c for c in df.columns if c.endswith("_code")]:
                df = df[df[c] != "TOTAL"]  # published totals are used for validation, not stored
            for c in df.columns:
                if df[c].dtype == bool:
                    df[c] = df[c].astype(int)
            try:
                df.to_sql(name, con, if_exists="append", index=False)
            except sqlite3.IntegrityError as e:
                raise sqlite3.IntegrityError(f"{name}: {e}") from e
        con.executescript(views)
    return db


def build(raw: Path = config.RAW, db: Path = config.DB_PATH) -> tuple[dict[str, pd.DataFrame], list[str]]:
    t = load_tables(raw)
    fails = validate(t)
    write_sqlite(t, db)
    return t, fails
