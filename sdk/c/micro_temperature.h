/* SPDX-License-Identifier: Apache-2.0 */
#ifndef PAOS_MICRO_TEMPERATURE_H
#define PAOS_MICRO_TEMPERATURE_H

#include <stdbool.h>
#include <stdint.h>

enum paos_micro_temperature_status {
    PAOS_MICRO_TEMPERATURE_OK,
    PAOS_MICRO_TEMPERATURE_UNAVAILABLE,
    PAOS_MICRO_TEMPERATURE_INVALID_READING,
};

struct paos_micro_temperature {
    enum paos_micro_temperature_status status;
    /* Meaningful only when status is PAOS_MICRO_TEMPERATURE_OK. */
    int32_t centi_celsius;
};

/* Normalize a binary64 BME280 driver value to hundredths of a degree Celsius.
 * Callers must keep the floating-point environment at FE_TONEAREST; this
 * function neither inspects nor changes it. Do not compile with fast-math.
 * See sdk/README.md.
 */
struct paos_micro_temperature paos_micro_bme280_temperature(bool available, double celsius);
const char *paos_micro_temperature_status_name(enum paos_micro_temperature_status status);

#endif
