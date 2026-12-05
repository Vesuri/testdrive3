; Test Drive III's src/port/port_entry.i (src/runtime/PORT.md): the assembler side of the
; port interface; rt_entry.s includes it first. Only macros: no symbol is defined here.

; Build variants: the Makefiles define TD3_REPLAY for the diagnostic replay image.
	ifd	TD3_REPLAY
RT_REPLAY	macro
	endm
	endif

; The options rt_entry.s and audio/fm_effect_run.s compile, one empty macro for each that
; port_config.h sets to 1 (scripts/lint_dos_runtime.py --port checks that the two agree).
RT_DEV_OPL_TIMERS	macro
	endm
RT_IRQ1_GUEST	macro
	endm
RT_OPL_ADLIB	macro
	endm
RT_VRAM_STRAY_AT	macro
	endm
FM_EFFECT_FIXES	macro
	endm
RT_BENCH	macro
	endm
RT_SMC_WINDOW	macro
	endm

; The private guest stack of interrupt handlers (port_config.h RT_IRQ_SS, RT_IRQ_SP): the
; monochrome window, unmapped in the game's colour modes.
PORT_IRQ_STACK	macro
IRQ_SS	equ	$b000
IRQ_SP	equ	$8000
	endm

; High-level entries: none.
PORT_HLE_XDEF	macro
	endm
PORT_HLE_XREF	macro
	endm
PORT_HLE_CODE	macro
	endm
