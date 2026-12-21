"""Every UI string exists in both languages, and every key the app uses is defined."""

import re
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

from i18n import S, t  # noqa: E402

ARABIC = re.compile(r"[\u0600-\u06FF]")
# The language toggle shows the other language's name, and "%" is the same in both.
NOT_ARABIC = {"lang", "pct"}


def test_every_string_has_english_and_arabic():
    for key, (en, ar) in S.items():
        assert en.strip() and ar.strip(), key
        if key not in NOT_ARABIC:
            assert ARABIC.search(ar), f"{key}: Arabic text expected"


def test_every_key_used_by_the_app_is_defined():
    src = (APP_DIR / "streamlit_app.py").read_text("utf-8")
    used = set(re.findall(r"""\bt\(\s*["']([a-z0-9_]+)["']""", src))
    assert used, "no t() calls found"
    assert not used - S.keys(), sorted(used - S.keys())


def test_language_switch():
    assert t("title", ar=False) == "Saudi Job Insights"
    assert ARABIC.search(t("title", ar=True))
