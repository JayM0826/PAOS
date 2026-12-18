/* SPDX-License-Identifier: Apache-2.0 */
#include "micro_temperature.h"
#include "micro_temperature_vectors.h"

#include <stdlib.h>
#include <string.h>

int main(void)
{
    if (!paos_micro_temperature_vectors_pass()) {
        return EXIT_FAILURE;
    }
    if (strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_OK), "OK") != 0
        || strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_UNAVAILABLE), "UNAVAILABLE") != 0
        || strcmp(paos_micro_temperature_status_name(PAOS_MICRO_TEMPERATURE_INVALID_READING), "INVALID_READING") != 0) {
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
