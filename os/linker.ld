ENTRY(_start)
SECTIONS {
  . = 0x100000;
  .text : { *(.text.start) *(.text .text.*) }
  . = ALIGN(4096); __text_end = .;
  .rodata : { *(.rodata .rodata.*) }
  . = ALIGN(4096); __ro_end = .;
  .data : { *(.data .data.*) }
  . = ALIGN(4096); __bss_start = .;
  .bss : { *(.bss .bss.* COMMON) }
  . = ALIGN(4096); __bss_end = .;
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
