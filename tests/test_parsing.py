from datetime import date
from app.services.parsing import parse_trigger, validate_full_month_range


def test_parse_iso_trigger():
    parsed, err = parse_trigger('hosting for the period 2026-01-01 - 2026-03-31')
    assert err is None
    assert parsed.start_date == date(2026, 1, 1)
    assert parsed.end_date == date(2026, 3, 31)


def test_parse_us_trigger():
    parsed, err = parse_trigger('for the period 01/01/2026 - 03/31/2026')
    assert err is None
    assert parsed.start_date == date(2026, 1, 1)


def test_ambiguous_trigger():
    _, err = parse_trigger('for the period 2026-01-01 - 2026-03-31 and for the period 2026-04-01 - 2026-04-30')
    assert 'Ambiguous' in err


def test_full_month_validation():
    ok, reason = validate_full_month_range(date(2026, 1, 1), date(2026, 3, 31))
    assert ok and reason is None
    ok2, _ = validate_full_month_range(date(2026, 1, 2), date(2026, 3, 31))
    assert not ok2
