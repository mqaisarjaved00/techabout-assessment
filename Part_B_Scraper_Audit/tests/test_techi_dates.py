import sys
from pathlib import Path
from datetime import date

# Dynamic insert of folder root level
sys.path.insert(0, "/content/drive/MyDrive/Techabout /Part_B_Scraper_Audit")
from techi_audit import parse_article_date

def test_iso_date():
    assert parse_article_date("2026-08-03", date(2026, 8, 10)) == "2026-08-03"

def test_relative_days():
    assert parse_article_date("Updated 6 days ago", date(2026, 8, 10)) == "2026-08-04"

def test_relative_weeks():
    assert parse_article_date("2 weeks ago", date(2026, 8, 10)) == "2026-07-27"

def test_yesterday():
    assert parse_article_date("Yesterday", date(2026, 8, 10)) == "2026-08-09"

def test_today():
    assert parse_article_date("Today", date(2026, 8, 10)) == "2026-08-10"

def test_invalid_date():
    assert parse_article_date("unknown date", date(2026, 8, 10)) is None
