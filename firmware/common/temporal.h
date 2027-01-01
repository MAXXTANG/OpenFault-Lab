/* SPDX-License-Identifier: MIT */
#ifndef OF_TEMPORAL_H
#define OF_TEMPORAL_H

#include "phase.h"

/* SRAM and replay observer. Reset alongside the underlying D policy. */
typedef struct {
    float level, band[OF_BANDS];
    uint32_t rise[OF_BANDS], split_drop;
    unsigned warm, age, contrary, quiet, blocked;
#ifdef OF_OFFLINE_LATE_SPLIT
    unsigned pending;
#endif
} of_temporal;

/* The input is D's decision. Only the presentation changes, never D's fit. */
of_phase of_temporal_step(of_temporal *s, const of_features *f, of_phase phase,
                          of_detection *out);
#endif
