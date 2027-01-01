/* SPDX-License-Identifier: MIT */
#include "phase.h"
#include <limits.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(OF_PHASE_DIM == 13U && OF_PHASE_BLOCK == 78U, "Revisit phase thresholds");
_Static_assert(sizeof(of_phase_detector) <= 18000U, "Check static RAM budget");

void of_phase_reset(of_phase_detector *p)
{
    if (p) memset(p, 0, sizeof(*p));
}

static int distance18(const of_profile *q, const int16_t center[OF_PHASE_DIM])
{
    int level = center[0] - q->center[0];
    int distance = 6*abs(level);
    for (unsigned i = 1; i < OF_PHASE_DIM; ++i)
        distance += abs(center[i] - q->center[i] - level);
    return distance;
}

/* A quiet transition can be closer to a preparation profile than to idle.
   Only use this secondary match after observing a drop from an armed run. */
static int near_idle(const of_profile *profiles, size_t count,
                     const int16_t center[OF_PHASE_DIM], int limit)
{
    for (size_t i = 0; i < count; ++i) {
        if (profiles[i].label == OF_SOUND_IDLE &&
            abs(center[0] - profiles[i].center[0]) <= 400 &&
            distance18(&profiles[i], center) <= 18*limit) return 1;
    }
    return 0;
}

of_sound of_phase_nearest(const of_profile *profiles, size_t count, const int16_t center[OF_PHASE_DIM])
{
    if (!profiles || !center || count < 3U || count > 16U) return OF_SOUND_UNKNOWN;
    int best[4] = {INT_MAX, INT_MAX, INT_MAX, INT_MAX};
    for (size_t n = 0; n < count; ++n) {
        const of_profile *q = &profiles[n];
        if (q->label < OF_SOUND_IDLE || q->label > OF_SOUND_RUN) return OF_SOUND_UNKNOWN;
        int distance = distance18(q, center);
        if (distance < best[q->label]) best[q->label] = distance;
    }
    of_sound winner = OF_SOUND_UNKNOWN;
    for (unsigned i = 1; i <= OF_SOUND_RUN; ++i) {
        if (best[i] == INT_MAX) return OF_SOUND_UNKNOWN;
        if (best[i] < best[winner]) winner = (of_sound)i;
    }
    /* Weighted mean absolute distance <=4 dB and inter-class margin >=0.5 dB. */
    if (best[winner] > 18*400) return OF_SOUND_UNKNOWN;
    for (unsigned i = 1; i <= OF_SOUND_RUN; ++i)
        if (i != (unsigned)winner && best[i]-best[winner] < 18*50) return OF_SOUND_UNKNOWN;
    return winner;
}

static int16_t middle(int16_t *a, unsigned n)
{
    /* At most 78 entries. After this block the entire buffer is reused. */
    for (unsigned i = 1; i < n; ++i) {
        int16_t v = a[i];
        unsigned j = i;
        while (j && a[j-1U] > v) { a[j] = a[j-1U]; --j; }
        a[j] = v;
    }
    return (int16_t)((a[(n-1U)/2U] + a[n/2U])/2);
}

static int observe(of_phase_detector *p, const of_profile *profiles, size_t count,
                   const of_features *f, int usable)
{
    if (!usable) ++p->invalid;
    else {
        unsigned at = p->n-p->invalid;
        p->samples[0][at] = (int16_t)lroundf(f->rms_dbfs*100.f);
        for (unsigned i = 0; i < OF_BANDS; ++i)
            p->samples[i+1U][at] = (int16_t)lroundf(f->bands_dbfs[i]*100.f);
    }
    if (++p->n < OF_PHASE_BLOCK) return 0;
    of_sound label = OF_SOUND_UNKNOWN;
#ifdef OF_AE_V3_C
    int stop = 0;
#ifdef OF_AE_V3_D
    int quiet_tail = 0;
#endif
#endif
    if (p->invalid <= 3U) {
        int16_t v[OF_PHASE_DIM];
        for (unsigned i = 0; i < OF_PHASE_DIM; ++i)
            v[i] = middle(p->samples[i], p->n-p->invalid);
        label = of_phase_nearest(profiles, count, v);
#ifdef OF_AE_V3_D
        /* Compare five-second medians with a prior normal block. A frozen
           first-layer fit alone may not represent the final layers. */
        if (p->phase == OF_PHASE_RUN && p->locked && !p->invalid) {
            if (!p->alarm && !p->signal_lost && v[0] >= p->running_level - 300) {
                memcpy(p->recent, v, sizeof(p->recent));
                p->have_recent = 1;
            }
            if (p->have_recent && label != OF_SOUND_RUN &&
                v[0] <= p->recent[0] - 900 && near_idle(profiles, count, v, 500)) {
                unsigned down = 0, upper = 0;
                int low = INT_MAX, high = INT_MIN;
                for (unsigned i = 1; i < OF_PHASE_DIM; ++i) {
                    int drop = p->recent[i] - v[i];
                    if (drop < low) low = drop;
                    if (drop > high) high = drop;
                    if (drop >= 400) ++down;
                    if (i >= 9U && drop >= 800) ++upper;
                }
                quiet_tail = down >= 9U && upper >= 2U && low > -800 && high - low >= 600;
            }
        }
#endif
#ifdef OF_AE_V3_C
        /* An already armed detector may see a sustained quiet transition
           instead of an exact idle match. Preserve the original votes. */
        stop = p->phase == OF_PHASE_RUN && p->locked && !p->invalid &&
               label == OF_SOUND_TRANSITION && v[0] <= p->running_level - 900 &&
               near_idle(profiles, count, v, 400);
#endif
        if (!p->locked && label == OF_SOUND_RUN) p->running_level = v[0];
        if (p->locked && p->phase == OF_PHASE_IDLE && label != OF_SOUND_RUN &&
            near_idle(profiles, count, v, 400)) label = OF_SOUND_IDLE;
    }
#ifdef OF_AE_V3_C
    p->stop_blocks = stop ? p->stop_blocks + 1U : 0U;
#endif
#ifdef OF_AE_V3_D
    /* A broadband fall with a changed spectrum must persist for three
       full blocks. Never count missing samples or a uniform gain step. */
    p->quiet_blocks = quiet_tail ? p->quiet_blocks + 1U : 0U;
#endif
    p->n = p->invalid = 0;
    if (label != p->last) p->same = 0;
    if (p->same < 100U) ++p->same;
    p->last = label;
    return 1;
}

static unsigned bits(uint32_t word)
{
    unsigned n = 0;
    while (word) { word &= word-1U; ++n; }
    return n;
}

static void clear_alarm(of_phase_detector *p)
{
    p->enter_bits = p->exit_bits = 0;
    p->falling_bits = p->deep_bits = p->quiet_bits = p->rising_bits = 0;
    p->cooldown_age = p->quiet_streak = p->confirmed = 0;
    p->reached_quiet = p->abrupt = 0;
    p->alarm = 0;
}

static void enter_idle(of_phase_detector *p)
{
#ifdef OF_AE_V3_D
    p->have_recent = p->quiet_blocks = 0;
#endif
    p->phase = OF_PHASE_IDLE;
    p->pending = p->attempts = p->retry_wait = 0;
    p->idle_high = p->idle_persistent = 0;
    clear_alarm(p);
}

static void reject_candidate(of_phase_detector *p)
{
    p->phase = OF_PHASE_UNCERTAIN;
    p->same = 0;
    p->learning_run = p->holdout = p->high = 0;
    if (p->attempts >= 3U) p->retry_wait = 6U;
}

static int next_block(of_phase_detector *p, const of_audio_model *model)
{
    if (p->phase == OF_PHASE_COOLDOWN) return 1;
#ifdef OF_AE_V3_C
#ifdef OF_AE_V3_D
    if (p->quiet_blocks >= 3U) {
        p->quiet_blocks = p->stop_blocks = 0;
        enter_idle(p);
        return 1;
    }
#endif
    if (p->stop_blocks >= 6U) {
        p->stop_blocks = 0;
        enter_idle(p);
        return 1;
    }
#endif
    if (p->last == OF_SOUND_IDLE && p->same >= 3U) {
        if (p->phase != OF_PHASE_IDLE) enter_idle(p);
        return 1;
    }
    /* Once armed, an unexplained change is evidence for the detector.
       It cannot initiate a second operating fit or disable the alarm. */
    if (p->phase == OF_PHASE_RUN) return 1;
    if (p->phase == OF_PHASE_LEARN || p->phase == OF_PHASE_CHECK) {
        if (p->phase == OF_PHASE_LEARN && p->last == OF_SOUND_RUN) ++p->learning_run;
        /* Ambiguous blocks earn no votes. Only repeated evidence of
           another known phase cancels the fit before its quality checks. */
        if ((p->last == OF_SOUND_IDLE || p->last == OF_SOUND_TRANSITION) &&
            p->same >= 2U) reject_candidate(p);
        return 1;
    }
    if (p->retry_wait) --p->retry_wait;
    unsigned required = !p->locked && p->attempts >= 3U ? 4U : 3U;
    if (p->last == OF_SOUND_RUN && p->same >= required) {
        if (p->locked) {
            p->phase = OF_PHASE_RUN;
            clear_alarm(p);
        } else if (!p->retry_wait) {
            if (!of_model_led_reset(&p->candidate, &p->fit, model, 15957U)) return 0;
            if (p->attempts < 3U) ++p->attempts;
            p->phase = OF_PHASE_LEARN;
            p->learning_run = p->holdout = p->high = 0;
        } else p->phase = OF_PHASE_UNCERTAIN;
        return 1;
    }
    if (p->last == OF_SOUND_IDLE && p->phase == OF_PHASE_IDLE) return 1;
    if (p->pending < 24U) ++p->pending;
    p->phase = (p->pending >= 24U || p->last == OF_SOUND_UNKNOWN) ?
               OF_PHASE_UNCERTAIN : OF_PHASE_TRANSITION;
    return 1;
}

static void start_check(of_phase_detector *p)
{
    /* Both the profile vote and the score budget must cover fresh data.
       Discard the partial learning block before the first holdout window. */
    p->n = p->invalid = 0;
    p->holdout = p->high = 0;
    p->phase = OF_PHASE_CHECK;
}

/* Reconstruct the fit medians from the centering shift. A falling level
   alone or a narrow-band change is insufficient evidence of spin-down. */
static void direction(of_phase_detector *p, const of_audio_model *model,
                      const float reference[OF_BANDS], const of_features *f, int usable)
{
    unsigned down = 0, upper = 0, deep = 0, rising = 0;
    for (unsigned b = 0; b < OF_BANDS; ++b) {
        float center = reference[b] + (p->fit.shifted.mean[b] - model->mean[b]);
        float drop = center - f->bands_dbfs[b];
        if (drop >= 4.f) {
            ++down;
            if (b >= 8U) ++upper;
        }
        if (b >= 8U && drop >= 8.f) ++deep;
        if (drop <= -8.f) ++rising;
    }
    int falling = usable && down >= 7U && upper >= 2U && !rising &&
                  lroundf(f->rms_dbfs * 100.f) <= p->running_level - 300;
    p->falling_bits = (p->falling_bits << 1) | (uint32_t)falling;
    p->deep_bits = (p->deep_bits << 1) | (uint32_t)(falling && deep >= 3U);
    p->rising_bits = (p->rising_bits << 1) | (uint32_t)(rising > 0U);
}

/* Blue is a bounded, unconfirmed transition. Continue scoring the frozen
   reference throughout. Contradictory evidence restores the alert. */
static void monitor_run(of_phase_detector *p, const of_profile *profiles, size_t count,
                        const of_audio_model *model, const float reference[OF_BANDS],
                        const of_features *f, float mse, of_detection *out)
{
    direction(p, model, reference, f, mse >= 0.f);
    p->enter_bits = (p->enter_bits << 1) | (uint32_t)(mse < 0.f || mse >= 3.f);
    p->exit_bits = (p->exit_bits << 1) | (uint32_t)(mse >= 0.f && mse <= 1.5f);
    if (bits(p->exit_bits) >= 24U) {
        p->phase = OF_PHASE_RUN;
        p->alarm = 0;
    } else if (p->phase == OF_PHASE_COOLDOWN) {
        int16_t v[OF_PHASE_DIM];
        v[0] = (int16_t)lroundf(f->rms_dbfs * 100.f);
        for (unsigned b = 0; b < OF_BANDS; ++b)
            v[b+1U] = (int16_t)lroundf(f->bands_dbfs[b] * 100.f);
        int quiet = mse >= 0.f && near_idle(profiles, count, v, 500);
        p->quiet_bits = (p->quiet_bits << 1) | (uint32_t)quiet;
        if (bits(p->quiet_bits) >= 24U) {
            p->reached_quiet = 1;
            ++p->quiet_streak;
        } else p->quiet_streak = 0;
        /* Look for a second drop in the upper bands. If they were already
           low at entry, require a direct match to the idle class instead.
           A single gain step must not buy the whole confirmation period. */
        if (p->cooldown_age < 16U && (p->deep_bits & 1U) &&
            (!p->abrupt || (quiet && of_phase_nearest(profiles, count, v) == OF_SOUND_IDLE)))
            ++p->confirmed;
        ++p->cooldown_age;
        if (p->signal_lost || bits(p->rising_bits & 0xffffU) >= 8U ||
            bits(p->falling_bits) < 8U ||
            (p->cooldown_age <= 16U && p->cooldown_age > p->confirmed + 6U) ||
            (p->cooldown_age >= 2U*OF_PHASE_BLOCK && !p->reached_quiet) ||
            p->cooldown_age >= 9U*OF_PHASE_BLOCK) {
            p->phase = OF_PHASE_RUN;
            p->alarm = 1;
        } else if (p->quiet_streak >= OF_PHASE_BLOCK) {
            enter_idle(p);
            *out = (of_detection){OF_NORMAL, 0.f};
            return;
        } else return;
    } else if (bits(p->enter_bits) >= 24U) {
        if (!p->alarm && !p->signal_lost && mse >= 3.f && bits(p->falling_bits) >= 20U) {
            p->phase = OF_PHASE_COOLDOWN;
            p->cooldown_age = p->quiet_streak = p->quiet_bits = 0;
            p->abrupt = bits(p->deep_bits & 0xffffU) >= 8U;
            p->confirmed = 0;
            p->reached_quiet = 0;
            return;
        }
        p->alarm = 1;
    }
    *out = (of_detection){p->alarm ? OF_ANOMALY : OF_NORMAL, mse < 0.f ? 3.f : mse};
}

int of_phase_step(of_phase_detector *p, const of_profile *profiles, size_t count,
                  const of_audio_model *model, const float reference[OF_BANDS],
                  const of_band_fit *boot_fit, const of_features *f,
                  const of_detection *base, of_detection *out)
{
    if (!p || !profiles || !model || !reference || !boot_fit || !f || !base || !out ||
        count < 3U || count > 16U || !isfinite(f->rms_dbfs) || f->rms_dbfs < OF_DB_MIN ||
        f->rms_dbfs > .01f || !isfinite(base->score) || base->score < 0.f) return 0;
    for (unsigned i = 0; i < OF_BANDS; ++i)
        if (!isfinite(f->bands_dbfs[i]) || f->bands_dbfs[i] < OF_DB_MIN || f->bands_dbfs[i] > .01f)
            return 0;
    *out = (of_detection){OF_CALIBRATING, 0.f};
    int usable = !f->clipped_samples && f->rms_dbfs >= -120.f;
    if (base->state == OF_CALIBRATING) {
        int block = observe(p, profiles, count, f, usable);
        if (block && p->last == OF_SOUND_RUN && p->startup_run < 5U) ++p->startup_run;
        if (block && (p->last == OF_SOUND_IDLE || p->last == OF_SOUND_TRANSITION))
            p->startup_other = 1U;
        return 1;
    }
    if (boot_fit->phase != OF_FIT_READY) return 0;
    if (!p->active) {
        p->active = 1;
        p->startup_idle = p->last == OF_SOUND_IDLE && p->same >= 3U;
        p->phase = p->startup_idle ? OF_PHASE_IDLE : OF_PHASE_TRANSITION;
        /* Reuse a quality-checked boot fit if a majority of its blocks
           agree and the remaining ones were ambiguous, never another class. */
        if (p->startup_run >= 3U && !p->startup_other) {
            p->fit = *boot_fit;
            p->attempts = 1U;
            start_check(p);
        }
    }
    int block = observe(p, profiles, count, f, usable);
    if (usable) {
        p->consecutive_bad = 0;
        if (p->consecutive_good < 8U) ++p->consecutive_good;
        if (p->consecutive_good >= 8U) p->signal_lost = 0;
    } else {
        p->consecutive_good = 0;
        if (p->consecutive_bad < 3U) ++p->consecutive_bad;
        if (p->consecutive_bad >= 3U) p->signal_lost = 1;
    }
    if (p->phase == OF_PHASE_IDLE && p->startup_idle && base->score >= 3.f) ++p->idle_high;
    if (block) {
        if (p->last == OF_SOUND_IDLE && p->idle_high >= 58U) {
            if (p->idle_persistent < 2U) ++p->idle_persistent;
        } else p->idle_persistent = 0;
        p->idle_high = 0;
        if (!next_block(p, model)) return 0;
    }
    if (p->phase == OF_PHASE_LEARN) {
        of_detection ignored;
        float mse;
        float limit = 3.f;
#ifdef OF_AE_V3_D
        /* On retries require all five votes before allowing more scatter.
           The independent score and holdout gates are unchanged. */
        if (p->attempts >= 2U && p->learning_run >= 5U) limit = 3.5f;
        if (!of_operating_step(&p->candidate, &p->fit, reference, f, &ignored, &mse, limit)) return 0;
#else
        if (!of_model_led_step(&p->candidate, &p->fit, reference, f, &ignored, &mse)) return 0;
#endif
        if (!usable || p->candidate.failed) reject_candidate(p);
        else if (p->candidate.ready) {
            /* Five complete votes fit in the learning period. A fourth
               positive vote is still mandatory in the independent check. */
            if (p->learning_run < 3U || p->candidate.std_db > limit) reject_candidate(p);
            else start_check(p);
        }
    } else if (p->phase == OF_PHASE_CHECK || p->phase == OF_PHASE_RUN ||
               p->phase == OF_PHASE_COOLDOWN) {
        float mse = of_fit_step(&p->fit, reference, f, 1);
        if (p->phase == OF_PHASE_CHECK) {
            if (mse < 0.f || (mse >= 3.f && ++p->high > 7U)) reject_candidate(p);
            else if ((++p->holdout % OF_PHASE_BLOCK) == 0U) {
                /* Wait once for a decisive block. Retain the cumulative
                   seven-score budget across both checks. */
                if (p->last == OF_SOUND_RUN) {
                    p->locked = 1;
                    p->phase = OF_PHASE_RUN;
                    clear_alarm(p);
                    *out = (of_detection){OF_NORMAL, mse};
                } else if (p->last != OF_SOUND_UNKNOWN || p->holdout > OF_PHASE_BLOCK)
                    reject_candidate(p);
            }
        } else {
            monitor_run(p, profiles, count, model, reference, f, mse, out);
        }
    } else if (p->phase == OF_PHASE_IDLE) {
        *out = (of_detection){p->idle_persistent >= 2U ? OF_ANOMALY : OF_NORMAL,
                              p->startup_idle ? base->score : 0.f};
    }
    if (p->signal_lost) *out = (of_detection){OF_ANOMALY, 3.f};
    return 1;
}

const char *of_phase_name(of_phase phase)
{
    switch (phase) {
    case OF_PHASE_BOOT: return "startup";
    case OF_PHASE_IDLE: return "idle";
    case OF_PHASE_TRANSITION: return "transition";
    case OF_PHASE_LEARN: return "learning";
    case OF_PHASE_CHECK: return "checking";
    case OF_PHASE_RUN: return "running";
    case OF_PHASE_UNCERTAIN: return "uncertain";
    case OF_PHASE_SIGNAL: return "signal_loss";
    case OF_PHASE_COOLDOWN: return "cooldown";
    default: return NULL;
    }
}

int of_phase_append(char *line, size_t cap, const of_phase_detector *p, const of_detection *base)
{
    return p && of_phase_append_status(line, cap, p->signal_lost ? OF_PHASE_SIGNAL : p->phase, base);
}

int of_phase_append_status(char *line, size_t cap, of_phase phase, const of_detection *base)
{
    const char *states[] = {"calibrating", "normal", "anomaly"};
    if (!line || !cap || !base || (unsigned)base->state > (unsigned)OF_ANOMALY ||
        !isfinite(base->score) || base->score < 0.f || base->score > 1000000.f) return 0;
    const char *name = of_phase_name(phase);
    const char *end = memchr(line, 0, cap);
    if (!name || !end || end-line < 2 || end[-2] != '}' || end[-1] != '\n') return 0;
    size_t at = (size_t)(end-line)-2U;
    int n = snprintf(line+at, cap-at, ",\"phase\":\"%s\",\"base_state\":\"%s\",\"base_milli\":%lu}\n",
                     name, states[base->state], (unsigned long)(base->score*1000.f));
    if (n < 0 || (size_t)n >= cap-at) { line[0] = '\0'; return 0; }
    return 1;
}
