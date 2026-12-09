# Raw Dataset (Development Only)

> **IMPORTANT**: These files are for offline development, testing, and demonstration; they are not an authoritative current timetable.
>
> - `trains.csv` combines the existing development records with 2,088 train records from [DataMeet's Indian Railways dataset](https://github.com/datameet/railways), whose README describes the data gathering in 2016 and lists a CC0 license.
> - The DataMeet train records are historical, and fields not supplied by that source (such as operating days and Hindi names) use development defaults. Treat them as reference data, not current operations.
> - `schedules.csv` includes 245,020 historical stops for those trains. Source day numbers are incomplete or inconsistent, so day offsets were normalized where needed to preserve chronological order. Platform data is unavailable and distances are set to `0.0`; 116 stop stations have no source coordinates, which are left blank rather than estimated.
> - Schedule timings and stop lists may not match the current official timetable.
> - For production use, replace these files with data from an officially licensed Indian Railways / IRCTC / Centre for Railway Information Systems (CRIS) feed or an authorized commercial data provider (see `docs/data_sources.md`).
