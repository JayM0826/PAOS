/* One guest frame. The session owns input and recovery.
 * 仅绘制一帧。输入和故障恢复由会话管理。 */
#include "live.h"
#include "font.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __linux__
#include <linux/fb.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#endif

enum { NAVY = 0x081321, PANEL = 0x102338, TILE = 0x19344b, OUTLINE = 0x29536a,
       INK = 0xf0f7ff, MUTED = 0xb5ccdf, TEAL = 0x57e1c5, AMBER = 0xffcd82 };
enum { SMALL, MEDIUM, LARGE };

struct canvas {
    uint32_t *pixels;
    int width, height, scale, left, top, failed;
};

static int px(const struct canvas *c, int n)
{
    return n * c->scale / 2;
}

static void box(struct canvas *c, int x, int y, int w, int h, uint32_t color)
{
    int x0 = c->left + px(c, x), y0 = c->top + px(c, y);
    int x1 = c->left + px(c, x + w), y1 = c->top + px(c, y + h);
    if (x0 < 0 || y0 < 0 || x1 > c->width || y1 > c->height) {
        c->failed = 1;
        return;
    }
    for (int j = y0; j < y1; ++j)
        for (int i = x0; i < x1; ++i)
            c->pixels[j * c->width + i] = color;
}

static uint32_t blend(uint32_t bg, uint32_t fg, unsigned a)
{
    uint32_t result = 0;
    for (int shift = 0; shift < 24; shift += 8) {
        unsigned b = (bg >> shift) & 255, f = (fg >> shift) & 255;
        result |= ((b * (255 - a) + f * a + 127) / 255) << shift;
    }
    return result;
}

/* Strings come only from the compiled catalogue and numeric formatting.
 * 文本仅来自内置词表和数字格式化。 */
static void label(struct canvas *c, int x, int baseline, int width,
                  int size, uint32_t color, const char *s)
{
    int pen = c->left + px(c, x), end = pen + px(c, width);
    const struct glyph *row = atlas[size + (c->scale - 2) * 3];
    while (*s) {
        size_t i = 0, count = sizeof atlas[0] / sizeof atlas[0][0];
        while (i < count && strncmp(s, row[i].key, strlen(row[i].key)))
            ++i;
        if (i == count) {
            c->failed = 1;
            return;
        }
        const struct glyph *g = row + i;
        int left = pen + g->x, top = c->top + px(c, baseline) + g->y;
        if (left < 0 || top < 0 || left + g->w > end ||
            left + g->w > c->width || top + g->h > c->height) {
            c->failed = 1;
            return;
        }
        const unsigned char *alpha = coverage + g->start;
        for (int j = 0; j < g->h; ++j)
            for (int k = 0; k < g->w; ++k) {
                uint32_t *p = c->pixels + (top + j) * c->width + left + k;
                *p = blend(*p, color, *alpha++);
            }
        pen += g->advance;
        s += strlen(g->key);
    }
}

/* All coordinates use the same 752 x 560 layout. / 统一使用逻辑坐标布局。 */
static void card(struct canvas *c, int x, int y, int w, int h, int r, uint32_t color)
{
    box(c, x, y + r, w, h - r * 2, color);
    for (int k = 0; k < r; ++k) {
        int d = 0;
        while ((r - d)*(r - d) + (r - k - 1)*(r - k - 1) > r*r)
            ++d;
        box(c, x + d, y + k, w - d * 2, 1, color);
        box(c, x + d, y + h - k - 1, w - d * 2, 1, color);
    }
}

static void symbol(struct canvas *c, int x, int y, uint32_t color, uint32_t bg)
{
    card(c, x, y, 35, 27, 10, color);
    box(c, x, y + 11, 9, 28, color);
    card(c, x + 9, y + 8, 17, 11, 5, bg);
    card(c, x + 23, y + 31, 9, 9, 4, color);
}

static void orbit(struct canvas *c, int x, int y)
{
    int r = px(c, 96);
    for (int j = -r; j <= r; ++j)
        for (int i = -r; i <= r; ++i) {
            int d = i*i + j*j;
            if (d > r*r)
                continue;
            uint32_t color = blend(PANEL, 0x176478, (r*r - d) * 200 / (r*r));
            for (int k = 48; k <= 96; k += 24) {
                int radius = px(c, k);
                if (abs(d - radius*radius) < radius * 2)
                    color = k == 48 ? 0x3bafac : OUTLINE;
            }
            int row = c->top + px(c, y) + j, col = c->left + px(c, x) + i;
            c->pixels[row * c->width + col] = color;
        }
    card(c, x - 32, y - 32, 64, 64, 17, TEAL);
    symbol(c, x - 17, y - 20, NAVY, TEAL);
    card(c, x - 79, y - 7, 14, 14, 7, INK);
    card(c, x + 46, y - 84, 10, 10, 5, TEAL);
    card(c, x + 62, y + 61, 12, 12, 6, TEAL);
    card(c, x - 41, y + 32, 8, 8, 4, TEAL);
}

static void metric(struct canvas *c, int x, int y, const char *name,
                   unsigned long long value, int known)
{
    char number[32] = "--";
    if (known)
        snprintf(number, sizeof number, "%llu", value);
    card(c, x, y, 344, 92, 9, TILE);
    label(c, x + 16, y + 28, 312, SMALL, MUTED, name);
    label(c, x + 16, y + 71, 312, strlen(number) > 13 ? SMALL : LARGE,
          INK, number);
}

#define TR(en, cn) (zh ? (cn) : (en))

static void compose(struct canvas *c, enum page page, const struct live_view *v, int zh)
{
    /* Key 4 maps to SYSTEM. Confirmation has no navigation tab.
     * 按键 4 对应系统页，确认页没有导航标签。 */
    const struct { enum page target; const char *name; } tabs[] = {
        {HOME, TR("Home", "主页")}, {DEVICE, TR("Device", "设备")},
        {TASKS, TR("Tasks", "任务")}, {SERVICES, TR("Services", "服务")},
        {SYSTEM, TR("System", "系统")}
    };
    const char *titles[] = {TR("System overview", "系统概览"), TR("Memory", "内存"),
                            TR("Guest tasks", "本机任务"), TR("Local services", "本机服务"),
                            TR("Show memory usage?", "查看内存用量？"), TR("Memory result", "内存查询结果"),
                            TR("System status", "系统状态")};
    const char *command = TR("Local command", "本机命令");
    const char *status = v->model_present ? TR("Found", "已找到") : TR("Missing", "未找到");
    int sampled = v->sample_id != 0;
    for (int i = 0; i < c->width * c->height; ++i)
        c->pixels[i] = NAVY;

    symbol(c, 0, 6, TEAL, NAVY);
    label(c, 49, 40, 130, LARGE, INK, "PAOS");
    card(c, 179, 11, 68, 29, 7, TILE);
    label(c, 191, 33, 54, SMALL, TEAL, "LIVE");
    label(c, 304, 34, 169, SMALL, MUTED, TR("Local operator", "本机操作者"));
    box(c, 477, 16, 1, 22, OUTLINE);
    label(c, 503, 34, 150, SMALL, MUTED, command);
    card(c, 657, 21, 10, 10, 5, v->model_present ? TEAL : AMBER);
    label(c, 677, 34, 75, SMALL, v->model_present ? TEAL : AMBER, status);

    for (int i = 0; i < 5; ++i) {
        int x = 152 * i;
        int active = tabs[i].target == (page == RESULT ? DEVICE : page);
        card(c, x, 68, 144, 52, 10, active ? TEAL : PANEL);
        card(c, x + 13, 80, 28, 28, 7, active ? NAVY : TILE);
        label(c, x + 22, 101, 20, SMALL, TEAL, (char[]){'0' + i, 0});
        label(c, x + 52, 101, 88, SMALL, active ? NAVY : INK, tabs[i].name);
    }

    card(c, 0, 138, 752, 346, 16, PANEL);
    card(c, 0, 163, 5, 32, 2, TEAL);
    label(c, 24, 190, 480, MEDIUM, INK, titles[page]);
    const char *note;
    uint32_t note_color = v->denied ? AMBER : TEAL;
    if (page == DEVICE || page == RESULT || page == CONFIRM) {
        label(c, 515, 188, 213, SMALL, MUTED, "/proc/meminfo");
        metric(c, 24, 215, TR("Total / KiB", "总内存 / KiB"), v->total_kib, sampled);
        metric(c, 384, 215, TR("Available / KiB", "可用内存 / KiB"), v->available_kib, sampled);
        metric(c, 24, 320, TR("Snapshot ID", "快照编号"), v->sample_id, sampled);
        metric(c, 384, 320, TR("Uptime / ms", "运行时间 / ms"), v->uptime_ms, sampled);
        if (page == CONFIRM) {
            const char *prompt = sampled ?
                TR("Previous snapshot. Confirm one new local read within 60 s of pressing A.", "上次快照。按 A 后 60 秒内确认，重新读取一次本机内存。") :
                TR("No data read yet. Confirm one local read within 60 s of pressing A.", "尚未读取。按 A 后 60 秒内确认，读取一次本机内存。");
            label(c, 24, 438, 704, SMALL, TEAL, prompt);
            label(c, 24, 466, 704, SMALL, MUTED,
                  TR("A uses one of 8 launches per boot. Cancelling still counts.", "按 A 派发一次，每次开机限 8 次，取消不退。"));
            note = "";
        } else {
            char line[96];
            snprintf(line, sizeof line, TR("Online CPUs  %u       Used  %llu KiB", "在线处理器  %u       已用  %llu KiB"),
                     v->cpus, v->total_kib - v->available_kib);
            label(c, 24, 458, 700, SMALL, TEAL, line);
            note = "";
        }
    } else if (page == TASKS) {
        label(c, 515, 188, 213, SMALL, MUTED, "/proc");
        metric(c, 24, 215, TR("Visible processes", "可见进程数"), v->tasks, v->tasks != 0);
        metric(c, 384, 215, TR("Console PID", "控制台进程号"), v->pid, v->pid != 0);
        metric(c, 24, 320, TR("Uptime / ms", "运行时间 / ms"), v->uptime_ms, v->pid != 0);
        label(c, 401, 354, 310, SMALL, MUTED, TR("Source", "数据来源"));
        label(c, 401, 391, 310, MEDIUM, INK, "/proc/uptime");
        note = TR("R   Refresh task count", "R   刷新任务数");
    } else if (page == SERVICES) {
        char line[96];
        snprintf(line, sizeof line, "PID %u", v->pid);
        label(c, 24, 249, 362, MEDIUM, INK, TR("Operator console", "操作控制台"));
        label(c, 406, 249, 316, MEDIUM, TEAL, line);
        box(c, 24, 271, 704, 1, OUTLINE);
        label(c, 24, 321, 362, MEDIUM, INK, TR("Init / PID 1", "初始化进程 / PID 1"));
        label(c, 406, 321, 316, MEDIUM, v->init_present ? TEAL : AMBER,
              v->init_present ? TR("Visible", "可见") : TR("Unavailable", "不可用"));
        box(c, 24, 343, 704, 1, OUTLINE);
        label(c, 24, 392, 362, MEDIUM, INK, command);
        label(c, 406, 392, 316, MEDIUM, v->model_present ? TEAL : AMBER, status);
        snprintf(line, sizeof line, "/proc/1     /bin/paos     /proc/uptime  %llu ms", v->uptime_ms);
        label(c, 24, 458, 700, SMALL, MUTED, line);
        note = "";
    } else if (page == SYSTEM) {
        int valid = v->system_valid == 1;
        label(c, 515, 188, 213, SMALL, MUTED, TR("Restricted account", "受限账户"));
        metric(c, 24, 215, TR("Non-loopback interfaces", "非回环网络接口数"), v->interfaces, valid);
        metric(c, 384, 215, TR("Block device mounts", "块设备挂载数"), v->mounts, valid);
        metric(c, 24, 320, TR("Swap entries", "交换项数"), v->swaps, valid);
        metric(c, 384, 320, TR("RAM state volume size / KiB", "临时内存状态卷容量 / KiB"), v->state_kib, valid);
        note_color = valid ? TEAL : AMBER;
        note = valid ? TR("Read-only snapshot. Press R to refresh.", "只读快照。按 R 刷新。") :
                       TR("System status unavailable. Press R to retry.", "系统状态不可用。按 R 重试。");
    } else {
        orbit(c, 606, 303);
        label(c, 24, 260, 458, LARGE, INK, TR("Local session", "本机会话"));
        label(c, 24, 306, 456, SMALL, MUTED, TR("Read-only inspection. Session in RAM.", "只读查看。会话仅保留在内存中。"));
        label(c, 24, 340, 456, SMALL, MUTED, TR("X restarts the UI without resetting the limit.", "按 X 重启界面，剩余次数不变。"));
        card(c, 24, 366, 202, 42, 9, TILE);
        label(c, 41, 395, 174, SMALL, TEAL, TR("1   View memory", "1   查看内存"));
        card(c, 242, 366, 202, 42, 9, TILE);
        label(c, 259, 395, 174, SMALL, TEAL, TR("4   View system", "4   查看系统"));
#ifdef PAOS_QUERY
        note = v->denied ? TR("Request denied. Press 1 for manual inspection.", "请求未获授权。按 1 手动查看。") :
                           TR("A   Ask about memory usage   /   8 per boot. Cancellations count.", "A   询问内存用量   /   每次开机限 8 次，取消不退。");
#else
        note = TR("Use the number keys to switch views.", "使用数字键切换页面。");
#endif
    }
    label(c, 24, 459, 704, SMALL, note_color, note);
    box(c, 0, 508, 752, 1, OUTLINE);
    label(c, 0, 545, 204, SMALL, TEAL, page == CONFIRM ?
          TR("Y Confirm    N Cancel", "Y 确认    N 取消") : TR("R Refresh", "R 刷新"));
    label(c, 221, 545, 96, SMALL, INK, TR("L 中文", "L English"));
    label(c, 337, 545, 129, SMALL, INK, TR("T ASCII only", "T 仅英文文本"));
    label(c, 484, 545, 126, SMALL, INK, TR("X Restart UI", "X 重启界面"));
    label(c, 629, 545, 123, SMALL, INK, TR("Q Power off", "Q 关机"));
}

#ifdef __linux__
static int channel(struct fb_bitfield field, unsigned offset)
{
    return field.offset == offset && field.length == 8 && !field.msb_right;
}

int pc_draw(int fb_fd, enum page page, const struct live_view *view, int zh)
{
    struct fb_fix_screeninfo f = {0};
    struct fb_var_screeninfo v = {0};
    if (!view || (unsigned)page > SYSTEM || fb_fd < 0 ||
        ioctl(fb_fd, FBIOGET_FSCREENINFO, &f) < 0 ||
        ioctl(fb_fd, FBIOGET_VSCREENINFO, &v) < 0)
        return -1;

    /* Validate virtual coordinates before adding offsets. / 先检查虚拟坐标再加偏移。 */
    if (f.type != FB_TYPE_PACKED_PIXELS || f.visual != FB_VISUAL_TRUECOLOR ||
        v.bits_per_pixel != 32 || v.nonstd || v.grayscale ||
        !channel(v.blue, 0) || !channel(v.green, 8) || !channel(v.red, 16) ||
        (v.transp.length && !channel(v.transp, 24)) ||
        v.xres < 800 || v.xres > 1920 || v.yres < 600 || v.yres > 1080 ||
        v.xres_virtual < v.xres || v.xoffset > v.xres_virtual - v.xres ||
        v.yres_virtual < v.yres || v.yoffset > v.yres_virtual - v.yres ||
        v.xres_virtual > f.line_length / 4 || f.line_length % 4)
        return -1;

    size_t row = v.xres * 4;
    uint64_t length = (uint64_t)(v.yoffset + v.yres - 1) * f.line_length +
                      (v.xoffset + v.xres) * 4;
    if (length > f.smem_len || length > 64u * 1024 * 1024)
        return -1;

    struct canvas c = {
        .width = v.xres, .height = v.yres,
        .scale = v.xres >= 1200 && v.yres >= 900 ? 3 : 2,
        .pixels = malloc(row * v.yres)
    };
    if (!c.pixels)
        return -1;
    c.left = (c.width - px(&c, 752)) / 2;
    c.top = (c.height - px(&c, 560)) / 2;
    compose(&c, page, view, zh);
    if (c.failed) {
        free(c.pixels);
        return -1;
    }

    unsigned char *fb = mmap(NULL, length, PROT_WRITE, MAP_SHARED, fb_fd, 0);
    if (fb == MAP_FAILED) {
        free(c.pixels);
        return -1;
    }
    for (unsigned y = 0; y < v.yres; ++y) {
        size_t offset = (size_t)(v.yoffset + y) * f.line_length + v.xoffset * 4;
        uint32_t *line = c.pixels + y * v.xres;
        if (v.transp.length)
            for (unsigned x = 0; x < v.xres; ++x)
                line[x] |= 0xff000000;
        memcpy(fb + offset, line, row);
    }
    free(c.pixels);
    return munmap(fb, length);
}
#endif
