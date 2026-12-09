/* Word wrap for window text.

   The game prints into a text window object (TW; methods around 0x411790-0x411960): cursor
   x/y at +0/+4, line height +0x10, clip rect at +0x18..+0x24 (left, top, width, height). 0x4117e0
   copies the cursor to the global cursor 0x4df6e0/e4 and x to the left margin 0x4ccd80.
   The window print functions all end in the CRT-style formatter 0x49ca40(putc_cb, fmt, va)
   or in puts 0x49f39b:
     0x4124d0 (call 0x412521), printf(win, fmt, ...) 0x4125a0 (0x4125cb),
     printf_at(win, x, y, fmt, ...) 0x4125f0 (0x41262a)      esi = win at the call
     puts(win, s) 0x412540 (call puts at 0x412567, ecx = Draw2)  esi = win
   Japanese text has its own hard line breaks (no spaces, so nothing here changes it); English
   comes without them: these call sites go to our stubs, which format into a buffer first and
   then print it through the same callback, turning a space into a line break when the next
   word would cross the window's right edge.

   WRAP_LOG: log the window geometry of the first calls (TEXTLOG.TXT) to check the edge. */
typedef unsigned char u8;
typedef unsigned int u32;

extern const u8 ADV[256];   /* font.h (text.c) */

void hook_note(const char *s, u32 a, u32 b);
int names_xlat(const u8 *s, int n, u8 *out, int cap);   /* names.c */
void hook_str(const char *pre, const char *s);

typedef void (__cdecl *putfn)(int);
typedef int (__cdecl *vfmt_fn)(putfn, const char *, void *);
#define VFMT ((vfmt_fn)0x49ca40)
#define CUR_X (*(volatile int *)0x4df6e0)
#define MARGIN (*(volatile int *)0x4ccd80)

#define NEWS_W 400          /* news/info windows (0x40dab0 ...) */
#define BALLOON_W 256       /* speech balloon: text at x 104 in a 368-px window */

static u8 wbuf[4096];
static int wn;
int wrap_log = 1;

static void __cdecl collect(int ch)
{
    if (wn < (int)sizeof wbuf - 1) wbuf[wn++] = (u8)ch;
}

/* replace the names in wbuf[0..wn) (names.c) */
static u8 xbuf[4096];
static int jp_w;                 /* width the text had before its names were replaced, or 0 */
static void wnames(void)
{
    int n = names_xlat(wbuf, wn, xbuf, sizeof xbuf);
    jp_w = 0;
    if (n < 0) return;
    for (int i = 0; i < wn; i++) {               /* the game's 8 px per byte, ESC x n 0 */
        if (wbuf[i] == 0x1b) { i += 2; continue; }
        jp_w += 8;
    }
    for (int i = 0; i < n; i++) wbuf[i] = xbuf[i];
    wn = n;
}

/* s with its names replaced (a static buffer, or s) */
static u8 mbuf[2][1024];
static int mi;
static const u8 *named(const u8 *s)
{
    u8 *b = mbuf[mi++ & 1];
    return names_xlat(s, -1, b, sizeof mbuf[0]) < 0 ? s : b;
}

static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }

/* width of the word starting at s[i] (up to a space, newline or the end) */
static int word_w(const u8 *s, int i, int n)
{
    int w = 0;
    while (i < n && s[i] != ' ' && s[i] != '\n') {
        if (s[i] == 0x1b) { i += 3; continue; }
        if (s[i] == 0x1a) { i += 2; continue; }
        if (lead(s[i])) { w += 16; i += 2; continue; }
        w += ADV[s[i++]];
    }
    return w;
}

/* Self-sizing windows measure their text first: 0x4843d0(&lines, text) -> longest line in
   8-px units (ESC x n and 1A x are 0 wide, CR/LF/CRLF end a line); window = units * 8 + 32
   wide (news windows) or a balloon of units * 8 x lines * 20 (0x47fd50). Ours wraps at a
   width per call site with the same rule as emit(), and remembers text + width so that
   the printing wraps at the same place (the window may be a few px wider). */
static u32 meas_hash;
static int meas_w;

static u32 shash(const u8 *s, int n)
{
    u32 h = 0x811c9dc5u;
    for (int i = 0; i < n; i++) h = (h ^ s[i]) * 16777619u;
    return h;
}

static int measure(int *lines, const u8 *s, int W)
{
    int n = 0, x = 0, maxw = 0;
    s = named(s);
    while (s[n]) n++;
    *lines = 0;
    for (int i = 0; i < n;) {
        u8 c = s[i];
        if (c == '\n' || c == '\r') {
            if (c == '\r' && s[i + 1] == '\n') i++;
            i++;
            if (x > maxw) maxw = x;
            ++*lines;
            x = 0;
            continue;
        }
        if (c == ' ' && x > 0 && x + ADV[' '] + word_w(s, i + 1, n) > W) {
            if (x > maxw) maxw = x;
            ++*lines;
            x = 0;
            i++;
            continue;
        }
        if (c == 0x1b) { i += 3; continue; }
        if (c == 0x1a) { i += 2; continue; }
        if (lead(c) && s[i + 1]) { x += 16; i += 2; continue; }
        x += ADV[c];
        i++;
    }
    if (x > maxw) maxw = x;
    if (x) ++*lines;
    meas_hash = shash(s, n);
    meas_w = W;
    return (maxw + 7) / 8;
}

int __cdecl measure_news(int *lines, const u8 *s) { return measure(lines, s, NEWS_W); }
/* balloon print 0x47ff40 / 0x47ff90 (esi = the window): text at x 104, the balloon may not
   pass the window's right edge (368-px speech window: 256; 336-px war dialog: 224) */
int __cdecl measure_balloon(int *lines, const u8 *s, const u8 *win)
{
    int W = BALLOON_W;
    if (win) {
        int room = ((const int *)win)[8] - 112;
        if (room >= 128 && room < W) W = room;
    }
    return measure(lines, s, W);
}

__asm__(
    ".globl _measure_balloon_stub\n"
    "_measure_balloon_stub:\n"         /* call 0x4843d0(&lines, s): [esp] ret, +4, +8 */
    "    pushl %esi\n"
    "    pushl 12(%esp)\n"
    "    pushl 12(%esp)\n"
    "    call _measure_balloon\n"
    "    addl $12, %esp\n"
    "    ret\n");

static void logwin(const char *what, const u8 *win)
{
    static int n;
    char t[100];
    int k = 0;
    if (!wrap_log || n >= 3000) return;
    n++;
    const int *w = (const int *)win;
    hook_note(what, (u32)win, (u32)CUR_X | (u32)MARGIN << 16);
    hook_note("  rect lt/rb", (u32)w[6] << 16 | ((u32)w[7] & 0xffff), (u32)w[8] << 16 | ((u32)w[9] & 0xffff));
    for (int i = 0; i < wn && k < 96; i++) {
        u8 c = wbuf[i];
        t[k++] = c == '\n' ? '|' : (c >= 0x20 && c < 0x7f) ? (char)c : '.';
    }
    t[k] = 0;
    hook_str("  text", t);
}

/* printf padding before a number (2+ spaces, then a digit) -> 0x7f, a blank as wide as a digit
   (text.c FONT / ADV): our spaces are 3 px, so padded number columns would not line up */
static void figure_spaces(void)
{
    for (int i = 0; i < wn; i++) {
        if (wbuf[i] != ' ') continue;
        int j = i;
        while (j < wn && wbuf[j] == ' ') j++;
        if (j - i >= 2 && j < wn && wbuf[j] >= '0' && wbuf[j] <= '9')
            for (int k = i; k < j; k++) wbuf[k] = 0x7f;
        i = j;
    }
}

/* print wbuf[0..wn) through cb, wrapping at the window's right edge */
int adv_sq;                             /* text.c adv_stub: single-byte advance - adv_sq */
int field_w;                            /* next window print: one line in this many px */
u32 field_caller;                       /* field_stub: caller of 0x47f1c0 (log) */

/* A one-line window (table cells: the list screens print each cell in a 20-px clip rect) is
   not wrapped. Text whose names were replaced (names.c) and came out wider than the Japanese
   was (8 px per byte) is squeezed (advance -1 or -2 px) and cut at that width, so it stays
   out of the next column. */
static int one_line(int *end)
{
    int px = 0, n = 0;
    *end = wn;
    if (!jp_w) return 0;
    for (int i = 0; i < wn;) {
        if (wbuf[i] == 0x1b) { i += 3; continue; }
        if (lead(wbuf[i]) && i + 1 < wn) { px += 16; i += 2; continue; }
        if (wbuf[i] != ' ') n++;         /* spaces are not squeezed (text.c adv_stub) */
        px += ADV[wbuf[i++]];
    }
    if (px <= jp_w || !n) return 0;
    int sq = (px - jp_w + n - 1) / n;
    if (sq > 2) sq = 2;
    px = 0;
    for (int i = 0; i < wn;) {
        if (wbuf[i] == 0x1b) { i += 3; continue; }
        int dbl = lead(wbuf[i]) && i + 1 < wn;
        int a = dbl ? 16 : ADV[wbuf[i]] - (wbuf[i] == ' ' ? 0 : sq);
        if (px + a > jp_w) { *end = i; break; }
        px += a;
        i += dbl ? 2 : 1;
    }
    return sq;
}

static void emit(putfn cb, const u8 *win)
{
    const int *w = (const int *)win;
    int right = w ? w[8] - 8 : 0;      /* +0x20 = window width; cursor x is relative */
    int end = wn;
    if (win == (const u8 *)0x4dd124 && !field_w) {  /* battle bar (HENV): city at x 88 has 40 px */
        if (CUR_X == 0x58 && MARGIN == 0x58)
            field_w = 40;
        else if (CUR_X == 0x80 && MARGIN == 0x80 && wn && wbuf[0] == ' ') {
            /* ruler "%8s" right-aligned to x 192: its pad spaces would paint over the city */
            int i = 0, px = 0;
            while (i < wn && wbuf[i] == ' ') i++;
            int edge = CUR_X + (jp_w ? jp_w : wn * 8);     /* the Japanese width */
            for (int j = i; j < wn; j++) wbuf[j - i] = wbuf[j];
            wn -= i;
            end = wn;
            for (int j = 0; j < wn; j++) px += ADV[wbuf[j]];
            if (edge - px > CUR_X) CUR_X = edge - px;
            right = 0;
        }
    }
    if (field_w) {                      /* a fixed field (stubs below): one line, squeezed */
        int save = jp_w;
        if (wrap_log && field_caller) {
            int px = 0;
            for (int i = 0; i < wn;) {
                if (wbuf[i] == 0x1b) { i += 3; continue; }
                if (lead(wbuf[i]) && i + 1 < wn) { px += 16; i += 2; continue; }
                px += ADV[wbuf[i++]];
            }
            if (px > field_w) hook_note("field overflow from / px|w", field_caller, (u32)px << 16 | (u32)field_w);
        }
        field_caller = 0;
        jp_w = field_w;
        right = 0;
        adv_sq = one_line(&end);
        jp_w = save;
        field_w = 0;
    } else if (meas_w && shash(wbuf, wn) == meas_hash)
        right = MARGIN + meas_w;        /* measured text: same breaks as measure() */
    else if (w && w[9] < 32) {          /* +0x24 = height: a one-line cell */
        right = 0;
        for (int i = 0; i < wn; i++)    /* the list formats ("%s%-*s\x1aA0") end the padded
            cell with 0x1a A 0, drawn past the clip (putc has no code 0x1a): not shown, dropped */
            if (wbuf[i] == 0x1a) { wn = i; break; }
        int t = wn;                     /* trailing spaces (before a closing ESC x n) go */
        while (t >= 3 && wbuf[t - 3] == 0x1b) t -= 3;
        int k = t;
        while (k > 0 && wbuf[k - 1] == ' ') k--;
        for (int i = t; i < wn; i++) wbuf[k + i - t] = wbuf[i];
        wn -= t - k;
        if (CUR_X == 0 && MARGIN == 0) {    /* column headers (lists): centred by the game
            with spaces for strlen * 8; centred in px here (else they start under the separator) */
            int i = 0, px = 0;
            while (i < wn && wbuf[i] == ' ') i++;
            for (int j = i; j < wn; j++) wbuf[j - i] = wbuf[j];
            wn -= i;
            for (int j = 0; j < wn;) {
                if (wbuf[j] == 0x1b) { j += 3; continue; }
                if (lead(wbuf[j]) && j + 1 < wn) { px += 16; j += 2; continue; }
                px += ADV[wbuf[j++]];
            }
            int x = (w[8] - px) / 2;
            CUR_X = x > 2 ? x : 2;
        } else if (CUR_X < 0) {         /* lead-in: most cells print from 4 px left of their
            clip, a 3-px space would cut the first letter */
            for (int i = 0; i < wn && wbuf[i] == ' '; i++) wbuf[i] = 0x7f;
        } else if (jp_w) {              /* cells inside their clip (city column at x 12): the
            leading space only costs room */
            int i = 0;
            while (i < wn && wbuf[i] == ' ') i++;
            for (int j = i; j < wn; j++) wbuf[j - i] = wbuf[j];
            wn -= i;
        }
        int save = jp_w, avail = w[8] - CUR_X;   /* squeeze to the room up to the clip */
        if (jp_w && avail > 8) jp_w = avail;
        adv_sq = one_line(&end);
        jp_w = save;
    }
    for (int i = 0; i < end;) {
        u8 c = wbuf[i];
        if (c == ' ' && right > 0 && CUR_X > MARGIN
            && CUR_X + ADV[' '] + word_w(wbuf, i + 1, wn) > right) {
            cb('\n');
            i++;
            continue;
        }
        if (c == 0x1b) {
            for (int k = 0; k < 3 && i < wn; k++) cb(wbuf[i++]);
            continue;
        }
        cb(c);
        i++;
    }
    for (int i = end; i + 2 < wn; i++)      /* a cut text still ends its ESC x n (attributes) */
        if (wbuf[i] == 0x1b) { cb(wbuf[i]); cb(wbuf[i + 1]); cb(wbuf[i + 2]); i += 2; }
    adv_sq = 0;
}

int __cdecl wrap_vprintf(putfn cb, const char *fmt, void *va, const u8 *win, u32 caller)
{
    wn = 0;
    int r = VFMT(collect, fmt, va);
    wnames();
    figure_spaces();
    if (wrap_log && wn > 30) hook_note("long text from", caller, (u32)fmt);
    logwin("vprintf win / x|margin", win);
    emit(cb, win);
    return r;
}

static void __cdecl draw2_putc(int ch)
{
    __asm__ volatile("pushl %0\n\tmovl $0x4be0a4, %%ecx\n\tmovl $0x49f1f2, %%eax\n\tcall *%%eax"
                     : : "r"(ch) : "eax", "ecx", "edx", "memory");
}

void __cdecl wrap_puts(const u8 *s, const u8 *win)
{
    ((void (__cdecl *)(int))0x41e300)(0);
    for (wn = 0; s[wn] && wn < (int)sizeof wbuf - 1; wn++) wbuf[wn] = s[wn];
    wnames();
    figure_spaces();
    logwin("puts win / x|margin", win);
    emit(draw2_putc, win);
    ((void (__cdecl *)(int))0x41e300)(1);
}

/* call 0x49ca40 at the three sites: [esp] ret, +4 cb, +8 fmt, +12 va (caller cleans) */
__asm__(
    ".globl _vprintf_stub\n"
    "_vprintf_stub:\n"
    "    pushl 20(%esp)\n"          /* return address of the print function (log) */
    "    pushl %esi\n"
    "    pushl 20(%esp)\n"
    "    pushl 20(%esp)\n"
    "    pushl 20(%esp)\n"
    "    call _wrap_vprintf\n"
    "    addl $20, %esp\n"
    "    ret\n"
    /* thiscall puts(str, max) at 0x412567: [esp] ret, +4 str, +8 max */
    ".globl _puts_stub\n"
    "_puts_stub:\n"
    "    pushl %esi\n"
    "    pushl 8(%esp)\n"
    "    call _wrap_puts\n"
    "    addl $8, %esp\n"
    "    ret $8\n");

/* Width of a string in px as drawn by putc (our ADV for single bytes, 16 for a 2-byte
   character, ESC x n = 0). Replaces strlen(text) * 8 in the button label centering at
   0x4858e2 (button draw; menu items, scenario list, ...). */
int __cdecl text_px(const u8 *s)
{
    int w = 0;
    s = named(s);
    while (*s) {
        if (*s == 0x1b) { s++; if (*s) s++; if (*s) s++; continue; }
        if (lead(*s) && s[1]) { w += 16; s += 2; continue; }
        w += ADV[*s++];
    }
    return w;
}

/* Scenario list (0x48d4f0): the 11 titles are strcpy'd into 23-byte slots on the stack
   (0x48d528), longer English would overrun them. The copy goes here instead: the full text
   into one of our slots, whose address the loop stores in the item table (0x48d52d: edi ->
   eax); the stack slot gets a cut copy. The game shows title + 11 elsewhere (0x48d87b): the
   English keeps an 11-byte date field (tl/msg/13.txt). */
static u8 slots[16][128];
static int slot_i;

u8 *__cdecl slot_copy(u8 *dst, const u8 *src)
{
    u8 *s = slots[slot_i++ & 15];
    int k = 0;
    for (; src[k] && k < 127; k++) s[k] = src[k];
    s[k] = 0;
    for (k = 0; src[k] && k < 22; k++) dst[k] = src[k];
    dst[k] = 0;
    return s;
}

/* strlen replacement where the game centers or sizes by strlen * 8 in fixed cells:
   the width in 8-px units, rounded (centering then is within 4 px). */
int __cdecl text_units(const u8 *s) { return (text_px(s) + 4) / 8; }

/* Turn display (0x480300, window 0x4dd1d8): ruler at x 8 (64 px), city at x 0x50 in a 32-px
   field (two kanji), clipped at the window edge -> English city names were cut and left
   remnants. The field's clear box (0x4804e9) becomes x 0x48 w 0x34 (text.c) and the city is
   drawn right-aligned to x 122 (at least x 70): thiscall puts 0x412580(x, y, str) at 0x48052c. */
__asm__(
    ".globl _city_puts_stub\n"
    "_city_puts_stub:\n"
    "    pushl %ecx\n"
    "    pushl 16(%esp)\n"          /* str */
    "    call _text_px\n"
    "    addl $4, %esp\n"
    "    popl %ecx\n"
    "    movl $122, %edx\n"
    "    subl %eax, %edx\n"
    "    cmpl $70, %edx\n"
    "    jge 1f\n"
    "    movl $70, %edx\n"
    "1:  movl %edx, 4(%esp)\n"
    "    movl $0x412580, %eax\n"
    "    jmp *%eax\n");

/* Main panel (window 0x4da1c4, 0x473fc0): the city name in a 32-px field at x 0xb8 between the
   season mark and the officer-list toggle. The clear box becomes x 0xb0 w 0x2c (text.c), the
   printf at 0x473fe6 (cdecl 0x4125f0(win, x, y, "%s", name)) centres the name in those 44 px,
   squeezed if wider. */
int __cdecl panel_city_x(const u8 *name)
{
    int w = text_px(name);
    if (w > 44) w = 44;
    return 0xb0 + (44 - w) / 2;
}

__asm__(
    ".globl _panel_city_stub\n"
    "_panel_city_stub:\n"
    "    pushl 20(%esp)\n"            /* name */
    "    call _panel_city_x\n"
    "    addl $4, %esp\n"
    "    movl %eax, 8(%esp)\n"
    "    movl $44, _field_w\n"
    "    movl $0x4125f0, %eax\n"
    "    jmp *%eax\n");

/* Field print 0x47f1c0(win, x, y, w, fmt, arg): clears x..x+w (16 high), then cdecl
   0x4125f0(win, x, y, fmt, arg) at 0x47f1fb. That call comes here: the print is one line,
   squeezed and cut to w px (only when wider: numbers are narrower than the Japanese).
   [esp+0x24] = caller of 0x47f1c0, [esp+0x34] = w. */
__asm__(
    ".globl _field_stub\n"
    "_field_stub:\n"
    "    movl 0x34(%esp), %eax\n"
    "    movl %eax, _field_w\n"
    "    movl 0x24(%esp), %eax\n"
    "    movl %eax, _field_caller\n"
    "    movl $0x4125f0, %eax\n"
    "    jmp *%eax\n");
