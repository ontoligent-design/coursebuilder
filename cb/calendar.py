from datetime import date, timedelta
from typing import Any


DAY_INDEX = {'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4}
DAY_LABEL = {
    'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday',
    'thu': 'Thursday', 'fri': 'Friday',
}
MONTH_SHORT = {
    1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr',
    5: 'May', 6: 'Jun', 7: 'Jul', 8: 'Aug',
    9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec',
}


def build_weeks(schedule: dict) -> list[dict[str, Any]]:
    """Build the WEEKS array from a YAML schedule config."""
    meeting_days = schedule['meeting_days']
    start_date   = _parse_date(schedule['start_date'])
    end_date     = _parse_date(schedule['end_date'])

    recesses = [
        {
            'start': _parse_date(r['start']),
            'end':   _parse_date(r['end']),
            'label': r.get('label', 'No Classes'),
        }
        for r in schedule.get('recesses', [])
    ]

    holiday_dates = {_parse_date(h['date']) for h in schedule.get('holidays', [])}

    week_start = _week_start(start_date)
    weeks = []
    week_num = 1

    while week_start <= _week_start(end_date):
        day_dates = {
            day: week_start + timedelta(days=DAY_INDEX[day])
            for day in meeting_days
        }

        in_semester = [d for d in day_dates.values() if start_date <= d <= end_date]

        if not in_semester:
            week_start += timedelta(weeks=1)
            continue

        week_id = f'w{week_num:02d}'

        recess_match = next(
            (r for r in recesses if all(r['start'] <= d <= r['end'] for d in in_semester)),
            None,
        )

        if recess_match:
            weeks.append({
                'id':          week_id,
                'label':       _week_label(sorted(in_semester)),
                'recess':      True,
                'recessLabel': recess_match['label'],
            })
        else:
            active = [d for d in in_semester if d not in holiday_dates
                      and not any(r['start'] <= d <= r['end'] for r in recesses)]
            label_dates = active if active else in_semester
            week_dict: dict[str, Any] = {
                'id':    week_id,
                'label': _week_label(sorted(label_dates)),
            }
            for day in meeting_days:
                d = day_dates[day]
                if d < start_date or d > end_date:
                    week_dict[day] = None
                elif d in holiday_dates:
                    week_dict[day] = None
                elif any(r['start'] <= d <= r['end'] for r in recesses):
                    week_dict[day] = None
                else:
                    week_dict[day] = _date_label(d)
            weeks.append(week_dict)

        week_num += 1
        week_start += timedelta(weeks=1)

    return weeks


def _parse_date(d: Any) -> date:
    if isinstance(d, date):
        return d
    return date.fromisoformat(str(d))


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _date_label(d: date) -> str:
    return f"{MONTH_SHORT[d.month]} {d.day}"


def _week_label(dates: list[date]) -> str:
    first, last = dates[0], dates[-1]
    if first == last:
        return f"{MONTH_SHORT[first.month]} {first.day}"
    if first.month == last.month:
        return f"{MONTH_SHORT[first.month]} {first.day}–{last.day}"
    return f"{MONTH_SHORT[first.month]} {first.day}–{MONTH_SHORT[last.month]} {last.day}"
