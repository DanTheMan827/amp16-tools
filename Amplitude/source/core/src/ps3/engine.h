#ifndef AMP_ENGINE_H
#define AMP_ENGINE_H

typedef unsigned int size_t;
typedef unsigned long long u64;
typedef unsigned int u32;
typedef unsigned short u16;
typedef short s16;

typedef struct DataNode {
    union { int i; float f; void *p; const char *s; } v;
    u32 type;
} DataNode;
typedef struct DataArray {
    DataNode *nodes;
    const char *file;
    int refs;
    s16 size, line;
} DataArray;
typedef struct { unsigned char type, length; char name[256]; } Dirent;
_Static_assert(sizeof(DataNode)==8 && sizeof(DataArray)==16, "wrong engine layout");
_Static_assert(__builtin_offsetof(DataArray,size)==12, "wrong size offset");
enum { T_INT=0, T_FLOAT=1, T_SYM=5, T_UNH=6, T_ARRAY=16, T_COMMAND=17, T_STRING=18, T_PROPERTY=19 };

extern void game_Symbol(const char **out,const char *s);
extern DataArray *game_FindArray(DataArray *a,const char *sym,int fail);
extern void game_DataReadString(DataArray **out,const char *s);
extern const char *game_NodeStr(DataNode *node);
extern void game_DataArrayDtor(DataArray *a);
extern void game_PoolFree(size_t bytes,void *p,const char *tag);
extern void game_Resize(DataArray *a,int size);
extern DataArray *game_SystemConfig(void);
extern void tty(const char *);
extern int fs_open(const char *,int,int *,void *,int);
extern int fs_read(int,void *,unsigned,u64 *);
extern int fs_close(int);
extern int fs_opendir(const char *,int *);
extern int fs_readdir(int,Dirent *,u64 *);
extern int fs_closedir(int);
extern int fs_stat(const char *,void *);

#define AMP_DIR_EU "/dev_hdd0/game/NPEB02398/USRDIR/ps3/custom_songs"
#define AMP_DIR_US "/dev_hdd0/game/NPUB31810/USRDIR/ps3/custom_songs"
#define NODE_TEXT(node,arr) game_NodeStr(node)

#endif
