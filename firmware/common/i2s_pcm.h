/* SPDX-License-Identifier: MIT */
#ifndef OF_I2S_PCM_H
#define OF_I2S_PCM_H
#include <stdint.h>
/* I2S 32-bit slot: signed 24-bit microphone data in bits 31:8. Gain is 1..32. */
int16_t of_i2s_pcm16(uint32_t word, unsigned gain);
int32_t of_i2s_pcm24(uint32_t word);
#endif
