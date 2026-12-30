/* SPDX-License-Identifier: MIT */
#include "openfault.h"
#include <math.h>
#include <string.h>
#define OF_PI 3.14159265358979323846f

void of_detector_reset(of_detector *d) { if (d) memset(d, 0, sizeof(*d)); }

static int32_t sample_at(const void *pcm, size_t i, int bits)
{
    return bits == 24 ? ((const int32_t *)pcm)[i] : ((const int16_t *)pcm)[i];
}
float of_band_edge(unsigned index)
{
    return index <= OF_BANDS ? 60.0f * powf(125.0f, (float)index/(float)OF_BANDS) : 0.0f;
}
static float power_db(float power)
{
    return fmaxf(OF_DB_MIN, 10.0f * log10f(fmaxf(power, 1.0e-16f)));
}
static int analyze(const void *pcm, size_t n, uint32_t rate,
                   of_workspace *w, of_features *out, int bits)
{
    if (!pcm || !w || !out || n != OF_WINDOW || !rate) return 0;
    of_features f = {0};
    int64_t sum_samples = 0;
    float squares = 0.0f;
    float full_scale = bits == 24 ? 8388608.0f : 32768.0f;
    int32_t minimum = bits == 24 ? -8388608 : INT16_MIN;
    int32_t maximum_sample = bits == 24 ? 8388607 : INT16_MAX;
    unsigned crossings = 0;
    for (size_t i = 0; i < n; ++i) {
        int32_t sample = sample_at(pcm, i, bits);
        if (sample < minimum || sample > maximum_sample) return 0;
        float x = (float)sample / full_scale;
        sum_samples += sample;
        if (fabsf(x) > f.peak) f.peak = fabsf(x);
        if (sample == minimum || sample == maximum_sample) ++f.clipped_samples;
    }
    /* Exact integer accumulation avoids float DC-sum drift hiding small 24-bit changes. */
    f.mean = (float)sum_samples / ((float)n * full_scale);
    float hann_squares = 0.0f;
    for (size_t i = 0; i < n; ++i) {
        float x = (float)sample_at(pcm, i, bits) / full_scale - f.mean;
        squares += x * x;
        if (i && ((x >= 0.0f) != (((float)sample_at(pcm, i-1, bits) / full_scale - f.mean) >= 0.0f)))
            ++crossings;
        float hann = 0.5f - 0.5f * cosf(2.0f * OF_PI * (float)i / (float)(n-1));
        hann_squares += hann * hann;
        w->real[i] = x * hann;
        w->imag[i] = 0.0f;
    }
    f.ac_rms = sqrtf(squares / (float)n);
    f.rms_dbfs = power_db(squares / (float)n);
    f.zero_crossing_rate = (float)crossings / (float)(n-1);
    /* In-place radix-2 complex FFT, with a real, Hann-windowed input. */
    for (size_t i = 1, j = 0; i < n; ++i) {
        size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            float t = w->real[i]; w->real[i] = w->real[j]; w->real[j] = t;
        }
    }
    for (size_t len = 2; len <= n; len <<= 1) {
        float angle = -2.0f * OF_PI / (float)len;
        float step_r = cosf(angle), step_i = sinf(angle);
        for (size_t start = 0; start < n; start += len) {
            float wr = 1.0f, wi = 0.0f;
            for (size_t j = 0; j < len / 2; ++j) {
                size_t a = start + j, b = a + len / 2;
                float vr = w->real[b]*wr - w->imag[b]*wi;
                float vi = w->real[b]*wi + w->imag[b]*wr;
                float ur = w->real[a], ui = w->imag[a];
                w->real[a] = ur+vr; w->imag[a] = ui+vi;
                w->real[b] = ur-vr; w->imag[b] = ui-vi;
                float next = wr*step_r - wi*step_i;
                wi = wr*step_i + wi*step_r; wr = next;
            }
        }
    }
    float total = 0.0f, weighted = 0.0f, maximum = 0.0f;
    float edges[OF_BANDS+1U], band_power[OF_BANDS] = {0};
    for (unsigned b = 0; b <= OF_BANDS; ++b) edges[b] = of_band_edge(b);
    for (size_t k = 1; k <= n/2; ++k) {
        float power = w->real[k]*w->real[k] + w->imag[k]*w->imag[k];
        float hz = (float)k * (float)rate / (float)n;
        total += power; weighted += power * hz;
        for (unsigned b = 0; b < OF_BANDS; ++b) {
            if (hz >= edges[b] && hz < edges[b+1U])
                band_power[b] += power * (k == n/2 ? 1.0f : 2.0f) / ((float)n * hann_squares);
        }
        if (power > maximum) { maximum = power; f.dominant_hz = hz; }
    }
    if (total > 1.0e-12f) f.centroid_hz = weighted / total;
    else f.dominant_hz = 0.0f;
    for (unsigned b = 0; b < OF_BANDS; ++b) f.bands_dbfs[b] = power_db(band_power[b]);
    *out = f;
    return 1;
}
int of_analyze(const int16_t *pcm, size_t n, uint32_t rate, of_workspace *w, of_features *out)
{
    return analyze(pcm, n, rate, w, out, 16);
}
int of_analyze24(const int32_t *pcm, size_t n, uint32_t rate, of_workspace *w, of_features *out)
{
    if (rate < 15000U || rate > 17000U) return 0; /* Fixed 60..7500 Hz band definition. */
    return analyze(pcm, n, rate, w, out, 24);
}

int of_detector_update(of_detector *d, float rms, of_detection *out)
{
    if (!d || !out || !isfinite(rms) || rms < 0.0f || rms > 1.0f) return 0;
    of_detection result = {OF_CALIBRATING, 0.0f};
    if (d->count < OF_CALIBRATION_WINDOWS) {
        ++d->count;
        float delta = rms - d->mean;
        d->mean += delta / (float)d->count;
        d->m2 += delta * (rms - d->mean);
    } else {
        float stddev = sqrtf(fmaxf(0.0f, d->m2 / (float)(d->count-1)));
        result.score = fabsf(rms-d->mean) / fmaxf(stddev, 0.005f);
        if (result.score >= 6.0f) {
            if (d->consecutive < 3U) ++d->consecutive;
        } else d->consecutive = 0;
        result.state = d->consecutive >= 3U ? OF_ANOMALY : OF_NORMAL;
    }
    *out = result;
    return 1;
}
