; BorneOS: glue between the processor and the Borne kernel. Stack, SSE, interrupts, memcpy.
bits 64
default rel
section .text.start
extern kmain, irq_entry
extern __bss_start, __bss_end, __text_end, __ro_end
global _start
_start:
    cli                                  ; the BIOS may have left interrupts open
    mov rdi, __bss_start
    mov rcx, __bss_end
    sub rcx, rdi
    shr rcx, 3
    xor eax, eax
    rep stosq
    mov rsp, stack_top
    mov rax, cr0
    and eax, ~(1 << 2)                   ; EM
    or eax, 1 << 1                       ; MP
    mov cr0, rax
    mov rax, cr4
    or eax, (1 << 9) | (1 << 10)         ; SSE
    mov cr4, rax
    mov rbx, 0x5000
    mov rax, isr_table
    mov [rbx + 64], rax
    mov rax, __text_end
    mov [rbx + 72], rax
    mov rax, __ro_end
    mov [rbx + 80], rax
    mov rax, __bss_end
    mov [rbx + 88], rax
    mov rax, stack_guard
    mov [rbx + 96], rax
    mov rax, tss                         ; task segment: emergency stack for the double fault
    mov rcx, rescue_top
    mov [rax + 36], rcx                  ; IST1
    mov word [rax + 102], 104
    mov rcx, tss_desc
    mov rdx, rax
    mov word [rcx], 103
    mov [rcx + 2], dx
    shr rdx, 16
    mov [rcx + 4], dl
    mov byte [rcx + 5], 0x89
    mov [rcx + 7], dh
    lgdt [gdt_ptr]
    mov ax, 0x18
    ltr ax
    call kmain
.stop:
    hlt
    jmp .stop

section .text
%macro ISR 1
isr%1:
%if %1 != 8 && %1 != 10 && %1 != 11 && %1 != 12 && %1 != 13 && %1 != 14 && %1 != 17 && %1 != 21
    push qword 0
%endif
    push qword %1
    jmp isr_common
%endmacro
%assign i 0
%rep 48
ISR i
%assign i i + 1
%endrep
isr_common:
    push rax
    push rcx
    push rdx
    push rbx
    push rbp
    push rsi
    push rdi
    push r8
    push r9
    push r10
    push r11
    push r12
    push r13
    push r14
    push r15
    mov rdi, [rsp + 120]                 ; vector
    test byte [rsp + 144], 3             ; fault of an unprivileged program: it is stopped, not the system
    jz .kernel
    cmp edi, 32
    jae .kernel
    cmp edi, 2                           ; machine failures and double fault: always serious
    je .kernel
    cmp edi, 8
    je .kernel
    cmp edi, 18
    je .kernel
    lea rax, [rdi + 1]
    jmp user_back
.kernel:
    mov rsi, [rsp + 128]                 ; error code
    mov rdx, [rsp + 136]                 ; rip
    mov rcx, [rsp + 112]                 ; rax (source line in --verify mode)
    mov rbx, rsp
    sub rsp, 512
    and rsp, -16
    fxsave [rsp]
    cld
    call irq_entry
    fxrstor [rsp]
    mov rsp, rbx
    test byte [rsp + 144], 3             ; program interrupted by the clock: its time is counted
    jz .resume
    cmp qword [rsp + 120], 32
    jne .resume
    dec dword [user_ticks]
    jns .resume
    mov eax, 100
    jmp user_back
.resume:
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    pop rdx
    pop rcx
    pop rax
    add rsp, 16
    iretq

; ---------------------------------------------------------------- unprivileged programs (ring 3)
; The machine code of the studio and extensions runs nothing here: it only sees its own pages.
; rax = address, rcx = shared state, rdx = top of its stack, r8 = clock ticks granted.
; Returns rax = 0 (normal exit), 1 + vector (fault) or 100 (out of time).
global user_enter, user_leave
user_enter:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    mov [tss + 4], rsp                   ; kernel stack on return
    mov [user_ticks], r8d
    push qword 0x2B                      ; data, ring 3
    push rdx
    push qword 0x202                     ; interrupts allowed, no input-output right
    push qword 0x33                      ; code, ring 3
    push rax
    mov rbp, rcx
    xor eax, eax                         ; no kernel value stays in the registers
    xor ecx, ecx
    xor edx, edx
    xor ebx, ebx
    xor esi, esi
    xor edi, edi
    xor r8d, r8d
    xor r9d, r9d
    xor r10d, r10d
    xor r11d, r11d
    xor r12d, r12d
    xor r13d, r13d
    xor r14d, r14d
    xor r15d, r15d
%assign i 0
%rep 16
    pxor xmm %+ i, xmm %+ i
%assign i i + 1
%endrep
    iretq
user_leave:                              ; int 0x30: the only door open to ring 3
    xor eax, eax
user_back:
    mov rsp, [tss + 4]
    cld
    mov ecx, 0x10
    mov ss, ecx
    sti
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret

global memcpy, memset, memmove, memcmp
memcpy:
    mov rax, rdi
    mov rcx, rdx
    shr rcx, 3
    rep movsq
    mov ecx, edx
    and ecx, 7
    rep movsb
    ret
memmove:
    mov rax, rdi
    mov rcx, rdx
    cmp rdi, rsi
    jbe .fw
    lea rsi, [rsi + rcx - 1]
    lea rdi, [rdi + rcx - 1]
    std
    rep movsb
    cld
    ret
.fw:
    rep movsb
    ret
memset:
    mov r8, rdi
    movzx eax, sil
    mov rcx, 0x0101010101010101
    imul rax, rcx
    mov rcx, rdx
    shr rcx, 3
    rep stosq
    mov ecx, edx
    and ecx, 7
    rep stosb
    mov rax, r8
    ret
memcmp:
    xor eax, eax
    mov rcx, rdx
    test rcx, rcx
    jz .eq
    repe cmpsb
    je .eq
    movzx eax, byte [rdi - 1]
    movzx ecx, byte [rsi - 1]
    sub ecx, eax
    mov eax, ecx
.eq:
    ret

section .rodata
align 8
isr_table:
%assign i 0
%rep 48
    dq isr%+i
%assign i i + 1
%endrep
    dq user_leave

section .data
align 8
gdt64: dq 0
    dq 0x00209A0000000000
    dq 0x00CF92000000FFFF
tss_desc: dq 0, 0
    dq 0x00CFF2000000FFFF                ; 0x28: data, ring 3
    dq 0x0020FA0000000000                ; 0x30: code, ring 3
gdt_ptr: dw 55
    dq gdt64

section .bss
alignb 16
tss: resb 112
user_ticks: resd 1
alignb 16
rescue: resb 32768
rescue_top:
alignb 4096
stack_guard: resb 4096                   ; forbidden page: a stack overflow stops dead
stack_bottom: resb 1572864
stack_top:
