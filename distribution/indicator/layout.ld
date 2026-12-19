/* Restrict the lab image to a small slice of each emulated SRAM bank.
 * 只使用两块仿真 SRAM 的一小部分。 */
ENTRY(reset)
MEMORY
{
    code (rx)  : ORIGIN = 0x00000000, LENGTH = 64K
    ram  (rw)  : ORIGIN = 0x20000000, LENGTH = 16K
}
stack_top = ORIGIN(ram) + LENGTH(ram);
SECTIONS
{
    .vectors : { KEEP(*(.vectors)) } > code
    .text : { *(.text .text.*) *(.rodata .rodata.*) } > code
    .data : { *(.data .data.*) } > ram
    .bss (NOLOAD) : { *(.bss .bss.* COMMON) } > ram
    /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment) }
}
ASSERT(ADDR(.vectors) == 0 && SIZEOF(.vectors) == 192, "invalid AN385 vectors")
ASSERT(SIZEOF(.data) + SIZEOF(.bss) == 0, "startup only initializes the stack")
