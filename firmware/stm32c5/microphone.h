/* SPDX-License-Identifier: MIT */
#ifndef OF_MICROPHONE_H
#define OF_MICROPHONE_H
#include <stdint.h>
int microphone_start(void);
const int32_t *microphone_next(void);
void microphone_release(void);
uint32_t microphone_rate(void);
uint32_t microphone_windows(void);
uint32_t microphone_errors(void);
#endif
