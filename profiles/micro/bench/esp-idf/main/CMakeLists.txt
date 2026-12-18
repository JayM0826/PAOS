set(PAOS_MICRO_SDK "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../sdk/c" CACHE PATH "PAOS Micro C SDK")
idf_component_register(SRCS "sensor_bench.c" "${PAOS_MICRO_SDK}/micro_temperature.c"
                       INCLUDE_DIRS "${PAOS_MICRO_SDK}" "${PAOS_MICRO_SDK}/tests")
