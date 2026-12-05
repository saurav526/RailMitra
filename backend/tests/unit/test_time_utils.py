"""Unit tests for IST time utilities, midnight crossings, and multi-day weekday logic."""

from datetime import date, datetime, time

from app.utils.time_utils import (
    IST,
    get_train_start_date,
    resolve_running_start_date,
    runs_on_date,
    runs_on_stop_date,
    to_ist_datetime,
)


def test_to_ist_datetime_same_day_and_midnight_crossing() -> None:
    """day_offset=1 advances the calendar date by 1 day in IST."""
    start = date(2026, 12, 3)
    dep = to_ist_datetime(start, time(17, 0), day_offset=0)
    arr_next_day = to_ist_datetime(start, time(0, 25), day_offset=1)

    assert dep.tzinfo == IST
    assert dep.date() == date(2026, 12, 3)
    assert arr_next_day.date() == date(2026, 12, 4)
    assert arr_next_day.hour == 0 and arr_next_day.minute == 25


def test_to_ist_datetime_two_day_journey() -> None:
    """day_offset=2 advances by 2 days (e.g. 12627 Karnataka Express)."""
    start = date(2026, 12, 1)
    arr = to_ist_datetime(start, time(9, 0), day_offset=2)
    assert arr.date() == date(2026, 12, 3)


def test_weekday_of_start_date_for_multiday_train() -> None:
    """12263 Pune Duronto runs Tue (idx 1) and Fri (idx 4): '0100100'."""
    runs_on = "0100100"
    # 2026-12-01 is Tuesday (weekday=1), 2026-12-02 is Wednesday (weekday=2)
    tuesday = date(2026, 12, 1)
    wednesday = date(2026, 12, 2)

    assert runs_on_date(runs_on, tuesday) is True
    assert runs_on_date(runs_on, wednesday) is False

    # If the train reaches Kota on day_offset=1 (Wednesday), its origin start_date was Tuesday!
    assert get_train_start_date(wednesday, day_offset=1) == tuesday
    assert runs_on_stop_date(runs_on, wednesday, stop_day_offset=1) is True
    assert runs_on_stop_date(runs_on, wednesday, stop_day_offset=0) is False


def test_resolve_running_start_date_overnight_and_multiday() -> None:
    """Overnight train at 02:00 IST on Dec 4 belongs to start_date Dec 3."""
    now_overnight = datetime(2026, 12, 4, 2, 0, tzinfo=IST)
    resolved = resolve_running_start_date(
        runs_on="1111111",
        first_dep_time=time(17, 0),
        last_arr_time=time(8, 32),
        last_day_offset=1,
        now=now_overnight,
    )
    assert resolved == date(2026, 12, 3)

    # 2-day train (runs Tuesdays only: '0100000') at 06:00 IST on Dec 3 belongs to start_date Dec 1
    now_2day = datetime(2026, 12, 3, 6, 0, tzinfo=IST)
    resolved_2day = resolve_running_start_date(
        runs_on="0100000",
        first_dep_time=time(19, 20),
        last_arr_time=time(9, 0),
        last_day_offset=2,
        now=now_2day,
    )
    assert resolved_2day == date(2026, 12, 1)
