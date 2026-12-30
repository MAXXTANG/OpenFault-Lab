/* SPDX-License-Identifier: MIT */
#ifndef OF_RAW_FRAME_H
#define OF_RAW_FRAME_H
#include <stddef.h>
#include <stdint.h>
#define OF_RAW_HEADER 20U
#define OF_RAW_MAX_PAYLOAD 3072U
/* Experimental transport only. Not linked into normal firmware. */
size_t of_raw_audio(uint8_t *frame, size_t capacity, uint32_t seq,
                    const int32_t *pcm, uint16_t count, unsigned bits);
size_t of_raw_json(uint8_t *frame, size_t capacity, uint32_t seq, const char *json, size_t length);
int32_t of_spike_sample(uint32_t seq, uint32_t index);
#endif
