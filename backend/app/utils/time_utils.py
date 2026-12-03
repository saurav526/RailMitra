"""IST timezone and multi-day train schedule time utilities."""

from datetime import date, datetime, time, timedelta, timezone

# Indian Standard Time is fixed at UTC+05:30 (no DST).
IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def now_ist() -> datetime:
    """Return the current timezone-aware datetime in IST."""
    return datetime.now(IST)


def to_ist_datetime(start_date: date, wall_time: time, day_offset: int = 0) -> datetime:
    """Convert (train origin start_date + local IST wall_time + day_offset) to IST datetime."""
    actual_date = start_date + timedelta(days=day_offset)
    return datetime.combine(actual_date, wall_time, tzinfo=IST)


def get_train_start_date(stop_date: date, day_offset: int) -> date:
    """Compute the train's origin start_date given a stop's local date and day_offset."""
    return stop_date - timedelta(days=day_offset)


def runs_on_date(runs_on: str, start_date: date) -> bool:
    """Return True if a train with 7-char Mon-Sun bitmask `runs_on` starts on `start_date`."""
    if len(runs_on) != 7:
        return False
    # Python date.weekday(): Monday=0 .. Sunday=6
    return runs_on[start_date.weekday()] == "1"


def runs_on_stop_date(runs_on: str, stop_date: date, stop_day_offset: int) -> bool:
    """Return True if a train stops at an intermediate station on `stop_date`.

    For multi-day trains (stop_day_offset > 0), checks the weekday of the train's
    origin `start_date` rather than `stop_date`.
    """
    origin_start_date = get_train_start_date(stop_date, stop_day_offset)
    return runs_on_date(runs_on, origin_start_date)
