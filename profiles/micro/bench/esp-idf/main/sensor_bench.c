/* SPDX-License-Identifier: Apache-2.0 */

#include "bme280.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "i2c_bus.h"

static const char *const TAG = "paos_sensor_bench";

void app_main(void)
{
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
        ESP_LOGE(TAG, "i2c_init_failed");
        return;
    }

    bme280_handle_t sensor = bme280_create(bus, BME280_I2C_ADDRESS_DEFAULT);
    if (sensor == NULL) {
        ESP_LOGE(TAG, "sensor_handle_failed");
        i2c_bus_delete(&bus);
        return;
    }

    esp_err_t error = bme280_default_init(sensor);
    if (error != ESP_OK) {
        ESP_LOGE(TAG, "sensor_init_failed error=%s", esp_err_to_name(error));
        bme280_delete(&sensor);
        i2c_bus_delete(&bus);
        return;
    }

    for (;;) {
        float temperature;
        error = bme280_read_temperature(sensor, &temperature);
        if (error == ESP_OK) {
            ESP_LOGI(TAG, "temperature_c=%.2f", (double)temperature);
        } else {
            ESP_LOGE(TAG, "sensor_read_failed error=%s", esp_err_to_name(error));
        }
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
