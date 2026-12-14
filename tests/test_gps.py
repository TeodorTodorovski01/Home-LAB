"""GPS / trip-mode checks, no hardware needed.
   python3 tests/test_gps.py            run the checks
   python3 tests/test_gps.py walk.nmea  write a fake NMEA walk for GPS_REPLAY (made-up route, city centre)"""
import os, sqlite3, sys, tempfile, threading, time, types
# the repo only tracks mesure.py (it writes ~/clock.py): load the code between its heredoc lines
src = open(os.path.join(os.path.dirname(__file__), "..", "mesure.py")).read().split("\n")[1:-2]
clock = types.ModuleType("clock")
exec(compile("\n".join(src), "clock.py", "exec"), clock.__dict__)

def nmea(body):
    cs = 0
    for c in body:
        cs ^= ord(c)
    return "$%s*%02X\r\n" % (body, cs)

def fake_walk(n=120, lat=41.9961, lon=21.4316):
    out = []
    for i in range(n):
        la, lo = lat + i * 0.00004, lon + i * 0.00005
        dm = lambda x, w: "%0*d%07.4f" % (w, int(x), (x % 1) * 60)
        hh, mm, ss = 12, i // 60, i % 60
        out.append(nmea("GPRMC,%02d%02d%02d.00,A,%s,N,%s,E,2.7,45.0,141226,,,A" % (hh, mm, ss, dm(la, 2), dm(lo, 3))))
        out.append(nmea("GPGGA,%02d%02d%02d.00,%s,N,%s,E,1,07,1.3,240.0,M,36.0,M,," % (hh, mm, ss, dm(la, 2), dm(lo, 3))))
    return "".join(out)

def test_parse():
    p = clock.nmea_parse
    r = p(nmea("GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W"))
    assert r == {"lat": 48.1173, "lon": 11.516667, "kmh": 41.5}, r
    assert p(nmea("GNRMC,123519,A,3352.128,S,15112.558,W,0,0,230394,,"))["lat"] < 0      # south / west negative
    assert p(nmea("GPRMC,123519,V,,,,,,,230394,,,N")) == {"lat": None, "lon": None, "kmh": None}
    assert p(nmea("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,")) == {"sats": 8, "hdop": 0.9}
    good = nmea("GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W")
    assert p(good.replace("*", "0*")) is None                                     # bad checksum
    assert p(nmea("GPGSV,3,1,11,03,03,111,00")) is None and p("garbage\x00\xff") is None
    assert p(nmea("GPRMC,123519,A,48x7.038,N,01131.000,E,022.4,084.4,230394,,")) is None  # bad number

class FakeSDS:
    """answers like an SDS011 in active mode: one valid frame per read burst"""
    def __init__(self, p25=12.3, p10=20.0):
        a, b = int(p25 * 10), int(p10 * 10)
        d = [a & 255, a >> 8, b & 255, b >> 8, 0, 0]
        self.frame = bytes([0xAA, 0xC0] + d + [sum(d) % 256, 0xAB])
        self.buf, self.writes = b"", []
    def write(self, b): self.writes.append(b)
    def reset_input_buffer(self): self.buf = b""
    def read(self, n):
        if not self.buf:
            time.sleep(0.05)
            self.buf = b"\x00" + self.frame               # junk byte first: parser must resync
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

def test_trip_run():
    clock.TRACK_DB = os.path.join(tempfile.mkdtemp(), "track.sqlite3")
    clock.PM_WARM_S, clock.TRIP_STEP_S, clock.GPS_STALE_S = 0, 0.4, 0.3
    clock.init_track()
    s = FakeSDS()
    clock.trip["id"] = 1000
    clock.trip_on.set()
    clock.live.update(t=21.0, h=75.0)
    def feed():                                            # fresh fix for 1.5 s, then the GPS goes stale
        end = time.time() + 1.5
        while time.time() < end:
            clock.gps.update(ts=time.time(), lat=42.0, lon=21.4, kmh=3.0, sats=7, hdop=1.1)
            time.sleep(0.05)
    threading.Thread(target=feed).start()
    t = threading.Thread(target=clock.trip_run, args=(s,))
    t.start()
    time.sleep(3.0)
    clock.trip_on.clear()
    clock.trip["id"] = None
    t.join(5)
    assert not t.is_alive(), "trip_run did not stop"
    rows = sqlite3.connect(clock.TRACK_DB).execute("SELECT trip, lat, lon, pm25, pm10, t, rh FROM track").fetchall()
    assert 2 <= len(rows) <= 5, rows                       # ~1.5 s of fix / 0.4 s steps; none after it went stale
    assert all(r == (1000, 42.0, 21.4, 12.3, 20.0, 21.0, 75.0) for r in rows), rows
    assert s.writes[-1] == clock.sds_cmd(0x06, 1, 0), "sensor not put back to sleep"
    assert "no GPS fix" in clock.sds_state["msg"], clock.sds_state["msg"]
    d = clock.track_data(None, 0)
    assert d["trip"] == 1000 and d["trips"] == [1000] and len(d["points"]) == len(rows)

def test_trip_uses_hand_point():
    clock.TRACK_DB = os.path.join(tempfile.mkdtemp(), "track.sqlite3")
    clock.POINT_FILE = os.path.join(os.path.dirname(clock.TRACK_DB), "gps_point.json")
    open(clock.POINT_FILE, "w").write('{"lat": 41.99, "lon": 21.43}')
    clock.init_track()                                     # loads the saved point
    clock.gps["ts"] = None                                 # no GPS at all
    clock.trip["id"] = 2000
    clock.trip_on.set()
    t = threading.Thread(target=clock.trip_run, args=(FakeSDS(),))
    t.start()
    time.sleep(2.2)                                        # 1 s of it is the wake-up pause in trip_run
    clock.trip_on.clear()
    clock.trip["id"] = None
    t.join(5)
    rows = sqlite3.connect(clock.TRACK_DB).execute("SELECT trip, lat, lon, kmh FROM track").fetchall()
    assert rows and all(r == (2000, 41.99, 21.43, None) for r in rows), (rows, clock.sds_state, clock.point)
    clock.point.update(lat=None, lon=None)

def test_find_port_skips_gps():
    real = clock.glob.glob
    clock.glob.glob = lambda pat: ["/dev/ttyUSB0", "/dev/ttyUSB1"] if pat == "/dev/ttyUSB*" else []
    try:
        clock.GPS_PORT = "/dev/ttyUSB0"
        assert clock.find_port() == "/dev/ttyUSB1"
    finally:
        clock.glob.glob = real

if __name__ == "__main__":
    if len(sys.argv) > 1:
        open(sys.argv[1], "w").write(fake_walk())
        sys.exit()
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
