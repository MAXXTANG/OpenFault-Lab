/* SPDX-License-Identifier: MIT */
#ifndef OF_BLE_UART_H
#define OF_BLE_UART_H
#include "ble.h"
void ble_uart_start(void);
int ble_uart_health(char *line, size_t size);
void ble_uart_publish(uint32_t seq, const of_features *features, of_phase phase,
                      of_detection result, const of_acoustic_detector *boot);
#endif
