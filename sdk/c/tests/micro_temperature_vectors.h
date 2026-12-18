/* SPDX-License-Identifier: Apache-2.0 */
#ifndef PAOS_MICRO_TEMPERATURE_VECTORS_H
#define PAOS_MICRO_TEMPERATURE_VECTORS_H

#include "micro_temperature.h"

#include <fenv.h>
#include <math.h>
#include <stddef.h>

struct paos_micro_temperature_vector {
    double celsius;
    int32_t centi_celsius;
};

static inline bool paos_micro_temperature_vectors_pass(void)
{
    if (fegetround() != FE_TONEAREST) {
        return false;
    }

    static const struct paos_micro_temperature_vector fixed[] = {
        { 25.08, 2508 },
        { 0.0, 0 },
        { 0.125, 13 },
        { -0.125, -13 },
        { 0.145, 14 },
        { -0.145, -14 },
        { -40.0, -4000 },
        { 85.0, 8500 },
    };
    for (size_t i = 0; i < sizeof(fixed) / sizeof(fixed[0]); ++i) {
        const struct paos_micro_temperature sample =
            paos_micro_bme280_temperature(true, fixed[i].celsius);
        if (sample.status != PAOS_MICRO_TEMPERATURE_OK
            || sample.centi_celsius != fixed[i].centi_celsius) {
            return false;
        }
    }

    const struct paos_micro_temperature_vector adjacent[] = {
        /* Small midpoint neighbors catch errors from adding/subtracting 0.5. */
        { nextafter(0.005, 0.0), 0 },
        { nextafter(0.005, INFINITY), 1 },
        { nextafter(-0.005, -INFINITY), -1 },
        { nextafter(-0.005, 0.0), 0 },
        { nextafter(0.125, 0.0), 12 },
        { nextafter(0.125, INFINITY), 13 },
        { nextafter(-0.125, -INFINITY), -13 },
        { nextafter(-0.125, 0.0), -12 },
        { nextafter(-40.0, INFINITY), -4000 },
        { nextafter(85.0, 0.0), 8500 },
    };
    for (size_t i = 0; i < sizeof(adjacent) / sizeof(adjacent[0]); ++i) {
        const struct paos_micro_temperature sample =
            paos_micro_bme280_temperature(true, adjacent[i].celsius);
        if (sample.status != PAOS_MICRO_TEMPERATURE_OK
            || sample.centi_celsius != adjacent[i].centi_celsius) {
            return false;
        }
    }

    if (paos_micro_bme280_temperature(false, 25.08).status
        != PAOS_MICRO_TEMPERATURE_UNAVAILABLE
        || paos_micro_bme280_temperature(false, NAN).status
            != PAOS_MICRO_TEMPERATURE_UNAVAILABLE
        || paos_micro_bme280_temperature(true, nextafter(-40.0, -INFINITY)).status
            != PAOS_MICRO_TEMPERATURE_INVALID_READING
        || paos_micro_bme280_temperature(true, nextafter(85.0, INFINITY)).status
            != PAOS_MICRO_TEMPERATURE_INVALID_READING
        || paos_micro_bme280_temperature(true, NAN).status
            != PAOS_MICRO_TEMPERATURE_INVALID_READING
        || paos_micro_bme280_temperature(true, INFINITY).status
            != PAOS_MICRO_TEMPERATURE_INVALID_READING
        || paos_micro_bme280_temperature(true, -INFINITY).status
            != PAOS_MICRO_TEMPERATURE_INVALID_READING) {
        return false;
    }
    return true;
}

#endif
