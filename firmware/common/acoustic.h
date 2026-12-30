/* SPDX-License-Identifier: MIT */
#ifndef OF_ACOUSTIC_H
#define OF_ACOUSTIC_H
#include "openfault.h"
#define OF_CAL_MAX 512U
typedef struct {
    uint32_t settling_windows, calibration_windows, enter_windows, exit_windows;
    float std_floor_db, enter_score, exit_score, mad_multiplier, outlier_floor_db, min_signal_dbfs;
    float max_baseline_std_db;
} of_acoustic_config;
typedef enum { OF_CAL_OK, OF_CAL_EXCESS_REJECTION, OF_CAL_NO_SIGNAL, OF_CAL_UNSTABLE,
               OF_CAL_INVALID_BANDS, OF_CAL_MODEL_MISMATCH } of_cal_failure;
typedef struct {
    of_acoustic_config config;
    float values[OF_CAL_MAX], scratch[OF_CAL_MAX];
    float mean_db, std_db;
    uint32_t settling_remaining, seen, candidates, accepted;
    uint32_t rejected_clipped, rejected_outlier, clipped_samples;
    uint32_t enter_streak, exit_streak;
    int ready, failed;
    of_cal_failure failure_reason;
    of_state state;
} of_acoustic_detector;
of_acoustic_config of_acoustic_defaults(uint32_t sample_rate);
int of_acoustic_reset(of_acoustic_detector *detector, const of_acoustic_config *config);
/* Clipping counts toward entry evidence; it cannot count toward recovery. */
int of_acoustic_update(of_acoustic_detector *detector, const of_features *features, of_detection *out);
const char *of_cal_failure_name(of_cal_failure reason);
int of_format_event_v2(char *buffer, size_t capacity, uint32_t sequence, uint32_t uptime_ms,
                       unsigned source, uint32_t rate, uint32_t overruns,
                       const of_features *features, const of_detection *detection,
                       const of_acoustic_detector *detector);
#endif
