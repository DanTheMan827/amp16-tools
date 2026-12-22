#include "scroll.h"

#ifdef AMP_PS3
enum { SPEED=228, WRAP=272 };
#else
enum { SPEED=0x170, WRAP=0x19c };
#endif

void apply_setting(Byte *list) {
    if (!list) return;
#if defined(SET_SPEED)
    *(float *)(list+SPEED) = 0.05f;
#elif defined(SET_WRAP)
    list[WRAP] = 1;
#else
#error Select a list setting
#endif
}
