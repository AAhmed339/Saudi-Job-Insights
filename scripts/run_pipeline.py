"""Build the warehouse from cached raw files, validate, analyse, and export.

Outputs: data/processed/saudi_jobs.db, data/processed/powerbi/*.csv, reports/metrics.json,
reports/analysis.md, reports/figures/*.png.  Run scripts/refresh_data.py first to download sources.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from saudijobs import analysis as A  # noqa: E402
from saudijobs import config, parse, warehouse  # noqa: E402

GREEN, SAND, INK, CLAY = "#006C35", "#C8A96A", "#1F2A24", "#B5562C"


def export_powerbi(t: dict[str, pd.DataFrame], out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for name, df in t.items():
        df = df.copy()
        for c in [c for c in df.columns if c.endswith("_code")]:
            df = df[df[c] != "TOTAL"]
        df.to_csv(out / f"{name}.csv", index=False, encoding="utf-8-sig")
        names.append(name)
    return names


def figures(con: sqlite3.Connection, fc: pd.DataFrame, figdir: Path) -> None:
    figdir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
    nat = A.q(con, "SELECT * FROM v_national_quarter ORDER BY period")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(nat.period, nat.saudi_workers / 1e6, color=GREEN, lw=2, label="Saudi workers (actual)")
    ax.plot(fc.period, fc.forecast / 1e6, color=CLAY, lw=2, ls="--", label="Forecast (drift)")
    ax.fill_between(fc.period, fc.lower_80 / 1e6, fc.upper_80 / 1e6, color=CLAY, alpha=.15, label="80% empirical interval")
    ax.set_ylabel("Millions"); ax.set_title("Saudi workers in the labour-market register")
    ax.set_xticks(list(nat.period[::4]) + [fc.period.iloc[-1]]); ax.tick_params(axis="x", rotation=45); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(figdir / "saudi_workers_forecast.png", dpi=150); plt.close(fig)

    une = A.q(con, "SELECT period, sex, value FROM fact_unemployment_series WHERE nationality='Saudi'").pivot(index="period", columns="sex", values="value")
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for sex, col in (("Total", GREEN), ("Female", CLAY), ("Male", SAND)):
        ax.plot(une.index, une[sex], color=col, lw=2, label=sex)
    ax.set_ylabel("%"); ax.set_title("Saudi unemployment rate (LFS)"); ax.tick_params(axis="x", rotation=45); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(figdir / "saudi_unemployment.png", dpi=150); plt.close(fig)

    reg = A.q(con, "SELECT name_en, saudization_pct FROM v_region_quarter WHERE period=(SELECT MAX(period) FROM fact_insured_region) ORDER BY saudization_pct")
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.barh(reg.name_en, reg.saudization_pct, color=GREEN)
    ax.set_xlabel("% Saudi among workers"); ax.set_title("Saudization by region (latest quarter)")
    fig.tight_layout(); fig.savefig(figdir / "saudization_by_region.png", dpi=150); plt.close(fig)


def main() -> int:
    t, fails = warehouse.build()
    con = sqlite3.connect(config.DB_PATH)
    k = A.kpis(con)
    tr = A.trends(con)
    reg_df, reg = A.regional(con)
    wages = A.wage_gaps(con)
    post = A.postings(con)
    clf_dev = A.classifier_eval(config.ROOT / "data/labels/role_labels.csv")
    clf_test = A.classifier_eval(config.ROOT / "data/labels/role_labels_test.csv")
    fc, fc_info, bt = A.forecast(con)
    exported = export_powerbi(t, config.EXPORT_DIR)
    fc.to_csv(config.EXPORT_DIR / "forecast_saudi_workers.csv", index=False)
    reg_df.to_csv(config.EXPORT_DIR / "region_profile_latest.csv", index=False, encoding="utf-8-sig")
    figures(con, fc, config.FIGURES)

    metrics = {
        "data_quality": {"validation_failures": fails, "repairs": parse.REPAIRS,
                         "rows": {k2: int(len(v)) for k2, v in t.items()},
                         "periods_register": sorted(t["fact_insured_region"].period.unique().tolist())},
        "kpis": k, "trends": tr, "regional": reg,
        "wages_latest": wages.round(2).to_dict(orient="records"),
        "postings": post,
        "role_classifier": {"dev_set_v2_after_error_analysis": {x: clf_dev[x] for x in ("n", "accuracy", "macro_f1", "majority_baseline_accuracy")},
                            "blind_test_v2": {x: clf_test[x] for x in ("n", "accuracy", "macro_f1", "majority_baseline_accuracy")},
                            "dev_set_v1_initial_rules": {"n": 100, "accuracy": 0.68, "macro_f1": 0.588},
                            "test_errors": clf_test["errors"]},
        "forecast": {**fc_info, "values": fc.to_dict(orient="records")},
        "exports": exported,
    }
    (config.REPORTS / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({"validation_failures": fails, "repairs": len(parse.REPAIRS), "latest": k["period"],
                      "saudization_pct": k["saudization_pct"], "best_model": fc_info["best_model"]}, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
