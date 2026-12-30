/* SPDX-License-Identifier: MIT */
#include "shadow_report.h"
#include <inttypes.h>
#include <math.h>
#include <stdio.h>

void of_shadow_measure(of_shadow_peaks *p, uint32_t dsp, uint32_t infer, uint32_t format,
                       uint32_t tx, uint32_t loop, uint32_t budget)
{
    if (dsp > p->dsp_us) p->dsp_us = dsp;
    if (infer > p->infer_us) p->infer_us = infer;
    if (format > p->format_us) p->format_us = format;
    if (tx > p->tx_us) p->tx_us = tx;
    if (loop > p->loop_us) p->loop_us = loop;
    if (loop > budget) ++p->late;
}

int of_shadow_report(char *dst, size_t cap, const of_shadow_peaks *p,
                     uint32_t valid, uint32_t skipped, float last_mse)
{
    if (!dst || !cap) return 0;
    dst[0] = '\0';
    if (!p || !isfinite(last_mse) || last_mse > 2000000.0f ||
        (last_mse < 0.f && last_mse != -1.f)) return 0;
    long milli = last_mse < 0.f ? -1L : lroundf(last_mse * 1000.f);
    int n = snprintf(dst, cap,
        "{\"type\":\"shadow\",\"feature_seq\":%" PRIu32 ",\"mse_milli\":%ld,"
        "\"valid\":%" PRIu32 ",\"skipped\":%" PRIu32 ",\"late\":%" PRIu32
        ",\"dsp_us\":%" PRIu32 ",\"infer_us\":%" PRIu32 ",\"format_us\":%" PRIu32
        ",\"tx_us\":%" PRIu32 ",\"loop_us\":%" PRIu32 "}\n",
        valid + skipped - 1U, milli, valid, skipped, p->late, p->dsp_us,
        p->infer_us, p->format_us, p->tx_us, p->loop_us);
    if (n < 0 || (size_t)n >= cap) { dst[0] = '\0'; return 0; }
    return n;
}
