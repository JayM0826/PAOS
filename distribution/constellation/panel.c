/* Desktop panel: a disposable display process. No device opens or control commands.
 * 桌面面板仅显示收到的状态，不打开设备，也没有执行任务的权限。 */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "font.h"

enum { W = 1024, H = 768, SMALL = 0, MEDIUM = 1, LARGE = 2, TITLE = 4 };
enum { BG = 0x081321, SHEET = 0x102338, TILE = 0x152c43, LINE = 0x254059,
       WHITE = 0xf1f7ff, MUTED = 0xadbed3, AQUA = 0x57e1c5, BLUE = 0x83baff,
       GOLD = 0xffc672, VIOLET = 0xc1aaff };
enum stage { EMPTY, IDLE, BUSY, DONE };
struct state { enum stage stage; unsigned total, available; int low, restored; };

/* A restarted viewer can receive the current task directly.
 * 新面板可以直接显示当前任务。仅接受单次实验中的任务 1。 */
static int number(const char **p, unsigned *out)
{
    const char *start = *p;
    unsigned n = 0;
    while (**p >= '0' && **p <= '9') {
        if ((*p != start && *start == '0') || (n = n*10 + (**p - '0')) > 16777216u)
            return 0;
        ++*p;
    }
    if (*p == start || **p != ' ')
        return 0;
    ++*p;
    *out = n;
    return 1;
}

static int update(struct state *s, const char *line)
{
    if (s->stage == EMPTY && !strcmp(line, "IDLE"))
        s->stage = IDLE;
    else if ((s->stage == EMPTY || s->stage == IDLE) && !strcmp(line, "BUSY 1"))
        s->stage = BUSY;
    else if ((s->stage == EMPTY || s->stage == BUSY) && !strncmp(line, "DONE 1 ", 7)) {
        const char *p = line + 7;
        unsigned t, a;
        if (!number(&p, &t) || !t || !number(&p, &a) || a > t)
            return 0;
        int low = a * 100 < t * 20;
        if (strcmp(p, low ? "LOW" : "NORMAL"))
            return 0;
        /* Only a completed first frame represents a restored result.
         * 只有首帧直接给出结果才算恢复；等待中的面板也可原地完成一次。 */
        *s = (struct state){DONE, t, a, low, s->stage == EMPTY};
    } else
        return 0;
    return 1;
}

/* Draw a complete frame in RAM before publishing. All geometry is local.
 * 在内存中画完整帧再提交。坐标和文本均由本地代码定义。 */
static uint32_t canvas[H][W];
static int invalid;

static uint32_t blend(uint32_t a, uint32_t b, unsigned alpha)
{
    uint32_t result = 0;
    for (int shift = 0; shift < 24; shift += 8)
        result |= ((((a >> shift) & 255) * (255 - alpha) +
                    ((b >> shift) & 255) * alpha + 127) / 255) << shift;
    return result;
}

static void box(int x, int y, int w, int h, int r, uint32_t color)
{
    if (x < 0 || y < 0 || w < 0 || h < 0 || x+w > W || y+h > H || 2*r > w || 2*r > h) {
        invalid = 1;
        return;
    }
    for (int j = 0; j < h; ++j) {
        int dy = j < r ? r-j-1 : j >= h-r ? j-(h-r) : 0;
        int pad = 0;
        while ((r-pad)*(r-pad) + dy*dy > r*r)
            ++pad;
        for (int i = pad; i < w-pad; ++i)
            canvas[y+j][x+i] = color;
    }
}

static void dot(int x, int y, int radius, uint32_t color)
{
    box(x-radius, y-radius, 2*radius, 2*radius, radius, color);
}

static int width(int size, const char *text)
{
    int pixels = 0;
    for (; *text; ++text) {
        if (*text < 32 || *text > 126) {
            invalid = 1;
            return 0;
        }
        pixels += atlas[size][*text-32].advance;
    }
    return pixels;
}

/* The shared PAOS bitmap atlas starts with printable ASCII.
 * 复用 PC 字库的前 95 个可打印 ASCII 字形。 */
static void label(int x, int y, int limit, int size, uint32_t color, const char *text)
{
    if (width(size, text) > limit || invalid) {
        invalid = 1;
        return;
    }
    for (; *text; ++text) {
        const struct glyph *g = &atlas[size][*text-32];
        int left = x + g->x, top = y + g->y;
        if (left < 0 || top < 0 || left+g->w > W || top+g->h > H) {
            invalid = 1;
            return;
        }
        const unsigned char *alpha = coverage + g->start;
        for (int j = 0; j < g->h; ++j)
            for (int i = 0; i < g->w; ++i) {
                uint32_t *pixel = &canvas[top+j][left+i];
                *pixel = blend(*pixel, color, *alpha++);
            }
        x += g->advance;
    }
}

static void centre(int x, int y, int size, uint32_t color, const char *text)
{
    label(x-width(size, text)/2, y, 200, size, color, text);
}

static void node_card(int x, int role, int active)
{
    static const char *const names[] = {"Desktop", "Edge", "Server"};
    static const char *const jobs[] = {"Request", "Memory sample", "Analysis"};
    static const uint32_t colors[] = {BLUE, AQUA, VIOLET};
    uint32_t ink = colors[role];
    box(x, 194, 276, 132, 18, active ? ink : LINE);
    box(x+1, 195, 274, 130, 17, SHEET);
    box(x+20, 228, 62, 62, 16, blend(SHEET, ink, 32));
    if (!role) {
        box(x+32, 244, 38, 25, 4, ink);
        box(x+35, 247, 32, 19, 2, SHEET);
        box(x+49, 268, 4, 6, 0, ink);
        box(x+41, 273, 20, 3, 1, ink);
    } else if (role == 1) {
        for (int i = 0; i < 3; ++i) {
            box(x+42+8*i, 240, 3, 38, 1, ink);
            box(x+32, 250+8*i, 38, 3, 1, ink);
        }
        box(x+37, 245, 28, 28, 4, ink);
        box(x+40, 248, 22, 22, 2, SHEET);
        box(x+45, 253, 12, 12, 2, ink);
    } else {
        for (int y = 244; y < 274; y += 16) {
            box(x+33, y, 36, 13, 3, ink);
            dot(x+40, y+6, 2, SHEET);
            box(x+49, y+5, 14, 2, 1, SHEET);
        }
    }
    label(x+100, 254, 166, MEDIUM, WHITE, names[role]);
    label(x+100, 284, 166, SMALL, MUTED, jobs[role]);
    if (role < 2) {
        box(x+276, 259, 50, 2, 0, LINE);
        for (int i = 0; i <= 7; ++i) {
            box(x+303-i, 259-i, 3, 2, 0, MUTED);
            box(x+303-i, 259+i, 3, 2, 0, MUTED);
        }
    }
}

/* Use an integer approximation of an angle for the available-memory arc.
 * 仅圆弧使用整数近似；百分比和容量均直接来自收到的样本。 */
static void gauge(const struct state *s, uint32_t color)
{
    int done = s->stage == DONE;
    unsigned pct = done ? s->available*100/s->total : 0;
    int cx = 195, cy = 510;
    for (int y = -102; y <= 102; ++y)
        for (int x = -102; x <= 102; ++x) {
            int d = x*x+y*y;
            if (d < 85*85 || d > 102*102)
                continue;
            int ax = x < 0 ? -x : x, ay = y < 0 ? -y : y;
            int hi = ax > ay ? ax : ay, lo = ax > ay ? ay : ax;
            int t = lo*1000/hi;
            int angle = t*(45000+15600*(1000-t)/1000)/1000;
            if (ax > ay) angle = 90000-angle;
            if (y > 0) angle = 180000-angle;
            if (x < 0) angle = 360000-angle;
            unsigned a = (unsigned)angle;
            int active = done && (uint64_t)a*s->total < (uint64_t)s->available*360000;
            uint32_t ink = active ? color : LINE;
            if (s->stage == BUSY && a % 30000 < 4500)
                ink = BLUE;
            unsigned opacity = d < 86*86 ? (unsigned)(d-85*85)*255/171 :
                               d > 101*101 ? (unsigned)(102*102-d)*255/203 : 255;
            canvas[cy+y][cx+x] = blend(SHEET, ink, opacity);
        }
    char value[12] = "--";
    if (done)
        snprintf(value, sizeof value, "%u%%", pct);
    centre(cx, cy+4, TITLE, done ? color : MUTED, value);
    centre(cx, cy+35, SMALL, MUTED, "Available");
}

static int compose(const struct state *s)
{
    invalid = 0;
    int done = s->stage == DONE, busy = s->stage == BUSY;
    uint32_t accent = done ? (s->low ? GOLD : AQUA) : busy ? BLUE : MUTED;
    box(0, 0, W, H, 0, BG);
    box(0, 0, W, 82, 0, 0x0c1b2c);
    box(0, 81, W, 1, 0, LINE);
    /* PAOS mark and cluster identity. / PAOS 标记及本次协作域。 */
    box(48, 22, 34, 24, 10, AQUA);
    box(48, 34, 8, 25, 3, AQUA);
    box(57, 29, 16, 10, 5, BG);
    dot(75, 54, 5, AQUA);
    label(98, 50, 100, MEDIUM, WHITE, "PAOS");
    box(187, 28, 1, 25, 0, LINE);
    label(208, 48, 265, SMALL, MUTED, "Desktop");
    for (int x = 824; x <= 864; x += 20) {
        if (x < 864)
            box(x, 40, 20, 2, 0, LINE);
        dot(x, 41, 5, AQUA);
    }
    label(890, 48, 95, SMALL, WHITE, "3 nodes");
    label(48, 150, 478, TITLE, WHITE, "Edge memory");
    if (s->stage != IDLE)
        label(648, 144, 124, MEDIUM, MUTED, "Task 1");
    box(788, 106, 188, 54, 25, blend(BG, accent, 29));
    dot(814, 133, 5, accent);
    label(834, 142, 133, MEDIUM, accent, done ? (s->restored ? "Restored" : "Complete") :
          busy ? "Pending" : "Ready");

    node_card(48, 0, !done);
    node_card(374, 1, done);
    node_card(700, 2, done);
    box(48, 360, 928, 298, 20, SHEET);
    gauge(s, accent);
    box(342, 396, 1, 226, 0, LINE);
    label(386, 424, 230, SMALL, MUTED, "Total / KiB");
    label(677, 424, 240, SMALL, MUTED, "Available / KiB");
    char total[16] = "--", available[16] = "--";
    if (done) {
        snprintf(total, sizeof total, "%u", s->total);
        snprintf(available, sizeof available, "%u", s->available);
    }
    label(386, 472, 252, LARGE, WHITE, total);
    label(677, 472, 246, LARGE, WHITE, available);
    box(386, 502, 548, 1, 0, LINE);
    label(386, 551, 531, MEDIUM, accent, done ? (s->low ? "LOW" : "NORMAL") :
          busy ? "Awaiting sample" : "No sample yet");
    label(386, 594, 552, SMALL, WHITE, done ?
          (s->low ? "Defer new tasks until more memory is available." :
                    "Keep the current workload on Edge.") :
          busy ? "Wait here, or close with X and return with R." :
                 "Start a check to request a sample from Edge.");
    box(48, 693, 928, 1, 0, LINE);
    box(48, 714, 38, 34, 7, AQUA);
    centre(67, 738, SMALL, BG, done ? "Q" : busy ? "X" : "S");
    label(100, 738, 510, SMALL, WHITE, done ? "Shut down" : busy ? "Close panel" : "Start check");
    label(708, 738, 284, SMALL, MUTED, "Low if below 20% available");
    return !invalid;
}

/* Only the visible pixels, never stride padding or virtual pages.
 * 仅更新可见区域，保留每行填充字节和其余虚拟页面。 */
struct display {
    unsigned char *pixels;
    unsigned w, h, stride, bytes;
};

static void present(const struct display *d, int clear)
{
    unsigned width = d->w < d->h*4/3 ? d->w : d->h*4/3, height = width*3/4;
    unsigned left = (d->w-width)/2, top = (d->h-height)/2;
    for (unsigned y = 0; y < d->h; ++y) {
        unsigned char *row = d->pixels + y*d->stride;
        if (clear || y < top || y >= top+height) {
            memset(row, 0, d->w*d->bytes);
            continue;
        }
        unsigned sy = (y-top)*H/height;
        memset(row, 0, left*d->bytes);
        unsigned end = (left+width)*d->bytes;
        memset(row+end, 0, d->w*d->bytes-end);
        for (unsigned x = 0; x < width; ++x) {
            unsigned char *pixel = row+(x+left)*d->bytes;
            uint32_t color = canvas[sy][x*W/width];
            if (d->bytes == 4) {
                color |= 0xff000000u;
                memcpy(pixel, &color, 4);
            } else {
                uint16_t rgb = ((color >> 8) & 0xf800) |
                               ((color >> 5) & 0x07e0) | ((color >> 3) & 31);
                memcpy(pixel, &rgb, 2);
            }
        }
    }
}

/* Decode exactly one printable line at a time. No user-supplied display strings.
 * 消息按字节校验，拒绝控制字符和溢长消息，不直接显示外部字符串。 */
struct stream { struct state task; char line[64]; unsigned n; };

static int consume(struct stream *s, unsigned char ch)
{
    if (ch == '\n') {
        s->line[s->n] = 0;
        s->n = 0;
        return update(&s->task, s->line) && compose(&s->task) ? 1 : -1;
    }
    if (ch < 32 || ch > 126 || s->n >= sizeof s->line - 1)
        return -1;
    s->line[s->n++] = (char)ch;
    return 0;
}

#ifndef PANEL_FIXTURE
#include <errno.h>
#include <linux/fb.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

enum { INPUT = 3, ACK = 4, FB = 5 };

static int channel(struct fb_bitfield c, unsigned shift, unsigned bits)
{
    return c.offset == shift && c.length == bits && !c.msb_right;
}

static int serve(const struct display *display)
{
    struct stream s = {0};
    for (;;) {
        unsigned char ch;
        ssize_t n = read(INPUT, &ch, 1);
        if (!n)
            return s.n || s.task.stage == EMPTY;
        if (n < 0 && errno == EINTR)
            continue;
        if (n < 0)
            return 1;
        int result = consume(&s, ch);
        if (result < 0)
            return 1;
        if (result) {
            present(display, 0);
            do {
                n = write(ACK, "READY\n", 6);
            } while (n < 0 && errno == EINTR);
            if (n != 6)
                return 1;
        }
    }
}

/* Desktop controls the tty and passes only two pipes and the framebuffer.
 * 桌面进程管理终端；面板仅接收两条管道和预先打开的帧缓冲。 */
int main(int argc, char **argv)
{
    (void)argv;
    struct stat in, out, fb;
    struct fb_fix_screeninfo f = {0};
    struct fb_var_screeninfo v = {0};
    if (argc != 1 || getuid() != 1101 || geteuid() != 1101 ||
        fstat(INPUT, &in) || !S_ISFIFO(in.st_mode) ||
        fstat(ACK, &out) || !S_ISFIFO(out.st_mode) ||
        fstat(FB, &fb) || !S_ISCHR(fb.st_mode) || signal(SIGPIPE, SIG_IGN) == SIG_ERR ||
        ioctl(FB, FBIOGET_FSCREENINFO, &f) || ioctl(FB, FBIOGET_VSCREENINFO, &v))
        return 1;
    int rgb565 = v.bits_per_pixel == 16 && !v.transp.length &&
        channel(v.red, 11, 5) && channel(v.green, 5, 6) && channel(v.blue, 0, 5);
    int rgb888 = v.bits_per_pixel == 32 &&
        (!v.transp.length || channel(v.transp, 24, 8)) &&
        channel(v.red, 16, 8) && channel(v.green, 8, 8) && channel(v.blue, 0, 8);
    if ((!rgb565 && !rgb888) || f.type != FB_TYPE_PACKED_PIXELS ||
        f.visual != FB_VISUAL_TRUECOLOR || v.nonstd || v.grayscale ||
        v.xres < 800 || v.yres < 600 || v.xres > 1920 || v.yres > 1080 ||
        (uint64_t)v.xoffset + v.xres > v.xres_virtual ||
        (uint64_t)v.yoffset + v.yres > v.yres_virtual)
        return 1;
    unsigned bytes = v.bits_per_pixel / 8;
    uint64_t row = ((uint64_t)v.xoffset+v.xres)*bytes;
    uint64_t len = (uint64_t)(v.yoffset+v.yres)*f.line_length;
    if (row > f.line_length || len > f.smem_len || len > 64*1024*1024)
        return 1;
    unsigned char *pixels = mmap(NULL, len, PROT_WRITE, MAP_SHARED, FB, 0);
    if (pixels == MAP_FAILED)
        return 1;
    size_t start = v.yoffset*f.line_length + v.xoffset*bytes;
    struct display d = {pixels+start, v.xres, v.yres, f.line_length, bytes};
    int status = serve(&d);
    present(&d, 1);
    return munmap(pixels, len) ? 1 : status;
}
#endif
