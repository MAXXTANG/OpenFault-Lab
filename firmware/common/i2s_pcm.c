/* SPDX-License-Identifier: MIT */
#include "i2s_pcm.h"
#include <limits.h>
int32_t of_i2s_pcm24(uint32_t word)
{
    int32_t sample = (int32_t)(word >> 8);
    if (word & 0x80000000U) sample -= 0x1000000;
    return sample;
}
int16_t of_i2s_pcm16(uint32_t word, unsigned gain)
{
    if (gain < 1U || gain > 32U) return 0;
    int32_t sample = of_i2s_pcm24(word);
    sample = sample * (int32_t)gain / 256;
    if (sample > INT16_MAX) sample = INT16_MAX;
    if (sample < INT16_MIN) sample = INT16_MIN;
    return (int16_t)sample;
}
