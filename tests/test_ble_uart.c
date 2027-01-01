/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#include "ble_uart.h"
#include <stdio.h>
#include <string.h>
#define CHECK(e) do { if (!(e)) { fprintf(stderr,"UART assertion at %d: %s\n",__LINE__,#e); return 1; } } while (0)
fake_uart stub;
void USART3_IRQHandler(void);

static void notify(const uint8_t *message, size_t size)
{
    uint8_t check = 0;
    stub.has_byte = 1;
    for (size_t i = 0; i < size; ++i) {
        stub.input = message[i];
        check ^= message[i];
        USART3_IRQHandler();
    }
    stub.input = check;
    USART3_IRQHandler();
    stub.has_byte = 0;
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    stub.tick = UINT32_MAX - 2U;
    stub.allow = strcmp(argv[1], "disabled") != 0;
    stub.te = strcmp(argv[1], "no_tx_ack") != 0;
    stub.re = strcmp(argv[1], "no_rx_ack") != 0;
    ble_uart_start();
    char line[512] = "{}\n";
    if (!stub.allow || !stub.te || !stub.re) {
        CHECK(!stub.enabled && !stub.rx_irq && !stub.nvic && !stub.tx_irq);
        CHECK(ble_uart_health(line,sizeof(line)) && strstr(line,"\"ble_flags\":16,"));
        return 0;
    }
    CHECK(stub.enabled && stub.nvic && stub.rx_irq && !stub.premature);
    of_features f = {.rms_dbfs = -52.f};
    of_acoustic_detector boot = {.seen=436};
    of_detection d = {OF_NORMAL, .2f};
    /* Successful connect, secured and subscribed indications. */
    notify((uint8_t[]){2,0x86,9,0,3,0,0,1,2,3,4,5,6}, 13);
    notify((uint8_t[]){2,0x88,3,0,3,0,2}, 7);
    notify((uint8_t[]){2,0xc6,2,0,3,1}, 6);
    ble_uart_publish(42,&f,OF_PHASE_RUN,d,&boot);
    CHECK(stub.tx_irq);
    for (int i = 0; i < 25; ++i) USART3_IRQHandler();
    CHECK(!stub.tx_irq && stub.count == 25);
    CHECK(!memcmp(stub.sent,(uint8_t[]){2,4,20,0,3,0xd3,0x15,42,0},9));
    notify((uint8_t[]){2,0x44,1,0,0}, 5);
    notify((uint8_t[]){2,0x87,2,0,3,0}, 6);
    ble_uart_publish(43,&f,OF_PHASE_RUN,d,&boot);
    CHECK(!stub.tx_irq && ble_uart_health(line,sizeof(line)));
    CHECK(strstr(line,"\"ble_tx\":25,\"ble_cnf\":1,"));
    stub.enabled = 0;
    ble_uart_publish(44,&f,OF_PHASE_RUN,d,&boot);
    CHECK(!stub.nvic && !stub.tx_irq);
    return 0;
}
