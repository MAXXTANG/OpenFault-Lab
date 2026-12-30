/* SPDX-License-Identifier: MIT */
#ifndef OF_BOARD_H
#define OF_BOARD_H
#include "openfault.h"
int board_init(void);
void board_state(of_state state);
void board_calibration_failed(void);
int board_calibration_released(void);
#endif
