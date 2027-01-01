"""Bounded, feature-only dashboard state for OpenFaultBLE journals (MIT)."""
from collections import Counter, deque
from datetime import datetime, timezone
import json
import threading
import time

PHASES = ("startup", "idle", "transition", "learning", "checking", "running",
          "uncertain", "signal_loss", "cooldown")
SCENES = ("idle", "preparing", "printing", "pause", "filament", "finishing", "finished", "noise")


def stamp(row):
    if "monotonic_ns" in row:
        return row["monotonic_ns"] / 1e9
    return datetime.fromisoformat(row["host_time_utc"].replace("Z", "+00:00")).timestamp()


def feature(row):
    """Only expose known, bounded fields to the browser."""
    limits = dict(seq16=(0, 65535), segment=(1, 2**31), rms_dbfs=(-160, 0),
                  score_milli=(0, 65535), boot_cal_pct=(0, 100))
    bands = row["bands_dbfs"]
    if (row["phase"] not in PHASES or row["state"] not in ("normal", "calibrating", "anomaly")
            or row["led"] not in ("LD1", "LD2", "LD3", "LD2/LD3")
            or type(row["clipped"]) is not bool or type(row["cal_failed"]) is not bool
            or not isinstance(bands, list) or len(bands) != 12
            or any(type(x) is not int or not -126 <= x <= 0 for x in bands)
            or any(type(row[k]) is not int or not lo <= row[k] <= hi for k, (lo, hi) in limits.items())):
        raise ValueError("Invalid BLE feature")
    return {k: row[k] for k in (*limits, "bands_dbfs", "phase", "state", "led", "clipped", "cal_failed")}


class Wireless:
    def __init__(self, out=None, *, clock=time.monotonic):
        self.out = out
        self.clock = clock
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.stop_receiver = threading.Event()
        self.restart = threading.Event()
        self.paused = threading.Event()
        self.reset()

    def reset(self):
        with self.lock:
            self.status = "waiting"
            self.error = None
            self.done = False
            self.start = self.last = self.last_seen = self.started_utc = None
            self.elapsed = 0
            self.packet = None
            self.count = Counter()
            self.phases = Counter()
            self.history = deque(maxlen=1300)
            self.log = deque(maxlen=60)
            self.times = deque(maxlen=256)
            self.break_line = True
            self.paused.clear()

    def note(self, kind, detail=None):
        self.log.appendleft(dict(t=round(self.elapsed, 2), kind=kind, detail=detail))

    def consume(self, row):
        with self.lock:
            kind = row["type"]
            if self.count["summary"]:
                raise ValueError("Unexpected event after BLE summary")
            if kind != "summary":
                now = stamp(row)
                if self.start is None:
                    self.start = now
                    if "host_time_utc" in row:
                        self.started_utc = datetime.fromtimestamp(now, timezone.utc).isoformat()
                self.elapsed = max(self.elapsed, now-self.start)
            if kind == "of_ble_v1":
                item = feature(row)
                gap = row.get("gap", 0)
                if type(gap) is not int or not 0 <= gap < 32768:
                    raise ValueError("Invalid gap")
                if row.get("discontinuity"):
                    self.count["resets"] += 1
                    self.note("discontinuity")
                    self.break_line = True
                if gap:
                    self.count["missing"] += gap
                    self.note("gap", gap)
                    self.break_line = True
                if self.last is not None and self.elapsed-self.last > 3 and self.status == "receiving":
                    self.note("stale")
                    self.count["stale"] += 1
                    self.break_line = True
                if self.status != "receiving":
                    self.note("receiving")
                if not self.packet or self.packet["phase"] != item["phase"]:
                    self.note("phase", item["phase"])
                if item["state"] == "anomaly" and (not self.packet or self.packet["state"] != "anomaly" or self.break_line):
                    self.note("anomaly")
                    self.count["alerts"] += 1
                if self.break_line:
                    self.times.clear()
                self.history.append([round(self.elapsed, 3), item["rms_dbfs"], self.break_line])
                self.break_line = False
                self.times.append(self.elapsed)
                while len(self.times) > 1 and self.elapsed-self.times[0] > 5:
                    self.times.popleft()
                self.packet = item
                self.count["received"] += 1
                self.count["clipped"] += int(item["clipped"])
                self.phases[item["phase"]] += 1
                self.last = self.elapsed
                self.last_seen = self.clock()
                self.status = "receiving"
            elif kind == "marker" and self.out is None and row["scene"] in SCENES:
                self.note("marker", row["scene"])
                self.count["markers"] += 1
            elif kind == "summary":
                for key, counter in (("received", "received"), ("duplicates", "duplicate"),
                                     ("invalid", "invalid"), ("missingWithinSegments", "missing")):
                    if self.count[counter] != row[key]:
                        raise ValueError("BLE summary disagrees with journal")
                self.count["summary"] += 1
            elif kind in ("invalid", "duplicate"):
                self.count[kind] += 1
                self.note(kind)
            elif kind in ("start", "scanning", "subscribed", "disconnected", "stale",
                          "bluetooth_unavailable", "connection_timeout", "subscription_error",
                          "characteristic_error", "notification_error", "service_error", "end"):
                self.count[kind] += 1
                self.note(kind)
                self.status = kind
                self.break_line = True
            else:
                raise ValueError("Unexpected receiver event")

    def finish(self, error=None):
        with self.lock:
            self.done = True
            self.error = error
            if not error and (not self.count["received"] or self.count["summary"] != 1):
                self.error = "incomplete"
            if self.error:
                self.note("error", self.error)
            if self.out:
                result = self.snapshot()
                for k in ("points", "packet", "log"):
                    result.pop(k)
                (self.out/"summary.json").write_text(json.dumps(result, indent=2)+"\n")

    def snapshot(self):
        with self.lock:
            age = None if self.last_seen is None else max(0, self.clock()-self.last_seen)
            status = self.status
            if self.done:
                status = "error" if self.error else "complete"
            elif self.out and status == "receiving" and age > 3:
                status = "stale"
            span = self.times[-1]-self.times[0] if self.times else 0
            hz = (len(self.times)-1)/span if span > 0 else 0
            return dict(replay=self.out is None, paused=self.paused.is_set(), status=status,
                        done=self.done, error=self.error, stats=dict(self.count), phases=dict(self.phases),
                        elapsed=round(self.elapsed, 2), started_utc=self.started_utc, age=age if self.out else None,
                        hz=round(hz, 1) if status in ("receiving", "complete") else 0,
                        packet=self.packet if status in ("receiving", "complete") else None,
                        points=[p for p in self.history if p[0] >= self.elapsed-60],
                        log=list(self.log))

    def mark(self, scene, edge):
        with self.lock:
            if self.out is None and edge == "playback":
                if scene == "restart":
                    self.restart.set()
                elif scene == "pause" and not self.done:
                    self.paused.set()
                elif scene == "resume" and not self.done:
                    self.paused.clear()
                else:
                    raise ValueError("Invalid replay command")
                return {"ok": True}
            if not self.out or self.done or self.stop.is_set() or self.stop_receiver.is_set():
                raise ValueError("No active live session")
            if edge == "stop" and scene == "receiver":
                self.stop_receiver.set()
                return {"ok": True}
            if edge != "point" or scene not in SCENES:
                raise ValueError("Invalid scene")
            fresh = self.snapshot()["packet"]
            marker = dict(host_time_utc=datetime.now(timezone.utc).isoformat(), scene=scene,
                          source="observer", seq16=fresh and fresh["seq16"], segment=fresh and fresh["segment"])
            with (self.out/"markers.jsonl").open("a") as f:
                f.write(json.dumps(marker)+"\n")
            self.count["markers"] += 1
            self.note("marker", scene)
            return marker
