# Intents & Entities

## Intents (15)
`live_status`, `arrival_time`, `departure_time`, `delay_info`, `platform_info`, `trains_between`, `train_schedule`, `pnr_status` (stub), `seat_availability` (stub), `cancellations`, `help`, `greeting`, `thanks`, `goodbye`, `out_of_scope`.

## Entities
- **train_number**: 5-digit number (including Devanagari digits `१२९५१`), validated against `trains` table.
- **train_name**: Fuzzy matched via `rapidfuzz` against train names and `train_aliases.json`.
- **station**: Word-boundary matched against `stations` and `station_aliases.json` (EN/HI/MR/legacy aliases), with `from_station`, `to_station`, `at_station` roles from English and Hindi/Marathi cues.
- **date**: IST date resolution (`today`, `tomorrow`, `yesterday`, `kal`/`कल` tense disambiguation, `उद्या`, `काल`, `परसों`, `5 Dec`, `05/12`, `next Monday`).
