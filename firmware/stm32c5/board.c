/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#include "board.h"
int board_init(void)
{
    HAL_RCC_GPIOG_EnableClock();
    HAL_RCC_GPIOC_EnableClock();
    hal_gpio_config_t config = {0};
    config.mode = HAL_GPIO_MODE_OUTPUT;
    config.output_type = HAL_GPIO_OUTPUT_PUSHPULL;
    config.speed = HAL_GPIO_SPEED_FREQ_LOW;
    config.pull = HAL_GPIO_PULL_NO;
    config.init_state = HAL_GPIO_PIN_SET; /* PG1/PG2 are active low. */
    if (HAL_GPIO_Init(HAL_GPIOG, HAL_GPIO_PIN_1 | HAL_GPIO_PIN_2, &config) != HAL_OK) return 0;
    config.mode = HAL_GPIO_MODE_INPUT;
    config.pull = HAL_GPIO_PULL_DOWN;
    return HAL_GPIO_Init(HAL_GPIOC, HAL_GPIO_PIN_13, &config) == HAL_OK;
}
void board_state(of_state state)
{
    HAL_GPIO_WritePin(HAL_GPIOA, HAL_GPIO_PIN_5, state == OF_NORMAL ? HAL_GPIO_PIN_SET : HAL_GPIO_PIN_RESET);
    HAL_GPIO_WritePin(HAL_GPIOG, HAL_GPIO_PIN_1, state == OF_ANOMALY ? HAL_GPIO_PIN_RESET : HAL_GPIO_PIN_SET);
    HAL_GPIO_WritePin(HAL_GPIOG, HAL_GPIO_PIN_2, state == OF_CALIBRATING ? HAL_GPIO_PIN_RESET : HAL_GPIO_PIN_SET);
#ifdef OF_RAW_CAPTURE
    /* Experimental raw mode: LD3 flashes at 2 Hz in every detector state. */
    HAL_GPIO_WritePin(HAL_GPIOG, HAL_GPIO_PIN_2, (HAL_GetTick()/250U)%2U ? HAL_GPIO_PIN_SET : HAL_GPIO_PIN_RESET);
#endif
}
int board_calibration_released(void)
{
    static uint32_t changed;
    static int previous, stable;
    int pressed = HAL_GPIO_ReadPin(HAL_GPIOC, HAL_GPIO_PIN_13) == HAL_GPIO_PIN_SET;
    uint32_t now = HAL_GetTick();
    if (pressed != previous) { previous = pressed; changed = now; }
    if (pressed != stable && (uint32_t)(now - changed) >= 40U) {
        stable = pressed;
        return !stable; /* Start settling only after the debounced B1 release. */
    }
    return 0;
}
void board_calibration_failed(void)
{
    /* Alternating red/blue at 2 Hz; green off. Distinct from solid calibration blue. */
    int phase = (HAL_GetTick()/250U)%2U != 0U;
    HAL_GPIO_WritePin(HAL_GPIOA, HAL_GPIO_PIN_5, HAL_GPIO_PIN_RESET);
    HAL_GPIO_WritePin(HAL_GPIOG, HAL_GPIO_PIN_1, phase ? HAL_GPIO_PIN_RESET : HAL_GPIO_PIN_SET);
    HAL_GPIO_WritePin(HAL_GPIOG, HAL_GPIO_PIN_2, phase ? HAL_GPIO_PIN_SET : HAL_GPIO_PIN_RESET);
}
