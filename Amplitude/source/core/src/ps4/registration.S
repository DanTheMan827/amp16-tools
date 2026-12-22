/* Replay the store after FindArray(db, "songs"), then call shared C. */
.section .text.entry,"ax",@progbits
.globl amp_entry
.type amp_entry,@function
amp_entry:
    mov %rax, 0xa0(%r12)
    push %rbp
    mov %rsp, %rbp
    and $-16, %rsp
    push %rax
    push %r14
    mov %rax, %rdi
    mov %r14, %rsi
    call amp_main
    pop %r14
    pop %rax
    mov %rbp, %rsp
    pop %rbp
    ret
.size amp_entry,.-amp_entry
.section .note.GNU-stack,"",@progbits
