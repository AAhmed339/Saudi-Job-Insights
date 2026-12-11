"""Paths and source settings."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
DB_PATH = PROCESSED / "saudi_jobs.db"
MANIFEST = RAW / "manifest.json"
EXPORT_DIR = PROCESSED / "powerbi"

GASTAT_BASE = "https://www.stats.gov.sa"
# Public search pages of GASTAT (stats.gov.sa). Reuse is allowed with attribution and a note of
# modifications (GASTAT Use Policy §1.2.2); see data/README.md.
SEARCHES = {
    "register": '"Register-based Labour Market Statistics"',
    "lfs": '"Labor Market Statistics"',
}
SEARCH_PAGES = int(os.environ.get("SJI_SEARCH_PAGES", "4"))
REQUEST_DELAY_S = float(os.environ.get("SJI_REQUEST_DELAY_S", "1.0"))
USER_AGENT = "Saudi-Job-Insights/1.0 (open-data research; +https://github.com/AAhmed339/Saudi-Job-Insights)"

# Job-postings sample: Hugging Face dataset, CC BY 4.0, pinned to a revision for reproducibility.
POSTINGS_REPO = "rowharbor/gulf-jobs-dubai-uae-saudi"
POSTINGS_REVISION = os.environ.get("SJI_POSTINGS_REVISION", "bbdbf99e4ef1db3e64b31b28e28f900bafdf7e97")
POSTINGS_FILE = "gulf-jobs-sample.csv"

SEED = 42
