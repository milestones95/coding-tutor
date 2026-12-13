"""T-081 acceptance: the ask page (architecture §18.3, D-116). Static checks of the one file; the live check
(a fixture question answered in a browser, steps shown) is done by hand and logged in the task.
Tester-owned (`/test write T-081`, 2026-12-12).
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PAGE = REPO / "src" / "tutor" / "web" / "static" / "index.html"


def page():
    return PAGE.read_text()


def test_the_page_exists_and_is_one_file():
    assert PAGE.exists()
    assert not re.search(r"<script[^>]+src=", page(), re.I), "no external or separate scripts"
    assert not re.search(r"<link[^>]+href=", page(), re.I), "no stylesheets or fonts from elsewhere"


def test_no_external_requests():
    assert not re.search(r"""(src|href|action)\s*=\s*["']?(https?:)?//""", page(), re.I)
    assert not re.search(r"@import|url\(\s*['\"]?(https?:)?//", page(), re.I)
    assert not re.search(r"fetch\(\s*['\"`]https?:", page())


def test_it_posts_to_the_api():
    s = page()
    assert re.search(r"fetch\(\s*['\"`]/api/ask['\"`]", s)
    assert re.search(r"method\s*:\s*['\"]POST['\"]", s)


def test_db_choice_offers_analysis_and_fixture():
    s = page()
    assert re.search(r"<select[^>]*>", s, re.I)
    assert re.search(r"<option[^>]*value=['\"]analysis['\"]", s) and re.search(r"<option[^>]*value=['\"]fixture['\"]", s)


def test_it_reads_the_reply_fields():
    s = page()
    for field in ("prose", "claims", "events", "stop_reason", "steps", "cost_usd", "run_id", "error"):
        assert re.search(rf"\.{field}\b|\[['\"]{field}['\"]\]", s), field


def test_untrusted_text_is_never_parsed_as_html():
    s = page()
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert sink not in s, sink
