#include "../scan.h"
#include "../registration.h"
#include "../io.h"
#include "pfs.h"

_Static_assert(DENTS_MAX == PFS_BLOCK, "PFS scratch size");
enum { MAX_BLOCKS = 16 };

/* Validate each complete block before using its names. Some rb4 builds
 * restart from an earlier index on the next read after a padded listing. */
static int walk_block(Work *w, unsigned used, DataArray *world,
                      DataArray *unlock, DataArray *campaign, int *folders) {
    unsigned end = 0;
    PfsEntry entry;
    const unsigned char *data = (const unsigned char *)w->dents;
    while (end < used) {
        int size = pfs_record(data + end, used - end, &entry);
        if (size < 0) {
            printf("[Amp] invalid PFS record at %u of %u\n", end, used);
            return -1;
        }
        if (!size) break;
        end += size;
    }
    for (unsigned pos = 0; pos < end; ) {
        int size = pfs_record(data + pos, end - pos, &entry);
        if (size <= 0) return -1;
        pos += size;
        /* Hardware uses 2 for regular files, rb4 uses 8. The registration
         * path validates the ID and all three siblings for other types. */
        if (entry.type == 2 || entry.type == 8 || entry.name[0] == '.' ||
            entry.length > MAX_ID) continue;
        char id[MAX_ID + 1];
        memcpy(id, entry.name, entry.length);
        id[entry.length] = 0;
        ++*folders;
        register_song(id, world, unlock, campaign, w);
    }
    /* A smaller gap can mean the next aligned record wouldn't fit. */
    return used - end > 272 || !end;
}

/* Returns 1 when the listing ended normally. */
static int scan_dir(Work *w, DataArray *world, DataArray *unlock, DataArray *campaign) {
    int fd = sceKernelOpen(AMP_SONG_DIR, 0x20000, 0);
    if (fd < 0) {
        printf("[Amp] cannot open %s (0x%x)\n", AMP_SONG_DIR, fd);
        return 0;
    }
    int folders = 0, blocks = 0, complete = 0;
    unsigned used = 0;
    while (blocks < MAX_BLOCKS) {
        unsigned room = PFS_BLOCK - used;
        ssize_t n = sceKernelRead(fd, w->dents + used, room);
        if (n < 0 || (size_t)n > room) {
            printf("[Amp] PFS read error 0x%x\n", (unsigned)n);
            break;
        }
        if (!n && !used) { complete = 1; break; }
        used += (unsigned)n;
        if (n && used < PFS_BLOCK) continue;
        ++blocks;
        int result = walk_block(w, used, world, unlock, campaign, &folders);
        if (result || !n) { complete = result >= 0; break; }
        used = 0;
    }
    sceKernelClose(fd);
    printf("[Amp] PFS scan: %d candidate(s), %d block(s)\n", folders, blocks);
    if (blocks == MAX_BLOCKS) printf("[Amp] PFS block limit reached\n");
    return complete;
}

int scan(DataArray *world1, DataArray *unlock, DataArray *campaign, Refresh *refresh) {
    Work *w = (Work *)game_Alloc(sizeof(Work), "AmpCustom", 0);
    if (!w) { printf("[Amp] out of memory\n"); return 0; }
    w->refresh = refresh;
    int before=world1->size;
    int complete = scan_dir(w, world1, unlock, campaign);
    printf("[Amp] World1 added %d song(s)\n", (int)world1->size-before);
    game_Free(sizeof(Work), w, "AmpCustom");
    printf("[Amp] scan done\n");
    return complete;
}
