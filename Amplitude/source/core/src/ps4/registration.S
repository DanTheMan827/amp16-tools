#include "../features.h"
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

#if AMP_REFRESH_SONGS
/* Replaces the song select's call to the world list builder. Rescan, then
 * tail call the builder with its original arguments and return address. */
.text
.globl amp_refresh_entry
.type amp_refresh_entry,@function
amp_refresh_entry:
    push %rdi
    push %rsi
    push %rdx
    call amp_refresh
    pop %rdx
    pop %rsi
    pop %rdi
    jmp game_WorldList
.size amp_refresh_entry,.-amp_refresh_entry
#endif
.section .note.GNU-stack,"",@progbits
