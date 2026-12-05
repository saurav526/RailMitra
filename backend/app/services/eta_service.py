"""Pure functions to recompute downstream station ETAs from current train delay."""

from datetime import timedelta

from app.schemas.train import RunningStatusDetail, StationEvent


def recompute_downstream_etas(
    detail: RunningStatusDetail,
    max_recovery_per_section: int = 10,
) -> RunningStatusDetail:
    """Recompute expected arrival/departure for all non-departed stations.

    Rules:
    - Departed stations keep their recorded times.
    - For downstream stations, start from `detail.delay_minutes`.
    - At halts longer than 2 minutes, delay can recover up to
      `min(halt_minutes - 2, max_recovery_per_section)` minutes.
    - Never produce an ETA earlier than scheduled time unless `detail.delay_minutes < 0`
      (the train is genuinely running early).
    """
    if detail.status in ("cancelled", "terminated"):
        return detail

    allow_early = detail.delay_minutes < 0
    running_delay = detail.delay_minutes
    updated_events: list[StationEvent] = []

    for event in detail.stations:
        if event.has_departed:
            updated_events.append(event)
            continue

        # Arrival uses incoming running_delay
        arr_delay = running_delay
        if not allow_early and arr_delay < 0:
            arr_delay = 0

        exp_arr = (
            event.scheduled_arrival + timedelta(minutes=arr_delay)
            if event.scheduled_arrival is not None
            else None
        )

        # Recover some delay at long halts (keeping at least a 2-minute stop)
        if running_delay > 0 and event.halt_minutes > 2:
            recovery = min(event.halt_minutes - 2, max_recovery_per_section, running_delay)
            running_delay -= recovery

        dep_delay = running_delay
        if not allow_early and dep_delay < 0:
            dep_delay = 0

        exp_dep = (
            event.scheduled_departure + timedelta(minutes=dep_delay)
            if event.scheduled_departure is not None
            else None
        )

        # Ensure expected_departure is never earlier than expected_arrival
        if exp_arr is not None and exp_dep is not None and exp_dep < exp_arr:
            exp_dep = exp_arr

        updated_events.append(
            event.model_copy(
                update={
                    "expected_arrival": exp_arr,
                    "expected_departure": exp_dep,
                    "delay_minutes": arr_delay,
                }
            )
        )

    # Sync top-level next_station_eta with the first non-departed station
    next_eta = detail.next_station_eta
    if detail.next_station is not None:
        for ev in updated_events:
            if ev.station_code == detail.next_station.code:
                next_eta = ev.expected_arrival or ev.expected_departure
                break

    return detail.model_copy(
        update={
            "stations": updated_events,
            "next_station_eta": next_eta,
        }
    )
