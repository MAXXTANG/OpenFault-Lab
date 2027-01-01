/* SPDX-License-Identifier: MIT */
#include "ble.h"
#include <stdio.h>
#include <string.h>
#include <math.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "BLE test line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static void inject(of_radio *r, unsigned cmd, const uint8_t *p, unsigned n, unsigned damage)
{
    uint8_t check = (uint8_t)(2U ^ cmd ^ n ^ damage);
    of_radio_receive(r, 2);
    of_radio_receive(r, (uint8_t)cmd);
    of_radio_receive(r, (uint8_t)n);
    of_radio_receive(r, 0);
    for (unsigned i = 0; i < n; ++i) { check ^= p[i]; of_radio_receive(r, p[i]); }
    of_radio_receive(r, check);
}

static void connect_peer(of_radio *r)
{
    inject(r, 0x86, (uint8_t[]){3,0,0,1,2,3,4,5,6}, 9, 0);
    inject(r, 0xc6, (uint8_t[]){3,1}, 2, 0);
}

/* Only feature vectors enter this native fixture. Simulate the UART module
   and emit the 19 bytes a Bluetooth notification would carry. */
static int stream(void)
{
    of_radio r = {0};
    connect_peer(&r);
    inject(&r, 0x88, (uint8_t[]){3,0,2}, 3, 0);
    for (;;) {
        unsigned seq, phase, state, score, seen, failed, skipped, clipped;
        int rms;
        int n = scanf("%u%u%u%u%u%u%u%u%d", &seq,&phase,&state,&score,&seen,&failed,&skipped,&clipped,&rms);
        if (n == EOF) return 0;
        CHECK(n == 9);
        of_features f = {.rms_dbfs=(float)rms/100.f, .clipped_samples=clipped};
        of_detection d = {(of_state)state, (float)score/1000.f};
        for (unsigned i = 0; i < OF_BANDS; ++i) {
            int v;
            CHECK(scanf("%d", &v) == 1);
            f.bands_dbfs[i] = (float)v/100.f;
        }
        uint8_t p[OF_BLE_BYTES], q[OF_RADIO_BYTES];
        CHECK(of_ble_encode(p, seq, &f, (of_phase)phase, d, seen, (int)failed, skipped));
        CHECK(of_radio_send(&r, seq, p, q));
        CHECK(!memcmp(q, (uint8_t[]){2,4,20,0,3}, 5));
        uint8_t check = 0;
        for (unsigned i = 0; i < sizeof(q); ++i) check ^= q[i];
        CHECK(!check && !memcmp(q+5,p,19));
        CHECK(fwrite(q+5, 1, 19, stdout) == 19);
        inject(&r, 0x44, (uint8_t[]){0}, 1, 0);
    }
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1],"--stream")) return stream();
    of_radio r = {0};
    uint8_t p[19] = {0}, q[25];
    CHECK(!of_radio_send(&r,0,p,q) && r.skipped == 1);
    connect_peer(&r);
    CHECK(!of_radio_ready(&r));
    inject(&r, 0x88, (uint8_t[]){2,0,2}, 3, 0);
    CHECK(!of_radio_ready(&r) && r.unexpected == 1);
    inject(&r, 0x88, (uint8_t[]){3,0,1}, 3, 0);
    CHECK(!of_radio_ready(&r));
    inject(&r, 0x88, (uint8_t[]){3,0,2}, 3, 0);
    CHECK(of_radio_send(&r,0,p,q));
    CHECK(!of_radio_send(&r,1,p,q) && r.skipped == 2);
    inject(&r, 0x44, (uint8_t[]){1}, 1, 0);
    CHECK(!r.confirmed && r.rejected == 1);
    CHECK(of_radio_send(&r,2,p,q));
    inject(&r, 0x44, (uint8_t[]){0}, 1, 0);
    CHECK(r.confirmed == 1);
    inject(&r, 0xc6, (uint8_t[]){3,0}, 2, 0);
    CHECK(!of_radio_ready(&r));
    inject(&r, 0x87, (uint8_t[]){3,0}, 2, 0);
    CHECK(!r.connected);
    connect_peer(&r);
    inject(&r, 0x88, (uint8_t[]){3,0,2}, 3, 1);
    CHECK(!of_radio_ready(&r) && r.malformed == 1);
    of_radio_receive(&r,2); of_radio_receive(&r,4);
    of_radio_receive(&r,255); of_radio_receive(&r,255);
    CHECK(!r.used && r.malformed == 2);
    connect_peer(&r);
    inject(&r, 0x88, (uint8_t[]){3,0,2}, 3, 0);
    CHECK(of_radio_send(&r,UINT32_MAX-100U,p,q));
    of_radio_tick(&r,898U);
    CHECK(!r.fault);
    of_radio_tick(&r,899U);
    inject(&r, 0x44, (uint8_t[]){0}, 1, 0);
    CHECK(r.fault && !of_radio_ready(&r));
    of_features f = {.rms_dbfs = -51.2f};
    of_detection d = {OF_ANOMALY, 99.f};
    CHECK(of_ble_encode(p,65537U,&f,OF_PHASE_RUN,d,436,0,256));
    CHECK(p[0]==0xd3 && p[1]==0x25 && p[2]==1 && p[3]==0 && p[4]==51);
    CHECK(p[5]==255 && p[6]==255 && p[16]==100 && !p[17]);
    f.bands_dbfs[0] = NAN;
    CHECK(!of_ble_encode(p,0,&f,OF_PHASE_RUN,d,0,0,0));
    return 0;
}
