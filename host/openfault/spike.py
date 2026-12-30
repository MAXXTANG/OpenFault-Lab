"""Transport-spike acceptance: cadence, volume, integrity and explicit non-I2S limits (MIT)."""
import statistics

SYNTHETIC_INTERVAL_MS = 65


def assess_spike(summary, rows, expected_sha256):
    failures = []
    if summary.get("transport") != "serial" or summary.get("source") != "synthetic" or summary.get("transport_spike") is not True:
        failures.append("Not an explicitly synthetic physical serial spike")
    if summary.get("elf_sha256") != expected_sha256:
        failures.append("ELF SHA-256 does not match the explicitly authorized image")
    if summary.get("baud") != 921600 or summary.get("raw_bits") != 24:
        failures.append("This gate requires the authorized 921600 / PCM24 candidate")
    if not summary.get("complete") or not summary.get("valid_for_evaluation") or summary.get("error"):
        failures.append("Capture incomplete/invalid")
    counters = ("crc_errors", "framing_errors", "missing_audio_frames", "missing_json_frames", "pattern_errors",
                "feature_sequence_gaps", "overruns")
    if any(type(summary.get(k)) is not int or summary[k] != 0 for k in counters):
        failures.append("Integrity/sequence/overrun counters are missing or nonzero")
    count = summary.get("audio_frames", 0)
    if type(count) is not int or count < 2:
        failures.append("At least two audio/feature pairs are required")
    if len(rows) != count or summary.get("feature_events") != count:
        failures.append("One-to-one audio/feature count mismatch")
    if summary.get("boot_events") != 1 or summary.get("calibration_resets") != 0:
        failures.append("Unexpected boot/B1-reset count")
    device_deltas, host_deltas, phase_errors = [], [], [0]
    elapsed = 0
    for before, after in zip(rows, rows[1:]):
        a, b = before["event"], after["event"]
        if (b["seq"]-a["seq"]) % 2**32 != 1:
            failures.append("Feature/audio sequence not consecutive")
            break
        device_deltas.append((b["uptime_ms"]-a["uptime_ms"]) % 2**32)
        elapsed += device_deltas[-1]
        phase_errors.append(elapsed-len(device_deltas)*SYNTHETIC_INTERVAL_MS)
        host_deltas.append(after["host_elapsed_ms"]-before["host_elapsed_ms"])
    mean_ms = statistics.mean(device_deltas) if device_deltas else None
    # One tick of quantization is allowed. A larger timestamp excursion must
    # recover on the next pair; a permanently slower stream cannot pass.
    jitter = [i for i, error in enumerate(phase_errors) if abs(error) > 1]
    cadence_ok = bool(device_deltas) and abs(phase_errors[-1]) <= 1 and all(
        i+1 < len(phase_errors) and abs(phase_errors[i+1]) <= 1 for i in jitter)
    if not cadence_ok:
        failures.append("Synthetic cadence must remain 65 ms with only isolated, next-pair-compensated timestamp jitter; cumulative drift fails")
    expected_count = 1+round(elapsed/SYNTHETIC_INTERVAL_MS) if device_deltas else None
    if expected_count is None or type(count) is not int or abs(count-expected_count) > 1:
        failures.append("Audio volume disagrees with first-to-last device time / 65 ms (+1 endpoint frame), tolerance one frame")
    host_span = rows[-1]["host_elapsed_ms"]-rows[0]["host_elapsed_ms"] if len(rows) > 1 else 0
    if not 600000 <= host_span <= 611050:
        failures.append("First-to-last host exposure must be 600..611.05 seconds")
    if any(ms < 0 for ms in host_deltas):
        failures.append("Host arrival timestamps move backwards")
    return {"passed": not failures, "failures": failures, "audio_frames": count,
            "expected_audio_frames_from_device_time": expected_count, "frame_count_tolerance": 1,
            "nominal_device_interval_ms": SYNTHETIC_INTERVAL_MS,
            "cadence_passed": cadence_ok, "device_span_seconds": elapsed/1000,
            "final_phase_error_ms": phase_errors[-1],
            "max_abs_phase_error_ms": max(map(abs, phase_errors)),
            "compensated_timestamp_excursions": len(jitter),
            "mean_device_interval_ms": mean_ms, "max_device_interval_ms": max(device_deltas) if device_deltas else None,
            "device_interval_histogram_ms": {str(ms): device_deltas.count(ms) for ms in sorted(set(device_deltas))},
            "first_to_last_host_seconds": host_span/1000,
            "max_host_arrival_gap_ms": max(host_deltas) if host_deltas else None,
            "timestamp_basis": "Each audio sequence paired with feature.uptime_ms; frozen frame header has no uptime field",
            "load_limit": "Synthetic spike contains no I2S ISR load. Microphone raw cadence follows I2S (1024/sample_rate_hz, approximately 64.17 ms), separately requiring overrun=0, integrity and WAV/MCU consistency."}
