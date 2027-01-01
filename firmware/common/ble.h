/* SPDX-License-Identifier: MIT */
#ifndef OF_BLE_H
#define OF_BLE_H
#include "phase.h"

enum { OF_BLE_BYTES = 19, OF_RADIO_BYTES = OF_BLE_BYTES + 6 };
typedef struct {
    uint8_t input[517], id;
    unsigned used;
    int connected, secured, subscribed, pending, fault;
    uint32_t started, confirmed, rejected, skipped, malformed, unexpected;
} of_radio;

/* All state belongs to the foreground. The driver owns the UART queues. */
void of_radio_receive(of_radio *link, uint8_t byte);
void of_radio_tick(of_radio *link, uint32_t now);
int of_radio_ready(const of_radio *link);
int of_radio_send(of_radio *link, uint32_t now, const uint8_t payload[OF_BLE_BYTES],
                  uint8_t request[OF_RADIO_BYTES]);
int of_ble_encode(uint8_t payload[OF_BLE_BYTES], uint32_t seq, const of_features *f,
                  of_phase phase, of_detection result, unsigned seen, int failed, uint32_t skipped);
#endif
