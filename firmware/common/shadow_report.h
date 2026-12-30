/* SPDX-License-Identifier: MIT */
#ifndef OF_SHADOW_REPORT_H
#define OF_SHADOW_REPORT_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t dsp_us, infer_us, format_us, tx_us, loop_us, late;
} of_shadow_peaks;

/* Unsigned deltas cover timer wrap. Measurements include interrupt time. */
void of_shadow_measure(of_shadow_peaks *p, uint32_t dsp, uint32_t infer, uint32_t format,
                       uint32_t tx, uint32_t loop, uint32_t budget);
int of_shadow_report(char *dst, size_t cap, const of_shadow_peaks *p,
                     uint32_t valid, uint32_t skipped, float last_mse);
#endif
