/* SPDX-License-Identifier: MIT */
#include "raw_frame.h"
#include <string.h>
static void put32(uint8_t *p, uint32_t value)
{
    for (unsigned i = 0; i < 4; ++i) p[i] = (uint8_t)(value >> (8U*i));
}
static uint32_t crc_update(uint32_t crc, const uint8_t *p, size_t n)
{
    for (size_t i = 0; i < n; ++i) {
        crc ^= p[i];
        for (unsigned j = 0; j < 8; ++j) crc = (crc >> 1) ^ ((crc & 1U) ? 0xedb88320U : 0U);
    }
    return crc;
}
static size_t frame_header(uint8_t *p, size_t cap, unsigned kind, unsigned bits,
                           uint16_t count, uint32_t seq, size_t n)
{
    if (!p || n > OF_RAW_MAX_PAYLOAD || cap < n+OF_RAW_HEADER) return 0;
    memcpy(p, "OFR2", 4); p[4] = (uint8_t)kind; p[5] = (uint8_t)bits;
    p[6] = (uint8_t)count; p[7] = (uint8_t)(count >> 8);
    put32(p+8, seq); put32(p+12, (uint32_t)n);
    return n+OF_RAW_HEADER;
}
static void finish(uint8_t *p, size_t n)
{
    uint32_t crc = crc_update(0xffffffffU, p, 16);
    crc = crc_update(crc, p+OF_RAW_HEADER, n-OF_RAW_HEADER) ^ 0xffffffffU;
    put32(p+16, crc);
}
size_t of_raw_audio(uint8_t *p, size_t cap, uint32_t seq, const int32_t *pcm, uint16_t count, unsigned bits)
{
    if (!pcm || !count || (bits != 16U && bits != 24U)) return 0;
    size_t n = frame_header(p, cap, 1, bits, count, seq, (size_t)count*(bits/8U));
    if (!n) return 0;
    for (unsigned i = 0; i < count; ++i) {
        if (pcm[i] < -8388608 || pcm[i] > 8388607) return 0;
        /* PCM16 fallback truncates toward zero with no gain; report quantization in comparison. */
        uint32_t value = (uint32_t)(bits == 16U ? pcm[i]/256 : pcm[i]);
        for (unsigned j = 0; j < bits/8U; ++j) p[OF_RAW_HEADER+i*(bits/8U)+j] = (uint8_t)(value >> (j*8U));
    }
    finish(p, n); return n;
}
size_t of_raw_json(uint8_t *p, size_t cap, uint32_t seq, const char *json, size_t length)
{
    if (!json || !length) return 0;
    size_t n = frame_header(p, cap, 2, 0, 0, seq, length);
    if (!n) return 0;
    memcpy(p+OF_RAW_HEADER, json, length); finish(p, n); return n;
}
int32_t of_spike_sample(uint32_t seq, uint32_t index)
{
    uint32_t value = (seq*1024U+index)*1664525U+1013904223U;
    return (int32_t)(value & 0xffffffU)-8388608;
}
