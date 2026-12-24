/* NPUB31810 DataResource loader: replaces the resolver call. r3-r7 hold the
 * resolver arguments and r30 the resource. Pass the resource instead of its
 * path to the shared C, then resume at the nop after the original call. */
.text
.globl hook
hook:
    mflr 0
    /* A truncated payload makes the original call instead. */
    bl 1f
1:  mflr 12
    mtlr 0
    mfcr 10
    lwz 11,0x1234(12)
    xoris 11,11,0x416d
    cmplwi 11,0x7033
    beq 2f
    mtcr 10
    bla 0x12b614
    ba 0x16a4b8
2:  mtcr 10
    stdu 1,-320(1)
    std 0,112(1)
    std 2,120(1)
    mfcr 0
    std 0,128(1)
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        std \n,136+8*(\n-13)(1)
    .endr
    mr 3,30
    bl amp_dta
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        ld \n,136+8*(\n-13)(1)
    .endr
    ld 0,128(1)
    mtcr 0
    ld 2,120(1)
    ld 0,112(1)
    mtlr 0
    addi 1,1,320
    ba 0x16a4b8

#include "calls.h"
bridge game_ResolveDta,0x12b614
bridge game_StreamOpen,0x4f3c08
bridge game_StreamFailed,0x4f3ec4
bridge game_StreamClose,0x4f3cc4
bridge game_ReadResource,0x16a168
