/* The song list is in r31 during initialization. */
.text
.globl hook
hook:
    mflr 0
    stdu 1,-352(1)
    std 0,112(1)
    std 2,120(1)
    mfcr 0
    std 0,128(1)
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        std \n,136+8*(\n-13)(1)
    .endr
    std 3,296(1)
    mr 3,31
    bl apply_setting
    .irp n,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        ld \n,136+8*(\n-13)(1)
    .endr
    ld 3,296(1)
    ld 0,128(1)
    mtcr 0
    ld 2,120(1)
    ld 0,112(1)
    mtlr 0
    addi 1,1,352
#if defined(SET_SPEED)
    stw 31,28(29)
#elif defined(SET_WRAP)
    li 3,108
#endif
    ba CONTINUE
