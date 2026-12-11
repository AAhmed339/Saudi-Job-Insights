"""Data refresh: discover new GASTAT quarters on the public website, download what is missing,
then rebuild and validate the warehouse.

Usage:  python scripts/refresh_data.py            # incremental
        python scripts/refresh_data.py --offline  # rebuild from cached files only
Exit code 0 = success, 1 = validation failure, 2 = source not reachable (cached data kept).
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saudijobs import config, sources  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--pages", type=int, default=None, help="search result pages to scan per publication type")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    log = {"started_utc": datetime.now(UTC).isoformat(timespec="seconds"), "new_files": [], "status": "ok"}
    if not args.offline:
        try:
            pubs = sources.discover(pages=args.pages)
            reg = [p for p in pubs if p.kind == "register"]
            lfs = [p for p in pubs if p.kind == "lfs"]
            latest_lfs = [max(lfs, key=lambda p: p.period)] if lfs else []  # one LFS workbook carries the time series
            log["discovered"] = {"register": [p.period for p in reg], "lfs_latest": [p.period for p in latest_lfs]}
            log["new_files"] = [p.name for p in sources.download(reg + latest_lfs)]
            sources.download_postings()
        except OSError as exc:
            logging.error("source not reachable: %s", exc)
            log["status"] = f"source not reachable: {exc}"
    rc = subprocess.call([sys.executable, str(ROOT / "scripts" / "run_pipeline.py")])
    if rc != 0:
        log["status"] = "validation failed"
    log["finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    (config.REPORTS / "refresh_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print(json.dumps(log, indent=1))
    return 1 if rc else (2 if log["status"].startswith("source") else 0)


if __name__ == "__main__":
    raise SystemExit(main())
