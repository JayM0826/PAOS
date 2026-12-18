/* SPDX-License-Identifier: Apache-2.0 */
#include "micro_temperature.h"
#include "micro_temperature_vectors.h"

#include <assert.h>
#include <string.h>

int main(void)
{
    assert(paos_micro_temperature_vectors_pass());
    assert(strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_OK), "OK") == 0);
    assert(strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_UNAVAILABLE), "UNAVAILABLE") == 0);
    assert(strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_INVALID_READING), "INVALID_READING") == 0);
    return 0;
}
