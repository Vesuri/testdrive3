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

; The private guest stack of interrupt handlers (port_config.h RT_IRQ_SS, RT_IRQ_SP): the
; monochrome window, unmapped in the game's colour modes.
PORT_IRQ_STACK	macro
IRQ_SS	equ	$b000
IRQ_SP	equ	$8000
	endm

; High-level entries (annotations/hle.csv): the copy protection bypass (docs/design.md
; "Copy protection") and the frame cap (docs/design.md "Frame rate"). Each returns NE to
; skip its guest range and EQ to run it as in the original: port_copy_bypass and
; port_frame_cap, 1 unless a harness clears them (host lockstep runs the original against
; the reference). d7 is scratch at a hook.
PORT_HLE_XDEF	macro
	xdef	rt_hle_code_wheel
	xdef	rt_hle_keep_right
	xdef	port_copy_bypass
	xdef	rt_hle_frame_cap
	xdef	port_frame_cap
	xdef	port_frames
	xdef	port_frames_waited
	xdef	port_delay_native
	xdef	rt_hle_opl_delay_index
	xdef	rt_hle_opl_delay_data
	xdef	port_opl_delay_short
	xdef	port_opl_delays
	xdef	rt_hle_start_wait
	xdef	rt_hle_start_wait_pel
	xdef	port_start_wait_skip
	xdef	port_start_waits
	xdef	rt_hle_frame_wait
	xdef	port_frame_wait_skip
	xdef	port_frame_waits
	xdef	rt_hle_depth_sort
	xdef	port_sort_native
	xdef	port_sorts
	ifd	TD3_SYNC
	xdef	port_sort_plant
	endif
	endm
PORT_HLE_XREF	macro
	xref	port_frames_draw
	xref	port_substep
	xref	port_substep_cap
	xref	port_substep_skip
	xref	port_substep_omit
	endm
PORT_HLE_CODE	macro
; The code-wheel question's far call skipped, with its right-answer return: AX = 0.
rt_hle_code_wheel:
	tst.b	port_copy_bypass
	beq.s	.run
	clr.w	d0
	moveq	#1,d7
.run:	rts
; The right-answer flag's clear skipped.
rt_hle_keep_right:
	tst.b	port_copy_bypass
	rts
; The driving pass's wait (its compare of the ticks since the pass began, AX, with 5) held
; to PORT_FRAME_CAP_TICKS: below it AX reads 0 there, so the game's own loop keeps waiting
; (its random step at 0000:0F30 included); at or above it the compare runs unchanged.
; Always EQ: the guest compare runs.
PORT_FRAME_CAP_TICKS	equ	29		; 145.65 Hz / 29 = 5.02 passes a second (owner, 2026-12-04)
; With port_substep (open work 2e) the cap is port_substep_cap (port_substep.c: the build's
; TD3_SUBSTEP_TICKS, 6 unless set, 24.3 runs a second, 12 ticks 12.1; with the fixed step,
; open work 2f, the frame's remaining ticks, 0 in a run without the drawing); a cap below
; the original's 5 ends the wait at the cap (AX raised to 5 for the guest's compare: a value
; the original has there whenever its wait ends, and the head reads only AL's load at 008A).
; With port_frames (open work 2c) each visit below the cap first draws a frame between the
; last two ticks at alpha AX / 29 (port_frames.c; a no-op without both ticks recorded), and
; the visit at or above it draws the pass's last at alpha 1 if none was drawn, then marks the
; pass's wait ended (port_frames_waited) for the next pass's first site.
rt_hle_frame_cap:
	tst.b	port_frame_cap
	beq.s	.eq
	moveq	#PORT_FRAME_CAP_TICKS,d7
	tst.b	port_substep
	beq.s	.cap
	moveq	#0,d7
	move.b	port_substep_cap,d7
	cmp.w	d7,d0
	blo.s	.below
	cmp.w	#5,d0			; at the cap: below the original's 5 the wait ends here
	bhs.s	.done
	moveq	#5,d0
	bra.s	.done
.cap:	cmp.w	d7,d0
	bhs.s	.done
.below:
	tst.b	port_frames
	beq.s	.hold
	bsr.s	.draw
.hold:	clr.w	d0
.eq:	ori.b	#4,ccr
	rts
.done:	tst.b	port_frames
	beq.s	.eq
	bsr.s	.draw
	st	port_frames_waited
	bra.s	.eq
.draw:	movem.l	d0-d6/a0-a5,-(a7)
	bsr	save_regs
	moveq	#0,d7
	move.w	d0,d7
	move.l	d7,-(a7)
	jsr	port_frames_draw
	addq.l	#4,a7
	movem.l	(a7)+,d0-d6/a0-a5
	rts
; The OPL write's delays (annotations/hle.csv opl_delay_*): with port_opl_delay_short the
; count of status reads is 1 (CX = 1, the guest's mov skipped: NE) and port_opl_delays counts
; the hooks run; without it EQ, the original's count.
rt_hle_opl_delay_index:
rt_hle_opl_delay_data:
	tst.b	port_opl_delay_short
	beq.s	.opl_run
	move.w	#1,d1
	addq.l	#1,port_opl_delays
	moveq	#1,d7
.opl_run:
	rts
; The display start's retrace waits (annotations/hle.csv start_wait*): with port_start_wait_skip
; skipped (NE), DL raised by 6 as the skipped add leaves it (start_wait), port_start_waits
; counting them; without it EQ, the original's waits.
rt_hle_start_wait:
	tst.b	port_start_wait_skip
	beq.s	start_wait_run
	addq.b	#6,d2
	bra.s	start_wait_skip
rt_hle_start_wait_pel:
	tst.b	port_start_wait_skip
	beq.s	start_wait_run
start_wait_skip:
	addq.l	#1,port_start_waits
	moveq	#1,d7
start_wait_run:
	rts
; The frame routine's retrace wait (annotations/hle.csv frame_wait): with port_frame_wait_skip
; skipped (NE), DX 3DAh and AL 09h as the loop leaves them, port_frame_waits counting them;
; without it EQ, the original's wait.
rt_hle_frame_wait:
	tst.b	port_frame_wait_skip
	beq.s	.frame_wait_run
	move.w	#$3da,d2
	move.b	#9,d0
	addq.l	#1,port_frame_waits
	moveq	#1,d7
.frame_wait_run:
	rts
; The depth sort (annotations/hle.csv depth_sort, 0E0A:7A05, open work 3d): native with
; port_sort_native. The original sorts the words ES:[start..end] ([SP+4], [SP+2]) ascending,
; unsigned, by bubble passes, each pass's bound the last swap's element, swapping the words
; 0C80h below each pair alongside, and stops when that bound leaves two elements or fewer (so
; a pair left behind the last swap stays as it is). Guest RAM is reversed, so a key is a native
; word and the next element lies two bytes lower: the pass walks it with -(a4); a swapped pair's
; companions are adjacent, one long swapped. The range leaves AX, CX, DX, SI, DI and BX as the
; original's two exits do (no swap in a pass: DX the last key, AX the one before or ES with
; one element, SI past the last, DI the bound, CX the caller's on the first pass else the
; bound; a swap's bound of two or fewer: AX start+4, SI start, DI and CX the bound, DX the last
; key); BP, DS and the stack as before. Declined (EQ, the original) when ES is VRAM (its writes
; marked), start is below 0C80h, end+2 is 8000h or more (the first loop's signed compare), the
; range is empty or odd, or SP lies within 6 of its segment's end.
rt_hle_depth_sort:
	tst.b	port_sort_native
	beq	.ds_run
	cmpi.w	#$a000,G_ES(a6)
	beq	.ds_run
	move.w	d4,d7			; SP mirrored: d4 = SP ^ 7FFFh
	subi.w	#$8000,d7
	cmpi.w	#6,d7
	bcs	.ds_run
	moveq	#0,d6
	move.w	-5(a2,d4.w),d6		; start, [SP+4]
	moveq	#0,d7
	move.w	-3(a2,d4.w),d7		; end, [SP+2]
	cmpi.w	#$c80,d6
	bcs	.ds_run
	addq.l	#2,d7			; the bound, end+2
	cmpi.l	#$8000,d7
	bcc	.ds_run
	sub.l	d6,d7			; 2m, m the elements
	ble	.ds_run
	btst	#0,d7
	bne	.ds_run
	move.l	d1,-(a7)		; the caller's CX
	move.w	#$7fff,d3
	sub.w	d6,d3
	lea	1(a1,d3.w),a0		; key 0's address + 2
	movea.l	a0,a5
	suba.l	d7,a5			; the last key's address
	moveq	#1,d3			; the first pass
.ds_pass:
	moveq	#0,d1			; the last swap's key address
	movea.l	a0,a4
	move.w	-(a4),d2		; DX: the pass's largest so far
	bra.s	.ds_test
.ds_loop:
	move.w	-(a4),d0
	cmp.w	d0,d2
	bhi.s	.ds_swap
	move.w	d0,d2
.ds_test:
	cmpa.l	a5,a4
	bhi.s	.ds_loop
	tst.l	d1
	beq.s	.ds_sorted
	movea.l	d1,a4
	lea	-6(a0),a5		; key 2's address
	cmpa.l	a5,a4
	bcc.s	.ds_stop		; the bound two elements or fewer
	lea	2(a4),a5		; the next pass's last key: the one before the last swap's
	moveq	#0,d3
	bra.s	.ds_pass
.ds_swap:
	move.w	d0,2(a4)
	move.w	d2,(a4)
	ifd	TD3_SYNC
	tst.b	port_sort_plant		; the native check's plant (tools/native_check.py)
	bne.s	.ds_swapped
	endif
	move.l	$c80(a4),d7		; the companions, 0C80h lower in the guest
	swap	d7
	move.l	d7,$c80(a4)
.ds_swapped:
	move.l	a4,d1
	bra.s	.ds_test
.ds_stop:
	move.l	a0,d1
	sub.l	a4,d1
	subq.l	#2,d1
	add.w	d6,d1			; CX = DI: start + 2 * the last swap's element
	move.w	d6,d0
	addq.w	#4,d0			; AX
	movea.w	d1,a5
	movea.w	d6,a4			; SI
	addq.l	#4,a7
	bra.s	.ds_out
.ds_sorted:
	move.l	a0,d7
	sub.l	a5,d7			; 2m
	move.w	G_ES(a6),d0		; AX: ES with one element
	cmpi.l	#4,d7
	bcs.s	.ds_one
	move.w	2(a5),d0		; else the key before the last
.ds_one:
	move.l	d7,d1
	add.w	d6,d1
	movea.w	d1,a4			; SI: past the last key
	add.w	d6,d7
	movea.w	d7,a5			; DI: the bound
	move.l	(a7)+,d1
	tst.b	d3
	bne.s	.ds_out
	move.w	d7,d1			; CX: the last pass's bound, the swap before it
.ds_out:
	moveq	#2,d3			; BX
	addq.l	#1,port_sorts
	moveq	#1,d7			; NE: the range skipped
	rts
.ds_run:
	cmp.w	d7,d7			; EQ: the original
	rts
	section	.data,data
port_copy_bypass:
	dc.b	1
port_frame_cap:
	dc.b	1
; The frame scheduler: on in the Amiga image, off in the host image (a sync build; its gates
; measure the original's passes, and make frames draws its own) unless a harness sets it.
port_frames:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
port_frames_waited:
	dc.b	0
; The tick delay native (port_delay.c): on in the Amiga image, off in the host image (a sync
; build: no tick arrives while a native wait spins, so the original's INT 1Ah polls run).
port_delay_native:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
; The OPL write's delays short (opl_delay_*): on in the Amiga image, off in the host image.
port_opl_delay_short:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	even
port_opl_delays:
	dc.l	0
port_start_waits:
	dc.l	0
; The display start's retrace waits skipped (start_wait*): on in the Amiga image, off in the
; host image.
port_start_wait_skip:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	even
port_frame_waits:
	dc.l	0
; The frame routine's retrace wait skipped (frame_wait): on in the Amiga image, off in the host
; image.
port_frame_wait_skip:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	even
port_sorts:
	dc.l	0
; The depth sort native (depth_sort): on in the Amiga image, off in the host image (a sync build
; takes interrupts at the original's poll points; tools/native_check.py turns it on call by call).
port_sort_native:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	ifd	TD3_SYNC
port_sort_plant:
	dc.b	0
	endif
	even
	section	.text,code
	endm

; The frame scheduler's recording hooks (annotations/hle.csv frame_site_*, the order of
; annotations/guest-calls.csv): the guest registers saved into rt_r, port_frame_site(id)
; records the site; NE (it returned nonzero) skips the guest call: only the frame copy, when
; the pass's frames copy instead. Every register kept; d7 is scratch at a hook.
PORT_HLE_CALL_XDEF	macro
	xdef	rt_hle_frame_site_project
	xdef	rt_hle_frame_site_objects
	xdef	rt_hle_frame_site_between
	xdef	rt_hle_frame_site_background
	xdef	rt_hle_frame_site_cars
	xdef	rt_hle_frame_site_road
	xdef	rt_hle_frame_site_copy
	xref	port_frame_site
	xdef	rt_hle_substep_head
	xdef	rt_hle_substep_position
	xdef	rt_hle_substep_steer_ticks
	xdef	rt_hle_substep_target_add
	xdef	rt_hle_substep_target_sub
	xdef	rt_hle_substep_heading_sub
	xdef	rt_hle_substep_heading_add
	xdef	rt_hle_substep_objects
	xdef	rt_hle_substep_pitch_rate
	xdef	rt_hle_substep_pitch_filter
	xdef	rt_hle_substep_fall
	xdef	rt_hle_substep_spring
	xdef	rt_hle_substep_dash
	xdef	rt_hle_substep_keys
	xdef	rt_hle_substep_wheel
	xdef	rt_hle_substep_scenery
	xdef	rt_hle_substep_near
	xref	port_substep_hook
	xref	port_rem_obj
	xref	port_substep_scaled
	xdef	rt_hle_tick_delay
	xref	port_tick_delay
	endm
PORT_HLE_CALL_CODE	macro
rt_hle_frame_site_project:
	moveq	#0,d7
	bra.s	frame_site
rt_hle_frame_site_objects:
	moveq	#1,d7
	bra.s	frame_site
rt_hle_frame_site_between:
	moveq	#2,d7
	bra.s	frame_site
rt_hle_frame_site_background:
	moveq	#3,d7
	bra.s	frame_site
rt_hle_frame_site_cars:
	moveq	#4,d7
	bra.s	frame_site
rt_hle_frame_site_road:
	moveq	#5,d7
	bra.s	frame_site
rt_hle_frame_site_copy:
	moveq	#6,d7
frame_site:
	tst.b	port_frames
	beq.s	.sub
	movem.l	d0-d6/a0-a5,-(a7)
	bsr	save_regs
	move.l	d7,-(a7)
	jsr	port_frame_site
	addq.l	#4,a7
	move.l	d0,d7
	movem.l	(a7)+,d0-d6/a0-a5
	tst.l	d7
	rts
.sub:	cmp.b	#6,d7			; the fixed step's world alone: NE skips the call
	beq.s	.copy
	tst.b	port_substep_omit
	rts
.copy:	tst.b	port_substep_omit	; the run's last drawing: the sites' flag cleared after it,
	sne	d7			; so a drawing reached outside the loop (the menu's car
	clr.b	port_substep_omit	; preview after the race is left) is never left out
	tst.b	d7
	rts

; The sub-stepped world's hooks (annotations/hle.csv substep_*, src/port/port_substep.c): the
; guest registers saved into rt_r, port_substep_hook(id) may change rt_r's AX, CX, DX and
; guest memory; AX, CX, DX and BX are loaded back from rt_r (sign-extended, as load_regs
; does); NE (it returned nonzero) skips the guest instruction(s). Without port_substep: EQ.
rt_hle_substep_head:
	moveq	#0,d7
	bra	substep
rt_hle_substep_position:
	moveq	#1,d7
	bra	substep
rt_hle_substep_steer_ticks:
	moveq	#2,d7
	bra	substep
rt_hle_substep_target_add:
	moveq	#3,d7
	bra	substep
rt_hle_substep_target_sub:
	moveq	#4,d7
	bra	substep
rt_hle_substep_heading_sub:
	moveq	#5,d7
	bra	substep
rt_hle_substep_heading_add:
	moveq	#6,d7
	bra	substep
; The objects' steps taken f (annotations/hle.csv substep_objects, port_substep.c case 7), the
; fixed step's most frequent hook (an object a call, about 30 a step): native here, not through
; save_regs and the C dispatch. DX, CX and AX each take a tenth with its remainder carried in
; port_rem_obj[(BX >> 1) % 160][0..2] (int16), as part(): q = (v + rem) / 10 truncated, rem the
; rest with the dividend's sign (divs). EQ: the guest instruction runs with the new DX, CX, AX.
; Without port_substep, or with its scaled bit 7 clear (a harness's plant): EQ, unchanged.
rt_hle_substep_objects:
	tst.b	port_substep
	beq.s	.obj_run
	btst	#7,port_substep_scaled+1
	beq.s	.obj_run
	cmpi.b	#2,port_substep
	bne.s	.obj_c			; the 25-a-second build: part() by the ticks, through C
	movem.l	d4-d6/a0,-(a7)
	moveq	#0,d7
	move.w	d3,d7
	lsr.w	#1,d7
	divu.w	#160,d7
	swap	d7			; (BX >> 1) % 160
	mulu.w	#6,d7
	lea	port_rem_obj,a0
	adda.l	d7,a0
	move.w	d2,d6			; DX
	ext.l	d6
	move.w	(a0),d4
	ext.l	d4
	add.l	d4,d6
	divs.w	#10,d6
	move.w	d6,d2
	ext.l	d2
	swap	d6
	move.w	d6,(a0)+
	move.w	d1,d6			; CX
	ext.l	d6
	move.w	(a0),d4
	ext.l	d4
	add.l	d4,d6
	divs.w	#10,d6
	move.w	d6,d1
	ext.l	d1
	swap	d6
	move.w	d6,(a0)+
	move.w	d0,d6			; AX
	ext.l	d6
	move.w	(a0),d4
	ext.l	d4
	add.l	d4,d6
	divs.w	#10,d6
	move.w	d6,d0
	ext.l	d0
	swap	d6
	move.w	d6,(a0)
	movem.l	(a7)+,d4-d6/a0
.obj_run:
	cmp.w	d7,d7			; EQ
	rts
.obj_c:
	moveq	#7,d7
	bra	substep
rt_hle_substep_pitch_rate:
	moveq	#8,d7
	bra	substep
rt_hle_substep_pitch_filter:
	moveq	#9,d7
	bra	substep
rt_hle_substep_fall:
	moveq	#10,d7
	bra	substep
rt_hle_substep_spring:
	moveq	#11,d7
	bra	substep
rt_hle_substep_dash:
	moveq	#12,d7
	bra	substep
rt_hle_substep_keys:
	moveq	#13,d7
	bra	substep
rt_hle_substep_wheel:
	moveq	#14,d7
	bra	substep
rt_hle_substep_scenery:
	moveq	#15,d7
	bra	substep
rt_hle_substep_near:
	moveq	#16,d7
substep:
	tst.b	port_substep
	beq.s	.run
	movem.l	d0-d6/a0-a5,-(a7)
	bsr	save_regs
	move.l	d7,-(a7)
	jsr	port_substep_hook
	addq.l	#4,a7
	move.l	d0,d7
	movem.l	(a7)+,d0-d6/a0-a5
	movem.w	rt_r,d0-d3
	tst.l	d7
	rts
.run:	cmp.w	d7,d7
	rts

; The tick delay (annotations/hle.csv tick_delay, src/port/port_delay.c): with
; port_delay_native the guest registers saved into rt_r, port_tick_delay() waits and sets rt_r's
; AX, CX, DX and BX as the original's range leaves them; they are loaded back (sign-extended,
; as load_regs does) and NE skips the range. Without it: EQ, the original's polls.
rt_hle_tick_delay:
	tst.b	port_delay_native
	beq.s	.run
	movem.l	d0-d6/a0-a5,-(a7)
	bsr	save_regs
	jsr	port_tick_delay
	movem.l	(a7)+,d0-d6/a0-a5
	movem.w	rt_r,d0-d3
	moveq	#1,d7
.run:	rts
	endm
