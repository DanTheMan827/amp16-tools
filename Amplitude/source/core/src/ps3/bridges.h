#ifndef AMP_PS3_BRIDGES_H
#define AMP_PS3_BRIDGES_H
/* Game and import entry points used by the shared registration C. */
#include "calls.h"
bridge tty,0x847284
bridge fs_open,0xd25e6c
bridge fs_read,0xd25e2c
bridge fs_close,0xd25dcc
bridge fs_stat,0xd25eac
bridge fs_opendir,0xd25dec
bridge fs_readdir,0xd25e4c
bridge fs_closedir,0xd2600c
bridge game_Symbol,0x504470
bridge game_FindArray,0x4ca93c
bridge game_DataReadString,0x4cdcfc
bridge game_NodeStr,0x4e6fa8
bridge game_DataArrayDtor,0x4c6580
bridge game_PoolFree,0x196d04
bridge game_Resize,0x4c83cc
#ifndef AMP_BOOT_ONLY
bridge game_SystemConfig,0x198648
#endif
#endif
