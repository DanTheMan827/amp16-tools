#include "features.h"
#include "preview.h"

#if AMP_SKIP_EMPTY_EVENTS
_Static_assert(__builtin_offsetof(PreviewTrack, end)==8, "unexpected vector layout");

/* The native signed maximum starts at tick zero, so returning zero
 * contributes nothing. Never subtract an event from an empty vector. */
int last_event_tick(const PreviewTrack *track) {
    if (!track) return 0;
    __UINTPTR_TYPE__ start = track->begin, end = track->end;
    if (!start || end <= start || ((end - start) & 7) || (start & 3))
        return 0;
    return *(const int *)(end - 8);
}
#endif
