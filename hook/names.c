/* Names at draw time: the game's tables keep their Japanese names (officers, cities, items,
   formations); every string on its way to the screen goes through names_xlat(), which replaces
   the names found in it from a dictionary (build/dict.h, tools/names.py: hash + length of the
   cp932 key, English; no Japanese in the DLL).

   A string of half-width kana only is a name's reading: blanked (spaces, same byte count); so is
   a run of 2+ half-width kana inside a string (ruler panel "name  reading").
   Where: wrap.c (window printf/puts, measure, text_px) and here, Draw::puts 0x49f39b and
   Draw::printf 0x49f3ea (text.c hooks).
   A name padded with 2+ spaces (printf "%-8s" columns) eats up to as many of them as the
   English is longer (one is kept), so the columns after it move less. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

struct dent { u32 h; u8 klen; u16 off; };
#include "dict.h"

static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }

static const char *find(const u8 *s, int n)
{
    u32 h = 0x811c9dc5u;
    for (int i = 0; i < n; i++) h = (h ^ s[i]) * 16777619u;
    int lo = 0, hi = NDICT - 1;
    while (lo <= hi) {                       /* DICT is sorted by (h, klen) */
        int m = (lo + hi) / 2;
        if (DICT[m].h < h) lo = m + 1;
        else if (DICT[m].h > h) hi = m - 1;
        else {
            while (m > 0 && DICT[m - 1].h == h) m--;
            for (; m < NDICT && DICT[m].h == h; m++)
                if (DICT[m].klen == n) return DICT_EN + DICT[m].off;
            return 0;
        }
    }
    return 0;
}

/* s -> out (cap bytes); returns the length, or -1 if nothing was replaced (out unused) */
int names_xlat(const u8 *s, int n, u8 *out, int cap)
{
    int i = 0, k = 0, hit = 0;
    if (n < 0) for (n = 0; s[n]; n++) ;
    {   /* a name's kana reading (only half-width kana and spaces): not shown in English */
        int kana = 0, other = 0;
        for (int j = 0; j < n; j++) {
            if (s[j] >= 0xa1 && s[j] <= 0xdf) kana++;
            else if (s[j] != ' ') other++;
        }
        if (kana >= 2 && !other) {
            for (k = 0; k < n && k < cap - 1; k++) out[k] = ' ';
            out[k] = 0;
            return k;
        }
    }
    while (i < n && k < cap - 1) {
        u8 c = s[i];
        if (c == 0x1b && i + 2 < n) {        /* ESC x n */
            if (k + 3 >= cap) break;
            out[k++] = s[i++]; out[k++] = s[i++]; out[k++] = s[i++];
            continue;
        }
        if (lead(c) && i + 1 < n) {
            int len = 0;                     /* the run of 2-byte characters from i */
            while (i + len + 1 < n && lead(s[i + len]) && len < DICT_MAXK) len += 2;
            const char *en = 0;
            for (; len >= 2; len -= 2)
                if ((en = find(s + i, len))) break;
            if (en) {
                int el = 0;
                while (en[el] && k < cap - 1) { out[k++] = (u8)en[el]; el++; }
                i += len;
                int sp = 0;                  /* padding: eat spaces of a run of 2+, keep one */
                while (i + sp < n && s[i + sp] == ' ') sp++;
                for (int extra = el - len; extra > 0 && sp > 1; extra--, sp--) i++;
                hit = 1;
                continue;
            }
            out[k++] = s[i++];
            if (k < cap - 1) out[k++] = s[i++];
            continue;
        }
        if (c >= 0xa1 && c <= 0xdf) {        /* a reading inside a string ("name  reading") */
            int len = 0;
            while (i + len < n && s[i + len] >= 0xa1 && s[i + len] <= 0xdf) len++;
            if (len >= 2) {
                for (; len > 0 && k < cap - 1; len--, i++) out[k++] = ' ';
                hit = 1;
                continue;
            }
        }
        out[k++] = s[i++];
    }
    out[k] = 0;
    return hit ? k : -1;
}

/* Draw::puts(this, s, max) 0x49f39b: at 0x49f3ae `mov esi, [ebp+8]; cmp [esi], bl` (5 bytes)
   -> call puts_names: esi = the translated string (max lifted: callers pass a field length) */
static u8 pbuf[4][512];
static int pi;

const u8 *__cdecl puts_names(const u8 *s, int *maxp)
{
    u8 *b = pbuf[pi++ & 3];
    if (names_xlat(s, -1, b, sizeof pbuf[0]) < 0) return s;
    *maxp = 0x7fffffff;
    return b;
}

__asm__(
    ".globl _draw_puts_stub\n"
    "_draw_puts_stub:\n"
    "    pushl %eax\n"
    "    pushl %ecx\n"
    "    pushl %edx\n"
    "    leal 0xc(%ebp), %eax\n"
    "    pushl %eax\n"
    "    pushl 8(%ebp)\n"
    "    call _puts_names\n"
    "    addl $8, %esp\n"
    "    movl %eax, %esi\n"
    "    popl %edx\n"
    "    popl %ecx\n"
    "    popl %eax\n"
    "    cmpb %bl, (%esi)\n"
    "    ret\n");

/* Draw::printf 0x49f3ea: its formatter call (0x49f40c: 0x49ca40(cb 0x49f41f, fmt, va)) -> here:
   format into a buffer, replace the names, then feed the callback */
typedef void (__cdecl *putfn)(int);
typedef int (__cdecl *vfmt_fn)(putfn, const char *, void *);
#define VFMT ((vfmt_fn)0x49ca40)

static u8 fbuf[2048], fout[2048];
static int fn;

static void __cdecl fcollect(int ch)
{
    if (fn < (int)sizeof fbuf - 1) fbuf[fn++] = (u8)ch;
}

int __cdecl draw_vprintf_names(putfn cb, const char *fmt, void *va)
{
    fn = 0;
    int r = VFMT(fcollect, fmt, va);
    int n = names_xlat(fbuf, fn, fout, sizeof fout);
    const u8 *p = n < 0 ? fbuf : fout;
    if (n < 0) n = fn;
    for (int i = 0; i < n; i++) cb(p[i]);
    return r;
}
