/* Sentences that San5WPK.exe assembles from Japanese pieces (inlined strcat of short literals, in
   Japanese word order): replaced by C routines that write the English sentence whole.

   0x43e810 battle result (big-font message after a battle): sprintf(buf, name of the losing side's
   ruler) + 軍 + a piece chosen by the result kind 0x443de0() and by "the winner is the player"
   (0x44deb0 of the winner's ruler) + ました, shown by 0x40dd50(buf, -1, 2, -1). Kind 6 without the
   player winning shows MESSAGE 0x5217 instead. The pieces (0x4ac64c..0x4ac6e6) stay unused. */
typedef unsigned char u8;
typedef unsigned int u32;


typedef int (__cdecl *fn0)(void);
typedef int (__cdecl *fn1)(int);
typedef const char *(__cdecl *name_fn)(int);
typedef void (__cdecl *show_fn)(const char *, int, int, int);

#define WINNER     ((fn0)0x443dc0)
#define KIND       ((fn0)0x443de0)
#define RULER_OF   ((fn1)0x443340)    /* side -> ruler */
#define IS_PLAYER  ((fn1)0x44deb0)
#define OFFICER_OF ((fn1)0x44d520)    /* ruler -> officer */
#define NAME       ((name_fn)0x4025c0)
#define MESSAGE    ((name_fn)0x477c60)
#define SHOW       ((show_fn)0x40dd50)

static char buf[256];

static void put(const char *a, const char *name, const char *b)
{
    u32 n = 0;
    while (*a && n < sizeof buf - 1) buf[n++] = *a++;
    if (name) while (*name && n < sizeof buf - 1) buf[n++] = *name++;
    if (b) while (*b && n < sizeof buf - 1) buf[n++] = *b++;
    buf[n] = 0;
}

void __cdecl battle_result(void)
{
    int win = WINNER();
    int us = IS_PLAYER(RULER_OF(win));
    const char *loser = NAME(OFFICER_OF(RULER_OF(win ^ 1)));
    switch (KIND()) {
    case 0: if (us) put("We defeated the commander\nof ", loser, "'s army!");
            else put("The commander of\n", loser, "'s army has fallen.");
            break;
    case 1: if (us) put("We wiped out\n", loser, "'s army!");
            else put("", loser, "'s army\nwas wiped out.");
            break;
    case 2: put("", loser, "'s army withdrew\nfrom the field."); break;
    case 3: put("", loser, "'s army\nsurrendered."); break;
    case 4: put(us ? "We took every castle!" : "Every castle has fallen.", 0, 0); break;
    case 6: if (!us) { SHOW(MESSAGE(0x5217), 0xffff, 2, 0xffff); return; }
            put("We held the castle!", 0, 0);
            break;
    default: put("The battle is over.", 0, 0); break;
    }
    SHOW(buf, 0xffff, 2, 0xffff);
}
