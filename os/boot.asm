; BorneOS: hand-written BIOS boot loader (no GRUB).
; Disk: sector 0 = stage 1, 1..16 = stage 2, 64.. = kernel, 12288.. = file system.
bits 16
org 0x7C00
%define INFO 0x5000                      ; information handed to the kernel
start:
    cli
    xor ax, ax
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov sp, 0x7C00
    sti
    cld
    mov [drive], dl
    mov si, dap
    mov ah, 0x42
    int 0x13
    jc fail
    jmp stage2
fail:
    mov si, msg_disk
print:
    lodsb
    test al, al
    jz halt
    mov ah, 0x0E
    mov bx, 7
    int 0x10
    jmp print
halt:
    hlt
    jmp halt
drive db 0
msg_disk db "BorneOS: disk read error", 0
msg_vbe db "BorneOS: 1280x720 graphics mode not available", 0
align 4
dap: db 16, 0
     dw 16                               ; sectors
     dw 0x7E00, 0                        ; destination
     dq 1                                ; LBA
times 510 - ($ - $$) db 0
dw 0xAA55

stage2:
    in al, 0x92                          ; A20 line
    or al, 2
    and al, 0xFE
    out 0x92, al
    ; --- kernel: read in 32 KiB blocks at 0x10000, then copied above 1 MiB
    mov dword [kdst], 0x100000
    mov dword [klba], 64
    mov word [kleft], KSECT
.next:
    mov ax, [kleft]
    test ax, ax
    jz .loaded
    cmp ax, 64
    jbe .n
    mov ax, 64
.n: mov [kdap + 2], ax
    mov [kcount], ax
    mov eax, [klba]
    mov [kdap + 8], eax
    mov dl, [drive]
    mov si, kdap
    mov ah, 0x42
    int 0x13
    jc fail
    call unreal
    movzx ecx, word [kcount]
    shl ecx, 7                           ; 32-bit words
    mov esi, 0x10000
    mov edi, [kdst]
    a32 rep movsd
    mov [kdst], edi
    movzx eax, word [kcount]
    add [klba], eax
    sub [kleft], ax
    jmp .next
.loaded:
    ; --- available memory (E820)
    mov dword [INFO + 24], 0
    mov dword [INFO + 28], 0
    xor ebx, ebx
.e820:
    mov eax, 0xE820
    mov edx, 0x534D4150
    mov ecx, 24
    mov di, 0x5400
    int 0x15
    jc .vbe
    cmp eax, 0x534D4150
    jne .vbe
    cmp dword [0x5410], 1
    jne .skip
    mov eax, [0x5408]
    add [INFO + 24], eax
    mov eax, [0x540C]
    adc [INFO + 28], eax
.skip:
    test ebx, ebx
    jnz .e820
.vbe:
    ; --- look for a 1280x720 mode, 32 bits, linear framebuffer
    mov ax, 0x4F00
    mov di, 0x5800
    mov dword [di], 'VBE2'
    int 0x10
    cmp ax, 0x004F
    jne novbe
    mov si, [0x580E]
    mov ax, [0x5810]
    mov fs, ax
.mode:
    mov cx, [fs:si]
    add si, 2
    cmp cx, 0xFFFF
    je novbe
    mov ax, 0x4F01
    mov di, 0x5600
    push cx
    push si
    push fs
    int 0x10
    pop fs
    pop si
    pop cx
    cmp ax, 0x004F
    jne .mode
    test byte [0x5600], 0x80
    jz .mode
    cmp word [0x5612], 1280
    jne .mode
    cmp word [0x5614], 720
    jne .mode
    cmp byte [0x5619], 32
    jne .mode
    mov eax, [0x5628]
    mov [INFO], eax
    mov dword [INFO + 4], 0
    movzx eax, word [0x5610]
    mov [INFO + 8], eax
    mov bx, cx
    or bx, 0x4000
    mov ax, 0x4F02
    int 0x10
    cmp ax, 0x004F
    jne novbe
    ; --- temporary page tables: 4 GiB identity-mapped, 2 MiB pages
    cli
    call unreal
    mov edi, 0x70000
    xor eax, eax
    mov ecx, 0x6000 / 4
    a32 rep stosd
    mov dword [dword 0x70000], 0x71003
    mov edi, 0x71000
    mov eax, 0x72003
    mov cx, 4
.pdpt:
    mov [edi], eax
    add edi, 8
    add eax, 0x1000
    loop .pdpt
    mov edi, 0x72000
    mov eax, 0x83
    mov cx, 2048
.pd:
    mov [edi], eax
    add edi, 8
    add eax, 0x200000
    loop .pd
    ; --- long mode
    mov eax, cr4
    or eax, 1 << 5
    mov cr4, eax
    mov eax, 0x70000
    mov cr3, eax
    mov ecx, 0xC0000080
    rdmsr
    or eax, (1 << 8) | (1 << 11)         ; LME, NXE
    wrmsr
    lgdt [gdtr]
    mov eax, cr0
    or eax, 0x80010001                   ; PG, WP, PE
    mov cr0, eax
    jmp 0x08:long_mode
novbe:
    mov si, msg_vbe
    jmp print

unreal:                                  ; 4 GiB data segments in real mode
    push eax
    push bx
    cli
    lgdt [gdtr]
    mov eax, cr0
    or al, 1
    mov cr0, eax
    mov bx, 0x10
    mov ds, bx
    mov es, bx
    and al, 0xFE
    mov cr0, eax
    xor bx, bx
    mov ds, bx
    mov es, bx
    sti
    pop bx
    pop eax
    ret

kdst dd 0
klba dd 0
kleft dw 0
kcount dw 0
align 4
kdap: db 16, 0
      dw 0
      dw 0, 0x1000
      dq 0
align 8
gdt: dq 0
     dq 0x00209A0000000000               ; code 64 bits
     dq 0x00CF92000000FFFF               ; data
gdtr: dw 23
      dd gdt
bits 64
long_mode:
    mov ax, 0x10
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov fs, ax
    mov gs, ax
    mov rax, 0x100000
    jmp rax
times 512 * 17 - ($ - $$) db 0
