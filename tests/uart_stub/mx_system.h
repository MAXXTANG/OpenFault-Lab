/* SPDX-License-Identifier: MIT
 * Host-only stand-in. SetConfig deliberately leaves the UART disabled. */
#ifndef OF_UART_STUB_H
#define OF_UART_STUB_H
#include <stdint.h>
#include <stdlib.h>
enum { HAL_OK, HAL_UART3, HAL_GPIOB, HAL_RCC_USART3_CLK_SRC_PCLK1,
       HAL_UART_PRESCALER_DIV1, HAL_UART_WORD_LENGTH_8_BIT, HAL_UART_STOP_BIT_1,
       HAL_UART_PARITY_NONE, HAL_UART_DIRECTION_TX_RX, HAL_UART_HW_CONTROL_RTS_CTS,
       HAL_UART_OVERSAMPLING_16, HAL_UART_ONE_BIT_SAMPLE_DISABLE, HAL_GPIO_MODE_ALTERNATE,
       HAL_GPIO_OUTPUT_PUSHPULL, HAL_GPIO_SPEED_FREQ_HIGH, HAL_GPIO_PULL_UP,
       HAL_GPIO_AF_7, HAL_GPIO_AF_11, HAL_GPIO_PIN_4=16, HAL_GPIO_PIN_6=64,
       HAL_GPIO_PIN_7=128, HAL_GPIO_PIN_10=1024 };
typedef int hal_uart_handle_t;
typedef struct {
    unsigned baud_rate, clock_prescaler, word_length, stop_bits, parity, direction,
             hw_flow_ctl, oversampling, one_bit_sampling;
} hal_uart_config_t;
typedef struct { unsigned mode, output_type, speed, pull, alternate; } hal_gpio_config_t;

typedef struct {
    uint32_t tick, polls;
    int has_byte, enabled, allow, te, re, nvic, rx_irq, tx_irq, premature;
    uint8_t input, sent[25];
    unsigned count;
} fake_uart;
extern fake_uart stub;

#define HAL_RCC_GPIOB_EnableClock() ((void)0)
#define HAL_RCC_USART3_EnableClock() ((void)0)
#define HAL_RCC_USART3_Reset() (stub.enabled = 0)
#define HAL_RCC_USART3_SetKernelClkSource(sel) ((sel) != HAL_RCC_USART3_CLK_SRC_PCLK1)
#define HAL_UART_Init(port, index) (*(port) = (index), HAL_OK)
#define HAL_UART_SetConfig(port, cfg) ((cfg)->baud_rate != 115200 || (cfg)->hw_flow_ctl != HAL_UART_HW_CONTROL_RTS_CTS)
#define HAL_GPIO_Init(bank, pins, cfg) ((cfg)->pull != HAL_GPIO_PULL_UP)
#define __DMB() ((void)0)
#define NVIC_SetPriority(irq, priority) ((void)0)
#define NVIC_EnableIRQ(irq) (stub.nvic = 1)
#define NVIC_DisableIRQ(irq) (stub.nvic = 0)
static inline uint32_t HAL_GetTick(void)
{
    if (++stub.polls > 32U) abort();
    return stub.tick++;
}
#endif
