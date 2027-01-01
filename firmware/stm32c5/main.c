/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#include "mx_usart2.h"
#include "acoustic.h"
#include "board.h"
#ifdef OF_PROTEUS_IV
#include "ble_uart.h"
#endif
#ifdef OF_AUDIO_SHADOW
#include "tiny_audio.h"
#include "of_model_weights.h"
/* The unadjusted score is always diagnostic. */
volatile float of_shadow_mse = -1.0f;
volatile uint32_t of_shadow_valid, of_shadow_skipped;
#ifdef OF_BAND_FIT
#include "band_fit.h"
static of_band_fit band_fit;
#ifdef OF_MODEL_LED
#include "model_led.h"
#ifdef OF_AE_V3
#include "of_phase_profiles.h"
static of_phase_detector phase_detector;
#ifdef OF_AE_V4
#include "temporal.h"
static of_temporal temporal;
#endif
static of_state phase_led = OF_CALIBRATING;
#endif
#else
static int band_requested;
#endif
static float last_fit_mse = -1.f;
static of_fit_phase last_fit_phase;
#endif
#endif
#ifdef OF_SHADOW_REPORT
#include "shadow_report.h"
static of_shadow_peaks peaks;
/* Use the existing 1 ms HAL timebase. No timer or debug configuration writes. */
static uint32_t now_us(void)
{
    uint32_t tick, down;
    const uint32_t period = SysTick->LOAD + 1U;
    do {
        tick = HAL_GetTick();
        down = SysTick->VAL;
    } while (tick != HAL_GetTick() || down == 0U);
    return tick * 1000U + (period - 1U - down) * 1000U / period;
}
#endif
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
#ifdef OF_AE_V2
        "\"fit_high\":%d,\"hf_comp\":%s,"
#endif
        "\"reason\":\"%s\",\"min_signal_dbfs_centi\":%ld}\n",
        detector.seen, detector.accepted, detector.rejected_clipped, detector.rejected_outlier,
        detector.clipped_samples, lroundf(detector.mean_db*100.0f), lroundf(detector.std_db*100.0f),
        detector.ready ? "true" : "false",
#ifdef OF_AE_V2
        band_fit.guard == OF_FIT_GUARD ? (int)band_fit.elevated : -1,
        band_fit.broad == 4U ? "true" : "false",
#endif
        of_cal_failure_name(detector.failure_reason),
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
#elif defined(OF_SHADOW_FAST)
    const unsigned raw_bits = 0, baud = 230400;
    const char *raw = "false";
    if (HAL_UART_SetBaudRate(uart, baud) != HAL_OK) for (;;) {}
#else
    const unsigned raw_bits = 0, baud = 115200;
    const char *raw = "false";
#endif
    if (!board_init()) fail("board_init");
#ifdef OF_SHADOW_REPORT
    if (HAL_GetTickFreq() != HAL_TICK_FREQ_1KHZ || SysTick->LOAD < 999U ||
        SysTick->LOAD > UINT32_MAX / 1000U) fail("shadow_timebase");
#endif
    board_state(OF_CALIBRATING);
    uint32_t sample_rate = 15957;
    unsigned source = 0;
    const char *mode = "synthetic";
#ifdef OF_MICROPHONE
    if (!microphone_start()) fail("i2s_init");
    sample_rate = microphone_rate(); source = 1; mode = "microphone";
#endif
#ifdef OF_MODEL_LED
    if (!of_model_led_reset(&detector, &band_fit, &of_local_model, sample_rate)) fail("model_config");
    const of_acoustic_config config = detector.config;
#else
    of_acoustic_config config = of_acoustic_defaults(sample_rate);
    config.std_floor_db = OF_STD_FLOOR_DB; config.enter_score = OF_ENTER_SCORE;
    config.exit_score = OF_EXIT_SCORE; config.enter_windows = OF_ENTER_WINDOWS;
    config.exit_windows = OF_EXIT_WINDOWS;
    config.min_signal_dbfs = OF_MIN_SIGNAL_DBFS;
    if (!of_acoustic_reset(&detector, &config)) fail("detector_config");
#endif
    (void)snprintf(line, sizeof(line),
        "{\"type\":\"boot\",\"v\":2,\"target\":\"NUCLEO-C5A3ZG\",\"mode\":\"%s\","
#ifdef OF_AE_V4
        "\"decision\":\"ae_v4\",\"revision\":\"A\","
#elif defined(OF_AE_V3)
        "\"decision\":\"ae_v3\","
#ifdef OF_AE_V3_D
        "\"revision\":\"D\","
#elif defined(OF_AE_V3_C)
        "\"revision\":\"C\","
#endif
#elif defined(OF_AE_V2)
        "\"decision\":\"ae_v2\","
#elif defined(OF_MODEL_LED)
        "\"decision\":\"ae_v1\","
#endif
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
#ifdef OF_PROTEUS_IV
    ble_uart_start();
#endif
    uint32_t seq = 0, process_ms_max = 0;
#ifdef OF_AE_V2
    uint32_t failure_seq = 0;
    unsigned retries = 0;
#endif
#ifdef OF_MICROPHONE
    uint32_t last_window = HAL_GetTick();
#endif
    for (;;) {
#ifdef OF_AE_V3
        if (detector.failed) board_calibration_failed(); else board_state(phase_led);
#else
        if (detector.failed) board_calibration_failed(); else board_state(detector.state);
#endif
#ifdef OF_AE_V2
        int manual = board_calibration_released();
        if (manual || of_retry_due(&detector, retries, seq - failure_seq)) {
            retries = manual ? 0U : retries + 1U;
#else
        if (board_calibration_released()) {
#endif
#ifdef OF_MODEL_LED
            if (!of_model_led_reset(&detector, &band_fit, &of_local_model, sample_rate)) fail("model_config");
#ifdef OF_AE_V3
            of_phase_reset(&phase_detector);
#ifdef OF_AE_V4
            temporal = (of_temporal){0};
#endif
            phase_led = OF_CALIBRATING;
#endif
#else
            if (!of_acoustic_reset(&detector, &config)) fail("detector_config");
#ifdef OF_BAND_FIT
            /* Idle at startup. A deliberate B1 release arms this experiment. */
            of_fit_start(&band_fit, NULL);
            band_requested = 1;
#endif
#endif
#ifdef OF_AE_V2
            if (!manual) send_line("{\"type\":\"calibration_reset\",\"reason\":\"auto_retry\"}\n");
            else
#endif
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
#ifdef OF_SHADOW_REPORT
        uint32_t begin_us = now_us();
#endif
        int was_terminal = detector.ready || detector.failed;
        of_features f; of_detection d;
        if (!of_analyze24(pcm, OF_WINDOW, sample_rate, &workspace, &f)) fail("signal_processing");
#ifndef OF_MODEL_LED
        if (!of_acoustic_update(&detector, &f, &d)) fail("signal_processing");
#endif
#ifdef OF_RAW_CAPTURE
        size_t n = of_raw_audio(frame, sizeof(frame), seq, pcm, OF_WINDOW, OF_RAW_BITS);
        if (!n) fail("raw_frame");
        transmit(frame, (uint32_t)n);
#endif
#ifdef OF_MICROPHONE
        microphone_release();
#endif
#ifdef OF_AUDIO_SHADOW
#ifdef OF_SHADOW_REPORT
        uint32_t dsp_end = now_us();
        /* Report the preceding completed window, offset from health by 32.
           The cost of sending this record counts towards the current loop. */
        if (seq % 64U == 32U) {
            if (!of_shadow_report(line, sizeof(line), &peaks, of_shadow_valid,
                                  of_shadow_skipped, of_shadow_mse)) fail("shadow_format");
#ifdef OF_BAND_FIT
            if (!of_fit_append(line, sizeof(line), last_fit_phase, last_fit_mse)) fail("band_format");
#endif
            send_line(line);
        }
        uint32_t infer_start = now_us();
#endif
        float score;
        if (of_audio_mse(&of_local_model, &f, &score)) {
            of_shadow_mse = score;
            ++of_shadow_valid;
        } else {
            of_shadow_mse = -1.0f;
            ++of_shadow_skipped;
        }
#ifdef OF_SHADOW_REPORT
#ifdef OF_BAND_FIT
#ifdef OF_MODEL_LED
        if (!of_model_led_step(&detector, &band_fit, of_training_median, &f, &d,
                               &last_fit_mse)) fail("model_step");
#ifdef OF_AE_V3
        of_detection boot_result = d;
        if (!of_phase_step(&phase_detector, of_profiles, sizeof(of_profiles)/sizeof(of_profiles[0]),
                           &of_local_model, of_training_median, &band_fit, &f, &boot_result, &d))
            fail("phase_step");
        of_phase display = phase_detector.signal_lost ? OF_PHASE_SIGNAL : phase_detector.phase;
#ifdef OF_AE_V4
        display = of_temporal_step(&temporal, &f, display, &d);
#endif
        phase_led = d.state;
#ifdef OF_PROTEUS_IV
        ble_uart_publish(seq, &f, display, d, &detector);
#endif
#endif
#else
        /* The terminal RMS-fit window is excluded from the frequency reference. */
        if (band_requested && (detector.ready || detector.failed)) {
            band_requested = 0;
            if (detector.ready) of_fit_start(&band_fit, &of_local_model);
            else band_fit.phase = OF_FIT_REJECTED;
            last_fit_mse = -1.f;
        } else {
            last_fit_mse = of_fit_step(&band_fit, of_training_median, &f, d.state == OF_NORMAL);
        }
#endif
        last_fit_phase = band_fit.phase;
#endif
        uint32_t infer_end = now_us();
#endif
#endif
        if (detector.failed) board_calibration_failed(); else board_state(d.state);
#ifdef OF_SHADOW_REPORT
        uint32_t format_start = now_us();
#endif
        if (!of_format_event_v2(line, sizeof(line), seq++, HAL_GetTick(), source,
                                sample_rate, overruns, &f, &d, &detector)) fail("telemetry_format");
#ifdef OF_AE_V3
        if (!of_phase_append_status(line, sizeof(line), display, &boot_result)) fail("phase_format");
#endif
#ifdef OF_SHADOW_REPORT
        uint32_t tx_start = now_us();
#endif
        send_line(line);
#ifdef OF_SHADOW_REPORT
        uint32_t tx_end = now_us();
#endif
        if (!was_terminal && (detector.ready || detector.failed)) {
#ifdef OF_AE_V2
            if (detector.failed) failure_seq = seq;
#endif
            calibration_summary();
        }
        uint32_t elapsed = HAL_GetTick() - start;
        if (elapsed > process_ms_max) process_ms_max = elapsed;
#ifdef OF_MICROPHONE
        if (seq % 64U == 0U) {
            (void)snprintf(line, sizeof(line),
                "{\"type\":\"health\",\"sample_rate_hz\":%" PRIu32 ",\"captured_windows\":%" PRIu32
                ",\"processed_windows\":%" PRIu32 ",\"overruns\":%" PRIu32 ",\"process_ms_max\":%" PRIu32 "}\n",
                sample_rate, microphone_windows(), seq, microphone_errors(), process_ms_max);
#ifdef OF_PROTEUS_IV
            if (!ble_uart_health(line, sizeof(line))) fail("ble_health");
#endif
            send_line(line);
        }
#ifdef OF_SHADOW_REPORT
        of_shadow_measure(&peaks, dsp_end - begin_us, infer_end - infer_start,
                          tx_start - format_start, tx_end - tx_start,
                          now_us() - begin_us, (OF_WINDOW * 1000000U) / sample_rate);
#endif
#else
        if (elapsed < 64U) HAL_Delay(64U-elapsed); /* Synthetic pacing, not a sampling clock. */
#endif
    }
}
