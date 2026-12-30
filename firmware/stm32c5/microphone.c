/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#include "stm32c5xx_ll_spi.h"
#include "openfault.h"
#include "i2s_pcm.h"
#include "microphone.h"
#define BLOCKS 4U
static int32_t samples[BLOCKS][OF_WINDOW];
static volatile uint32_t produced, consumed, errors;
static uint32_t offset, slot, discarded;
static uint32_t rate;
int microphone_start(void)
{
    HAL_RCC_GPIOA_EnableClock();
    HAL_RCC_GPIOC_EnableClock();
    HAL_RCC_SPI3_EnableClock();
    HAL_RCC_SPI3_Reset();
    if (HAL_RCC_SPI3_SetKernelClkSource(HAL_RCC_SPI3_CLK_SRC_PCLK1) != HAL_OK) return 0;
    hal_gpio_config_t config = {0};
    config.mode = HAL_GPIO_MODE_ALTERNATE;
    config.output_type = HAL_GPIO_OUTPUT_PUSHPULL;
    config.pull = HAL_GPIO_PULL_NO;
    config.speed = HAL_GPIO_SPEED_FREQ_HIGH;
    config.alternate = HAL_GPIO_AF_6;
    if (HAL_GPIO_Init(HAL_GPIOA, HAL_GPIO_PIN_4, &config) != HAL_OK ||
        HAL_GPIO_Init(HAL_GPIOC, HAL_GPIO_PIN_10, &config) != HAL_OK) return 0;
    config.pull = HAL_GPIO_PULL_DOWN; /* SD is tri-stated outside the selected slot. */
    if (HAL_GPIO_Init(HAL_GPIOC, HAL_GPIO_PIN_11, &config) != HAL_OK) return 0;
    LL_I2S_ConfigBus(SPI3, LL_I2S_MODE_MASTER_RX | LL_I2S_STANDARD_PHILIPS |
                    LL_I2S_DATA_FORMAT_32_BIT | LL_I2S_CLOCK_POLARITY_LOW, LL_I2S_MSB_FIRST);
    LL_I2S_SetDataAlignmentLeft(SPI3);
    /* 144 MHz / (64 clocks/frame * 141) = 15957.4468 Hz. No MCLK. */
    if (HAL_RCC_SPI_GetKernelClkFreq(SPI3) != 144000000U) return 0;
    LL_I2S_SetPrescaler(SPI3, 70U, 1U);
    rate = HAL_RCC_SPI_GetKernelClkFreq(SPI3) / (64U * 141U);
    LL_I2S_SetFIFOThreshold(SPI3, LL_I2S_FIFO_THRESHOLD_1_DATA);
    LL_I2S_EnableI2SMode(SPI3);
    NVIC_SetPriority(SPI3_IRQn, 2U);
    NVIC_EnableIRQ(SPI3_IRQn);
    LL_I2S_EnableIT_RXP(SPI3);
    LL_I2S_EnableIT_OVR(SPI3);
    LL_I2S_Enable(SPI3);
    LL_I2S_StartTransfer(SPI3);
    return 1;
}
void SPI3_IRQHandler(void)
{
    if (LL_I2S_IsActiveFlag_OVR(SPI3)) {
        ++errors;
        LL_I2S_ClearFlag_OVR(SPI3);
    }
    if (errors) {
        LL_I2S_DisableIT_RXP(SPI3);
        LL_I2S_DisableIT_OVR(SPI3);
        return; /* Fail closed; channel alignment is no longer trustworthy. */
    }
    while (LL_I2S_IsActiveFlag_RXP(SPI3)) {
        uint32_t word = LL_I2S_ReceiveData32(SPI3);
        if ((slot++ & 1U) != 0U) continue; /* SEL=GND: left slot only. */
        if (discarded < rate / 2U) { ++discarded; continue; } /* Warm up for 500 ms. */
        if ((uint32_t)(produced - consumed) >= BLOCKS) {
            ++errors;
            LL_I2S_DisableIT_RXP(SPI3);
            LL_I2S_DisableIT_OVR(SPI3);
            return;
        }
        samples[produced % BLOCKS][offset++] = of_i2s_pcm24(word);
        if (offset == OF_WINDOW) {
            offset = 0;
            __DMB();
            ++produced;
        }
    }
}
const int32_t *microphone_next(void)
{
    if (produced == consumed) return 0;
    __DMB();
    return samples[consumed % BLOCKS];
}
void microphone_release(void) { __DMB(); ++consumed; }
uint32_t microphone_rate(void) { return rate; }
uint32_t microphone_windows(void) { return produced; }
uint32_t microphone_errors(void) { return errors; }
