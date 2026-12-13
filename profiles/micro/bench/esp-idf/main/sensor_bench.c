/* SPDX-License-Identifier: Apache-2.0 */

#include "bme280.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "i2c_bus.h"
#include "micro_temperature.h"
#include "micro_temperature_vectors.h"

#include <inttypes.h>

static const char *const TAG = "paos_sensor_bench";

static bool report_temperature(bool available, double celsius)
{
    const struct paos_micro_temperature sample = paos_micro_bme280_temperature(available, celsius);
    const char *status = paos_micro_temperature_status_name(sample.status);
    if (sample.status != PAOS_MICRO_TEMPERATURE_OK) {
        ESP_LOGW(TAG, "paos_micro_temperature status=%s", status);
        return false;
    }
    ESP_LOGI(TAG, "paos_micro_temperature status=%s centi_celsius=%" PRId32,
             status, sample.centi_celsius);
    return true;
}

static void report_memory(void)
{
    multi_heap_info_t heap;
    heap_caps_get_info(&heap, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    const size_t stack_min_free = uxTaskGetStackHighWaterMark(NULL);
    ESP_LOGI(TAG,
             "internal_heap_free_bytes=%zu internal_heap_min_free_bytes=%zu "
             "internal_heap_largest_free_block_bytes=%zu main_stack_min_free_bytes=%zu",
             heap.total_free_bytes, heap.minimum_free_bytes,
             heap.largest_free_block, stack_min_free);
}

void app_main(void)
{
    if (!paos_micro_temperature_vectors_pass()) {
        ESP_LOGE(TAG, "temperature_contract_vectors=FAIL");
        return;
    }
    ESP_LOGI(TAG, "temperature_contract_vectors=PASS");

    const i2c_config_t config = {
        .mode = I2C_MODE_MASTER,
        .sda_io_num = 1,
        .scl_io_num = 2,
        .sda_pullup_en = GPIO_PULLUP_ENABLE,
        .scl_pullup_en = GPIO_PULLUP_ENABLE,
        .master.clk_speed = 100000,
    };
    i2c_bus_handle_t bus = i2c_bus_create(I2C_NUM_0, &config);
    if (bus == NULL) {
        report_temperature(false, 0.0);
        ESP_LOGE(TAG, "i2c_init_failed");
        return;
    }

    bme280_handle_t sensor = bme280_create(bus, BME280_I2C_ADDRESS_DEFAULT);
    if (sensor == NULL) {
        report_temperature(false, 0.0);
        ESP_LOGE(TAG, "sensor_handle_failed");
        i2c_bus_delete(&bus);
        return;
    }

    esp_err_t error = bme280_default_init(sensor);
    if (error != ESP_OK) {
        report_temperature(false, 0.0);
        ESP_LOGE(TAG, "sensor_init_failed error=%s", esp_err_to_name(error));
        bme280_delete(&sensor);
        i2c_bus_delete(&bus);
        return;
    }

    unsigned successful_reads = 0;
    for (;;) {
        float temperature;
        error = bme280_read_temperature(sensor, &temperature);
        if (error == ESP_OK) {
            if (report_temperature(true, (double)temperature)) {
                ESP_LOGI(TAG, "temperature_c=%.2f", (double)temperature);
                if (++successful_reads == 5) {
                    report_memory();
                    successful_reads = 0;
                }
            }
        } else {
            report_temperature(false, 0.0);
            ESP_LOGE(TAG, "sensor_read_failed error=%s", esp_err_to_name(error));
        }
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
