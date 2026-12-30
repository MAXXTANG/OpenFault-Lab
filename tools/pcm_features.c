/* SPDX-License-Identifier: MIT */
#include "openfault.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

static of_workspace workspace;
static unsigned char bytes[OF_WINDOW * 3U];
static int16_t pcm[OF_WINDOW];
static int32_t pcm24[OF_WINDOW];

int main(int argc, char **argv)
{
    if (argc != 2 && argc != 4) { fprintf(stderr, "Usage: pcm_features INPUT [16|24 RATE]\n"); return 2; }
    unsigned bits = argc == 4 ? (unsigned)strtoul(argv[2], NULL, 10) : 16U;
    uint32_t rate = argc == 4 ? (uint32_t)strtoul(argv[3], NULL, 10) : OF_SAMPLE_RATE;
    if ((bits != 16U && bits != 24U) || rate < 15000U || rate > 17000U) return 2;
    size_t window_bytes = OF_WINDOW*(bits/8U);
    FILE *input = fopen(argv[1], "rb");
    if (!input) { perror("open PCM"); return 2; }
    uint64_t window = 0;
    size_t count;
    while ((count = fread(bytes, 1, window_bytes, input)) != 0) {
        if (count != window_bytes) {
            fprintf(stderr, "Incomplete PCM window: %zu bytes (expected %zu)\n", count, window_bytes);
            fclose(input); return 2;
        }
        for (size_t i = 0; i < OF_WINDOW; ++i) {
            size_t offset = i*(bits/8U);
            uint32_t value = (uint32_t)bytes[offset] | ((uint32_t)bytes[offset+1U] << 8);
            if (bits == 24U) {
                value |= (uint32_t)bytes[offset+2U] << 16;
                pcm24[i] = value < 8388608U ? (int32_t)value : (int32_t)value-16777216;
            } else pcm[i] = (int16_t)(value < 32768U ? (int32_t)value : (int32_t)value-65536);
        }
        of_features f;
        int valid = bits == 24U ? of_analyze24(pcm24, OF_WINDOW, rate, &workspace, &f)
                               : of_analyze(pcm, OF_WINDOW, rate, &workspace, &f);
        if (!valid) { fclose(input); return 2; }
        if (printf("{\"window\":%" PRIu64 ",\"sample_offset\":%" PRIu64
                   ",\"ac_rms\":%.9g,\"peak\":%.9g,\"mean\":%.9g,\"zcr\":%.9g,"
                   "\"dominant_hz\":%.9g,\"centroid_hz\":%.9g,\"clipped\":%" PRIu32 ",\"rms_dbfs\":%.9g,\"sample_rate_hz\":%" PRIu32 ",\"bands_dbfs\":[",
                   window, window*(uint64_t)OF_WINDOW, (double)f.ac_rms, (double)f.peak,
                   (double)f.mean, (double)f.zero_crossing_rate, (double)f.dominant_hz,
                   (double)f.centroid_hz, f.clipped_samples, (double)f.rms_dbfs, rate) < 0) {
            fclose(input); return 2;
        }
        for (unsigned i = 0; i < OF_BANDS; ++i)
            if (printf("%s%.9g", i ? "," : "", (double)f.bands_dbfs[i]) < 0) { fclose(input); return 2; }
        if (puts("]}") < 0) { fclose(input); return 2; }
        ++window;
    }
    int failed = ferror(input);
    if (fclose(input) != 0 || fflush(stdout) != 0) failed = 1;
    if (!window) { fprintf(stderr, "Empty PCM input\n"); failed = 1; }
    return failed ? 2 : 0;
}
