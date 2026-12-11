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


_WEEKDAY_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def format_runs_on(runs_on: str) -> str:
    """Format a 7-char Mon-Sun bitmask into 'Daily' or 'Mon, Wed, Fri'."""
    if not runs_on or len(runs_on) != 7:
        return "Daily"
    if runs_on == "1111111":
        return "Daily"
    days = [_WEEKDAY_SHORT[i] for i, flag in enumerate(runs_on) if flag == "1"]
    return ", ".join(days) if days else "None"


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


def resolve_running_start_date(
    runs_on: str,
    first_dep_time: time,
    last_arr_time: time,
    last_day_offset: int,
    now: datetime | None = None,
) -> date:
    """Determine which origin `start_date` a train is currently on (or next/most-recent).

    Checks candidate start dates from `today - last_day_offset - 1` up to `today + 1`
    in IST. If a train instance is currently in progress (accounting for up to +180 min
    typical late arrival buffer), returns that start_date. Otherwise returns the most
    recent valid run date (if recently finished) or today's date if it runs today.
    """
    current = now.astimezone(IST) if now is not None else now_ist()
    today = current.date()

    # Check active journeys from oldest possible multi-day start up to today
    candidates: list[date] = [
        today - timedelta(days=offset) for offset in range(last_day_offset + 1, -1, -1)
    ]

    valid_candidates = [d for d in candidates if runs_on_date(runs_on, d)]
    for cand in reversed(valid_candidates):
        start_dt = to_ist_datetime(cand, first_dep_time, 0)
        end_dt = to_ist_datetime(cand, last_arr_time, last_day_offset) + timedelta(minutes=180)
        if start_dt <= current <= end_dt:
            return cand

    # If not currently active, return today if it runs today (not_started or terminated)
    if runs_on_date(runs_on, today):
        return today

    # Otherwise return the most recent valid run date, or today as fallback
    if valid_candidates:
        return valid_candidates[-1]
    return today
