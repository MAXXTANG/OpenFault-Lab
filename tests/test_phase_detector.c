/* SPDX-License-Identifier: MIT */
#include "phase.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

#define CHECK(exp) do { if (!(exp)) { fprintf(stderr, "Phase test failed at line %d: %s\n", \
                         __LINE__, #exp); return 1; } } while (0)
static of_audio_model model;
static float reference[OF_BANDS];
static of_profile profiles[3];
static of_phase_detector p;
static of_acoustic_detector base;
static of_band_fit fit;
static of_detection decision, boot;

static of_features sound(int level)
{
    of_features f = {.rms_dbfs = (float)level};
    for (unsigned i = 0; i < OF_BANDS; ++i) f.bands_dbfs[i] = f.rms_dbfs - 10.f;
    return f;
}

static int reset(void)
{
    of_phase_reset(&p);
    return of_model_led_reset(&base, &fit, &model, 15957U);
}

static int feed(of_features f, unsigned windows)
{
    for (unsigned i = 0; i < windows; ++i) {
        float score;
        if (!of_model_led_step(&base, &fit, reference, &f, &boot, &score) ||
            !of_phase_step(&p, profiles, 3, &model, reference, &fit, &f, &boot, &decision)) return 0;
    }
    return 1;
}

static int check_cooldown(of_features run, of_features quiet)
{
    of_features dip = sound(-60), attenuated = sound(-63), bad = run;
    CHECK(reset() && feed(run, 538) && p.phase == OF_PHASE_RUN);
    of_band_fit frozen = p.fit;
    CHECK(feed(dip, 23) && p.phase == OF_PHASE_RUN);
    CHECK(feed(dip, 1) && p.phase == OF_PHASE_COOLDOWN);
    CHECK(decision.state == OF_CALIBRATING && decision.score == 0.f);
    char line[192] = "{}\n";
    CHECK(of_phase_append(line, sizeof(line), &p, &boot) && strstr(line, "cooldown"));
    CHECK(feed(attenuated, 30) && feed(quiet, 110) && p.phase == OF_PHASE_IDLE);
    CHECK(decision.state == OF_NORMAL && p.locked);
    CHECK(feed(run, 4U*OF_PHASE_BLOCK) && p.phase == OF_PHASE_RUN);
    CHECK(!memcmp(&p.fit, &frozen, sizeof(frozen)));

    /* An abrupt gain step must either match idle or fail quickly. */
    CHECK(feed(attenuated, 24+6) && p.abrupt && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(attenuated, 1) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && feed(quiet, 24) && p.abrupt && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(quiet, 110) && p.phase == OF_PHASE_IDLE && decision.state == OF_NORMAL);
    CHECK(feed(run, 4U*OF_PHASE_BLOCK) && p.phase == OF_PHASE_RUN);
    /* A two-stage drop with no quiet match must time out red. */
    CHECK(feed(dip, 24) && feed(attenuated, 155) && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(attenuated, 1) && p.phase == OF_PHASE_RUN && decision.state == OF_ANOMALY);
    CHECK(feed(attenuated, 40) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && decision.state == OF_NORMAL);
    /* A short quiet dip cannot extend the transition indefinitely. */
    CHECK(feed(dip, 24) && feed(quiet, 40) && p.reached_quiet);
    CHECK(feed(attenuated, 9U*OF_PHASE_BLOCK-41U) && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(attenuated, 1) && p.phase == OF_PHASE_RUN && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && decision.state == OF_NORMAL);
    /* Sustained gain, shallow attenuation and spectral loss with no
       corresponding level change are distinct from a normal stop. */
    CHECK(feed(sound(-46), 24) && decision.state == OF_ANOMALY);
    CHECK(feed(attenuated, 32) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && decision.state == OF_NORMAL);
    CHECK(feed(dip, 24) && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(dip, 16) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && decision.state == OF_NORMAL);
    bad = attenuated;
    bad.rms_dbfs = run.rms_dbfs;
    CHECK(feed(bad, 24) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && feed(dip, 24) && feed(attenuated, 16) && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(sound(-46), 8) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && feed(attenuated, 24) && p.phase == OF_PHASE_COOLDOWN);
    bad.clipped_samples = 1;
    CHECK(feed(bad, 3) && p.signal_lost && decision.state == OF_ANOMALY);
    CHECK(feed(run, 32) && decision.state == OF_NORMAL);
    CHECK(!memcmp(&p.fit, &frozen, sizeof(frozen)));
    CHECK(feed(dip, 24) && feed(attenuated, 16) && p.phase == OF_PHASE_COOLDOWN);
    CHECK(feed(run, 24) && p.phase == OF_PHASE_RUN && decision.state == OF_NORMAL);
    CHECK(!memcmp(&p.fit, &frozen, sizeof(frozen)));
    return 0;
}

static int check_qualification(of_features run, of_features quiet)
{
    /* Simulate ambiguous phase labels without perturbing the independent
       MSE check. No unknown block earns a running vote. */
    int16_t saved = profiles[2].center[0];
    CHECK(reset() && feed(run, 234));
    profiles[2].label = OF_SOUND_TRANSITION;
    profiles[1].label = OF_SOUND_RUN;
    CHECK(feed(run, 226) && p.startup_other);
    profiles[2].label = OF_SOUND_RUN;
    profiles[1].label = OF_SOUND_TRANSITION;
    CHECK(feed(run, 1) && p.phase == OF_PHASE_TRANSITION && !p.locked);

    CHECK(reset() && feed(run, 234));
    profiles[2].center[0] = -10000;
    CHECK(feed(run, 226) && p.startup_run == 3U && !p.startup_other);
    CHECK(feed(run, 78) && p.phase == OF_PHASE_CHECK && !p.locked);
    profiles[2].center[0] = saved;
    CHECK(feed(run, 78) && p.phase == OF_PHASE_RUN && p.locked);
    CHECK(reset() && feed(run, 234));
    profiles[2].center[0] = -10000;
    CHECK(feed(run, 226+156) && p.phase == OF_PHASE_UNCERTAIN && !p.locked);
    profiles[2].center[0] = saved;
    /* Entire holdout block must be fresh. A second block does not reset
       the seven-high-score budget. */
    CHECK(reset() && feed(run, 460));
    profiles[2].center[0] = -10000;
    of_features high = run;
    high.bands_dbfs[3] += 20.f;
    CHECK(feed(high, 7) && feed(run, 71) && p.phase == OF_PHASE_CHECK);
    CHECK(p.n == 0U && p.high == 7U && p.holdout == OF_PHASE_BLOCK);
    profiles[2].center[0] = saved;
    CHECK(feed(high, 1) && p.phase == OF_PHASE_UNCERTAIN && !p.locked);
    CHECK(reset() && feed(quiet, 468) && feed(run, 234));
    of_features invalid = run;
    invalid.clipped_samples = 1;
    for (unsigned i = 0; i < 3; ++i) {
        CHECK(p.phase == OF_PHASE_LEARN && feed(invalid, 1));
        CHECK(p.phase == OF_PHASE_UNCERTAIN && !p.locked);
        if (i < 2U) CHECK(feed(run, 233));
    }
    CHECK(p.retry_wait == 6U && feed(run, 466));
    CHECK(p.phase != OF_PHASE_LEARN && !p.locked);
    CHECK(feed(run, 1) && p.phase == OF_PHASE_LEARN);
    CHECK(feed(run, 459+78) && p.phase == OF_PHASE_RUN && p.locked);
    return 0;
}

int main(void)
{
    const int levels[3] = {-70, -35, -55};
    of_features quiet = sound(-70), prep = sound(-35), run = sound(-55), bad = run;
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        model.mean[i] = reference[i] = -65.f;
        model.inv_std[i] = 1.f;
    }
    for (unsigned k = 0; k < 3; ++k) {
        profiles[k].label = (of_sound)(k+1U);
        for (unsigned j = 0; j < OF_PHASE_DIM; ++j)
            profiles[k].center[j] = (int16_t)(levels[k]*100 - (j ? 1000 : 0));
    }
    CHECK(of_phase_nearest(profiles, 3, profiles[0].center) == OF_SOUND_IDLE);
    CHECK(of_phase_nearest(profiles, 3, profiles[2].center) == OF_SOUND_RUN);
    CHECK(of_phase_nearest(profiles, 2, profiles[1].center) == OF_SOUND_UNKNOWN);
    int16_t tie[OF_PHASE_DIM];
    for (unsigned i = 0; i < OF_PHASE_DIM; ++i) tie[i] = (int16_t)(profiles[0].center[i]+750);
    CHECK(of_phase_nearest(profiles, 3, tie) == OF_SOUND_UNKNOWN);
    CHECK(reset() && feed(quiet, 460) && decision.state == OF_CALIBRATING);
    CHECK(feed(quiet, 8) && p.phase == OF_PHASE_IDLE && decision.state == OF_NORMAL);
    CHECK(feed(prep, 8) && feed(quiet, 70) && p.phase == OF_PHASE_IDLE);
    CHECK(feed(prep, 78U*6) && p.phase == OF_PHASE_TRANSITION && !p.locked);
    CHECK(feed(prep, 78U*20) && p.phase == OF_PHASE_UNCERTAIN && decision.state == OF_CALIBRATING);
    CHECK(feed(run, 78U*3) && p.phase == OF_PHASE_LEARN);
    CHECK(feed(run, 459) && p.phase == OF_PHASE_CHECK && !p.locked);
    CHECK(feed(run, 78) && p.phase == OF_PHASE_RUN && p.locked && decision.state == OF_NORMAL);
    CHECK(boot.state == OF_ANOMALY);
    of_band_fit frozen = p.fit;
    bad.bands_dbfs[3] -= 20.f;
    CHECK(feed(bad, 10) && feed(run, 40) && decision.state == OF_NORMAL);
    CHECK(feed(bad, 23) && decision.state == OF_NORMAL);
    CHECK(feed(bad, 1) && decision.state == OF_ANOMALY);
    CHECK(feed(bad, 240) && p.phase == OF_PHASE_RUN && decision.state == OF_ANOMALY);
    CHECK(feed(run, 23) && decision.state == OF_ANOMALY);
    CHECK(feed(run, 1) && decision.state == OF_NORMAL);
    CHECK(feed(quiet, 78U*4) && p.phase == OF_PHASE_IDLE && p.locked);
    CHECK(feed(run, 78U*4) && p.phase == OF_PHASE_RUN && p.locked);
    CHECK(!memcmp(&p.fit, &frozen, sizeof(frozen)));
    bad = run;
    bad.clipped_samples = 1;
    CHECK(feed(bad, 3) && p.signal_lost && decision.state == OF_ANOMALY);
    char buf[200] = "{}\n", tiny[4] = "{}\n";
    CHECK(of_phase_append(buf, sizeof(buf), &p, &boot) && strstr(buf, "signal_loss"));
    CHECK(!of_phase_append(tiny, sizeof(tiny), &p, &boot));
    CHECK(feed(run, 7) && p.signal_lost);
    CHECK(feed(run, 1) && !p.signal_lost);
    CHECK(reset() && !p.locked && !p.active && !p.attempts && !p.signal_lost);
    CHECK(feed(run, 460) && feed(run, 77) && p.phase == OF_PHASE_CHECK && !p.locked);
    CHECK(feed(run, 1) && p.phase == OF_PHASE_RUN && p.locked);
    CHECK(reset() && feed(run, 460) && feed(bad, 1) && p.phase == OF_PHASE_UNCERTAIN && !p.locked);
    CHECK(reset() && feed(quiet, 468) && feed(run, 234));
    CHECK(feed(bad, 1) && !p.locked && p.phase == OF_PHASE_UNCERTAIN);
    CHECK(reset() && feed(run, 460));
    bad = run;
    bad.bands_dbfs[3] += 20.f;
    CHECK(feed(bad, 8) && !p.locked && p.phase == OF_PHASE_UNCERTAIN);
    CHECK(reset() && feed(quiet, 468) && feed(sound(-110), 78U*4));
    CHECK(!p.locked && p.phase == OF_PHASE_UNCERTAIN);
    CHECK(reset() && feed(quiet, 468) && feed(run, 234));
    CHECK(feed(prep, 78U*3) && !p.locked && p.phase != OF_PHASE_RUN);
#ifdef OF_AE_V3_C
    /* Make the quiet sound closer to a transition than idle. An existing
       alert must survive an interrupted quiet streak and short pauses. */
    of_profile old = profiles[1];
    of_features ending = sound(-68);
    for (unsigned j = 0; j < OF_PHASE_DIM; ++j)
        profiles[1].center[j] = (int16_t)(profiles[0].center[j]+200);
    CHECK(reset() && feed(run, 538) && p.locked);
    frozen = p.fit;
    CHECK(feed(bad, 78) && p.alarm);
    CHECK(feed(ending, 5U*78U) && p.alarm && p.stop_blocks == 5U);
    CHECK(feed(bad, 78) && p.alarm && !p.stop_blocks);
    CHECK(feed(ending, 6U*78U-1U) && p.alarm);
    CHECK(feed(ending, 1) && p.phase == OF_PHASE_IDLE && !p.alarm);
    CHECK(feed(run, 4U*78U) && p.phase == OF_PHASE_RUN && p.locked);
    CHECK(!memcmp(&p.fit, &frozen, sizeof(frozen)));
#ifdef OF_AE_V3_D
    /* An already latched alarm must not clear on two quiet blocks,
       a flat gain shift, or missing samples. */
    CHECK(reset() && feed(run, 538+78) && p.have_recent);
    CHECK(feed(bad, 78) && p.alarm);
    CHECK(feed(ending, 78*3) && p.alarm && !p.quiet_blocks);
    of_features tail = ending;
    tail.bands_dbfs[0] += 7.f;
    CHECK(feed(tail, 78*2) && p.quiet_blocks == 2U && p.alarm);
    of_features missing = tail;
    missing.clipped_samples = 1;
    CHECK(feed(missing, 78) && p.signal_lost && !p.quiet_blocks);
    CHECK(feed(tail, 78*3-1) && p.alarm && p.quiet_blocks == 2U);
    CHECK(feed(tail, 1) && p.phase == OF_PHASE_IDLE && !p.have_recent);
    CHECK(feed(run, 4*78) && p.locked && p.phase == OF_PHASE_RUN);
#endif
    profiles[1] = old;
    base.failed = 1;
    base.failure_reason = OF_CAL_UNSTABLE;
    CHECK(!of_retry_due(&base, 2, 3230) && of_retry_due(&base, 2, 3231));
    CHECK(!of_retry_due(&base, 3, 9999));
    base.failure_reason = OF_CAL_NO_SIGNAL;
    CHECK(!of_retry_due(&base, 2, 9999));
#endif
    CHECK(check_cooldown(run, quiet) == 0);
    CHECK(check_qualification(run, quiet) == 0);
    CHECK(!of_phase_name((of_phase)999));
    bad.bands_dbfs[0] = NAN;
    CHECK(!of_phase_step(&p, profiles, 3, &model, reference, &fit, &bad, &boot, &decision));
    return 0;
}
