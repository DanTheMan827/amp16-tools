#include "dta.h"

extern _Bool game_ResolveDta(const char *, const char *, DtaPath *, unsigned char *, DtaTime *);
extern void game_StreamOpen(void *, const char *, int, int);
extern _Bool game_StreamFailed(void *);
extern void game_StreamClose(void *);
extern _Bool game_ReadResource(DtaResource *, void *, int);

/* Use the runtime text reader. It handles directives, assigns the array to
 * resource+0x28 and releases its temporary reference. No cache writer runs. */
static int read_source(DtaResource *resource, const char *name) {
    _Alignas(16) unsigned char stream[0x250];
    game_StreamOpen(stream, name, 0, 1);
    int opened = !game_StreamFailed(stream);
    if (opened) {
        /* FileStream stores its name at +0x30 (512 bytes). Keep relative
         * includes based on the logical file even for ps4/ siblings. */
        if (name != resource->path) {
            unsigned i = 0;
            while (i < 511 && resource->path[i]) {
                stream[0x30 + i] = resource->path[i];
                ++i;
            }
            stream[0x30 + i] = 0;
        }
        game_ReadResource(resource, stream, 0);
    }
    game_StreamClose(stream);
    return opened;
}

/* Return true only to continue into the game's compiled reader. False
 * branches to the loader epilogue, preserving the array we already set. */
__attribute__((section(".text.entry")))
_Bool amp_dta(DtaResource *resource, const char *suffix, DtaPath *compiled,
              unsigned char *rebuild, DtaTime *stamp) {
    const char *source = resource->path;
    if (!source || !*source) return 0;
    *stamp = 0;
    int resolved = game_ResolveDta(source, suffix, compiled, rebuild, stamp);
    *rebuild = 0;
    if (resolved && *stamp) return 1;
    if (read_source(resource, source)) return 0;

    /* Derive the sibling from the engine's normalized compiled path.
     * This also handles nested directories and names like .moggsong. */
    const char *path = compiled->text;
    static const char tail[] = "_dta_ps4";
    char sibling[512];
    unsigned n = 0;
    if (!path) return 0;
    while (n < sizeof sibling && path[n]) ++n;
    if (n == sizeof sibling || n < sizeof tail) return 0;
    n -= sizeof tail - 1;
    for (unsigned i = 0; i < sizeof tail - 1; ++i)
        if (path[n+i] != tail[i]) return 0;
    for (unsigned i = 0; i < n; ++i) sibling[i] = path[i];
    sibling[n] = 0;
    read_source(resource, sibling);
    return 0;
}
