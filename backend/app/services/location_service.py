"""Train geospatial position estimation using route progress and haversine interpolation."""

from datetime import datetime

from app.schemas.train import RunningStatusDetail, TrainLocationOut
from app.utils.geo import interpolate_coords
from app.utils.time_utils import IST, now_ist


def estimate_train_location(
    detail: RunningStatusDetail,
    station_coords: dict[str, tuple[float, float]],
    now: datetime | None = None,
) -> TrainLocationOut:
    """Estimate current (latitude, longitude) in exact_station or interpolated mode."""
    current_time = now.astimezone(IST) if now is not None else now_ist()

    last_code = detail.last_crossed_station.code if detail.last_crossed_station else None
    next_code = detail.next_station.code if detail.next_station else None

    # Exact station cases: not_started, cancelled, terminated, or missing next/last coords
    if (
        detail.status in ("not_started", "cancelled", "terminated")
        or not last_code
        or not next_code
        or last_code not in station_coords
        or next_code not in station_coords
    ):
        ref_code = last_code or next_code
        if not ref_code and detail.stations:
            ref_code = detail.stations[0].station_code
        lat, lon = station_coords.get(ref_code or "", (20.5937, 78.9629))
        return TrainLocationOut(
            train_no=detail.train_no,
            start_date=detail.start_date,
            mode="exact_station",
            latitude=lat,
            longitude=lon,
            last_crossed_station=detail.last_crossed_station,
            next_station=detail.next_station,
            progress_percent=detail.progress_percent,
            last_updated=detail.last_updated,
        )

    # Compute fraction along the current segment using distance or elapsed time
    last_ev = next((s for s in detail.stations if s.station_code == last_code), None)
    next_ev = next((s for s in detail.stations if s.station_code == next_code), None)

    fraction = 0.0
    if last_ev and next_ev and next_ev.distance_km > last_ev.distance_km:
        fraction = (detail.distance_covered_km - last_ev.distance_km) / (
            next_ev.distance_km - last_ev.distance_km
        )
    elif detail.last_crossed_at and detail.next_station_eta and detail.next_station_eta > detail.last_crossed_at:
        total_sec = (detail.next_station_eta - detail.last_crossed_at).total_seconds()
        elapsed_sec = (current_time - detail.last_crossed_at).total_seconds()
        fraction = elapsed_sec / total_sec

    lat1, lon1 = station_coords[last_code]
    lat2, lon2 = station_coords[next_code]
    lat, lon = interpolate_coords(lat1, lon1, lat2, lon2, fraction)

    return TrainLocationOut(
        train_no=detail.train_no,
        start_date=detail.start_date,
        mode="interpolated",
        latitude=lat,
        longitude=lon,
        last_crossed_station=detail.last_crossed_station,
        next_station=detail.next_station,
        progress_percent=detail.progress_percent,
        last_updated=detail.last_updated,
    )
