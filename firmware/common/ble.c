/* SPDX-License-Identifier: MIT */
#include "ble.h"
#include <math.h>
#include <string.h>

_Static_assert(OF_BANDS == 12 && OF_PHASE_COOLDOWN == 8, "Review BLE v1 layout");

static uint8_t crc8(const uint8_t *p, unsigned n)
{
    unsigned crc = 0;
    while (n--) {
        crc ^= *p++;
        for (unsigned j = 0; j < 8; ++j)
            crc = (crc << 1) ^ ((crc & 128U) ? 7U : 0U);
    }
    return (uint8_t)crc;
}

int of_ble_encode(uint8_t p[OF_BLE_BYTES], uint32_t seq, const of_features *f,
                  of_phase phase, of_detection result, unsigned seen, int failed, uint32_t skipped)
{
    if (!p || !f || !isfinite(f->rms_dbfs) || !isfinite(result.score) ||
        result.score < 0.f || seen > 436U || (unsigned)phase > OF_PHASE_COOLDOWN ||
        (unsigned)result.state > OF_ANOMALY) return 0;
    p[0] = 0xd3;
    p[1] = (uint8_t)((unsigned)phase | ((unsigned)result.state << 4) |
                     (failed ? 64U : 0U) | (f->clipped_samples ? 128U : 0U));
    p[2] = (uint8_t)seq;
    p[3] = (uint8_t)(seq >> 8);
    p[4] = (uint8_t)lroundf(fminf(160.f, fmaxf(0.f, -f->rms_dbfs)));
    unsigned score = (unsigned)fminf(65535.f, result.score * 1000.f);
    p[5] = (uint8_t)score;
    p[6] = (uint8_t)(score >> 8);
    for (unsigned i = 0; i < 3; ++i) {
        uint32_t group = 0;
        for (unsigned j = 0; j < 4; ++j) {
            float x = f->bands_dbfs[4*i+j];
            if (!isfinite(x)) return 0;
            group |= (uint32_t)lroundf(fminf(63.f, fmaxf(0.f, -x * .5f))) << (6*j);
        }
        for (unsigned j = 0; j < 3; ++j) p[7+3*i+j] = (uint8_t)(group >> (8*j));
    }
    p[16] = (uint8_t)(100U * seen / 436U);
    p[17] = (uint8_t)skipped;
    p[18] = crc8(p, 18);
    return 1;
}

/* Proteus-IV command mode, manual 1.1 sections 8.5 and 8.6. */
static void invalidate(of_radio *r)
{
    ++r->malformed;
    r->connected = r->secured = r->subscribed = 0;
    if (r->pending) r->fault = 1;
}

static void event(of_radio *r, unsigned code, const uint8_t *v, unsigned n)
{
    switch (code) {
    case 0x44: /* DATA_CNF confirms module acceptance only. */
        if (n != 1) { invalidate(r); return; }
        if (!r->pending) { ++r->unexpected; return; }
        r->pending = 0;
        if (v[0]) ++r->rejected;
        else ++r->confirmed;
        return;
    case 0x86: /* CONNECTED_IND */
        if (n != 9 || v[0] >= 10 || v[1] != 0 || r->connected || r->pending) {
            invalidate(r);
            return;
        }
        r->id = v[0];
        r->connected = 1;
        r->secured = r->subscribed = 0;
        return;
    case 0x87: case 0x88: case 0xc6:
        if (n != (code == 0x88 ? 3U : 2U)) { invalidate(r); return; }
        if (!r->connected || v[0] != r->id) { ++r->unexpected; return; }
        if (code == 0x87) r->connected = r->secured = r->subscribed = 0;
        if (code == 0x88) r->secured = !v[1] && v[2] >= 2 && v[2] <= 4;
        if (code == 0xc6) r->subscribed = v[1] == 1;
        return;
    default: return; /* No wireless control of the detector. */
    }
}

void of_radio_receive(of_radio *r, uint8_t byte)
{
    if (!r->used && byte != 2) return;
    r->input[r->used++] = byte;
    if (r->used < 4) return;
    unsigned n = r->input[2] + 256U*r->input[3];
    if (n > sizeof(r->input)-5U) { r->used = 0; invalidate(r); return; }
    if (r->used < n + 5U) return;
    uint8_t check = 0;
    for (unsigned i = 0; i < r->used; ++i) check ^= r->input[i];
    r->used = 0;
    if (check) invalidate(r);
    else event(r, r->input[1], r->input+4, n);
}

void of_radio_tick(of_radio *r, uint32_t now)
{
    /* Confirmations carry no sequence. Never match a late reply to new data. */
    if (r->pending && now - r->started >= 1000U) r->fault = 1;
}

int of_radio_ready(const of_radio *r)
{
    return r->connected && r->secured && r->subscribed && !r->fault && !r->pending;
}

int of_radio_send(of_radio *r, uint32_t now, const uint8_t p[OF_BLE_BYTES],
                  uint8_t q[OF_RADIO_BYTES])
{
    if (!of_radio_ready(r)) { ++r->skipped; return 0; }
    q[0] = 2; q[1] = 4; q[2] = OF_BLE_BYTES + 1; q[3] = 0; q[4] = r->id;
    memcpy(q+5, p, OF_BLE_BYTES);
    uint8_t check = 0;
    for (unsigned i = 0; i < OF_RADIO_BYTES-1; ++i) check ^= q[i];
    q[OF_RADIO_BYTES-1] = check;
    r->pending = 1;
    r->started = now;
    return 1;
}
