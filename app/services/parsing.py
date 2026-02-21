import re
from dataclasses import dataclass
from datetime import date, datetime
from calendar import monthrange

TRIGGER_PATTERN = re.compile(
    r'for\s+the\s+period\s+'
    r'(?P<start>(?:\d{4}-\d{2}-\d{2})|(?:\d{2}/\d{2}/\d{4}))\s*-\s*'
    r'(?P<end>(?:\d{4}-\d{2}-\d{2})|(?:\d{2}/\d{2}/\d{4}))',
    flags=re.IGNORECASE,
)


@dataclass
class ParsedTrigger:
    start_date: date
    end_date: date
    format_detected: str
    cleaned_description: str


def _parse_date(value: str) -> tuple[date, str]:
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return datetime.strptime(value, '%Y-%m-%d').date(), 'iso'
    if re.fullmatch(r'\d{2}/\d{2}/\d{4}', value):
        return datetime.strptime(value, '%m/%d/%Y').date(), 'us'
    raise ValueError('Unsupported date format')


def parse_trigger(description: str) -> tuple[ParsedTrigger | None, str | None]:
    if not description:
        return None, None
    matches = list(TRIGGER_PATTERN.finditer(description))
    if not matches:
        return None, None

    first = matches[0]
    start, fmt1 = _parse_date(first.group('start'))
    end, fmt2 = _parse_date(first.group('end'))
    if start > end:
        return None, 'Start date is after end date'

    if len(matches) > 1:
        return None, 'Ambiguous trigger: multiple period phrases found'

    cleaned = f"{description[:first.start()].strip()} {description[first.end():].strip()}".strip()
    return ParsedTrigger(start, end, f'{fmt1}->{fmt2}', cleaned), None


def validate_full_month_range(start: date, end: date) -> tuple[bool, str | None]:
    if start.day != 1:
        return False, 'Start date must be first day of month'
    if end.day != monthrange(end.year, end.month)[1]:
        return False, 'End date must be last day of month'
    return True, None
