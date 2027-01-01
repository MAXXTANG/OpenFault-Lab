/* SPDX-License-Identifier: MIT */
#include "temporal.h"

_Static_assert(OF_BANDS == 12U, "Recheck frequency groups");
_Static_assert(sizeof(of_temporal) <= 160U, "Review temporal memory budget");

static unsigned votes(uint32_t v)
{
    unsigned count = 0;
    while (v) { v &= v - 1U; ++count; }
    return count;
}

static void learn(of_temporal *s, const of_features *f)
{
    /* Running mean during warmup, then about 16 s of effective history. */
    if (s->warm < 256U) ++s->warm;
    const float alpha = 1.f / (float)s->warm;
    s->level += alpha * (f->rms_dbfs - s->level);
    for (unsigned i = 0; i < OF_BANDS; ++i)
        s->band[i] += alpha * (f->bands_dbfs[i] - s->band[i]);
}

of_phase of_temporal_step(of_temporal *s, const of_features *f, of_phase phase,
                          of_detection *out)
{
    if (phase != OF_PHASE_RUN || f->clipped_samples || f->rms_dbfs < -120.f) {
        *s = (of_temporal){0};
        return phase;
    }
    const int alarm = out->state == OF_ANOMALY;
    if (s->warm < 156U) {
        if (!alarm) learn(s, f);
        return phase;
    }

    const float drop = s->level - f->rms_dbfs;
    float low = 0.f, high = 0.f;
    unsigned falling = 0, rising = 0, narrow = 0;
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        float delta = s->band[i] - f->bands_dbfs[i];
        if (i < 6U) low += delta;
        else {
            high += delta;
            if (delta >= 6.f) ++falling;
        }
        /* Absolute and level-normalized excess must persist in one band. */
        int excess = delta <= -10.f && drop - delta >= 10.f;
        s->rise[i] = (s->rise[i] << 1) | (uint32_t)excess;
        if (votes(s->rise[i]) >= 24U) narrow = 1;
        if (delta < -8.f) ++rising;
    }
    low /= 6.f;
    high /= 6.f;
    int split = falling >= 5U && high >= 9.f && high - low >= 6.f &&
                drop >= 0.f && drop < 10.f && !rising;
    s->split_drop = (s->split_drop << 1) | (uint32_t)split;

    if (!alarm) {
        s->age = s->contrary = s->quiet = s->blocked = 0;
#ifdef OF_OFFLINE_LATE_SPLIT
        s->pending = 0;
#endif
        if (!narrow) learn(s, f);
    }
    if (narrow) {
        out->state = OF_ANOMALY;
        s->blocked = 1;
        return phase;
    }
    if (!alarm) return phase;

    /* Only a new alarm may become an unconfirmed finishing transition.
       A broad, simultaneous collapse remains an unexplained stop. */
    if (!s->age && votes(s->split_drop & 0xffffffU) < 12U) {
#ifdef OF_OFFLINE_LATE_SPLIT
        /* Keep red while testing a weak, high-band-led onset. */
        if (falling >= 5U && high >= 8.f && high - low >= 6.f &&
            drop >= 0.f && drop < 10.f && !rising)
            s->pending = 1;
        else
#endif
            s->blocked = 1;
    }
    if (s->blocked) return phase;
    ++s->age;
    /* Require about one second of quiet evidence in the first six
       seconds. A contradictory two-second stretch, or a minute without
       resolution by D, restores the alarm for the rest of this episode. */
    if (drop >= 9.f && high >= 7.f) ++s->quiet;
    s->contrary = rising || drop < 2.f || high < 3.f ? s->contrary + 1U : 0U;
    unsigned quiet_deadline = 94U;
#ifdef OF_OFFLINE_LATE_SPLIT
    if (s->pending > 1U) quiet_deadline += s->pending;
#endif
    if (s->contrary >= 32U || (s->quiet < 16U && s->age >= quiet_deadline) || s->age >= 935U) {
        s->blocked = 1;
        return phase;
    }
#ifdef OF_OFFLINE_LATE_SPLIT
    if (s->pending == 1U) {
        /* Require twelve consecutive split windows within 1.54 s.
           Measure quiet only after confirmation. Keep the overall cap. */
        if (rising || s->age > 24U) s->blocked = 1;
        if (s->blocked || s->age < 12U || (s->split_drop & 0xfffU) != 0xfffU)
            return phase;
        s->pending = s->age;
        s->quiet = 0;
    }
    if (s->pending > 1U && s->quiet < 16U) return phase;
#endif
    *out = (of_detection){OF_CALIBRATING, 0.f};
    return OF_PHASE_COOLDOWN;
}
