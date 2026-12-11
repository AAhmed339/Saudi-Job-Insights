"""Parse GASTAT labour-market workbooks into tidy (long) tables.

Tables are located by their **title text**, not by sheet number (numbering changed over the
years), and column meaning (nationality x sex) is read from the header cells, because some
years order the columns sex-first and others nationality-first.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import pandas as pd

from .taxonomy import dimension_code

log = logging.getLogger(__name__)

NAT = {"saudi": "Saudi", "non saudi": "Non-Saudi", "non-saudi": "Non-Saudi", "total": "Total"}
SEX = {"male": "Male", "female": "Female", "males": "Male", "females": "Female", "total": "Total"}


@dataclass(frozen=True)
class Spec:
    table: str  # output table name
    pattern: str  # regex on the normalised title
    kind: str  # natsex (rows = dimension, cols = nationality x sex) | crosstab (rows x cols dimensions)
    row_dim: str
    col_dim: str | None = None


REGISTER_SPECS = [
    Spec("stock_region", r"^participants on the job .*social insurance by (nationality,? sex|sex,? nationality) and admin", "natsex", "region"),
    Spec("stock_occupation", r"^participants on the job .*social insurance by (nationality,? sex|sex,? nationality) and main groups? of occup", "natsex", "occupation"),
    Spec("stock_activity", r"^participants on the job .*social insurance by (nationality,? sex|sex,? nationality) and (main )?(groups? of )?economic activ", "natsex", "activity"),
    Spec("stock_region_activity", r"^participants on the job .*social insurance by administrative region and (main )?(groups? of )?economic activ", "crosstab", "activity", "region"),
    Spec("stock_region_occupation", r"^participants on the job .*social insurance by administrative region and main groups? of occup", "crosstab", "region", "occupation"),
    Spec("new_occupation", r"^new participants .*social insurance by (nationality,? sex|sex,? nationality) and main groups? of occup", "natsex", "occupation"),
    Spec("new_region", r"^new participants .*social insurance by (nationality,? sex|sex,? nationality) and admin", "natsex", "region"),
]
LFS_SPECS = [
    Spec("lfs_wage_activity_group", r"^average monthly wages per paid employee .*by nationality,? sex,? and group of main", "natsex", "activity_group"),
    Spec("lfs_wage_education", r"^average monthly wages per paid employee .*by nationality,? sex,? and educational", "natsex", "education"),
    Spec("lfs_unemployment_region", r"^unemployment rate by nationality,? sex,? and administrative region", "natsex", "region"),
    Spec("lfs_participation_region", r"^labou?r force participation rate by nationality,? sex,? and administrative region", "natsex", "region"),
]


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").replace("\xa0", " ")).strip().lower()


def _grid(ws, max_rows: int = 120) -> list[list]:
    return [list(r) for r in ws.iter_rows(max_row=max_rows, values_only=True)]


def sheet_title(grid: list[list]) -> str:
    for row in grid[:8]:
        for c in row[:4]:
            t = norm(c)
            if len(t) > 35 and not t.startswith(("administrative registers", "register-based", "labor market statistics,",
                                                    "labour market statistics,", "administrative records data")):
                return t
    return ""


def _is_num(v) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def _first_data_row(grid: list[list]) -> int | None:
    for i, row in enumerate(grid):
        if row and isinstance(row[0], str) and row[0].strip() and sum(_is_num(v) for v in row[1:]) >= 2:
            return i
    return None


def _header_labels(grid: list[list], start: int, ncols: int) -> list[list[str]]:
    """Header text per column, top to bottom, with horizontally merged cells forward-filled."""
    rows = []
    for r in range(max(0, start - 4), start):
        row, last = [], ""
        for c in range(ncols):
            v = grid[r][c] if c < len(grid[r]) else None
            if v is not None and str(v).strip():
                last = norm(v)
            row.append(last if c > 0 else "")
        rows.append(row)
    return [[rows[k][c] for k in range(len(rows))] for c in range(ncols)]


def parse_natsex(grid: list[list], dim: str) -> pd.DataFrame:
    start = _first_data_row(grid)
    if start is None:
        return pd.DataFrame()
    ncols = max(len(r) for r in grid)
    heads = _header_labels(grid, start, ncols)
    colmap = {}
    for c in range(1, ncols):
        nat = next((NAT[h] for h in reversed(heads[c]) if h in NAT and h != "total" or h in ("saudi", "non saudi", "non-saudi")), None)
        sex = next((SEX[h] for h in heads[c] if h in ("male", "female", "males", "females")), None)
        tokens = heads[c]
        if nat is None and "total" in tokens:
            nat = "Total"
        if sex is None and tokens and tokens[-1] == "total":
            sex = "Total"
        if nat and sex:
            colmap[c] = (nat, sex)
    out = []
    for row in grid[start:]:
        label = row[0]
        if not isinstance(label, str) or not label.strip() or norm(label).startswith(("source", "*")):
            if out:
                break
            continue
        code = dimension_code(dim, label) if not norm(label).startswith("total") else "TOTAL"
        if code is None:
            continue
        for c, (nat, sex) in colmap.items():
            v = row[c] if c < len(row) else None
            if _is_num(v):
                out.append((code, label.strip(), nat, sex, float(v)))
    return pd.DataFrame(out, columns=["code", "label", "nationality", "sex", "value"])


def parse_crosstab(grid: list[list], row_dim: str, col_dim: str) -> pd.DataFrame:
    start = _first_data_row(grid)
    if start is None:
        return pd.DataFrame()
    head = grid[start - 1]
    cols = {c: dimension_code(col_dim, h) for c, h in enumerate(head) if c > 0 and isinstance(h, str)}
    cols = {c: (v if v else ("TOTAL" if norm(head[c]).startswith("total") else None)) for c, v in cols.items()}
    out = []
    for row in grid[start:]:
        label = row[0]
        if not isinstance(label, str) or not label.strip():
            continue
        if norm(label).startswith(("source", "*", "data pulled", "the saudi classification")):
            break
        rcode = "TOTAL" if norm(label).startswith("total") else dimension_code(row_dim, label)
        if rcode is None:
            continue
        for c, ccode in cols.items():
            if ccode and c < len(row) and _is_num(row[c]):
                out.append((rcode, ccode, float(row[c])))
    return pd.DataFrame(out, columns=[f"{row_dim}_code", f"{col_dim}_code", "value"])


def parse_workbook(path: Path, specs: list[Spec], period: str) -> dict[str, pd.DataFrame]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    found: dict[str, pd.DataFrame] = {}
    for ws in wb.worksheets:
        grid = _grid(ws)
        title = sheet_title(grid)
        for spec in specs:
            if spec.table in found or not re.search(spec.pattern, title):
                continue
            df = parse_natsex(grid, spec.row_dim) if spec.kind == "natsex" else parse_crosstab(grid, spec.row_dim, spec.col_dim)
            if len(df):
                df.insert(0, "period", period)
                df["sheet"] = ws.title.strip()
                found[spec.table] = df
    return found


REPAIRS: list[str] = []  # data-quality repairs applied while parsing (reported by the pipeline)

INSURED_SERIES = r"^participants on the job .*social insurance by nationality,? sex ?- ?time ser"
UNEMPLOYMENT_SERIES = r"^quarterly unemployment rate by nationality and sex"


def parse_time_series(path: Path, title_pattern: str = INSURED_SERIES) -> pd.DataFrame:
    """Quarterly series by nationality x sex from one workbook (rows like '2021 Q1'; annual rows are skipped)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        grid = _grid(ws, 80)
        if re.search(title_pattern, sheet_title(grid)):
            start = _first_data_row(grid)
            heads = _header_labels(grid, start, max(len(r) for r in grid))
            out = []
            prev = None
            for row in grid[start:]:
                m = re.fullmatch(r"\s*(20\d\d)\s*Q([1-4])[\s*]*", str(row[0] or ""))
                if not m:
                    continue
                q = pd.Period(f"{m.group(1)}Q{m.group(2)}", freq="Q")
                if prev is not None and q <= prev:  # mislabelled row (e.g. '2024 Q2' printed for 2025Q2): rows are chronological
                    q = prev + 1
                    REPAIRS.append(f"{path.name}: row label '{row[0]}' out of sequence, read as {q}")
                prev = q
                for c in range(1, len(row)):
                    nat = "Saudi" if "saudi" in heads[c] and "non saudi" not in heads[c] else ("Non-Saudi" if "non saudi" in heads[c] else "Total")
                    sex = next((SEX[h] for h in heads[c] if h in SEX and h != "total"), "Total")
                    if _is_num(row[c]):
                        out.append((str(q), nat, sex, float(row[c])))
            return pd.DataFrame(out, columns=["period", "nationality", "sex", "value"])
    return pd.DataFrame()
