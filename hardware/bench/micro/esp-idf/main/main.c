// SPDX-License-Identifier: Apache-2.0
// Public continuity label for a disposable bench. Never use it as a credential.
// 一次性台架使用的公开连续性标记。禁止用作凭证。
#include <stdbool.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_partition.h"
#include "esp_random.h"
#include "nvs.h"
#include "nvs_flash.h"

#define HANDLE_SIZE 16
#define LABEL "paos"
#define KEY "handle_v1"
#define STATUS_KEY "status_v1"

enum action { INVALID, CREATE, READ_HANDLE, STATUS };

// Fixed ESP32-S3 little-endian format. Check accidental corruption, not authenticity.
// ESP32-S3 小端定长记录，校验意外损坏，不提供身份认证。
typedef struct {
    char magic[4];
    uint8_t handle[HANDLE_SIZE];
    uint32_t sequence;
    uint32_t inverse;
} checkpoint_t;
_Static_assert(sizeof(checkpoint_t) == 28, "unexpected checkpoint layout");

static void emit(const char *line)
{
    size_t length = strlen(line);
    if (uart_write_bytes(UART_NUM_0, line, length) != (int)length) abort();
}

static enum action request(void)
{
    char line[9];
    for (size_t i = 0; i < sizeof line; ++i) {
        uint8_t c;
        if (uart_read_bytes(UART_NUM_0, &c, 1, pdMS_TO_TICKS(5000)) != 1) return INVALID;
        if (c == '\n') {
            line[i] = 0;
            if (!strcmp(line, "CREATE 1")) return CREATE;
            if (!strcmp(line, "READ 1")) return READ_HANDLE;
            if (!strcmp(line, "STATUS 1")) return STATUS;
            return INVALID;
        }
        if (c < ' ' || c > '~') return INVALID;
        line[i] = (char)c;
    }
    return INVALID;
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

static bool read_record(checkpoint_t *record)
{
    nvs_handle_t store;
    if (nvs_open(LABEL, NVS_READONLY, &store) != ESP_OK) return false;
    uint8_t handle[HANDLE_SIZE];
    size_t count = sizeof handle, size = sizeof *record;
    bool ok = nvs_get_blob(store, KEY, handle, &count) == ESP_OK && count == sizeof handle
              && valid(handle) && nvs_get_blob(store, STATUS_KEY, record, &size) == ESP_OK
              && size == sizeof *record && !memcmp(record->magic, "PS95", 4)
              && !memcmp(record->handle, handle, count) && record->inverse == ~record->sequence;
    nvs_close(store);
    return ok;
}

static bool update(enum action action, checkpoint_t *record)
{
    if (action == INVALID || !permitted(action == CREATE) || nvs_flash_init() != ESP_OK)
        return false;
    if (action == CREATE) {
        memcpy(record->magic, "PS95", 4);
        esp_fill_random(record->handle, HANDLE_SIZE);
        if (!valid(record->handle)) return false;
        record->sequence = 0;
    } else {
        if (!read_record(record)) return false;
        if (action == READ_HANDLE) return true;
        if (record->sequence == UINT32_MAX) return false;
        ++record->sequence;
    }
    record->inverse = ~record->sequence;
    nvs_handle_t store;
    if (nvs_open(LABEL, NVS_READWRITE, &store) != ESP_OK) return false;
    bool saved = (action != CREATE || nvs_set_blob(store, KEY, record->handle, HANDLE_SIZE) == ESP_OK)
                 && nvs_set_blob(store, STATUS_KEY, record, sizeof *record) == ESP_OK
                 && nvs_commit(store) == ESP_OK;
    nvs_close(store);
    checkpoint_t check;
    return saved && read_record(&check) && !memcmp(&check, record, sizeof check);
}

void app_main(void)
{
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    if (chip.model != CHIP_ESP32S3) return;
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 512, 0, 0, NULL, 0));
    emit("PAOS HANDLE READY\n");
    enum action action = request();
    checkpoint_t record;
    uint32_t flash = 0;
    if (esp_flash_get_size(esp_flash_default_chip, &flash) != ESP_OK ||
        flash != 2 * 1024 * 1024 || !update(action, &record)) {
        emit("DENY\n");
    } else if (action == STATUS) {
        char line[64];
        int n = snprintf(line, sizeof line, "STATUS %" PRIu32 " ESP32S3 FLASH %" PRIu32 " NVS OK\n",
                         record.sequence, flash);
        emit(n > 0 && n < (int)sizeof line ? line : "DENY\n");
    } else {
        static const char hex[] = "0123456789abcdef";
        char result[HANDLE_SIZE * 2 + 1];
        for (size_t i = 0; i < HANDLE_SIZE; ++i) {
            result[i * 2] = hex[record.handle[i] >> 4];
            result[i * 2 + 1] = hex[record.handle[i] & 15];
        }
        result[HANDLE_SIZE * 2] = 0;
        emit("HANDLE ");
        emit(result);
        emit("\n");
    }
    emit("PAOS HANDLE END\n");
    // One request per boot. / 每次启动只处理一条请求。
    vTaskSuspend(NULL);
}
