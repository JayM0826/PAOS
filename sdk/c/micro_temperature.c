/* SPDX-License-Identifier: Apache-2.0 */
#include "micro_temperature.h"

#include <float.h>
#include <math.h>

#if FLT_RADIX != 2 || DBL_MANT_DIG != 53 || DBL_MAX_EXP != 1024 || DBL_MIN_EXP != -1021
#error "PAOS Micro temperature conversion requires radix-2 double with binary64 precision and range"
#endif
#if FLT_EVAL_METHOD != 0
#error "PAOS Micro temperature conversion requires double-precision evaluation"
#endif
#if defined(__FAST_MATH__) || (defined(__FINITE_MATH_ONLY__) && __FINITE_MATH_ONLY__ > 0)
#error "PAOS Micro temperature conversion does not support fast-math or finite-only math"
#endif

struct paos_micro_temperature paos_micro_bme280_temperature(bool available, double celsius)
{
    if (!available) {
        return (struct paos_micro_temperature){ .status = PAOS_MICRO_TEMPERATURE_UNAVAILABLE };
    }
    /* The positive range check also rejects NaN before converting to an integer. */
    if (!(celsius >= -40.0 && celsius <= 85.0)) {
        return (struct paos_micro_temperature){ .status = PAOS_MICRO_TEMPERATURE_INVALID_READING };
    }
    /* Scale once, then round without a second half-add operation. */
    const double scaled = celsius * 100.0;
    const double rounded = round(scaled);
    return (struct paos_micro_temperature){
        .status = PAOS_MICRO_TEMPERATURE_OK,
        .centi_celsius = (int32_t)rounded,
    };
}

const char *paos_micro_temperature_status_name(enum paos_micro_temperature_status status)
{
    switch (status) {
    case PAOS_MICRO_TEMPERATURE_OK:
        return "OK";
    case PAOS_MICRO_TEMPERATURE_UNAVAILABLE:
        return "UNAVAILABLE";
    case PAOS_MICRO_TEMPERATURE_INVALID_READING:
        return "INVALID_READING";
    }
    return "INVALID_READING";
}
