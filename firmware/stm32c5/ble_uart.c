/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#include "stm32c5xx_ll_usart.h"
#include "ble_uart.h"
#include <stdio.h>
#include <string.h>

/* One producer per queue. Only the main loop touches the protocol state. */
static hal_uart_handle_t port;
static of_radio link;
static uint8_t incoming[512], outgoing[OF_RADIO_BYTES];
static volatile uint32_t head, tail, io_error, tx = OF_RADIO_BYTES;
static volatile uint32_t written;

/* USB diagnostics remain available even if there is no UART response. */
int ble_uart_health(char *line, size_t size)
{
    size_t n = strlen(line);
    if (n < 2 || n >= size || line[n-2] != '}') return 0;
    unsigned flags = (link.connected ? 1U : 0U) | (link.secured ? 2U : 0U) |
                     (link.subscribed ? 4U : 0U) | (link.pending ? 8U : 0U) |
                     (link.fault ? 16U : 0U) | (io_error ? 32U : 0U);
    size_t free_bytes = size - (n-2);
    int length = snprintf(line+n-2, free_bytes,
        ",\"ble_flags\":%u,\"ble_rx\":%lu,\"ble_tx\":%lu,\"ble_cnf\":%lu,"
        "\"ble_skip\":%lu,\"ble_bad\":%lu,\"ble_reject\":%lu}\n",
        flags, (unsigned long)head, (unsigned long)written, (unsigned long)link.confirmed,
        (unsigned long)link.skipped, (unsigned long)link.malformed, (unsigned long)link.rejected);
    return length > 0 && (size_t)length < free_bytes;
}

static int configure_port(void)
{
    HAL_RCC_GPIOB_EnableClock();
    HAL_RCC_USART3_EnableClock();
    HAL_RCC_USART3_Reset();
    if (HAL_RCC_USART3_SetKernelClkSource(HAL_RCC_USART3_CLK_SRC_PCLK1) != HAL_OK ||
        HAL_UART_Init(&port, HAL_UART3) != HAL_OK) return 0;
    hal_uart_config_t cfg = {
        .baud_rate = 115200, .clock_prescaler = HAL_UART_PRESCALER_DIV1,
        .word_length = HAL_UART_WORD_LENGTH_8_BIT, .stop_bits = HAL_UART_STOP_BIT_1,
        .parity = HAL_UART_PARITY_NONE, .direction = HAL_UART_DIRECTION_TX_RX,
        .hw_flow_ctl = HAL_UART_HW_CONTROL_RTS_CTS,
        .oversampling = HAL_UART_OVERSAMPLING_16,
        .one_bit_sampling = HAL_UART_ONE_BIT_SAMPLE_DISABLE
    };
    if (HAL_UART_SetConfig(&port, &cfg) != HAL_OK) return 0;
    hal_gpio_config_t pins = {
        .mode = HAL_GPIO_MODE_ALTERNATE, .output_type = HAL_GPIO_OUTPUT_PUSHPULL,
        .speed = HAL_GPIO_SPEED_FREQ_HIGH, .pull = HAL_GPIO_PULL_UP, .alternate = HAL_GPIO_AF_7
    };
    if (HAL_GPIO_Init(HAL_GPIOB, HAL_GPIO_PIN_10, &pins) != HAL_OK) return 0;
    pins.alternate = HAL_GPIO_AF_11;
    return HAL_GPIO_Init(HAL_GPIOB, HAL_GPIO_PIN_4 | HAL_GPIO_PIN_6 | HAL_GPIO_PIN_7, &pins) == HAL_OK;
}

static int port_ready(void)
{
    return LL_USART_IsEnabled(USART3) && LL_USART_IsActiveFlag_TEACK(USART3) &&
           LL_USART_IsActiveFlag_REACK(USART3);
}

void ble_uart_start(void)
{
    if (!configure_port()) { link.fault = 1; return; }
    /* CubeC5 2.1.0 SetConfig preserves UE, which is zero after reset.
       This driver uses LL data I/O, so no HAL transfer will enable it. */
    uint32_t start = HAL_GetTick();
    LL_USART_Enable(USART3);
    while (!port_ready()) {
        if (HAL_GetTick() - start >= 5U) {
            LL_USART_Disable(USART3);
            link.fault = 1;
            return;
        }
    }
    NVIC_SetPriority(USART3_IRQn, 3U); /* SPI3 audio at priority 2 preempts this. */
    LL_USART_EnableIT_RXNE_RXFNE(USART3);
    NVIC_EnableIRQ(USART3_IRQn);
}

void USART3_IRQHandler(void)
{
    if (LL_USART_IsActiveFlag_ORE(USART3) || LL_USART_IsActiveFlag_FE(USART3) ||
        LL_USART_IsActiveFlag_NE(USART3)) io_error = 1;
    if (!io_error && LL_USART_IsActiveFlag_RXNE_RXFNE(USART3)) {
        if (head - tail >= sizeof(incoming)) io_error = 1;
        else {
            incoming[head % sizeof(incoming)] = LL_USART_ReceiveData8(USART3);
            __DMB();
            ++head;
        }
    }
    if (io_error) { NVIC_DisableIRQ(USART3_IRQn); return; }
    if (LL_USART_IsEnabledIT_TXE_TXFNF(USART3) && LL_USART_IsActiveFlag_TXE_TXFNF(USART3)) {
        LL_USART_TransmitData8(USART3, outgoing[tx]);
        ++written;
        if (++tx == OF_RADIO_BYTES) LL_USART_DisableIT_TXE_TXFNF(USART3);
    }
}

void ble_uart_publish(uint32_t seq, const of_features *features, of_phase phase,
                      of_detection result, const of_acoustic_detector *boot)
{
    if (io_error) link.fault = 1;
    if (link.fault) return;
    if (!port_ready()) {
        NVIC_DisableIRQ(USART3_IRQn);
        link.fault = 1;
        return;
    }
    uint32_t end = head;
    __DMB();
    while (tail != end) {
        of_radio_receive(&link, incoming[tail % sizeof(incoming)]);
        __DMB();
        ++tail;
    }
    of_radio_tick(&link, HAL_GetTick());
    if (link.fault || io_error) { NVIC_DisableIRQ(USART3_IRQn); return; }
    if (tx != OF_RADIO_BYTES || !of_radio_ready(&link)) { ++link.skipped; return; }
    uint8_t packet[OF_BLE_BYTES];
    if (!of_ble_encode(packet, seq, features, phase, result, boot->seen, boot->failed, link.skipped)) {
        ++link.skipped;
        return;
    }
    if (of_radio_send(&link, HAL_GetTick(), packet, outgoing)) {
        tx = 0;
        __DMB();
        LL_USART_EnableIT_TXE_TXFNF(USART3);
    }
}
