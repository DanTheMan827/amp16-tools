/* Replay the displaced size load or constructor call. */
.text
.globl init
init:
#ifdef SET_SPEED
    sub $8,%rsp
    mov %rbx,%rdi
    call apply_setting
    add $8,%rsp
    mov $216,%edi
    ret
#elif defined(SET_WRAP)
    push %rdi
    mov 0x30(%r14),%rdi
    call apply_setting
    pop %rdi
    jmp constructor
#endif
