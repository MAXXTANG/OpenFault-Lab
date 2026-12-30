#!/usr/bin/env python3
"""Train a small shadow model on a reviewed v2 ICS feature journal. No board I/O (MIT)."""
import argparse
import json
import math
from pathlib import Path
import random
from statistics import fmean, stdev, median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'host'))
from openfault.events import validate, unwrap

N, H, SEED = 12, 6, 43434


def frames(lines):
    previous = None
    for line in lines:
        event = unwrap(json.loads(line))
        if event.get("type") == "marker":
            continue
        kind = validate(event, "microphone")
        if kind in ("error", "calibration_reset") or event.get("overruns"):
            raise ValueError("Separate acquisitions at errors, overruns and B1 resets")
        if kind == "boot" and previous is not None:
            raise ValueError("Separate acquisitions at boot")
        if kind != "features":
            continue
        if (event['v'] != 2 or event["sample_rate_hz"] != 15957 or
                event["clipped"] or event["rms_dbfs_centi"] < -12000):
            raise ValueError("Need valid, unclipped normal-v2 I2S input at 15957 Hz")
        if previous is not None:
            if ((event['seq'] - previous['seq']) % 2**32 != 1 or
                    not 1 <= (event['uptime_ms'] - previous['uptime_ms']) % 2**32 <= 150):
                raise ValueError("Feature sequence or uptime discontinuity")
        previous = event
        yield event['seq'], [v / 100. for v in event["bands_dbfs_centi"]]


def dot(w, x):
    return sum(a * b for a, b in zip(w, x))


def forward(model, bands):
    x = [(v - center) * scale for v, center, scale in zip(bands, model["mean"], model["inv_std"])]
    hidden = [max(0., dot(w, x) + b) for w, b in zip(model["encoder"], model["enc_bias"])]
    residual = [dot(w, hidden) + b - y for w, b, y in zip(model["decoder"], model["dec_bias"], x)]
    return x, hidden, residual


def score(model, bands):
    res = forward(model, bands)[2]
    return dot(res, res) / N


def fit(rows, epochs=25):
    if len(rows) < 64 or epochs < 1:
        raise ValueError("Need at least 64 training windows and one epoch")
    rng = random.Random(SEED)
    def init(n, m):
        bound = math.sqrt(6 / (n + m))
        return [[rng.uniform(-bound, bound) for _ in range(m)] for _ in range(n)]
    m = dict(mean=[fmean(v) for v in zip(*rows)],
             inv_std=[1 / max(1., stdev(v)) for v in zip(*rows)],
             encoder=init(H, N), enc_bias=[0.1]*H,
             decoder=init(N, H), dec_bias=[0.]*N)
    order = list(range(len(rows)))
    for epoch in range(epochs):
        rng.shuffle(order)
        step = 0.02 * (2 / N) / (1 + 0.08 * epoch)
        for idx in order:
            x, hidden, residual = forward(m, rows[idx])
            # Backpropagate through the decoder before changing its weights.
            for h, column in enumerate(zip(*m["decoder"])):
                if hidden[h] > 0:
                    update = step * dot(column, residual)
                    m["enc_bias"][h] -= update
                    for j in range(N):
                        m["encoder"][h][j] -= update * x[j]
            for j, error in enumerate(residual):
                update = step * error
                m["dec_bias"][j] -= update
                for h in range(H):
                    m["decoder"][j][h] -= update * hidden[h]
    return m


def header(m, reference=None):
    def render(value):
        if isinstance(value, list):
            return "{" + ", ".join(map(render, value)) + "}"
        if not math.isfinite(value):
            raise ValueError("Invalid trained parameter")
        return f"{value:.9e}f"
    extra = ""
    if reference is not None:
        if not isinstance(reference, list) or len(reference) != N or not all(
                type(x) in (float, int) and -160. <= x <= .01 for x in reference):
            raise ValueError("Expected twelve finite training medians in dBFS")
        extra = ("#ifdef OF_BAND_FIT\nstatic const float of_training_median[OF_BANDS] = " +
                 render(reference) + ";\n#endif\n")
    return ("/* Generated local coefficients. Feature-only feasibility experiment. */\n"
            "static const of_audio_model of_local_model = {\n" +
            "".join(f"    .{key} = {render(value)},\n" for key, value in m.items()) + "};\n" + extra)


def stats(model, part):
    values = sorted(score(model, b) for _, b in part)
    return dict(first=part[0][0], last=part[-1][0], n=len(values), mean_mse=fmean(values),
                median_mse=median(values), p95_mse=values[math.ceil(len(values)*.95)-1])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--train-windows", type=int, required=True)
    p.add_argument("--guard-windows", type=int, default=16)
    p.add_argument("--band-reference", action="store_true", help="Include per-band medians from the training prefix")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    with args.input.open() as f:
        rows = list(frames(f))
    n, guard = args.train_windows, args.guard_windows
    if n < 64 or guard < 0 or len(rows) < n+guard+1:
        p.error("Provide a training prefix, a nonnegative guard and unused later windows")
    train, later = rows[:n], rows[n+guard:]
    model = fit([b for _, b in train])
    result = dict(seed=SEED, train=stats(model, train), guard_windows=guard,
                  later=stats(model, later), parameters=162, normalization_values=24,
                  scope="One feature stream. Reconstruction only. No fault labels or classification.")
    if args.band_reference:
        result["training_median_dbfs"] = [median(column) for column in zip(*(b for _, b in train))]
    encoded = json.dumps(result, indent=2, allow_nan=False)
    content = header(model, result.get("training_median_dbfs"))
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out/"weights.h").write_text(content)
    (args.out/"model.json").write_text(json.dumps(model, indent=2, allow_nan=False)+"\n")
    (args.out/"metrics.json").write_text(encoded+"\n")
    print(encoded)


if __name__ == "__main__":
    main()
