"""Event-based review of explicit operator labels on the host timeline (MIT)."""
import json
from pathlib import Path
from .events import validate, unwrap, Continuity
from .session import MarkerState, printer_baseline_usable
from .pipeline import dump


def review_session(session, label_map, output):
    session = Path(session)
    summary = json.loads((session/"session.json").read_text())
    if not summary.get("complete") or summary.get("error") or summary.get("labels_complete") is False or summary.get("baseline_valid") is False:
        raise ValueError("Session or labels incomplete")
    if not isinstance(label_map, dict) or not label_map or any(v not in ("normal", "machine_change", "environment", "exclude") for v in label_map.values()):
        raise ValueError("Explicit scene-to-label mapping is required")
    markers, continuity = MarkerState(), Continuity()
    printer = "printer_model" in summary
    printer_ready = False
    active = None
    intervals, features = [], []
    previous_time = -1
    for line in (session/"events.jsonl").read_text().splitlines():
        row = json.loads(line); event = unwrap(row)
        if "event" not in row:
            raise ValueError("Operator evaluation needs saved host timestamps")
        timestamp = row["host_elapsed_ms"]
        if timestamp < previous_time:
            raise ValueError("Host timestamps moved backwards; no silent label alignment")
        previous_time = timestamp
        if event.get("type") == "marker":
            markers.apply(event)
            if event["scene"] not in label_map:
                raise ValueError("Scene has no explicit ground-truth category: " + event["scene"])
            if event["edge"] == "start":
                if printer and label_map[event["scene"]] != "exclude" and not printer_ready:
                    raise ValueError("Printer scene requires a stable baseline observed before its start")
                active = {"scene": event["scene"], "category": label_map[event["scene"]], "start_ms": timestamp}
            else:
                if timestamp <= active["start_ms"]:
                    raise ValueError("Scene duration must be positive")
                intervals.append(dict(active, end_ms=timestamp)); active = None
        else:
            kind = validate(event, summary["source"], allow_raw=bool(summary.get("raw_capture")))
            continuity.update(event, kind)
            if event.get("overruns", 0) or kind == "error":
                raise ValueError("Capture quality failure")
            if printer and kind in ("calibration_reset", "boot", "calibration_summary"):
                if active and active["category"] != "exclude":
                    raise ValueError("Printer baseline changed during a labeled scene")
                printer_ready = kind == "calibration_summary" and printer_baseline_usable(event)
            if kind == "features":
                features.append((timestamp, event))
    if markers.active or not intervals or not features or continuity.missing or continuity.boots > 1:
        raise ValueError("Incomplete labels, feature gap, reset or empty session")
    episodes, previous_anomaly = [], False
    for timestamp, event in features:
        anomaly = event["state"] == "anomaly"
        if anomaly and not previous_anomaly:
            episodes.append({"onset_host_ms": timestamp, "seq": event["seq"], "matched_scene": None})
        previous_anomaly = anomaly
    results = []
    for interval in intervals:
        samples = [e for timestamp, e in features if interval["start_ms"] <= timestamp < interval["end_ms"]]
        if interval["category"] != "exclude" and (not samples or any(e["state"] == "calibrating" for e in samples)):
            raise ValueError("Labeled scene has no features or overlaps calibration")
        match = None
        if interval["category"] in ("machine_change", "environment"):
            match = next((e for e in episodes if e["matched_scene"] is None and
                          interval["start_ms"] <= e["onset_host_ms"] < interval["end_ms"]), None)
            if match:
                match["matched_scene"] = interval["scene"]
        false = sum(interval["start_ms"] <= e["onset_host_ms"] < interval["end_ms"] for e in episodes) if interval["category"] == "normal" else 0
        results.append(dict(interval, detected=bool(match), delay_host_ms=match["onset_host_ms"]-interval["start_ms"] if match else None,
                            normal_alert_onsets=false, windows=len(samples)))
    result = {"method": "One episode onset matched to at most one operator event; onset must lie inside its interval",
              "timing_basis": "Host arrival/marker time, including buffering and operator reaction; not MCU latency or exact acoustic onset",
              "normal_exposure_seconds": sum((i["end_ms"]-i["start_ms"])/1000 for i in intervals if i["category"] == "normal"),
              "normal_alert_episodes": sum(i["normal_alert_onsets"] for i in results),
              "machine_events": sum(i["category"] == "machine_change" for i in intervals),
              "detected_machine_events": sum(i["category"] == "machine_change" and i["detected"] for i in results),
              "environment_events": sum(i["category"] == "environment" for i in intervals),
              "alerted_environment_events": sum(i["category"] == "environment" and i["detected"] for i in results),
              "scenes": results, "predicted_episodes": episodes,
              "limitations": ["No per-hour false-alert extrapolation from a short exposure.",
                              "An episode already active before B is not a detected B event.",
                              "Machine and environmental sensitivity are reported separately; scalar energy does not identify cause."]}
    dump(output, result)
    return result
