#ifndef AMP_REGISTRATION_H
#define AMP_REGISTRATION_H

#include "platform.h"
#include "features.h"

/* The PS3 boot payload is built without the refresh code (AMP_BOOT_ONLY). */
#if AMP_REFRESH_SONGS && !defined(AMP_BOOT_ONLY)
#define AMP_REFRESH 1
#else
#define AMP_REFRESH 0
#endif

#define AMP_SONG_ROOT AMP_SONG_DIR "/"
#define AMP_SONG_REL "custom_songs/"
#define MAX_ID 64
#define MOGG_MAX 0x4000
#define TEXT_MAX (MOGG_MAX + 1024)
/* Songs a refresh can track. More folders than this are still registered,
 * but nothing is removed during that refresh. */
#define MAX_SEEN 256

/* State of one refresh pass. A boot scan passes no Refresh. */
typedef struct Refresh {
    int count, overflow, added, updated;
    const char *ids[MAX_SEEN];
} Refresh;

typedef struct Work {
    char text[TEXT_MAX];
#ifdef AMP_PS4
    char dents[DENTS_MAX];
#else
    const char *dir;
#endif
    Refresh *refresh;
} Work;

/* Called from the platform entry point after the game finds the song database. */
void amp_main(DataArray *songs, DataArray *db);
#if AMP_REFRESH
/* Called before the song list is built. Finds the database itself. */
void amp_refresh(void);
#endif
void register_song(const char *name, DataArray *world, DataArray *unlock,
                   DataArray *campaign, Work *scratch);
/* Drop one reference, freeing the array with the game's allocator at zero. */
void release_array(DataArray *a);

#endif
