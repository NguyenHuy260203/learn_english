import pytest
from datetime import date, datetime, timedelta, timezone

from app.review.clock import day_window_utc, local_today

TZ = "Asia/Ho_Chi_Minh"
UTC = timezone.utc


def _utc_from_local(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=UTC) - timedelta(hours=7)


def test_window_same_for_start_and_end_of_local_day():
    early = _utc_from_local(2026, 3, 15, 0, 30)
    late = _utc_from_local(2026, 3, 15, 23, 30)
    w1 = day_window_utc(early, TZ)
    w2 = day_window_utc(late, TZ)
    assert w1 == w2
    start, end = w1
    assert start == datetime(2026, 3, 14, 17, 0, tzinfo=UTC)
    assert end == datetime(2026, 3, 15, 17, 0, tzinfo=UTC)
    assert end - start == timedelta(hours=24)


def test_window_is_tz_aware_utc():
    start, end = day_window_utc(datetime(2026, 3, 15, 5, 0, tzinfo=UTC), TZ)
    assert start.tzinfo is not None and start.utcoffset() == timedelta(0)
    assert end.tzinfo is not None and end.utcoffset() == timedelta(0)


def test_local_today():
    assert local_today(_utc_from_local(2026, 3, 15, 0, 30), TZ) == date(2026, 3, 15)
    assert local_today(_utc_from_local(2026, 3, 15, 23, 30), TZ) == date(2026, 3, 15)
    # 17:30Z on 14th is already 15th locally
    assert local_today(datetime(2026, 3, 14, 17, 30, tzinfo=UTC), TZ) == date(2026, 3, 15)


def test_naive_datetime_rejected():
    naive = datetime(2026, 3, 15, 12, 0)
    with pytest.raises(ValueError):
        day_window_utc(naive, TZ)
    with pytest.raises(ValueError):
        local_today(naive, TZ)


def test_window_end_instant_is_exclusive():
    start, end = day_window_utc(_utc_from_local(2026, 3, 15, 12, 0), TZ)
    assert end == datetime(2026, 3, 15, 17, 0, tzinfo=UTC)
    nstart, nend = day_window_utc(end, TZ)
    assert nstart == end
    assert nend - nstart == timedelta(hours=24)
    # one microsecond before end is still the old window
    assert day_window_utc(end - timedelta(microseconds=1), TZ) == (start, end)
