from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def local_today(now: datetime, tz_name: str) -> date:
    if now.tzinfo is None:
        raise ValueError("now must be tz-aware")
    return now.astimezone(ZoneInfo(tz_name)).date()


def day_window_utc(now: datetime, tz_name: str) -> tuple[datetime, datetime]:
    """UTC instants [start, end) of the local calendar day containing `now`."""
    if now.tzinfo is None:
        raise ValueError("now must be tz-aware")
    tz = ZoneInfo(tz_name)
    today = now.astimezone(tz).date()
    start = datetime.combine(today, time.min, tzinfo=tz)
    end = datetime.combine(today + timedelta(days=1), time.min, tzinfo=tz)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)
