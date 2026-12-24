#ifndef AMP_ENGINE_H
#define AMP_ENGINE_H

typedef unsigned long size_t;
typedef long ssize_t;
typedef unsigned long u64;
typedef unsigned int u32;
typedef unsigned short u16;
typedef short s16;

/* ---- engine data layout (PS4 01.00 and 01.01) ---- */
typedef struct DataNode {
    union { long i; float f; void *p; const char *s; } v;   /* +0 */
    u32 type;                                               /* +8 */
    u32 pad;
} DataNode;                                                  /* 0x10 */

typedef struct DataArray {
    DataNode *nodes;        /* +0x00 */
    const char *file;       /* +0x08  Symbol */
    int refs;               /* +0x10 */
    s16 size;               /* +0x14 */
    s16 line;               /* +0x16 */
} DataArray;                /* 0x18 */

enum { T_INT = 0, T_FLOAT = 1, T_SYM = 5, T_UNH = 6, T_ARRAY = 0x10, T_COMMAND = 0x11,
       T_STRING = 0x12, T_PROPERTY = 0x13 };

#ifdef HOST
#define HID
#else
#define HID __attribute__((visibility("hidden")))
#endif
/* ---- engine functions ---- */
extern void game_Symbol(const char **out, const char *s) HID;
extern DataArray *game_FindArray(DataArray *a, const char *sym, int fail) HID;
extern DataArray **game_DataReadString(DataArray **out, const char *text) HID;
extern const char *game_NodeStr(DataNode *n, DataArray *owner) HID;
extern void game_DataArrayDtor(DataArray *a) HID;
extern void game_PoolFree(size_t sz, void *p, const char *name) HID;
extern void *game_Alloc(size_t sz, const char *name, int flags) HID;
extern void game_Free(size_t sz, void *p, const char *name) HID;
extern DataArray *game_SystemConfig(void) HID;
/* ---- imports (PLT stubs) ---- */
extern int printf(const char *fmt, ...) HID;
extern int sceKernelOpen(const char *path, int flags, int mode) HID;
extern ssize_t sceKernelRead(int fd, void *buf, size_t n) HID;
extern int sceKernelClose(int fd) HID;
extern int sceKernelStat(const char *path, void *st) HID;
extern void *memcpy(void *d, const void *s, size_t n) HID;
extern void *memset(void *d, int c, size_t n) HID;

#define AMP_SONG_DIR  "/app0/ps4/custom_songs"
#define NODE_TEXT(node,arr) game_NodeStr(node,arr)
#define DENTS_MAX 0x10000
_Static_assert(sizeof(DataNode)==16 && sizeof(DataArray)==24,"PS4 engine layout");

#endif
