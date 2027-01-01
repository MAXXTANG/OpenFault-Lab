/* SPDX-License-Identifier: MIT */
#ifndef OF_PHASE_H
#define OF_PHASE_H
#include "model_led.h"

#define OF_PHASE_BLOCK 78U
#define OF_PHASE_DIM (OF_BANDS + 1U)
typedef enum { OF_SOUND_UNKNOWN, OF_SOUND_IDLE, OF_SOUND_TRANSITION, OF_SOUND_RUN } of_sound;
typedef struct { of_sound label; int16_t center[OF_PHASE_DIM]; } of_profile;
typedef enum { OF_PHASE_BOOT, OF_PHASE_IDLE, OF_PHASE_TRANSITION, OF_PHASE_LEARN,
               OF_PHASE_CHECK, OF_PHASE_RUN, OF_PHASE_UNCERTAIN, OF_PHASE_SIGNAL,
               OF_PHASE_COOLDOWN } of_phase;

/* The original boot fit lives in the caller. This second fit has independent
   storage. A committed operating reference is never overwritten automatically. */
typedef struct {
    of_acoustic_detector candidate;
    of_band_fit fit;
    int16_t samples[OF_PHASE_DIM][OF_PHASE_BLOCK];
    unsigned n, invalid, consecutive_bad, consecutive_good;
    unsigned same, startup_run, startup_other, learning_run, attempts, pending, retry_wait;
    unsigned holdout, high, idle_high, idle_persistent;
    uint32_t enter_bits, exit_bits;
    uint32_t falling_bits, deep_bits, quiet_bits, rising_bits;
#ifdef OF_AE_V3_C
    unsigned stop_blocks;
#ifdef OF_AE_V3_D
    unsigned quiet_blocks, have_recent;
    int16_t recent[OF_PHASE_DIM];
#endif
#endif
    unsigned cooldown_age, quiet_streak, confirmed;
    int16_t running_level;
    int reached_quiet, abrupt;
    int active, locked, startup_idle, alarm, signal_lost;
    of_sound last;
    of_phase phase;
} of_phase_detector;

void of_phase_reset(of_phase_detector *p);
of_sound of_phase_nearest(const of_profile *profiles, size_t count, const int16_t center[OF_PHASE_DIM]);
int of_phase_step(of_phase_detector *p, const of_profile *profiles, size_t count,
                  const of_audio_model *model, const float reference[OF_BANDS],
                  const of_band_fit *boot_fit, const of_features *f,
                  const of_detection *boot_result, of_detection *out);
const char *of_phase_name(of_phase phase);
int of_phase_append_status(char *line, size_t cap, of_phase phase, const of_detection *base);
int of_phase_append(char *line, size_t cap, const of_phase_detector *p, const of_detection *boot_result);
#endif
