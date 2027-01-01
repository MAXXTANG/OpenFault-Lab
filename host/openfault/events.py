"""Strict feature-only firmware telemetry recording and replay (MIT)."""
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from .pipeline import SLUG, dump

FIELDS = {"v", "source", "seq", "uptime_ms", "state", "rms_milli", "dominant_hz", "score_milli", "clipped"}
FIELDS_V2 = (FIELDS-{"rms_milli"}) | {"rms_dbfs_centi", "rms_ppb", "bands_dbfs_centi", "sample_rate_hz",
                                                   "overruns", "cal_seen", "cal_target", "cal_accepted", "cal_rejected", "settling"}
FIELDS_PHASE = FIELDS_V2 | {"phase", "base_state", "base_milli"}
BOOT_V2 = {"type", "v", "target", "mode", "sample_rate", "window", "raw_audio_storage", "raw_capture", "raw_bits",
           "baud", "reset_flags", "transport_spike", "std_floor_db_centi", "enter_milli", "exit_milli", "enter_windows", "exit_windows"}
CAL_FIELDS = {"type", "v", "seen", "accepted", "rejected_clipped", "rejected_outlier", "clipped_samples",
              "mean_dbfs_centi", "std_db_centi", "valid"}
SHADOW_TIMES = ("dsp_us", "infer_us", "format_us", "tx_us", "loop_us")
SHADOW_FIELDS = {"type", "feature_seq", "mse_milli", "valid", "skipped", "late", *SHADOW_TIMES}
FIT_FIELDS = SHADOW_FIELDS | {"fit_state", "fit_milli"}
RADIO_FIELDS = {"ble_flags", "ble_rx", "ble_tx", "ble_cnf", "ble_skip", "ble_bad", "ble_reject"}
CONTROL_FIELDS = {"boot": {"type", "target", "mode", "sensors_connected", "sample_rate", "window", "raw_audio_storage"},
                  "calibration_reset": {"type"}, "error": {"type", "error"},
                  "health": {"type", "sample_rate_hz", "captured_windows", "processed_windows", "overruns", "process_ms_max"}}


def integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def validate(event, source, allow_raw=False):
    if not isinstance(event, dict):
        raise ValueError("Event must be an object")
    if "type" in event:
        kind = event["type"]
        if kind == "boot" and event.get("v") == 2:
            fields = set(event)
            if "revision" in fields or event.get("decision") == "ae_v4":
                if (event.get("decision"), event.get("revision")) not in (
                        ("ae_v3", "C"), ("ae_v3", "D"), ("ae_v4", "A")):
                    raise ValueError("Invalid phase revision")
                fields.remove("revision")
            if fields not in (BOOT_V2, BOOT_V2 | {"decision"}) or type(event["v"]) is not int:
                raise ValueError("Invalid v2 boot fields")
            if "decision" in event and (event["decision"] not in ("ae_v1", "ae_v2", "ae_v3", "ae_v4") or source != "microphone" or
                                        event["raw_capture"] or event["sample_rate"] != 15957 or
                                        event["baud"] != 230400):
                raise ValueError("Unexpected model decision configuration")
            if event["mode"] != source or event["target"] != "NUCLEO-C5A3ZG":
                raise ValueError("Boot mode/target mismatch")
            if event["raw_audio_storage"] is not False or type(event["raw_capture"]) is not bool:
                raise ValueError("Invalid raw mode declaration")
            if event["raw_capture"] and not allow_raw:
                raise ValueError("Raw mode requires the explicit experimental recorder")
            if type(event["transport_spike"]) is not bool or (event["transport_spike"] and (not event["raw_capture"] or source != "synthetic")):
                raise ValueError("Invalid spike mode")
            ranges = {"sample_rate": (15000, 17000), "window": (1024, 1024), "reset_flags": (0, 2**32-1),
                      "baud": (115200, 4000000), "raw_bits": (0, 24), "std_floor_db_centi": (1, 16000),
                      "enter_milli": (1, 10**9), "exit_milli": (0, 10**9),
                      "enter_windows": (1, 2**32-1), "exit_windows": (1, 2**32-1)}
            if any(not integer(event[k], lo, hi) for k, (lo, hi) in ranges.items()):
                raise ValueError("Invalid v2 boot parameters")
            if event["enter_milli"] <= event["exit_milli"] or event["raw_bits"] not in ((16, 24) if event["raw_capture"] else (0,)):
                raise ValueError("Inconsistent v2 boot parameters")
            return kind
        if kind == "shadow":
            if source != "microphone" or set(event) not in (SHADOW_FIELDS, FIT_FIELDS):
                raise ValueError("Unexpected shadow fields or source")
            if (not integer(event["mse_milli"], -1, 2_000_000_000) or
                    any(not integer(event[k], 0, 2**32 - 1) for k in SHADOW_FIELDS - {"type", "mse_milli"})):
                raise ValueError("Invalid shadow telemetry")
            if "fit_state" in event:
                state, value = event["fit_state"], event["fit_milli"]
                if (state not in ("idle", "collecting", "guard", "ready", "rejected") or
                        not integer(value, -1, 2_000_000_000) or
                        (value >= 0 and (state != "ready" or event["mse_milli"] < 0))):
                    raise ValueError("Invalid band fit telemetry")
            seq = event["feature_seq"]
            if (seq % 64 != 31 or (event["valid"] + event["skipped"] - 1) % 2**32 != seq or
                    max(event[k] for k in SHADOW_TIMES) != event["loop_us"]):
                raise ValueError("Inconsistent shadow sequence or timing")
            return kind
        if kind == "calibration_reset" and "reason" in event:
            if source != "microphone" or set(event) != {"type", "reason"} or event["reason"] != "auto_retry":
                raise ValueError("Unexpected calibration reset reason")
            return kind
        if kind == "calibration_summary":
            extended = CAL_FIELDS | {"reason", "min_signal_dbfs_centi"}
            if set(event) not in (CAL_FIELDS, extended, extended | {"fit_high", "hf_comp"}) or type(event["v"]) is not int or event["v"] != 2 or type(event["valid"]) is not bool:
                raise ValueError("Invalid calibration summary")
            if "fit_high" in event and (source != "microphone" or type(event["hf_comp"]) is not bool or
                    event["seen"] != 436 or not integer(event["fit_high"], -1, 420) or
                    (event["valid"] and not 0 <= event["fit_high"] <= 21)):
                raise ValueError("Invalid ae_v2 calibration counts")
            if event.get("reason") == "model_reference_mismatch" and event.get("fit_high", -1) <= 21:
                raise ValueError("Missing evidence of model mismatch")
            if "reason" in event:
                if (event["reason"] not in ("none", "no_signal", "excess_rejection", "unstable_baseline",
                                             "invalid_band_reference", "model_reference_mismatch") or
                        not integer(event["min_signal_dbfs_centi"], -16000, -1) or
                        (event["valid"] != (event["reason"] == "none"))):
                    raise ValueError("Invalid calibration reason/guard")
            counts = ("seen", "accepted", "rejected_clipped", "rejected_outlier")
            if any(not integer(event[k], 0, 512) for k in counts) or not integer(event["clipped_samples"], 0, 512*1024):
                raise ValueError("Invalid calibration counters")
            if (event["accepted"]+event["rejected_clipped"]+event["rejected_outlier"] != event["seen"] or
                    not integer(event["mean_dbfs_centi"], -16000, 0) or not integer(event["std_db_centi"], 0, 16000)):
                raise ValueError("Inconsistent calibration summary")
            return kind
        if kind == "health" and RADIO_FIELDS.intersection(event):
            if (set(event) != CONTROL_FIELDS["health"] | RADIO_FIELDS
                    or event.get("sample_rate_hz") != 15957
                    or not integer(event["ble_flags"], 0, 63)
                    or any(not integer(event[k], 0, 2**32-1) for k in RADIO_FIELDS)):
                raise ValueError("Invalid Proteus-IV diagnostics")
            event = {k: event[k] for k in CONTROL_FIELDS["health"]}
        if not isinstance(kind, str) or kind not in CONTROL_FIELDS or set(event)-CONTROL_FIELDS[kind]:
            raise ValueError("Unknown control event or unexpected fields")
        if kind == "boot":
            if event.get("mode") != source or not isinstance(event.get("target"), str) or len(event["target"]) > 64:
                raise ValueError("Boot mode/target mismatch")
            if event.get("raw_audio_storage", False) is not False:
                raise ValueError("Raw-audio storage must be disabled")
            if "sample_rate" in event and event["sample_rate"] != 16000:
                raise ValueError("Unexpected sample rate")
            if "window" in event and event["window"] != 1024:
                raise ValueError("Unexpected window size")
        elif kind == "error":
            if not isinstance(event.get("error"), str) or not SLUG.fullmatch(event["error"]):
                raise ValueError("Invalid device error code")
        elif kind == "health":
            if set(event) != CONTROL_FIELDS[kind] or source != "microphone":
                raise ValueError("Invalid capture health event")
            if not integer(event["sample_rate_hz"], 15000, 17000):
                raise ValueError("Invalid capture clock")
            if any(not integer(event[k], 0, 2**32-1) for k in CONTROL_FIELDS[kind]-{"type", "sample_rate_hz"}):
                raise ValueError("Invalid capture counters")
        return kind
    version = event.get("v")
    if type(version) is not int or version not in (1, 2) or event.get("source") != source:
        raise ValueError("Telemetry version/source mismatch")
    if version == 2 and set(event) == FIELDS_PHASE:
        phase, base = event["phase"], event["base_state"]
        if (source != "microphone" or event["sample_rate_hz"] != 15957 or event["cal_target"] != 436
                or not integer(event["base_milli"], 0, 10**9)
                or base not in ("calibrating", "normal", "anomaly")
                or phase not in ("startup", "transition", "learning", "checking", "uncertain",
                                 "idle", "running", "cooldown", "signal_loss")
                or (base == "calibrating") != (phase == "startup")
                or (base == "calibrating" and event["base_milli"] != 0)
                or (phase != "startup" and event["cal_seen"] != 436)
                or (phase in ("idle", "running", "signal_loss")) == (event["state"] == "calibrating")
                or (event["state"] == "calibrating" and event["score_milli"] != 0)
                or (phase == "signal_loss" and (event["state"] != "anomaly" or event["score_milli"] != 3000))):
            raise ValueError("Invalid acoustic phase or baseline diagnostic")
    elif set(event) != (FIELDS if version == 1 else FIELDS_V2):
        raise ValueError("Telemetry fields differ from schema; raw/extra fields are not accepted")
    if event["state"] not in ("calibrating", "normal", "anomaly"):
        raise ValueError("Unknown detector state")
    ranges = {"seq": (0, 2**32-1), "uptime_ms": (0, 2**32-1),
              "dominant_hz": (0, 8000), "score_milli": (0, 10**9), "clipped": (0, 1024)}
    if version == 1:
        ranges["rms_milli"] = (0, 1000)
    else:
        ranges.update({"rms_dbfs_centi": (-16000, 0), "rms_ppb": (0, 10**9), "sample_rate_hz": (15000, 17000),
                       "overruns": (0, 2**32-1), "cal_seen": (0, 512), "cal_target": (4, 512),
                       "cal_accepted": (0, 512), "cal_rejected": (0, 512)})
        bands = event["bands_dbfs_centi"]
        if type(event["settling"]) is not bool or not isinstance(bands, list) or len(bands) != 12 or any(not integer(b, -16000, 0) for b in bands):
            raise ValueError("Invalid frequency bands/quality")
    if any(not integer(event[k], lo, hi) for k, (lo, hi) in ranges.items()):
        raise ValueError("Telemetry values must be in-range integers")
    if version == 2 and (event["cal_seen"] > event["cal_target"] or event["cal_accepted"]+event["cal_rejected"] > event["cal_seen"] or
                         event["dominant_hz"] > event["sample_rate_hz"]//2):
        raise ValueError("Inconsistent v2 values")
    return "features"


def unwrap(row):
    """Accept saved session wrappers or bare firmware JSON, without discarding extra fields."""
    if isinstance(row, dict) and "event" in row:
        if set(row)-{"event", "host_elapsed_ms", "host_time_utc"}:
            raise ValueError("Unexpected session wrapper fields")
        elapsed = row.get("host_elapsed_ms")
        if type(elapsed) not in (int, float) or not 0 <= elapsed < float("inf"):
            raise ValueError("Invalid host elapsed time")
        if "host_time_utc" in row:
            if not isinstance(row["host_time_utc"], str):
                raise ValueError("Invalid host UTC time")
            stamp = datetime.fromisoformat(row["host_time_utc"])
            if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
                raise ValueError("Host wall time must declare UTC")
        return row["event"]
    return row


class Continuity:
    def __init__(self):
        self.previous = None
        self.missing = self.boots = self.sequence_wraps = self.uptime_wraps = 0

    def update(self, event, kind):
        if kind == "boot":
            self.previous = None
            self.boots += 1
        elif kind == "features":
            previous = self.previous
            if previous is not None:
                delta = (event["seq"]-previous["seq"]) % 2**32
                tick = (event["uptime_ms"]-previous["uptime_ms"]) % 2**32
                if delta == 0 or delta >= 2**31 or tick >= 2**31:
                    raise ValueError("Duplicate/backward sequence or clock without boot event")
                self.missing += delta-1
                self.sequence_wraps += event["seq"] < previous["seq"]
                self.uptime_wraps += event["uptime_ms"] < previous["uptime_ms"]
            self.previous = event


def record(lines, output, session_id, device_id, source, transport="replay"):
    if source not in ("synthetic", "microphone") or transport not in ("replay", "serial", "stdin"):
        raise ValueError("Declare expected source and transport")
    if any(not isinstance(value, str) or not SLUG.fullmatch(value) for value in (session_id, device_id)):
        raise ValueError("Session and device IDs must be anonymous slugs")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    summary = {"version": 1, "session_id": session_id, "device_id": device_id, "source": source,
               "transport": transport, "started_at": datetime.now(timezone.utc).isoformat(),
               "feature_events": 0, "control_events": 0, "boot_events": 0, "calibration_resets": 0,
               "missing_sequence_events": 0, "sequence_wraps": 0, "uptime_wraps": 0,
               "complete": False, "error": None,
               "calibration_failures": 0, "baseline_valid": None,
               "timing_note": "Host arrival times; not microphone sampling or inference latency"}
    previous = None
    started = time.monotonic()
    try:
        with (output/"events.jsonl").open("x", encoding="utf-8") as stream:
            for line_number, line in enumerate(lines, 1):
                if len(line) > 4096:
                    raise ValueError(f"Oversized event at line {line_number}")
                if not line.strip():
                    continue
                try:
                    event = unwrap(json.loads(line))
                except (ValueError, UnicodeError):
                    raise ValueError(f"Invalid JSON at line {line_number}") from None
                kind = validate(event, source)
                if kind == "features":
                    if previous is not None:
                        delta = (event["seq"]-previous["seq"]) % 2**32
                        tick_delta = (event["uptime_ms"]-previous["uptime_ms"]) % 2**32
                        if delta == 0 or delta >= 2**31 or tick_delta >= 2**31:
                            raise ValueError("Duplicate/backward sequence or clock without boot event")
                        summary["missing_sequence_events"] += delta-1
                        summary["sequence_wraps"] += event["seq"] < previous["seq"]
                        summary["uptime_wraps"] += event["uptime_ms"] < previous["uptime_ms"]
                    previous = event
                    summary["feature_events"] += 1
                else:
                    summary["control_events"] += 1
                    if kind in ("boot", "calibration_reset"):
                        summary["baseline_valid"] = None
                    if kind == "boot":
                        previous = None
                        summary["boot_events"] += 1
                    elif kind == "calibration_reset":
                        summary["calibration_resets"] += 1
                stream.write(json.dumps({"host_elapsed_ms": round((time.monotonic()-started)*1000, 3),
                                         "event": event}, allow_nan=False)+"\n")
                stream.flush()
                if kind == "error":
                    raise ValueError("Device reported error: " + event["error"])
                if kind == "health" and event["overruns"]:
                    raise ValueError("Device reported capture overruns")
                if kind == "features" and event.get("overruns", 0):
                    raise ValueError("Device reported capture overruns")
                if kind == "calibration_summary":
                    summary["baseline_valid"] = event["valid"]
                    summary["calibration_failures"] += not event["valid"]
            if not summary["feature_events"]:
                raise ValueError("No feature events recorded")
            summary["complete"] = True
    except (ValueError, OSError, UnicodeError) as error:
        summary["error"] = str(error)
        raise
    except KeyboardInterrupt:
        summary["error"] = "interrupted"
        raise
    finally:
        summary["host_duration_seconds"] = time.monotonic()-started
        dump(output/"session.json", summary)
    return summary
