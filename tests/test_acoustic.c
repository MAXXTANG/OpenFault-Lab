/* SPDX-License-Identifier: MIT */
#include "acoustic.h"
#include "i2s_pcm.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define NEAR(a,b,t) CHECK(fabsf((a)-(b)) < (t))
static of_workspace workspace;
static int32_t pcm[OF_WINDOW];
static of_acoustic_detector detector;
static void tone(float amplitude)
{
    for (size_t i = 0; i < OF_WINDOW; ++i)
        pcm[i] = (int32_t)(amplitude*8388608.0f*sinf(6.28318530718f*64.0f*(float)i/OF_WINDOW));
}
int main(void)
{
    CHECK(of_i2s_pcm24(0x800000ffU) == -8388608);
    CHECK(of_i2s_pcm24(0x7fffffffU) == 8388607);
    CHECK(of_i2s_pcm24(0xffffff00U) == -1);
    of_features f = {0}; of_detection out;
    CHECK(of_analyze24(pcm, OF_WINDOW, 15957, &workspace, &f));
    CHECK(f.rms_dbfs == OF_DB_MIN);
    tone(0.0001f);
    CHECK(of_analyze24(pcm, OF_WINDOW, 16000, &workspace, &f));
    NEAR(f.rms_dbfs, -83.0103f, 0.02f);
    NEAR(f.dominant_hz, 1000.0f, 0.1f);
    float band_power = 0;
    for (unsigned i = 0; i < OF_BANDS; ++i) band_power += powf(10.0f, f.bands_dbfs[i]/10.0f);
    NEAR(10.0f*log10f(band_power), f.rms_dbfs, 0.02f);
    tone(0.5f);
    CHECK(of_analyze24(pcm, OF_WINDOW, 15957, &workspace, &f));
    NEAR(f.rms_dbfs, -9.0309f, 0.001f);
    CHECK(f.clipped_samples == 0);
    for (unsigned i = 0; i < OF_WINDOW; ++i) pcm[i] = 5000000+(int32_t)(i%2U);
    CHECK(of_analyze24(pcm, OF_WINDOW, 15957, &workspace, &f));
    NEAR(f.rms_dbfs, -144.4944f, 0.01f); /* Half-LSB AC above a large DC offset. */
    tone(0.5f);
    pcm[0] = -8388608; pcm[1] = 8388607;
    CHECK(of_analyze24(pcm, OF_WINDOW, 15957, &workspace, &f));
    CHECK(f.clipped_samples == 2);
    pcm[0] = 8388608;
    CHECK(!of_analyze24(pcm, OF_WINDOW, 15957, &workspace, &f));
    CHECK(!of_analyze24(pcm, OF_WINDOW, 14999, &workspace, &f));

    of_acoustic_config config = of_acoustic_defaults(15957);
    CHECK(config.calibration_windows == 468 && config.settling_windows == 32);
    config.settling_windows = 2; config.calibration_windows = 8;
    CHECK(of_acoustic_reset(&detector, &config));
    f.rms_dbfs = -60; f.clipped_samples = 0;
    for (int i = 0; i < 2; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    CHECK(detector.seen == 0);
    for (int i = 0; i < 8; ++i) {
        f.rms_dbfs = i == 1 ? -20.0f : -60.0f;
        f.clipped_samples = i == 2 ? 1U : 0U;
        CHECK(of_acoustic_update(&detector, &f, &out));
        CHECK(out.state == OF_CALIBRATING);
    }
    CHECK(detector.ready && !detector.failed && detector.accepted == 6);
    CHECK(detector.rejected_clipped == 1 && detector.rejected_outlier == 1);
    NEAR(detector.mean_db, -60, 0.001f);
    f.rms_dbfs = -64; f.clipped_samples = 0;
    for (int i = 0; i < 3; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    CHECK(out.state == OF_ANOMALY); NEAR(out.score, 8, 0.001f);
    f.rms_dbfs = -62;
    for (int i = 0; i < 10; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    CHECK(out.state == OF_ANOMALY); /* score 4 lies inside hysteresis. */
    f.rms_dbfs = -60;
    for (int i = 0; i < 7; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    CHECK(out.state == OF_ANOMALY);
    CHECK(of_acoustic_update(&detector, &f, &out)); CHECK(out.state == OF_NORMAL);
    f.rms_dbfs = -56;
    for (int i = 0; i < 2; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    f.clipped_samples = 1;
    CHECK(of_acoustic_update(&detector, &f, &out)); CHECK(out.state == OF_ANOMALY);
    f.clipped_samples = 0;
    CHECK(of_acoustic_update(&detector, &f, &out)); CHECK(out.state == OF_ANOMALY);
    for (int i = 0; i < 2; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    CHECK(out.state == OF_ANOMALY);
    char line[1024], small[5];
    f.dominant_hz = 1000; f.ac_rms = .001f;
    for (unsigned i = 0; i < OF_BANDS; ++i) f.bands_dbfs[i] = -70;
    CHECK(of_format_event_v2(line, sizeof(line), UINT32_MAX, 42, 1, 15957, 0, &f, &out, &detector));
    CHECK(strstr(line, "\"v\":2"));
    CHECK(!of_format_event_v2(small, sizeof(small), 0, 0, 1, 15957, 0, &f, &out, &detector));
    CHECK(!small[0]);
    CHECK(of_acoustic_reset(&detector, &detector.config)); CHECK(detector.settling_remaining == 2);
    config.settling_windows = 0;
    CHECK(of_acoustic_reset(&detector, &config));
    f.clipped_samples = 1024;
    for (int i = 0; i < 8; ++i) CHECK(of_acoustic_update(&detector, &f, &out));
    CHECK(detector.failed && !detector.ready);
    CHECK(of_acoustic_update(&detector, &f, &out)); CHECK(out.state == OF_CALIBRATING);
    config.std_floor_db = NAN; CHECK(!of_acoustic_reset(&detector, &config));
    puts("PASS: 24-bit log energy, band normalization, robust baseline, bidirectional hysteresis, quality");
    return 0;
}
