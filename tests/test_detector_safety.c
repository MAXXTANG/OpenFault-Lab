/* SPDX-License-Identifier: MIT */
#include "acoustic.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static of_acoustic_detector d;
static of_features f;
static of_detection out;
static void reset(void)
{
    of_acoustic_config config = of_acoustic_defaults(15957);
    config.settling_windows = 0; config.calibration_windows = 8;
    CHECK(of_acoustic_reset(&d, &config));
    memset(&f, 0, sizeof(f)); f.rms_dbfs = -60;
}
static void baseline(void)
{
    for (unsigned i = 0; i < 8; ++i) CHECK(of_acoustic_update(&d, &f, &out));
}
static void failed_retry(void)
{
    reset(); f.clipped_samples = 1; baseline();
    CHECK(d.failed && !d.ready && d.failure_reason == OF_CAL_EXCESS_REJECTION);
    f.clipped_samples = 0;
    for (unsigned i = 0; i < 100; ++i) {
        CHECK(of_acoustic_update(&d, &f, &out));
        CHECK(out.state == OF_CALIBRATING && d.seen == 8 && !d.ready);
    }
    CHECK(of_acoustic_reset(&d, &d.config)); /* Same reset path used by B1 release. */
    baseline(); CHECK(d.ready && !d.failed && d.failure_reason == OF_CAL_OK);
    CHECK(of_acoustic_update(&d, &f, &out)); CHECK(out.state == OF_NORMAL);
}
static void clipped_entry(void)
{
    reset(); baseline();
    f.rms_dbfs = -54; f.clipped_samples = 1024;
    for (unsigned i = 0; i < 3; ++i) CHECK(of_acoustic_update(&d, &f, &out));
    CHECK(out.state == OF_ANOMALY && f.clipped_samples == 1024);
    f.rms_dbfs = -60;
    for (unsigned i = 0; i < 20; ++i) CHECK(of_acoustic_update(&d, &f, &out));
    CHECK(out.state == OF_ANOMALY); /* Clipping cannot provide recovery evidence. */
    f.clipped_samples = 0;
    for (unsigned i = 0; i < 8; ++i) CHECK(of_acoustic_update(&d, &f, &out));
    CHECK(out.state == OF_NORMAL);
}
static void no_signal(void)
{
    reset(); CHECK(d.config.min_signal_dbfs == -120.0f);
    f.rms_dbfs = -160; baseline();
    CHECK(d.failed && !d.ready && d.failure_reason == OF_CAL_NO_SIGNAL);
    CHECK(strcmp(of_cal_failure_name(d.failure_reason), "no_signal") == 0);
    for (unsigned i = 0; i < 10; ++i) CHECK(of_acoustic_update(&d, &f, &out));
    CHECK(d.seen == 8);
    CHECK(of_acoustic_reset(&d, &d.config)); f.rms_dbfs = -121; baseline();
    CHECK(d.failed && d.failure_reason == OF_CAL_NO_SIGNAL);
    CHECK(of_acoustic_reset(&d, &d.config)); f.rms_dbfs = -120; baseline();
    CHECK(d.ready && !d.failed); /* Strictly below guard fails; boundary is explicit. */
    CHECK(of_acoustic_reset(&d, &d.config)); f.rms_dbfs = -93; baseline();
    CHECK(d.ready && !d.failed);
}
static void alternating(float center, float delta)
{
    /* Four symmetric pairs plus the center give a sample std of exactly delta. */
    for (unsigned i = 0; i < 9; ++i) {
        f.rms_dbfs = i == 8 ? center : center + (i % 2 ? delta : -delta);
        CHECK(of_acoustic_update(&d, &f, &out));
    }
}
static void unstable(void)
{
    reset();
    of_acoustic_config config = d.config;
    CHECK(config.max_baseline_std_db == 3.0f);
    config.max_baseline_std_db = NAN;
    CHECK(!of_acoustic_reset(&d, &config));
    config.max_baseline_std_db = 0.1f;
    CHECK(!of_acoustic_reset(&d, &config));
    config = d.config;
    config.calibration_windows = 9;
    CHECK(of_acoustic_reset(&d, &config));
    alternating(-60, 4);
    CHECK(d.accepted == 9 && d.std_db == 4 && d.failed && !d.ready);
    CHECK(d.failure_reason == OF_CAL_UNSTABLE);
    CHECK(strcmp(of_cal_failure_name(d.failure_reason), "unstable_baseline") == 0);
    f.rms_dbfs = -20;
    for (unsigned i = 0; i < 100; ++i) {
        CHECK(of_acoustic_update(&d, &f, &out));
        CHECK(out.state == OF_CALIBRATING && out.score == 0 && d.seen == 9 && d.failed);
    }
    CHECK(of_acoustic_reset(&d, &d.config));
    alternating(-60, 3);
    CHECK(d.ready && !d.failed && d.std_db == 3 && d.failure_reason == OF_CAL_OK);
    CHECK(of_acoustic_update(&d, &f, &out) && out.state == OF_NORMAL);
    CHECK(of_acoustic_reset(&d, &config));
    alternating(-140, 4);
    CHECK(d.failed && d.failure_reason == OF_CAL_NO_SIGNAL);
}
int main(int argc, char **argv)
{
    CHECK(argc == 2);
    if (strcmp(argv[1], "retry") == 0) failed_retry();
    else if (strcmp(argv[1], "clipped") == 0) clipped_entry();
    else if (strcmp(argv[1], "no_signal") == 0) no_signal();
    else if (strcmp(argv[1], "unstable") == 0) unstable();
    else return 2;
    puts("PASS: detector safety regression"); return 0;
}
