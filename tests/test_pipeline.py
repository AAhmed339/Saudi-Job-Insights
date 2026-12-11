import importlib.util
import sqlite3
from pathlib import Path

import pandas as pd

from saudijobs import analysis, config


def _named_queries():
    spec = importlib.util.spec_from_file_location("run_sql", Path(config.ROOT) / "scripts" / "run_sql.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.named_queries()


def test_reconciliation_passes(built_db):
    _, tables, fails = built_db
    assert fails == []
    assert tables["fact_insured_region"].period.nunique() >= 20


def test_star_schema_integrity(built_db):
    db, _, _ = built_db
    con = sqlite3.connect(db)
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    tot = con.execute("SELECT COUNT(*) FROM fact_insured_region WHERE region_code='TOTAL'").fetchone()[0]
    assert tot == 0
    # series and region tables agree for the latest quarter
    a = con.execute("SELECT workers FROM v_national_quarter ORDER BY period DESC LIMIT 1").fetchone()[0]
    b = con.execute("""SELECT SUM(value) FROM fact_insured_region WHERE nationality='Total' AND sex='Total'
                       AND period=(SELECT MAX(period) FROM fact_insured_region)""").fetchone()[0]
    assert abs(a - b) / b < 0.005


def test_all_named_sql_queries_run(built_db):
    db, _, _ = built_db
    con = sqlite3.connect(db)
    for name, sql in _named_queries().items():
        df = pd.read_sql_query(sql, con)
        assert len(df) > 0, name


def test_kpis_are_consistent(built_db):
    db, _, _ = built_db
    con = sqlite3.connect(db)
    k = analysis.kpis(con)
    assert 0 < k["saudization_pct"] < 100
    assert abs(k["saudi_workers"] / k["workers"] * 100 - k["saudization_pct"]) < 0.01
    assert 0 < k["saudi_unemployment_pct"] < 30
    fc, info, _ = analysis.forecast(con)
    assert len(fc) == 4 and info["best_model"] in analysis.MODELS
