# Testing

## Without hardware (laptop)

    python3 tests/test_gps.py

Checks: NMEA parsing (checksum, no-fix, south/west, junk), trip mode with a fake SDS011
(points get the fix, no points once the fix goes stale, sensor put back to sleep, `/map/data` shape),
and that the SDS port search skips the GPS port.

Full app with fake sensors (needs `socat`, `pyserial`):

    python3 tests/test_gps.py /tmp/walk.nmea                    # made-up walk, city centre
    socat pty,raw,echo=0,link=/tmp/sds_dev pty,raw,echo=0,link=/tmp/sds_feed &
    # write SDS011 frames (AA C0 ... AB) once a second into /tmp/sds_feed
    HOME=/tmp/hl SDS_PORT=/tmp/sds_dev GPS_REPLAY=/tmp/walk.nmea python3 clock.py
    # open http://localhost:8080/map, press Start trip, dots appear after ~40-80 s (warm-up)

## On the Pi, with the GPS

1. `sudo raspi-config` -> Interface -> Serial: login shell **No**, serial hardware **Yes**, reboot.
2. `cat /dev/serial0` shows `$GPRMC...` lines (no lines: check TX/RX swap and baud).
3. `/map` status says `GPS: fix, N sats` outdoors (cold start can take 1-5 min).
4. Start trip, walk 5 min, stop. Dots on the map, station dashboard still fine afterwards.
