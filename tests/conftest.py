import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(scope="session")
def built_db(tmp_path_factory):
    """Warehouse built from the committed raw files (skipped if they are absent)."""
    from saudijobs import config, warehouse
    if not list(config.RAW.glob("register_*.xlsx")):
        pytest.skip("raw GASTAT files not present; run scripts/refresh_data.py")
    db = tmp_path_factory.mktemp("db") / "test.db"
    tables, fails = warehouse.build(db=db)
    return db, tables, fails
