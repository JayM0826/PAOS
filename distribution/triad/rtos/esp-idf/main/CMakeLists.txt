idf_component_register(SRCS "main.c" INCLUDE_DIRS "../../../micro"
                       PRIV_REQUIRES esp_driver_uart esp_timer esp_hw_support)
if(PAOS_PROBE)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE PAOS_PROBE=1)
endif()
