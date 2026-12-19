# Changelog

## 1.2.0 "Vardar" (2026-12-19)

**New**
- GPS trip mode: carry the Pi (power bank, phone hotspot) and map PM2.5/PM10 while walking or driving.
  NEO-6M or any NMEA GPS on the GPIO UART or USB (`GPS_PORT`, `GPS_BAUD`).
- Live map at `/map` (Leaflet + OpenStreetMap): Start/Stop trip, a dot every 10 s coloured by PM2.5,
  follows your position, lists past trips. Points stored in `~/track.sqlite3`.
- Point set by hand on the map (`~/gps_point.json`), used while there is no GPS fix.
- Hourly sync of the telemetry archive to a private GitHub repository (`TELEMETRY_GIT_REMOTE`).
- Live CPU load and RAM use in the dashboard header, next to CPU temperature.

**Fixed**
- Incident log page crash.

**Notes**
- Trip data never feeds station history, incident detection or the telemetry archive.
- No GPS fitted = the station behaves exactly as in 1.1.0.
- GPS hardware has not been field-tested yet; tested with recorded NMEA replay (`tests/test_gps.py`).

## Earlier versions

1.0.0, 1.0.1 and 1.1.0: see the [GitHub releases](https://github.com/TeodorTodorovski01/Home-LAB/releases).
