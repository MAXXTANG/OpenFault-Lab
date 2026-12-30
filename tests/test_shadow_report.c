/* SPDX-License-Identifier: MIT */
#include "shadow_report.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "Failure at %d\n", __LINE__); return 1; } } while (0)

int main(void)
{
    of_shadow_peaks p = {0};
    const uint32_t before = UINT32_MAX - 10U;
    of_shadow_measure(&p, 1000U, 1U - before, 100U, 32200U, 34567U, 64172U);
    of_shadow_measure(&p, 1500U, 3U, 98U, 32000U, 64172U, 64172U);
    CHECK(p.dsp_us == 1500U && p.infer_us == 12U && p.format_us == 100U);
    CHECK(p.tx_us == 32200U && p.loop_us == 64172U && p.late == 0U);
    char line[320];
    int n = of_shadow_report(line, sizeof(line), &p, 32U, 0U, 1.0004f);
    CHECK(n > 0 && (size_t)n == strlen(line));
    CHECK(fputs(line, stdout) >= 0);
    of_shadow_measure(&p, 1550U, 1U, 102U, 34400U, 65000U, 64172U);
    CHECK(p.late == 1U && p.loop_us == 65000U);
    CHECK(of_shadow_report(line, sizeof(line), &p, 95U, 1U, -1.f));
    CHECK(fputs(line, stdout) >= 0);
    CHECK(!of_shadow_report(line, 8, &p, 32U, 0U, 0.f) && line[0] == 0);
    CHECK(!of_shadow_report(line, sizeof(line), &p, 32U, 0U, NAN));
    CHECK(!of_shadow_report(line, sizeof(line), &p, 32U, 0U, -0.1f));
    CHECK(!of_shadow_report(line, sizeof(line), &p, 32U, 0U, 3e6f));
    CHECK(!of_shadow_report(NULL, 0, &p, 32U, 0U, 1.f));
    return 0;
}
