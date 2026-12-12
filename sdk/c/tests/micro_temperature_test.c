/* SPDX-License-Identifier: Apache-2.0 */
#include "micro_temperature.h"

#include <assert.h>
#include <math.h>
#include <string.h>

static void expect_reading(double celsius, int32_t expected)
{
    const struct paos_micro_temperature sample = paos_micro_bme280_temperature(true, celsius);
    assert(sample.status == PAOS_MICRO_TEMPERATURE_OK);
    assert(sample.centi_celsius == expected);
}

int main(void)
{
    expect_reading(25.08, 2508);
    expect_reading(0.0, 0);
    expect_reading(0.125, 13);
    expect_reading(-0.125, -13);
    expect_reading(-40.0, -4000);
    expect_reading(85.0, 8500);

    assert(paos_micro_bme280_temperature(false, 25.08).status == PAOS_MICRO_TEMPERATURE_UNAVAILABLE);
    assert(paos_micro_bme280_temperature(true, -40.01).status == PAOS_MICRO_TEMPERATURE_INVALID_READING);
    assert(paos_micro_bme280_temperature(true, 85.01).status == PAOS_MICRO_TEMPERATURE_INVALID_READING);
    assert(paos_micro_bme280_temperature(true, NAN).status == PAOS_MICRO_TEMPERATURE_INVALID_READING);
    assert(paos_micro_bme280_temperature(true, INFINITY).status == PAOS_MICRO_TEMPERATURE_INVALID_READING);
    assert(strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_OK), "OK") == 0);
    assert(strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_UNAVAILABLE), "UNAVAILABLE") == 0);
    assert(strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_INVALID_READING), "INVALID_READING") == 0);
    return 0;
}
