#ifndef AMP_CALLS_H
#define AMP_CALLS_H

#ifndef __ASSEMBLER__
#error This header contains PPU assembler macros
#endif
/* The game and its import stubs can save the TOC at sp+40 and LR at
 * sp+16. Give them their own caller frame. All inputs are 32-bit. */
.macro bridge name, address
.globl \name
\name:
    mflr 0
    stdu 1,-160(1)
    std 0,112(1)
    std 2,120(1)
    clrldi 3,3,32
    clrldi 4,4,32
    clrldi 5,5,32
    clrldi 6,6,32
    clrldi 7,7,32
    bla \address
    ld 2,120(1)
    ld 0,112(1)
    mtlr 0
    addi 1,1,160
    blr
.endm

#endif
