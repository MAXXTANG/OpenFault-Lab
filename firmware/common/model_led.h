/* SPDX-License-Identifier: MIT */
#ifndef OF_MODEL_LED_H
#define OF_MODEL_LED_H
#include "acoustic.h"
#include "band_fit.h"

/* Count complete windows after the failed one. In C the last retry is
   at window 4675 for 3 x 460 boot windows plus two 32-window waits.
   The long wait is only for unstable sound, never a missing sensor. */
static inline int of_retry_due(const of_acoustic_detector *d, unsigned retries, uint32_t waited)
{
    if (!d->failed) return 0;
    if (retries < 2U) return waited >= 32U;
#ifdef OF_AE_V3_C
    return retries == 2U && d->failure_reason == OF_CAL_UNSTABLE && waited >= 3231U;
#else
    return 0;
#endif
}

/* Boot and B1 use the same path. The model and reference stay immutable. */
int of_model_led_reset(of_acoustic_detector *d, of_band_fit *fit,
                       const of_audio_model *model, uint32_t rate);
int of_model_led_step(of_acoustic_detector *d, of_band_fit *fit,
                      const float reference[OF_BANDS], const of_features *f,
                      of_detection *out, float *adjusted_mse);
#ifdef OF_AE_V3_D
int of_operating_step(of_acoustic_detector *d, of_band_fit *fit,
                      const float reference[OF_BANDS], const of_features *f,
                      of_detection *out, float *adjusted_mse, float limit_db);
#endif
#endif
