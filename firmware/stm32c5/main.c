/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#include "mx_usart2.h"
#include "acoustic.h"
#include "board.h"
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#ifdef OF_RAW_CAPTURE
#include "raw_frame.h"
static uint8_t frame[OF_RAW_HEADER+OF_RAW_MAX_PAYLOAD];
static uint32_t json_sequence;
#endif
#ifdef OF_MICROPHONE
#include "microphone.h"
#else
static int32_t synthetic[OF_WINDOW];
#ifndef OF_RAW_SPIKE
static const int16_t wave[16] = {0,3135,5793,7568,8192,7568,5793,3135,0,-3135,-5793,-7568,-8192,-7568,-5793,-3135};
#endif
#endif
static of_workspace workspace;
static of_acoustic_detector detector;
static hal_uart_handle_t *uart;
static char line[1024];
static void transmit(const uint8_t *data, uint32_t length)
{
    if (HAL_UART_Transmit(uart, data, length, 200U) != HAL_OK)
        for (;;) { board_state(OF_ANOMALY); }
}
static void send_line(const char *message)
{
#ifdef OF_RAW_CAPTURE
    size_t n = of_raw_json(frame, sizeof(frame), json_sequence++, message, strlen(message));
    if (!n) for (;;) { board_state(OF_ANOMALY); }
    transmit(frame, (uint32_t)n);
#else
    transmit((const uint8_t *)message, (uint32_t)strlen(message));
#endif
}
static void fail(const char *code)
{
    (void)snprintf(line, sizeof(line), "{\"type\":\"error\",\"error\":\"%s\"}\n", code);
    send_line(line);
    for (;;) { board_state(OF_ANOMALY); }
}
static void calibration_summary(void)
{
    (void)snprintf(line, sizeof(line),
        "{\"type\":\"calibration_summary\",\"v\":2,\"seen\":%" PRIu32 ",\"accepted\":%" PRIu32
        ",\"rejected_clipped\":%" PRIu32 ",\"rejected_outlier\":%" PRIu32
        ",\"clipped_samples\":%" PRIu32 ",\"mean_dbfs_centi\":%ld,\"std_db_centi\":%ld,\"valid\":%s,"
        "\"reason\":\"%s\",\"min_signal_dbfs_centi\":%ld}\n",
        detector.seen, detector.accepted, detector.rejected_clipped, detector.rejected_outlier,
        detector.clipped_samples, lroundf(detector.mean_db*100.0f), lroundf(detector.std_db*100.0f),
        detector.ready ? "true" : "false", of_cal_failure_name(detector.failure_reason),
        lroundf(detector.config.min_signal_dbfs*100.0f));
    send_line(line);
}
int main(void)
{
    /* RM0522 Rev 1 section 9.3.4; HAL2 2.1.0 reads RSR then pulses RMVF. */
    uint32_t reset_flags = HAL_RCC_GetResetSource();
    HAL_RCC_ClearResetFlags();
    if (mx_system_init() != SYSTEM_OK) for (;;) {}
    uart = mx_usart2_uart_init();
    if (!uart) for (;;) {}
#ifdef OF_RAW_CAPTURE
    if (HAL_UART_SetBaudRate(uart, OF_RAW_BAUD) != HAL_OK) for (;;) {}
    const unsigned raw_bits = OF_RAW_BITS, baud = OF_RAW_BAUD;
    const char *raw = "true";
#else
    const unsigned raw_bits = 0, baud = 115200;
    const char *raw = "false";
#endif
    if (!board_init()) fail("board_init");
    board_state(OF_CALIBRATING);
    uint32_t sample_rate = 15957;
    unsigned source = 0;
    const char *mode = "synthetic";
#ifdef OF_MICROPHONE
    if (!microphone_start()) fail("i2s_init");
    sample_rate = microphone_rate(); source = 1; mode = "microphone";
#endif
    of_acoustic_config config = of_acoustic_defaults(sample_rate);
    config.std_floor_db = OF_STD_FLOOR_DB; config.enter_score = OF_ENTER_SCORE;
    config.exit_score = OF_EXIT_SCORE; config.enter_windows = OF_ENTER_WINDOWS;
    config.exit_windows = OF_EXIT_WINDOWS;
    config.min_signal_dbfs = OF_MIN_SIGNAL_DBFS;
    if (!of_acoustic_reset(&detector, &config)) fail("detector_config");
    (void)snprintf(line, sizeof(line),
        "{\"type\":\"boot\",\"v\":2,\"target\":\"NUCLEO-C5A3ZG\",\"mode\":\"%s\","
        "\"sample_rate\":%" PRIu32 ",\"window\":1024,\"raw_audio_storage\":false,\"raw_capture\":%s,"
        "\"raw_bits\":%u,\"baud\":%u,\"reset_flags\":%" PRIu32 ",\"transport_spike\":%s,"
        "\"std_floor_db_centi\":%ld,\"enter_milli\":%ld,\"exit_milli\":%ld,"
        "\"enter_windows\":%" PRIu32 ",\"exit_windows\":%" PRIu32 "}\n",
        mode, sample_rate, raw, raw_bits, baud, reset_flags,
#ifdef OF_RAW_SPIKE
        "true",
#else
        "false",
#endif
        lroundf(config.std_floor_db*100.0f), lroundf(config.enter_score*1000.0f),
        lroundf(config.exit_score*1000.0f), config.enter_windows, config.exit_windows);
    send_line(line);
    uint32_t seq = 0, process_ms_max = 0;
#ifdef OF_MICROPHONE
    uint32_t last_window = HAL_GetTick();
#endif
    for (;;) {
        if (detector.failed) board_calibration_failed(); else board_state(detector.state);
        if (board_calibration_released()) {
            if (!of_acoustic_reset(&detector, &config)) fail("detector_config");
            send_line("{\"type\":\"calibration_reset\"}\n");
        }
        const int32_t *pcm;
        uint32_t overruns = 0;
#ifdef OF_MICROPHONE
        overruns = microphone_errors();
        if (overruns) {
            (void)snprintf(line, sizeof(line),
                "{\"type\":\"health\",\"sample_rate_hz\":%" PRIu32 ",\"captured_windows\":%" PRIu32
                ",\"processed_windows\":%" PRIu32 ",\"overruns\":%" PRIu32 ",\"process_ms_max\":%" PRIu32 "}\n",
                sample_rate, microphone_windows(), seq, overruns, process_ms_max);
            send_line(line); fail("i2s_overrun");
        }
        pcm = microphone_next();
        if (!pcm) {
            if ((uint32_t)(HAL_GetTick() - last_window) > 1000U) fail("i2s_timeout");
            __WFI(); continue;
        }
        last_window = HAL_GetTick();
#else
        for (size_t i = 0; i < OF_WINDOW; ++i) {
#ifdef OF_RAW_SPIKE
            synthetic[i] = of_spike_sample(seq, (uint32_t)i);
#else
            unsigned scale = seq % 1024U >= 640U ? 2U : 1U;
            synthetic[i] = (int32_t)wave[i % 16U] * (int32_t)scale * 256;
#endif
        }
        pcm = synthetic;
#endif
        uint32_t start = HAL_GetTick();
        int was_terminal = detector.ready || detector.failed;
        of_features f; of_detection d;
        if (!of_analyze24(pcm, OF_WINDOW, sample_rate, &workspace, &f) ||
            !of_acoustic_update(&detector, &f, &d)) fail("signal_processing");
#ifdef OF_RAW_CAPTURE
        size_t n = of_raw_audio(frame, sizeof(frame), seq, pcm, OF_WINDOW, OF_RAW_BITS);
        if (!n) fail("raw_frame");
        transmit(frame, (uint32_t)n);
#endif
#ifdef OF_MICROPHONE
        microphone_release();
#endif
        if (detector.failed) board_calibration_failed(); else board_state(d.state);
        if (!of_format_event_v2(line, sizeof(line), seq++, HAL_GetTick(), source,
                                sample_rate, overruns, &f, &d, &detector)) fail("telemetry_format");
        send_line(line);
        if (!was_terminal && (detector.ready || detector.failed)) calibration_summary();
        uint32_t elapsed = HAL_GetTick() - start;
        if (elapsed > process_ms_max) process_ms_max = elapsed;
#ifdef OF_MICROPHONE
        if (seq % 64U == 0U) {
            (void)snprintf(line, sizeof(line),
                "{\"type\":\"health\",\"sample_rate_hz\":%" PRIu32 ",\"captured_windows\":%" PRIu32
                ",\"processed_windows\":%" PRIu32 ",\"overruns\":%" PRIu32 ",\"process_ms_max\":%" PRIu32 "}\n",
                sample_rate, microphone_windows(), seq, microphone_errors(), process_ms_max);
            send_line(line);
        }
#else
        if (elapsed < 64U) HAL_Delay(64U-elapsed); /* Synthetic pacing, not a sampling clock. */
#endif
    }
}
