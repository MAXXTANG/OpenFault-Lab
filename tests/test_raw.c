/* SPDX-License-Identifier: MIT */
#include "raw_frame.h"
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x) do { if (!(x)) exit(1); } while (0)
int main(int argc, char **argv)
{
    (void)argv;
    uint8_t frame[3092]; int32_t pcm[1024];
    for (unsigned i = 0; i < 1024; ++i) pcm[i] = of_spike_sample(42, i);
    CHECK(of_raw_audio(frame, sizeof(frame), 42, pcm, 1024, 24) == sizeof(frame));
    if (argc > 1) { CHECK(fwrite(frame, 1, sizeof(frame), stdout) == sizeof(frame)); return 0; }
    CHECK(!of_raw_audio(frame, 20, 42, pcm, 1024, 24));
    CHECK(!of_raw_audio(frame, sizeof(frame), 42, pcm, 1024, 32));
    CHECK(of_raw_audio(frame, sizeof(frame), 42, pcm, 1024, 16) == 2068);
    CHECK(of_raw_json(frame, sizeof(frame), 0, "{}\n", 3) == 23);
    puts("PASS: experimental raw frame bounds"); return 0;
}
