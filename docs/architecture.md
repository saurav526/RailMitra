# RailMitra Architecture

## High-Level Flow
User (Web / WhatsApp / Telegram) -> FastAPI Gateway -> Chat Engine (Language Detect -> NLU -> Dialogue State -> Handler) -> Train Service (Redis Cache -> Provider Adapter -> PostgreSQL Static Data) -> Response Builder (YAML Templates).

## Time & Date Handling Convention (IST Wall-Clock + `day_offset`)
All scheduled train arrival and departure times in the `routes` table are stored as **local IST (`Asia/Kolkata`, UTC+05:30) wall-clock `TIME`** values paired with an integer **`day_offset`** (`0` = train origin start day, `1` = next calendar day, `2` = day after, etc.).

- **Why not UTC?** Indian Railways timetables are published exclusively in IST, and a train's scheduled arrival at a station is invariant across the year (India does not observe DST). Storing naive UTC conversions would break midnight-crossing logic and confuse multi-day journeys.
- **Multi-day resolution**: Given a train's `start_date` (the calendar date in IST when the train departed its origin station) and a stop's `(wall_time, day_offset)`:
  ```
  actual_ist_datetime = datetime.combine(start_date + timedelta(days=day_offset), wall_time, tzinfo=IST)
  ```
- **Weekday-of-start-date**: A train's `runs_on` 7-character bitmask (`Mon`..`Sun`) always refers to the **origin departure date (`start_date`)**, not the intermediate station's calendar date.

## Route Graph
The static data pipeline builds a directed multigraph (`data/processed/route_graph.json`) where nodes are station codes and edges connect consecutive stops of each train, carrying `train_number`, `distance_km`, and `duration_minutes`.
