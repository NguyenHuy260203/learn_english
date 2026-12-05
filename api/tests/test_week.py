from datetime import datetime, timezone, date
import pytest
from app.gamification.week import week_start_for

TZ = "Asia/Ho_Chi_Minh"

def test_midweek_maps_to_monday():
    # 2026-12-09 is a Wednesday
    assert week_start_for(datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_monday_maps_to_itself():
    assert week_start_for(datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_sunday_maps_back_six_days():
    # 2026-12-13 is a Sunday
    assert week_start_for(datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_tz_shifts_the_local_day():
    # 2026-12-06 23:30 UTC is 2026-12-07 06:30 in Asia/Ho_Chi_Minh (UTC+7) -> that week's Monday is Dec 7
    assert week_start_for(datetime(2026, 12, 6, 23, 30, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_naive_now_raises():
    with pytest.raises(ValueError):
        week_start_for(datetime(2026, 12, 9, 3, 0), TZ)
