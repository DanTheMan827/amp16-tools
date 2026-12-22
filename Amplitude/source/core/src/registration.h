#ifndef AMP_REGISTRATION_H
#define AMP_REGISTRATION_H

#include "platform.h"

#define AMP_SONG_ROOT AMP_SONG_DIR "/"
#define AMP_SONG_REL "custom_songs/"
#define MAX_ID 64
#define MOGG_MAX 0x4000
#define TEXT_MAX (MOGG_MAX + 1024)
typedef struct Work {
    char text[TEXT_MAX];
#ifdef AMP_PS4
    char dents[DENTS_MAX];
#else
    const char *dir;
#endif
} Work;

/* Called from the platform entry point after the game finds the song database. */
void amp_main(DataArray *songs, DataArray *db);
void register_song(const char *name, DataArray *world, DataArray *unlock,
                   DataArray *campaign, Work *scratch);

#endif
