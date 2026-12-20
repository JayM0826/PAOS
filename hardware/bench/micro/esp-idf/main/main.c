// SPDX-License-Identifier: Apache-2.0
// Public continuity label for a disposable bench. Never use it as a credential.
// 一次性台架使用的公开连续性标记。禁止用作凭证。
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "esp_chip_info.h"
#include "esp_partition.h"
#include "esp_random.h"
#include "nvs.h"
#include "nvs_flash.h"

#define HANDLE_SIZE 16
#define LABEL "paos"
#define KEY "handle_v1"

static void emit(const char *line)
{
    size_t length = strlen(line);
    if (uart_write_bytes(UART_NUM_0, line, length) != (int)length) abort();
}

static bool request(bool *create)
{
    char line[9];
    for (size_t i = 0; i < sizeof line; ++i) {
        uint8_t c;
        if (uart_read_bytes(UART_NUM_0, &c, 1, pdMS_TO_TICKS(5000)) != 1) return false;
        if (c == '\n') {
            line[i] = 0;
            *create = !strcmp(line, "CREATE 1");
            return *create || !strcmp(line, "READ 1");
        }
        if (c < ' ' || c > '~') return false;
        line[i] = (char)c;
    }
    return false;
}

// Check raw bytes before NVS initialization can recover or format empty pages.
// NVS 初始化可能恢复或格式化空页，先检查原始分区。
static bool permitted(bool create)
{
    const esp_partition_t *part = esp_partition_find_first(
        ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_NVS, "nvs");
    if (!part || part->address != 0x9000 || part->size != 0x6000) return false;
    uint8_t buffer[128];
    bool blank = true;
    for (size_t off = 0; off < part->size; off += sizeof buffer) {
        if (esp_partition_read(part, off, buffer, sizeof buffer) != ESP_OK) return false;
        for (size_t i = 0; i < sizeof buffer; ++i)
            if (buffer[i] != 0xff) blank = false;
    }
    return create == blank;
}

static bool valid(const uint8_t *handle)
{
    for (size_t i = 1; i < HANDLE_SIZE; ++i)
        if (handle[i] != handle[0]) return true;
    return false;
}

static bool handle_request(uint8_t *handle)
{
    bool create;
    if (!request(&create) || !permitted(create) || nvs_flash_init() != ESP_OK)
        return false;
    nvs_handle_t store;
    uint8_t candidate[HANDLE_SIZE];
    if (create) {
        esp_fill_random(candidate, sizeof candidate);
        if (!valid(candidate) || nvs_open(LABEL, NVS_READWRITE, &store) != ESP_OK)
            return false;
        bool saved = nvs_set_blob(store, KEY, candidate, sizeof candidate) == ESP_OK
                     && nvs_commit(store) == ESP_OK;
        nvs_close(store);
        if (!saved) return false;
    }
    if (nvs_open(LABEL, NVS_READONLY, &store) != ESP_OK) return false;
    size_t size = HANDLE_SIZE;
    bool ok = nvs_get_blob(store, KEY, handle, &size) == ESP_OK && size == HANDLE_SIZE
              && valid(handle) && (!create || !memcmp(candidate, handle, size));
    nvs_close(store);
    return ok;
}

void app_main(void)
{
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    if (chip.model != CHIP_ESP32S3) return;
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 512, 0, 0, NULL, 0));
    emit("PAOS HANDLE READY\n");
    uint8_t handle[HANDLE_SIZE];
    if (handle_request(handle)) {
        static const char hex[] = "0123456789abcdef";
        char result[HANDLE_SIZE * 2 + 1];
        for (size_t i = 0; i < HANDLE_SIZE; ++i) {
            result[i * 2] = hex[handle[i] >> 4];
            result[i * 2 + 1] = hex[handle[i] & 15];
        }
        result[HANDLE_SIZE * 2] = 0;
        emit("HANDLE ");
        emit(result);
        emit("\n");
    } else {
        emit("DENY\n");
    }
    emit("PAOS HANDLE END\n");
    // One request per boot. / 每次启动只处理一条请求。
    vTaskSuspend(NULL);
}
