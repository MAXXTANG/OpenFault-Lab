/* SPDX-License-Identifier: MIT */
#include "acoustic.h"
#include "raw_frame.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
static of_workspace w;
static of_acoustic_detector detector;
static int32_t pcm[OF_WINDOW];
static uint8_t frame[3092];
static char line[1024];
int main(int argc, char **argv)
{
    int raw = argc == 2 && strcmp(argv[1], "--raw") == 0;
    of_acoustic_config config = of_acoustic_defaults(15957);
    if (!of_acoustic_reset(&detector, &config)) return 2;
    const char *boot = raw ?
        "{\"type\":\"boot\",\"v\":2,\"target\":\"NUCLEO-C5A3ZG\",\"mode\":\"synthetic\",\"sample_rate\":15957,\"window\":1024,\"raw_audio_storage\":false,\"raw_capture\":true,\"raw_bits\":24,\"baud\":921600,\"reset_flags\":0,\"transport_spike\":false,\"std_floor_db_centi\":50,\"enter_milli\":6000,\"exit_milli\":3000,\"enter_windows\":3,\"exit_windows\":8}\n" :
        "{\"type\":\"boot\",\"v\":2,\"target\":\"NUCLEO-C5A3ZG\",\"mode\":\"synthetic\",\"sample_rate\":15957,\"window\":1024,\"raw_audio_storage\":false,\"raw_capture\":false,\"raw_bits\":0,\"baud\":115200,\"reset_flags\":0,\"transport_spike\":false,\"std_floor_db_centi\":50,\"enter_milli\":6000,\"exit_milli\":3000,\"enter_windows\":3,\"exit_windows\":8}\n";
    uint32_t json_seq = 0;
    if (raw) {
        size_t n = of_raw_json(frame, sizeof(frame), json_seq++, boot, strlen(boot));
        if (fwrite(frame, 1, n, stdout) != n) return 2;
    } else if (fputs(boot, stdout) < 0) return 2;
    for (uint32_t seq = 0; seq < 650U; ++seq) {
        float amplitude = seq >= 540U && seq < 600U ? 0.1f : 0.01f;
        for (unsigned i = 0; i < OF_WINDOW; ++i)
            pcm[i] = (int32_t)(8388608.0f*amplitude*sinf(6.28318530718f*64.0f*(float)i/OF_WINDOW));
        of_features f; of_detection d;
        if (!of_analyze24(pcm, OF_WINDOW, 15957, &w, &f) || !of_acoustic_update(&detector, &f, &d)) return 2;
        if (raw) {
            size_t n = of_raw_audio(frame, sizeof(frame), seq, pcm, OF_WINDOW, 24);
            if (!n || fwrite(frame, 1, n, stdout) != n) return 2;
        }
        int length = of_format_event_v2(line, sizeof(line), seq, seq*64U, 0, 15957, 0, &f, &d, &detector);
        if (!length) return 2;
        if (raw) {
            size_t n = of_raw_json(frame, sizeof(frame), json_seq++, line, (size_t)length);
            if (!n || fwrite(frame, 1, n, stdout) != n) return 2;
        } else if (fputs(line, stdout) < 0) return 2;
    }
    return fflush(stdout) == 0 ? 0 : 2;
}
