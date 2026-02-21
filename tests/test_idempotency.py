from app.services.parsing import parse_trigger


def test_first_valid_match_only_and_ambiguous_marked():
    parsed, err = parse_trigger('for the period 2026-01-01 - 2026-03-31')
    assert parsed is not None and err is None
    parsed2, err2 = parse_trigger('for the period 2026-01-01 - 2026-03-31 ... for the period 2026-04-01 - 2026-04-30')
    assert parsed2 is None and err2 is not None
