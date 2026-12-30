"""Normalize a complete, redacted print snapshot offline (MIT). No transport or commands."""


def number(value, lo=0, hi=2**32 - 1):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 10:
        value = int(value)
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("Invalid printer counter")
    return value


def snapshot(report):
    """Accept one full snapshot, never impute fields from a previous job or delta."""
    if not isinstance(report, dict):
        raise ValueError("Expected a mapping")
    raw = report.get("print", report)
    if not isinstance(raw, dict):
        raise ValueError("Invalid print snapshot")
    state = raw.get("gcode_state")
    stage = raw.get("stage")
    new = stage.get("_id") if isinstance(stage, dict) else None
    old = raw.get("stg_cur")
    stages = {number(x, -1, 255) for x in (old, new) if x is not None}
    code = next(iter(stages)) if len(stages) == 1 else None
    out = {}
    for key, field, cap in (("layer_num", "layer", 1000000), ("total_layer_num", "total", 1000000),
                            ("mc_percent", "percent", 100), ("mc_remaining_time", "minutes", 1000000),
                            ("print_error", "error", 2**32 - 1)):
        out[field] = number(raw[key], 0, cap) if key in raw else None
    if out["layer"] is not None and out["total"] and out["layer"] > out["total"]:
        raise ValueError("Layer above total")
    # Stage 0 and 4 are the only mappings needed here. Unknown stages stay unlabeled.
    if state == "FAILED":
        status = "failed"
    elif state == "FINISH":
        status = "finished"
    elif out["error"]:
        status = "warning"
    elif state == "PAUSE":
        status = "paused"
    elif state == "RUNNING":
        status = {0: "printing", 4: "changing"}.get(code, "unknown")
    else:
        status = "unknown"
    return dict(out, status=status, stage=code)
