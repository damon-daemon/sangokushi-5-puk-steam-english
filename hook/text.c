/* Text engine patches: proportional Latin font (VWF) and a bigger MESSAGE buffer.

   All game text goes through Draw::putc 0x49f1f2 (thiscall, one byte; puts 0x49f39b and printf
   0x49f3ea call it): a lead byte is kept, the second byte draws a 16x16 glyph and moves the cursor
   x (0x4df6e0) by 16; a single byte (ASCII, half-width kana) draws an 8x16 glyph and moves it by 8
   (`add [0x4df6e0], 8` at 0x49f327). The draw methods (Draw/Draw2/Draw3 vtables) get the 8x16 glyph
   from 0x41df20(ch, buf): 16 bytes, one row each, bit 7 = left, made with TextOutA (MS Gothic).
   Here: the two calls of 0x41df20 (0x411523, 0x49f1a2) go to half_glyph() (our pixel font for
   ' '..'~', else the original), and the advance becomes ADV[ch] (adv_stub). Glyph cells stay 8 px
   (the advance is <= 8 and the cell after the ink), so the draw methods are unchanged.

   MESSAGE buffer 0x4dd110 (allocated 0x4000 at 0x491142): block 0 at +0, the current block at
   +0x159e (0x476210 load, 0x476240 entry lookup). English blocks are larger: MSG_BUF / MSG_SPLIT.

   Every patch checks the FNV-1a hash of the bytes it replaces (no Koei bytes stored here); a
   mismatch leaves that place alone and counts in text_bad. build/font.h: tools/fontgen.py. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef int BOOL;
#define WINAPI __stdcall
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);

#include "font.h"           /* FONT[95][16] for ' '..'~', ADV[256] */

#define MSG_BUF   0x20000u  /* clean 0x4000 */
#define MSG_SPLIT 0x8000u   /* clean 0x159e: block 0 may use up to this */

int text_ok, text_bad;

void hook_note(const char *s, u32 a, u32 b);
static u32 fnv(const u8 *p, u32 n)
{
    u32 h = 0x811c9dc5u;
    while (n--) h = (h ^ *p++) * 16777619u;
    return h;
}

static void put32(u8 *p, u32 v) { p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24); }

/* Replace len bytes at va with new[] if their hash is check. */
static void patch(u32 va, u32 len, u32 check, const u8 *new)
{
    u8 *at = (u8 *)va;
    u32 old;
    if (fnv(at, len) != check) { text_bad++; hook_note("text patch bad at / hash", va, fnv(at, len)); return; }
    VirtualProtect(at, len, 0x40, &old);
    for (u32 k = 0; k < len; k++) at[k] = new[k];
    VirtualProtect(at, len, old, &old);
    text_ok++;
}

/* E8/E9 rel32 to target, rest of len filled with nop. */
static void branch(u32 va, u32 len, u32 check, u8 op, const void *target)
{
    u8 b[16];
    b[0] = op;
    put32(b + 1, (u32)target - (va + 5));
    for (u32 k = 5; k < len; k++) b[k] = 0x90;
    patch(va, len, check, b);
}

/* Patch the imm32 at va + off (instruction of len bytes). */
static void imm(u32 va, u32 len, u32 off, u32 check, u32 v)
{
    u8 b[16];
    for (u32 k = 0; k < len; k++) b[k] = ((u8 *)va)[k];
    put32(b + off, v);
    patch(va, len, check, b);
}

typedef void (*glyph_fn)(int, u8 *);

static void half_glyph(int ch, u8 *buf)
{
    if (ch >= 0x20 && ch <= 0x7f) {     /* 0x7f: figure space (wrap.c) */
        const u8 *g = FONT[ch - 0x20];
        for (int y = 0; y < 16; y++) buf[y] = g[y];
        return;
    }
    ((glyph_fn)0x41df20)(ch, buf);
}

/* Replaces `add dword [0x4df6e0], 8; jmp 0x49f351` in putc (ebp frame, [ebp+8] = the byte). */
void adv_stub(void);
__asm__(
    ".globl _adv_stub\n"
    "_adv_stub:\n"
    "    movzbl 8(%ebp), %eax\n"
    "    cmpl $0x20, %eax\n"              /* a space keeps its 3 px */
    "    movzbl _ADV(%eax), %eax\n"
    "    je 1f\n"
    "    subl _adv_sq, %eax\n"           /* wrap.c: squeeze in narrow cells */
    "1:\n"
    "    addl %eax, 0x4df6e0\n"
    "    pushl $0x49f351\n"
    "    ret\n");

void vprintf_stub(void), puts_stub(void), city_puts_stub(void), panel_city_stub(void), field_stub(void);    /* wrap.c */
void __cdecl battle_result(void);            /* sentence.c */
void draw_puts_stub(void);                   /* names.c */
int __cdecl draw_vprintf_names(void *, const char *, void *);
int __cdecl text_px(const u8 *s), text_units(const u8 *s);
static const u8 RET1[1] = { 0xc3 };
static const u8 ADDESP4[9] = { 0x83, 0xc4, 0x04, 0x90, 0x90, 0x90, 0x90, 0x90, 0x90 };
u8 *__cdecl slot_copy(u8 *dst, const u8 *src);
int __cdecl measure_news(int *lines, const u8 *s);
void measure_balloon_stub(void);
static const u8 MOV_EAX[4] = { 0x89, 0x44, 0xb4, 0x14 };    /* mov [esp+esi*4+0x14], eax */
static const u8 NOP6[6] = { 0x90, 0x90, 0x90, 0x90, 0x90, 0x90 };
static const u8 PUSH34[2] = { 0x6a, 0x34 }, PUSH48[2] = { 0x6a, 0x48 }, PUSH2C[2] = { 0x6a, 0x2c };
static const u8 PUSHB0[5] = { 0x68, 0xb0, 0x00, 0x00, 0x00 };
static const u8 PUSH38[2] = { 0x6a, 0x38 };
static const u8 SAYS[6] = { ':', ' ', 0x1b, 'C', 'F', 0 };

void text_init(void)
{
    patch(0x484b20, 1, 0x6d0b6dd7, RET1);                  /* opening movie (OPEN.WMV) off: 0x484b20 returns at once */
#ifdef MOVIE_ONLY
    return;
#endif
    patch(0x4ad85d, 6, 0x7213d03f, SAYS);                  /* advisor label "\x1bCA%s \x1bCF<says>" -> "%s: " (not in exestr: ESC) */
    branch(0x412521, 5, 0xa266018e, 0xe8, vprintf_stub);  /* window text: word wrap (wrap.c) */
    branch(0x4125cb, 5, 0xfabb5853, 0xe8, vprintf_stub);
    branch(0x41262a, 5, 0xa74c95ba, 0xe8, vprintf_stub);
    branch(0x412567, 5, 0xe06594ea, 0xe8, puts_stub);
    branch(0x4858e2, 5, 0xb8eac4ce, 0xe8, text_px);       /* button label centering: px, */
    patch(0x4858eb, 6, 0x94d7ddae, NOP6);                  /* not strlen * 8 */
    branch(0x4855e5, 5, 0x74f47622, 0xe8, text_px);       /* 2nd button draw (main menu) */
    patch(0x4855ec, 9, 0x2fafd0b8, ADDESP4);               /* drop the 3 adds, keep add esp, 4 */
    /* (N - strlen) * 8 / 2 centering and strlen * 8 sizing: width in 8-px units */
    branch(0x448522, 5, 0xc11c03be, 0xe8, text_units);
    branch(0x4486af, 5, 0x0940a3ed, 0xe8, text_units);
    branch(0x448b0a, 5, 0x5e179458, 0xe8, text_units);
    branch(0x448b6a, 5, 0x336bd1b8, 0xe8, text_units);
    branch(0x448bd3, 5, 0xc96985d6, 0xe8, text_units);
    branch(0x448ca2, 5, 0x7f087ef6, 0xe8, text_units);
    branch(0x449cdc, 5, 0xb63e614c, 0xe8, text_units);
    branch(0x44b377, 5, 0x1cacf979, 0xe8, text_units);
    branch(0x461269, 5, 0x3dd20ba8, 0xe8, text_units);
    branch(0x4652ae, 5, 0x6e7eb2b2, 0xe8, text_units);
    branch(0x489648, 5, 0x8f7740d3, 0xe8, text_units);
    branch(0x489708, 5, 0xf97bd476, 0xe8, text_units);
    branch(0x48d528, 5, 0x10352de0, 0xe8, slot_copy);     /* scenario list: long titles */
    patch(0x48d52d, 4, 0xd34683a0, MOV_EAX);
    /* self-sizing windows: measure 0x4843d0 in px with word wrap (wrap.c) */
    branch(0x40dac1, 5, 0x939ac8d5, 0xe8, measure_news);
    branch(0x40dcb3, 5, 0x45c55471, 0xe8, measure_news);
    branch(0x40f117, 5, 0x5e7363c6, 0xe8, measure_news);
    branch(0x436711, 5, 0xd7f8c69d, 0xe8, measure_news);
    branch(0x47ff5a, 5, 0x08341c72, 0xe8, measure_balloon_stub);
    branch(0x47ffaa, 5, 0x1607d1c2, 0xe8, measure_balloon_stub);
    branch(0x411523, 5, 0x1e920b3c, 0xe8, half_glyph);     /* Draw2 glyph */
    branch(0x49f1a2, 5, 0xc460fd2b, 0xe8, half_glyph);     /* Draw glyph */
    branch(0x49f327, 9, 0x28ba3b16, 0xe9, adv_stub);       /* putc single-byte advance */
    branch(0x49f3ae, 5, 0x96a78001, 0xe8, draw_puts_stub);      /* names (names.c): Draw::puts */
    branch(0x49f40c, 5, 0xbae9a380, 0xe8, draw_vprintf_names);  /* Draw::printf formatter */
    patch(0x4804eb, 2, 0xad3fe067, PUSH34);              /* turn display: city clear box w 0x20 -> 0x34 */
    patch(0x4804ef, 2, 0x7d3f94d7, PUSH48);              /*   x 0x50 -> 0x48 */
    branch(0x48052c, 5, 0xee8abdc4, 0xe8, city_puts_stub); /*   city right-aligned (wrap.c) */
    patch(0x473fc2, 2, 0xad3fe067, PUSH2C);              /* main panel: city clear box w 0x20 -> 0x2c */
    patch(0x473fc6, 5, 0x0ca787df, PUSHB0);              /*   x 0xb8 -> 0xb0 */
    branch(0x473fe6, 5, 0x5780591c, 0xe8, panel_city_stub); /*   city centred in 44 px (wrap.c) */
    branch(0x47f1fb, 5, 0xc45d26da, 0xe8, field_stub);   /* field print 0x47f1c0: squeeze to w (wrap.c) */
    patch(0x466544, 2, 0xad3fe067, PUSH38);              /* city info: city field w 0x20 -> 0x38 */
    imm(0x466b77, 5, 1, 0x8e098067, 0xb2);                /*   Gov label x 0xa0 -> 0xb2 */
    branch(0x43e810, 7, 0xf0a6dac8, 0xe9, battle_result);   /* battle result sentence (sentence.c) */
    imm(0x491142, 5, 1, 0xb8b54307, MSG_BUF);              /* push 0x4000: buffer size */
    imm(0x47621a, 5, 1, 0x20db88e5, MSG_SPLIT);            /* and eax, 0x159e: load offset */
    imm(0x4762be, 5, 1, 0xd13579ea, MSG_SPLIT);            /* push 0x159e: offset table */
    imm(0x4762df, 7, 3, 0xe98e5972, MSG_SPLIT + 2);        /* lea eax, [edi+edi+0x15a0] */
    imm(0x4762f1, 10, 6, 0xac3cb96a, MSG_SPLIT);           /* add [pos], 0x159e */
}
