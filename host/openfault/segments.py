"""Non-overlapping acoustic feature summaries and independent point observations (MIT)."""
from collections import defaultdict
import math
from statistics import median

BANDS = 12
DURATION = 10
FLOOR_DB = 2.5


def powers(levels):
    if len(levels) != BANDS or any(type(x) not in (int, float) or not math.isfinite(x)
                                  or not -160 <= x <= 0 for x in levels):
        raise ValueError("Expected twelve dBFS band levels")
    return [10 ** (x / 10) for x in levels]


def log_level(p):
    return 10 * math.log10(max(1e-16, p))


def mean_bands(frames):
    """Average in power units. Each window in one input must have the same duration."""
    sums = [0.] * BANDS
    count = 0
    for frame in frames:
        sums = [a + b for a, b in zip(sums, powers(frame))]
        count += 1
    if not count:
        raise ValueError("Empty interval")
    return [log_level(p / count) for p in sums]


def segments(seconds, marks, *, session, channel):
    """Input tuples contain second start and dBFS vector or None. Marks are points only."""
    if not session or not channel:
        raise ValueError("Missing session or channel")
    observations = defaultdict(list)
    for t, status in marks.items():
        if type(t) is not int:
            raise ValueError("Expected integer observation time")
        observations[t // DURATION * DURATION].append((t, status))
    previous = None
    chunk = []
    for t, bands in seconds:
        if type(t) is not int or previous is not None and t <= previous:
            raise ValueError("Seconds must increase strictly")
        if previous != t - 1 or t % DURATION == 0 or bands is None:
            chunk.clear()
        previous = t
        if bands is not None:
            chunk.append(bands)
        if len(chunk) != DURATION:
            continue
        start = t + 1 - DURATION
        points = sorted(observations.get(start, []))
        states = {state for _, state in points}
        observed = next(iter(states)) if len(states) == 1 else "mixed" if states else "unobserved"
        avg = mean_bands(chunk)
        level = log_level(sum(powers(avg)))
        levels = [log_level(sum(powers(frame))) for frame in chunk]
        typical = [median(values) for values in zip(*chunk)]
        typical_level = log_level(sum(powers(typical)))
        center = median(levels)
        yield dict(session=session, channel=channel, start=start, end=t + 1,
                   observed=observed, point_times=[s for s, _ in points], level=level,
                   peak_excess=max(levels) - center,
                   elevated_seconds=sum(level - center >= 10. for level in levels),
                   bands=avg, shape=[v - level for v in avg],
                   typical_shape=[v - typical_level for v in typical])


def fit_print_reference(rows, cutoff):
    """Use separated, observed printing anchors from the chosen prefix of one acquisition."""
    selected = []
    for r in rows:
        if r["end"] > cutoff or r["observed"] != "printing":
            continue
        if selected and r["start"] - selected[-1]["start"] < 60:
            continue
        selected.append(r)
    if len(selected) < 3:
        raise ValueError("Need at least three distinct printing anchors")
    identities = {(r["session"], r["channel"]) for r in selected}
    if len(identities) != 1:
        raise ValueError("Use a single reference session and channel")
    session, channel = identities.pop()
    model = {"session": session, "channel": channel, "cutoff": cutoff,
             "starts": [r["start"] for r in selected]}
    for key in ("bands", "shape", "typical_shape"):
        centers = []
        scales = []
        for values in zip(*(r[key] for r in selected)):
            center = median(values)
            centers.append(center)
            scales.append(max(FLOOR_DB, 1.4826 * median(abs(x - center) for x in values)))
        model[key] = {"center": centers, "scale": scales}
    return model


def score(row, model):
    """Experimental diagonal distances. Do not convert these rankings to faults."""
    if row["channel"] != model["channel"]:
        raise ValueError("Reference channel mismatch")
    if row["session"] == model["session"] and row["start"] < model["cutoff"]:
        return None
    result = {}
    for key in ("bands", "shape", "typical_shape"):
        profile = model[key]
        squared = [((x - center) / scale) ** 2
                   for x, center, scale in zip(row[key], profile["center"], profile["scale"])]
        if len(squared) != BANDS or any(not math.isfinite(x) for x in squared):
            raise ValueError("Invalid vector or profile")
        result[key] = math.sqrt(sum(squared) / BANDS)
    return result
