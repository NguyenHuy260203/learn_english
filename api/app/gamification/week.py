from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def week_start_for(now: datetime, tz_name: str) -> date:
    """Monday (as a date) of the local week containing `now`."""
    if now.tzinfo is None:
        raise ValueError("now must be tz-aware")
    d = now.astimezone(ZoneInfo(tz_name)).date()
    return d - timedelta(days=d.weekday())
