/* NPUB31810 song select: rescan custom songs before the world list is built.
 * Hook replaces "clrldi r4,r4,32" ahead of the world list call. r4 and r5
 * are the call's live arguments. Keep full-width saved registers. */
.text
.globl hook
hook:
    clrldi 4,4,32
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
    ba 0x7eaf5c
2:  mtcr 10
    stdu 1,-320(1)
    std 0,112(1)
    std 2,120(1)
    mfcr 0
    std 0,128(1)
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        std \n,136+8*(\n-13)(1)
    .endr
    std 4,288(1)
    std 5,296(1)
    bl amp_refresh
    ld 4,288(1)
    ld 5,296(1)
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        ld \n,136+8*(\n-13)(1)
    .endr
    ld 0,128(1)
    mtcr 0
    ld 2,120(1)
    ld 0,112(1)
    mtlr 0
    addi 1,1,320
    ba 0x7eaf5c

#include "bridges.h"
