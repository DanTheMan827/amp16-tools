/* NPUB31810 PPU entry and PPC32 -> game call bridges.
 * r3 = songs, r31 = db, r24 = destination object.
 * Reserve linkage space for each ABI, keep full-width saved registers. */
.text
.globl hook
hook:
    stw 3,116(24)
    mflr 0
    /* Skip a truncated payload before entering the C stack frame.
     * build.py supplies the displacement to the final Amp3 word. */
    bl 1f
1:  mflr 12
    mtlr 0
    mfcr 10
    lwz 11,0x1234(12)
    xoris 11,11,0x416d
    cmplwi 11,0x7033
    beq 2f
    mtcr 10
    ba 0x70ceb0
2:  mtcr 10
    stdu 1,-320(1)
    std 0,112(1)
    std 2,120(1)
    mfcr 0
    std 0,128(1)
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        std \n,136+8*(\n-13)(1)
    .endr
    mr 4,31
    bl amp_main
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        ld \n,136+8*(\n-13)(1)
    .endr
    ld 0,128(1)
    mtcr 0
    ld 2,120(1)
    ld 0,112(1)
    mtlr 0
    addi 1,1,320
    ba 0x70ceb0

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
