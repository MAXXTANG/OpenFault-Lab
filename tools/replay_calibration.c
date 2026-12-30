/* SPDX-License-Identifier: MIT
 * One validated, contiguous v2 calibration from audit_calibration.py on stdin.
 * Use the same settling, filtering and failure rules as the board. */
#include "acoustic.h"
#include <stdio.h>

int main(void)
{
    of_acoustic_detector detector;
    of_acoustic_config config = of_acoustic_defaults(15957);
    of_features f = {0};
    of_detection out;
    if (!of_acoustic_reset(&detector, &config)) return 1;
    for (unsigned i = 0; i < config.settling_windows + config.calibration_windows; ++i) {
        int centi;
        unsigned clipped;
        if (scanf("%d %u", &centi, &clipped) != 2) return 1;
        f.rms_dbfs = (float)centi / 100.0f;
        f.clipped_samples = clipped;
        if (!of_acoustic_update(&detector, &f, &out)) return 1;
    }
    char extra;
    if (scanf(" %c", &extra) != EOF || ferror(stdin) || (!detector.ready && !detector.failed)) return 1;
    printf("{\"accepted\":%u,\"mean_dbfs\":%.4f,\"std_db\":%.4f,\"limit_db\":%.2f,"
           "\"valid\":%s,\"reason\":\"%s\"}\n",
           (unsigned)detector.accepted, detector.mean_db, detector.std_db, config.max_baseline_std_db,
           detector.ready ? "true" : "false", of_cal_failure_name(detector.failure_reason));
    return 0;
}
