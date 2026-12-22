#ifndef AMP_PREVIEW_H
#define AMP_PREVIEW_H

/* The first field in the PS3 track is a 32-bit prefix. The PS4 vector
 * begins at offset zero. Both platforms store 8-byte event records. */
typedef struct {
#ifdef AMP_PS3
    unsigned prefix;
#endif
    __UINTPTR_TYPE__ begin, end;
} PreviewTrack;
int last_event_tick(const PreviewTrack *track);
#endif
