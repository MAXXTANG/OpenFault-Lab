"""Operator metadata and scene markers, independent of detector predictions (MIT)."""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from .pipeline import SLUG

REQUIRED = {"session_id", "device_id", "fan_model", "supply_voltage_v", "microphone_distance_cm",
            "microphone_direction", "fixture", "firmware_commit", "elf_sha256", "schema_version",
            "raw_capture", "environment", "operator_notes", "dataset_license"}
PRINTER_REQUIRED = (REQUIRED - {"fan_model", "supply_voltage_v"}) | {"printer_model", "print_job", "reference_phase"}
PRINTER_STD_LIMIT_CENTI = 300


def printer_baseline_usable(calibration):
    """Screen older firmware from its rounded summary without changing the MCU verdict."""
    return bool(calibration and calibration["valid"] and calibration["std_db_centi"] <= PRINTER_STD_LIMIT_CENTI)


def load_metadata(path, transport_spike=False):
    doc = json.loads(Path(path).read_text())
    validate_metadata(doc, transport_spike)
    return doc


def validate_metadata(doc, transport_spike=False):
    if not isinstance(doc, dict) or set(doc) not in (REQUIRED, PRINTER_REQUIRED):
        raise ValueError("Use the exact fan or printer session template in dataset/")
    printer = "printer_model" in doc
    if printer and (transport_spike or doc["raw_capture"] is not False or doc["schema_version"] != 2):
        raise ValueError("Printer sessions require feature-only v2 monitoring")
    for key in ("session_id", "device_id"):
        if not isinstance(doc[key], str) or not SLUG.fullmatch(doc[key]):
            raise ValueError("Invalid anonymous session/device ID")
    for key, digits in (("firmware_commit", 40), ("elf_sha256", 64)):
        if not isinstance(doc[key], str) or not re.fullmatch("[0-9a-f]{"+str(digits)+"}", doc[key]):
            raise ValueError("Invalid firmware provenance hash")
        if doc[key] == "0"*digits:
            raise ValueError("Replace template hashes before recording")
    for key in {"supply_voltage_v", "microphone_distance_cm"}.intersection(doc):
        if transport_spike and doc[key] is None:
            continue
        if type(doc[key]) not in (int, float) or not math.isfinite(doc[key]) or doc[key] <= 0:
            raise ValueError("Fixture voltage/distance must be positive measured numbers")
    for key in set(doc)-{"schema_version", "raw_capture", "supply_voltage_v", "microphone_distance_cm"}:
        if not isinstance(doc[key], str) or not doc[key].strip() or len(doc[key]) > 2048:
            raise ValueError("Invalid metadata text")
        if doc[key].startswith("REPLACE_"):
            raise ValueError("Replace template fields before recording")
    if type(doc["schema_version"]) is not int or doc["schema_version"] not in (1, 2) or type(doc["raw_capture"]) is not bool:
        raise ValueError("Invalid metadata schema/mode")


def validate_marker(event):
    if (not isinstance(event, dict) or set(event) != {"type", "scene", "edge", "marker_id"} or
            event["type"] != "marker" or not isinstance(event["scene"], str) or not SLUG.fullmatch(event["scene"]) or
            event["edge"] not in ("start", "end") or type(event["marker_id"]) is not int or event["marker_id"] < 1):
        raise ValueError("Invalid operator scene marker")
    return event


def marker_row(scene, edge, marker_id, elapsed_ms):
    event = validate_marker({"type": "marker", "scene": scene, "edge": edge, "marker_id": marker_id})
    return {"host_time_utc": datetime.now(timezone.utc).isoformat(), "host_elapsed_ms": elapsed_ms, "event": event}


class MarkerState:
    def __init__(self):
        self.active = None
        self.last_id = 0

    def apply(self, event):
        validate_marker(event)
        if event["marker_id"] <= self.last_id:
            raise ValueError("Marker IDs must increase")
        if event["edge"] == "start":
            if self.active is not None:
                raise ValueError("End the active scene first")
            self.active = event["scene"]
        else:
            if self.active != event["scene"]:
                raise ValueError("Marker end has no matching scene start")
            self.active = None
        self.last_id = event["marker_id"]
