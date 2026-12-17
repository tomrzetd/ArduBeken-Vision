/* BK7252U XIP app, standard A9 2 MiB partition. No bootloader section. */
OUTPUT_FORMAT("elf32-littlearm")
OUTPUT_ARCH(arm)
ENTRY(_vector_start)
MEMORY {
 FLASH (rx) : ORIGIN = 0x00010000, LENGTH = 0x110000
 RAM (rw!x) : ORIGIN = 0x00400020, LENGTH = 0x3ffe0
}
SECTIONS {
 .vectors : { KEEP(*(.vectors)) } > FLASH
 .text : { *(.text .text.* .stub .gnu.linkonce.t*) *(.glue_7 .glue_7t)
  *(.rodata .rodata.* .gnu.linkonce.r*) . = ALIGN(4); } > FLASH
 .ARM.extab : { *(.ARM.extab* .gnu.linkonce.armextab.*) } > FLASH
 .ARM.exidx : { __exidx_start = .; *(.ARM.exidx* .gnu.linkonce.armexidx.*) __exidx_end = .; } > FLASH
 .preinit_array : { . = ALIGN(4); PROVIDE_HIDDEN(__preinit_array_start = .);
 KEEP(*(SORT(.preinit_array.*))) KEEP(*(.preinit_array)) PROVIDE_HIDDEN(__preinit_array_end = .); } > FLASH
 .init_array : { . = ALIGN(4); PROVIDE_HIDDEN(__init_array_start = .);
 KEEP(*(SORT(.init_array.*))) KEEP(*(.init_array)) PROVIDE_HIDDEN(__init_array_end = .); } > FLASH
 .fini_array : { . = ALIGN(4); PROVIDE_HIDDEN(__fini_array_start = .);
 KEEP(*(SORT(.fini_array.*))) KEEP(*(.fini_array)) PROVIDE_HIDDEN(__fini_array_end = .); } > FLASH
 .data : { . = ALIGN(4); _data_ram_begin = .; *(.data .data.* .sdata .sdata.*)
 . = ALIGN(4); _data_ram_end = .; } > RAM AT> FLASH
 _data_flash_begin = LOADADDR(.data);
 .bss (NOLOAD) : { . = ALIGN(4); _bss_start = .; *(.bss .bss.* .sbss .sbss.*) *(COMMON)
 . = ALIGN(8); _bss_end = .; } > RAM
 _heap_start = .; PROVIDE(end = .); PROVIDE(_end = .);
 /* sizes = 0x10 + 0x2000 + 0xff0 + 0x7f0 + 0x3f0 = 0x3be0 */
 _stack_end = ORIGIN(RAM) + LENGTH(RAM);
 .stacks (_stack_end - 0x3be0) (NOLOAD) : {
 _stack_begin = .;
 KEEP(*(.stack.unused)) KEEP(*(.stack.svc)) KEEP(*(.stack.irq))
 KEEP(*(.stack.fiq)) KEEP(*(.stack.sys))
 } > RAM
 ASSERT(_vector_start == ORIGIN(FLASH), "Missing app entry vector")
 ASSERT(_heap_start <= _stack_begin, "RAM overflow")
 ASSERT(SIZEOF(.stacks) == 0x3be0, "Stack layout mismatch")
 ASSERT(LOADADDR(.data) + SIZEOF(.data) <= ORIGIN(FLASH) + LENGTH(FLASH), "App partition overflow")
 /DISCARD/ : { *(.note.GNU-stack) *(.comment) }
}
