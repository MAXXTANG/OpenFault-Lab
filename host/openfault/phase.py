"""Experimental acoustic context for a single microphone, independent of fault scoring (MIT)."""
from collections import deque
import math
from statistics import median


PHASES = ("printing", "changing")
WINDOW = 5
MIN_SPACING = 60
SCALE_FLOOR = 2.5
MAX_DISTANCE = 3.5
MIN_MARGIN = 0.75


class History:
    """Each result at time t uses only the five complete seconds preceding t."""

    def __init__(self):
        self.buffer = deque(maxlen=WINDOW)
        self.previous = None

    def push(self, second, bands):
        if type(second) is not int or self.previous is not None and second <= self.previous:
            raise ValueError("Expect increasing integer seconds")
        if self.previous != second - 1:
            self.buffer.clear()
        self.previous = second
        if bands is None:
            self.buffer.clear()
            return None
        if len(bands) != 2 or any(not math.isfinite(x) or not -160 < x <= 0 for x in bands):
            raise ValueError("Expect two finite, non-silent dBFS levels")
        self.buffer.append(tuple(bands))
        if len(self.buffer) < WINDOW:
            return None
        return tuple(median(band) for band in zip(*self.buffer))


def contexts(seconds):
    history = History()
    for second, bands in seconds:
        yield second + 1, history.push(second, bands)


def fit(vectors, labels, cutoff):
    """Use only sparse, directly observed markers. Never fill the intervals between them."""
    selected = {k: [] for k in PHASES}
    times = {k: [] for k in PHASES}
    for t, state in sorted(labels.items()):
        if t > cutoff or state not in selected or vectors.get(t) is None:
            continue
        if times[state] and t - times[state][-1] < MIN_SPACING:
            continue
        selected[state].append(vectors[t])
        times[state].append(t)
    model = {}
    for state, points in selected.items():
        if len(points) < 2:
            raise ValueError("Need two usable observations at least 60 s apart per phase")
        center, scale = [], []
        for raw in zip(*points):
            m = median(raw)
            mad = median(abs(v - m) for v in raw)
            center.append(m)
            scale.append(max(SCALE_FLOOR, 1.4826 * mad))
        model[state] = {"center": center, "scale": scale, "markers": times[state]}
    return {"model": model, "cutoff": cutoff}


def predict(profile, vector, *, shared=False):
    """Conservative nearest profile. A match is not evidence of a mechanical condition."""
    if vector is None:
        return "unavailable"
    if len(vector) != 2 or any(not math.isfinite(x) or not -160 < x <= 0 for x in vector):
        raise ValueError("Invalid level")
    # The alternative uses one fixed dB scale for both profiles. A diffuse
    # class cannot win solely by having a larger denominator in both bands.
    distances = []
    for state in PHASES:
        ref = profile["model"][state]
        scale = (SCALE_FLOOR, SCALE_FLOOR) if shared else ref["scale"]
        distance = max(abs(vector[j] - ref["center"][j]) / scale[j] for j in range(2))
        distances.append((distance, state))
    (best, state), (other, _) = sorted(distances)
    if best > MAX_DISTANCE or other - best < MIN_MARGIN:
        return "uncertain"
    return state + "_like"


def compare(profile, vectors, labels, *, shared=False):
    """Separate calibration and follow-up. No random split of adjacent samples."""
    results = []
    for t, state in sorted(labels.items()):
        prediction = predict(profile, vectors.get(t), shared=shared)
        if t <= profile["cutoff"]:
            role = "calibration_period"
        elif t - profile["cutoff"] < WINDOW:
            role = "overlap"
        elif state not in PHASES:
            role = "other_status"
        elif prediction in ("unavailable", "uncertain"):
            role = prediction
        else:
            role = "agree" if prediction == state + "_like" else "disagree"
        results.append({"unix_sec": t, "observed": state, "acoustic": prediction, "comparison": role})
    return results
