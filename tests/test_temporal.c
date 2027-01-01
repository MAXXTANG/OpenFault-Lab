/* SPDX-License-Identifier: MIT */
#include "temporal.h"
#include <stdio.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "failed line %d\n", __LINE__); return 1; } } while (0)

static of_temporal s;
static of_detection out;

static of_phase feed(of_features f, unsigned n, int alarm)
{
    of_phase phase = OF_PHASE_RUN;
    while (n--) {
        out = (of_detection){alarm ? OF_ANOMALY : OF_NORMAL, alarm ? 4.f : 1.f};
        phase = of_temporal_step(&s, &f, OF_PHASE_RUN, &out);
    }
    return phase;
}

int main(void)
{
    of_features run = {.rms_dbfs = -50.f};
    for (unsigned i = 0; i < OF_BANDS; ++i) run.bands_dbfs[i] = -70.f;
    of_features split = run, stop = run, tone = run;
    split.rms_dbfs -= 4.f;
    stop.rms_dbfs -= 14.f;
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        if (i >= 6U) split.bands_dbfs[i] -= 14.f;
        stop.bands_dbfs[i] -= 14.f;
    }
    tone.bands_dbfs[9] += 14.f;
    feed(run, 256, 0);
    of_temporal warm = s;
    CHECK(feed(tone, 23, 0) == OF_PHASE_RUN && out.state == OF_NORMAL);
    feed(tone, 1, 0);
    CHECK(out.state == OF_ANOMALY);
    feed(run, 9, 0);
    CHECK(out.state == OF_NORMAL);
    s = warm;
    feed(tone, 4, 0);
    feed(run, 32, 0);
    CHECK(out.state == OF_NORMAL);
    CHECK(feed(stop, 1, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    CHECK(feed(split, 24, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);

    s = warm;
    feed(split, 16, 0);
    CHECK(feed(split, 1, 1) == OF_PHASE_COOLDOWN && out.state == OF_CALIBRATING);
    of_temporal pending = s;
    CHECK(feed(split, 93, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    s = pending;
    CHECK(feed(stop, 64, 1) == OF_PHASE_COOLDOWN);
    CHECK(feed(tone, 24, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    CHECK(feed(stop, 64, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    s = pending;
    CHECK(feed(stop, 933, 1) == OF_PHASE_COOLDOWN);
    CHECK(feed(stop, 1, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    s = pending;
    CHECK(feed(run, 32, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    s = pending;
    stop.clipped_samples = 1;
    CHECK(feed(stop, 1, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY && !s.warm);
    s = pending;
    CHECK(of_temporal_step(&s, &run, OF_PHASE_SIGNAL, &out) == OF_PHASE_SIGNAL);
    CHECK(out.state == OF_ANOMALY && !s.warm && !s.age);
#ifdef OF_OFFLINE_LATE_SPLIT
    stop.clipped_samples = 0;
    s = warm;
    CHECK(feed(split, 11, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    CHECK(feed(split, 1, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    of_temporal late = s;
    CHECK(feed(stop, 15, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    CHECK(feed(stop, 1, 1) == OF_PHASE_COOLDOWN);
    CHECK(feed(tone, 24, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    s = late;
    CHECK(feed(split, 94, 1) == OF_PHASE_RUN && s.blocked);
    CHECK(feed(stop, 32, 1) == OF_PHASE_RUN && out.state == OF_ANOMALY);
    s = warm;
    feed(split, 1, 1);
    feed(stop, 24, 1);
    CHECK(feed(split, 12, 1) == OF_PHASE_RUN && s.blocked);
    s = warm;
    feed(split, 2, 1);
    feed(tone, 1, 1);
    CHECK(feed(split, 12, 1) == OF_PHASE_RUN && s.blocked);
    s = late;
    feed(run, 1, 0);
    CHECK(!s.pending && !s.age && !s.blocked);
#endif
    printf("Temporal state: %zu bytes\n", sizeof s);
    return 0;
}
