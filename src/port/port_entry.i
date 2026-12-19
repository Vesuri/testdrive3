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
	xdef	port_delay_native
	xdef	rt_hle_menu_spin
	xdef	rt_hle_menu_blink
	xdef	rt_hle_menu_entry
	xdef	port_menu_spin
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
	xdef	rt_hle_projection
	xdef	port_proj_native
	xdef	port_projs
	xdef	rt_hle_span_fill
	xdef	port_span_native
	xdef	port_spans
	xdef	rt_hle_pair_search
	xdef	port_pair_native
	xdef	port_pairs
	xdef	rt_hle_sfx_start
	xdef	port_sfx_id
	xdef	port_sfx_starts
	xref	load_segment
	ifd	TD3_SYNC
	xdef	port_sort_plant
	xdef	port_proj_plant
	xdef	port_span_plant
	xdef	port_pair_plant
	endif
	endm
PORT_HLE_XREF	macro
	xref	rt_fields
	xref	port_substep
	xref	port_substep_cap
	ifnd TD3_SYNC
	xref	port_substep_frame_pending
	xref	port_substep_finish_frame
	endif
	xref	port_substep_skip
	xref	port_substep_omit
	xref	smc_lo
	xref	smc_hi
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
; Skip the add of 2 at 01EE:1727 when the angle is set at the start of the draw (menu_frame).
; The next guest instruction overwrites the add's flags.
rt_hle_menu_spin:
	tst.b	port_menu_spin
	rts
; The select screen entered (annotations/hle.csv menu_entry, 01EE:1708, once before its loop):
; start the turn's field clock here. The guest store then runs.
rt_hle_menu_entry:
	tst.b	port_menu_spin
	beq.s	.run
	move.l	rt_fields,port_menu_last_field
	moveq	#0,d7
.run:	rts
; The selection box's blink by time (annotations/hle.csv menu_blink): the loop's colour by the
; pass count's parity (01EE:172C-1738: DS:BCED even 0Fh, odd 07h) taken from the ticks instead,
; DS:00A0 / 29 even 0Fh, odd 07h, a change each 29 ticks; the
; box's rows converted only when its colour changes. AX holds the colour at 01EE:173B. With
; port_menu_spin 0 (the host image) the test runs.
rt_hle_menu_blink:
	tst.b	port_menu_spin
	beq.s	.run
	move.l	d1,-(a7)
	moveq	#0,d1
	move.w	($7ffe-$a0,a3),d1	; DS:00A0, the ticks
	divu.w	#29,d1
	move.w	#$0f,d0
	btst	#0,d1
	beq.s	.even
	moveq	#7,d1
	move.w	d1,d0
.even:	move.l	(a7)+,d1
	moveq	#1,d7
.run:	rts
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
rt_hle_frame_cap:
	ifnd TD3_SYNC
	ifnd TD3_PLANT_FRAME_AT_HEAD
	; Publish once, before the guest spins on its clock.
	tst.b	port_substep_frame_pending
	beq.s	.wait
	movem.l	d0-d1/a0-a1,-(a7)	; guest values in caller-saved registers
	jsr	port_substep_finish_frame
	movem.l	(a7)+,d0-d1/a0-a1
.wait:
	endif
	endif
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
	bhs.s	.eq
	moveq	#5,d0
	bra.s	.eq
.cap:	cmp.w	d7,d0
	bhs.s	.eq
.below:	clr.w	d0
.eq:	ori.b	#4,ccr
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
; The projection (annotations/hle.csv projection, 0E0A:384C-3897, open work 3e): native with
; port_proj_native. For each of the n points ([BA8Eh]) at SI = 0, 2, ..: the offsets
; |[3138h+SI] - [9457h]| and |[3DB8h+SI] - [9459h]| (their signs and which is larger an octant in
; DI 0-14), the smaller over the larger an angle (a divide, its quotient's top 9 bits; 1FFh when
; equal), from the code segment's tables at 11F5h and [B753h+DI] the heading [4A38h+SI] (plus
; [B763h+DI], less [944Eh]); the larger over a table at 0FF5h (indexed by the angle's word / 16)
; the depth [6FB8h+SI], [6338h+SI] the depth plus |[24B8h+SI] - [9454h]|, and 8000h into
; [56B8h+SI] and [7C38h+SI]. Leaves SI 2n and AX, BX, CX, DX, DI as the last point leaves them
; (n 0: AX and SI 0, the rest as they were). The loop writes only those five lists and reads
; none of them, so a decline after some points (a divide that would fault, as the original's
; would at the same point) runs the original over all of them again with the same result.
; Declined (EQ) when DS is VRAM (the writes marked) or n is above 600h.
rt_hle_projection:
	tst.b	port_proj_native
	beq	.pj_run
	cmpi.w	#$a000,G_DS(a6)
	beq	.pj_run
	lea	$7ffe(a3),a0		; DS:o's word at a0 - o
	movea.l	a0,a4
	suba.l	#$ba8e,a4
	moveq	#0,d6
	move.w	(a4),d6			; n
	bne.s	.pj_some
	moveq	#0,d0			; AX = n * 2
	suba.l	a4,a4			; SI
	bra	.pj_done
.pj_some:
	cmpi.w	#$600,d6
	bhi	.pj_run
	movem.l	d4-d5/a1-a3,-(a7)
	lea	-32(a7),a7
	movea.l	a7,a2
	movea.l	a0,a4
	suba.l	#$b763,a4		; [B763h+DI] at 0(a7), [B753h+DI] at 16(a7)
	moveq	#7,d7
.pj_t1:	move.w	(a4),(a2)+
	subq.l	#2,a4
	dbra	d7,.pj_t1
	movea.l	a0,a4
	suba.l	#$b753,a4
	moveq	#7,d7
.pj_t2:	move.w	(a4),(a2)+
	subq.l	#2,a4
	dbra	d7,.pj_t2
	movea.l	a0,a4
	suba.l	#$9457,a4
	movea.w	(a4),a2			; [9457h]
	movea.l	a0,a4
	suba.l	#$9459,a4
	movea.w	(a4),a3			; [9459h]
	movea.l	a0,a4
	suba.l	#$9454,a4
	move.w	(a4),d7			; [9454h]
	movea.l	a0,a4
	suba.l	#$944e,a4
	move.w	(a4),d5			; [944Eh]
	move.l	load_segment,d0
	addi.l	#$e0a,d0
	lsl.l	#4,d0
	movea.l	a6,a1
	suba.l	d0,a1
	subq.l	#1,a1			; CS:o's word at a1 - o
	movea.l	a0,a5			; point SI's lists at -list(a5)
	move.w	d6,-(a7)		; n, for SI at the end
.pj_loop:
	moveq	#0,d3			; the octant
	move.w	-$3138(a5),d2
	sub.w	a2,d2
	bpl.s	.pj_x
	neg.w	d2
	moveq	#6,d3
.pj_x:	move.w	-$3db8(a5),d1
	sub.w	a3,d1
	bpl.s	.pj_y
	neg.w	d1
	eori.w	#2,d3
.pj_y:	cmp.w	d1,d2
	bcs.s	.pj_lt
	bne.s	.pj_gt
	move.w	#$1ff,d0		; equal: the angle 1FFh
	bra.s	.pj_ang
.pj_gt:	exg	d1,d2
	eori.w	#8,d3
.pj_lt:	moveq	#0,d0			; the smaller over the larger (never 0, never past)
	move.w	d2,d0
	swap	d0
	divu.w	d1,d0
	lsr.w	#7,d0			; its top 9 bits
.pj_ang:
	exg	d1,d2			; DX the larger
	move.w	2(a7,d3.w),d1		; CX = [B763h+DI] (the n word above the tables)
	moveq	#0,d4
	move.w	d0,d4
	add.w	d4,d4
	addi.w	#$11f5,d4		; BX: the angle's word
	move.w	18(a7,d3.w),d3
	add.w	d4,d3			; DI = [B753h+DI] + BX
	andi.l	#$ffff,d3
	movea.l	a1,a4
	suba.l	d4,a4
	move.w	(a4),d4			; BX = CS:[BX]
	movea.l	a1,a4
	suba.l	d3,a4
	add.w	(a4),d1			; CX += CS:[DI]
	sub.w	d5,d1
	move.w	d1,-$4a38(a5)
	moveq	#0,d0
	move.w	d4,d0
	lsr.w	#4,d0
	addi.w	#$ff5,d0
	movea.l	a1,a4
	suba.l	d0,a4
	move.w	(a4),d4			; BX = CS:[BX / 16 + 0FF5h]
	cmp.w	d4,d2			; the original's divide would fault (0, or DX not below)
	bcc.s	.pj_fault
	moveq	#0,d0
	move.w	d2,d0
	swap	d0
	divu.w	d4,d0			; AX = DX:0 / BX
	move.w	d0,-$6fb8(a5)
	move.w	-$24b8(a5),d2
	sub.w	d7,d2
	bpl.s	.pj_z
	neg.w	d2
.pj_z:	add.w	d0,d2
	move.w	d2,-$6338(a5)
	ifd	TD3_SYNC
	tst.b	port_proj_plant		; the native check's plant (tools/native_check.py)
	bne.s	.pj_planted
	endif
	move.w	#$8000,-$56b8(a5)
.pj_planted:
	move.w	#$8000,-$7c38(a5)
	subq.l	#2,a5
	subq.w	#1,d6
	bne	.pj_loop
	moveq	#0,d6
	move.w	(a7)+,d6
	add.w	d6,d6			; SI = n * 2
	movea.l	d3,a0			; DI
	move.w	d4,d3			; BX
	ext.l	d3
	lea	32(a7),a7
	movem.l	(a7)+,d4-d5/a1-a3
	movea.w	d6,a4
	movea.w	a0,a5
	ext.l	d1
	ext.l	d2
.pj_done:
	ext.l	d0
	addq.l	#1,port_projs
	moveq	#1,d7			; NE: the range skipped
	rts
.pj_fault:
	addq.l	#2,a7
	lea	32(a7),a7
	movem.l	(a7)+,d4-d5/a1-a3
.pj_run:
	cmp.w	d7,d7			; EQ: the original
	rts
; An effect started (annotations/hle.csv sfx_start, 0C15:11D4 after the driver's start at
; 1AA1:0DBD): BX the effect, AL its OPL channel (FFh: none). port_sfx_id[channel] takes the
; effect and port_sfx_starts[channel] counts the starts, for the Test Drive II sample player
; (td2_paula.c), as Secret Weapons of the Luftwaffe's rt_sfx_id and rt_sfx_starts. Always EQ.
rt_hle_sfx_start:
	cmp.b	#9,d0
	bhs.s	.sfx_run
	moveq	#0,d7
	move.b	d0,d7
	move.l	a0,-(a7)
	lea	port_sfx_id,a0
	move.b	d3,(a0,d7.w)
	lea	port_sfx_starts,a0
	addq.b	#1,(a0,d7.w)
	movea.l	(a7)+,a0
.sfx_run:
	cmp.w	d7,d7
	rts
	section	.data,data
port_sfx_id:
	dcb.b	9,$ff
port_sfx_starts:
	dcb.b	9,0
	even
port_copy_bypass:
	dc.b	1
port_frame_cap:
	dc.b	1
; The tick delay native (port_delay.c): on in the Amiga image, off in the host image (a sync
; build: no tick arrives while a native wait spins, so the original's INT 1Ah polls run).
port_delay_native:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
; The select screen's turn by time (menu_spin): on in the Amiga image, off in the host image.
port_menu_spin:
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
; The select screen's frame end (menu_frame): on in the Amiga image, off in the host image and
; in the plant (TD3_PLANT_MENU_FRAME, amiga/menu_speed.gdb's control).
port_menu_frame:
	ifd	TD3_SYNC
	dc.b	0
	else
	ifd	TD3_PLANT_MENU_FRAME
	dc.b	0
	else
	dc.b	1
	endif
	endif
	even
port_opl_delays:
	dc.l	0
port_start_waits:
	dc.l	0
port_menu_last_field:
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
port_projs:
	dc.l	0
; The projection native (projection): on in the Amiga image, off in the host image (as the sort).
port_proj_native:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	ifd	TD3_SYNC
port_proj_plant:
	dc.b	0
	endif
	even
	section	.text,code
	endm

PORT_HLE_CALL_XDEF	macro
	xdef	rt_hle_frame_site_project
	xdef	rt_hle_frame_site_objects
	xdef	rt_hle_frame_site_between
	xdef	rt_hle_frame_site_background
	xdef	rt_hle_frame_site_cars
	xdef	rt_hle_frame_site_road
	xdef	rt_hle_frame_site_copy
	xdef	rt_hle_frame_drive_exit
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
	xdef	rt_hle_substep_restart
	xdef	rt_hle_substep_grade
	xdef	rt_hle_substep_shake
	xdef	rt_hle_substep_shake_save
	xdef	rt_hle_substep_drive_begin
	xdef	rt_hle_substep_drive_end
	xdef	rt_hle_substep_contact_begin
	xdef	rt_hle_substep_contact_end
	xdef	rt_hle_substep_view_prepare
	xdef	rt_hle_substep_view_restore
	xdef	rt_hle_substep_view_orientation
	xdef	rt_hle_substep_replay_slot
	xdef	rt_hle_replay_dialog_page
	xref	gc_select_graphics_page
	xref	port_substep_cockpit
	xdef	rt_hle_substep_view_player_mesh
	xdef	rt_hle_substep_view_origin
	xdef	rt_hle_sprite_screen_x
	xdef	rt_hle_close_player_wheel
	xref	port_substep_view_active
	xref	port_substep_view_draw
	xref	port_substep_view_mode
	xdef	rt_hle_substep_grip_target
	xdef	rt_hle_substep_grip_state
	xdef	rt_hle_substep_radar_depth
	xdef	rt_hle_substep_slope_target
	xdef	rt_hle_substep_object_positions
	xdef	rt_hle_substep_object_route_begin
	xdef	rt_hle_substep_object_route_end
	xref	port_substep_object_clock
	xref	port_substep_object_borrowed
	xdef	rt_hle_substep_road_end
	xref	port_substep_road_active
	xdef	rt_hle_substep_animation
	xdef	rt_hle_substep_car_draw
	xref	port_substep_car_clock
	xdef	rt_hle_substep_wiper_sweep
	xdef	rt_hle_substep_wiper_draw
	xref	port_substep_wipers
	xref	port_substep_wiper_hold
	xref	port_substep_wiper_undrawn
	xref	port_substep_hook
	xref	port_rem_obj
	xref	port_substep_scaled
	xdef	rt_hle_tick_delay
	xref	port_tick_delay
	xdef	rt_hle_menu_frame
	xdef	port_menu_frame
	xref	rt_video_frame
	endm
; Scale one signed displacement and carry the signed remainder. A numerator
; between -9 and 9 has quotient zero and is already its own remainder.
TD3_SCALE_OBJECT_AXIS	macro
	ext.l	\1
	move.w	\2(a0),d7
	ext.l	d7
	add.l	\1,d7
	cmp.l	#-9,d7
	blt.s	.divide\@
	moveq	#0,\1
	cmp.l	#9,d7
	ble.s	.save\@
.divide\@:
	divs.w	#10,d7
	move.w	d7,\1
	ext.l	\1
	swap	d7
.save\@:
	move.w	d7,\2(a0)
	endm
PORT_HLE_CALL_CODE	macro
; The fixed step's drawing sites (annotations/hle.csv frame_site_*). NE skips drawing while
; another step is owed. The cars' first step still runs the once-per-pass animation.
rt_hle_frame_site_project:
rt_hle_frame_site_objects:
rt_hle_frame_site_between:
rt_hle_frame_site_background:
	tst.b	port_substep_omit
	rts
rt_hle_frame_site_cars:
	cmp.b	#1,port_substep_car_clock
	bne.s	rt_hle_frame_site_project
	rts				; EQ: run the animation even when drawing is skipped
rt_hle_frame_site_road:
	cmp.b	#2,port_substep
	bne.s	rt_hle_frame_site_project
	tst.b	port_substep_omit
	seq	port_substep_road_active
	beq.s	.run
	tst.b	port_substep_wiper_hold
	bne.s	.run
	tst.b	port_substep_wipers
	beq.s	.skip
	moveq	#32,d7			; first step: advance the wipers even without a road draw
	bra.w	substep
.skip:
	moveq	#1,d7
.run:
	rts
rt_hle_frame_site_copy:
	tst.b	port_substep_omit	; the run's last drawing
	sne	d7
	clr.b	port_substep_omit
	tst.b	d7
	rts
rt_hle_frame_drive_exit:
	; Game over can leave before the frame copy. The preview shares the drawing routines.
	ifnd TD3_SYNC
	clr.b	port_substep_frame_pending
	endif
	clr.b	port_substep_view_mode
	clr.b	port_substep_omit	; EQ: run the original instruction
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
	move.b	port_substep,d7
	beq.w	.obj_run
	btst	#7,port_substep_scaled+1
	beq.w	.obj_run
	cmpi.b	#2,d7
	bne.w	.obj_c			; the 25-a-second build: part() by the ticks, through C
	move.l	a0,-(a7)
	move.w	d3,d7
	and.w	#$fffe,d7
	cmp.w	#320,d7
	blo.s	.obj_slot
	; Keep the modulo for offsets outside the ordinary 160 slots.
	and.l	#$ffff,d7
	lsr.w	#1,d7
	divu.w	#160,d7
	swap	d7
	add.w	d7,d7
.obj_slot:
	lea	port_rem_obj,a0
	lea	(a0,d7.w*2),a0
	adda.w	d7,a0			; six bytes per slot, d7 is twice the slot
	TD3_SCALE_OBJECT_AXIS d2,0
	TD3_SCALE_OBJECT_AXIS d1,2
	TD3_SCALE_OBJECT_AXIS d0,4
	movea.l	(a7)+,a0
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
	bra.s	substep
rt_hle_substep_restart:
	moveq	#17,d7
	bra.s	substep
rt_hle_substep_grade:
	moveq	#18,d7
	bra.s	substep
rt_hle_substep_shake:
	moveq	#19,d7
	bra.s	substep
rt_hle_substep_shake_save:
	moveq	#20,d7
	bra.s	substep
rt_hle_substep_drive_begin:
	moveq	#21,d7
	bra.s	substep
rt_hle_substep_drive_end:
	moveq	#22,d7
	bra.s	substep
rt_hle_substep_contact_begin:
	moveq	#23,d7
	bra.s	substep
rt_hle_substep_contact_end:
	moveq	#24,d7
	bra.s	substep
rt_hle_substep_grip_target:
	moveq	#25,d7
	bra.s	substep
rt_hle_substep_grip_state:
	moveq	#26,d7
	bra.s	substep
rt_hle_substep_radar_depth:
	moveq	#27,d7
	bra.s	substep
rt_hle_substep_slope_target:
	moveq	#28,d7
	bra.s	substep
rt_hle_substep_object_positions:
	cmp.b	#1,port_substep_object_clock
	bne.s	object_route_run
	moveq	#29,d7
	bra.s	substep
rt_hle_substep_object_route_begin:
	cmp.b	#2,port_substep_object_clock
	bne.s	object_route_run
	moveq	#30,d7
	bra.s	substep
rt_hle_substep_object_route_end:
	tst.b	port_substep_object_borrowed
	beq.s	object_route_run
	moveq	#31,d7
	bra.s	substep
object_route_run:
	cmp.w	d7,d7
	rts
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

rt_hle_substep_view_prepare:
	tst.b	port_substep_view_active
	beq.s	.run
	moveq	#33,d7
	bra.s	substep
.run:
	rts
rt_hle_substep_view_restore:
	tst.b	port_substep_view_draw
	beq.s	.run
	moveq	#34,d7
	bra.s	substep
.run:
	rts
rt_hle_substep_view_orientation:
	tst.b	port_substep_view_draw
	beq.s	.run
	moveq	#35,d7
	bra.s	substep
.run:
	rts
rt_hle_substep_replay_slot:
	tst.b	port_substep_view_active
	beq.s	.run
	moveq	#36,d7
	bra.s	substep
.run:
	rts

rt_hle_substep_view_player_mesh:
	tst.b	port_substep_view_active
	beq.s	.original
	tst.w	d3			; BX is zero for the player
	bne.s	.other_car
	moveq	#38,d7
	bra.w	substep
.other_car:
	cmp.w	d7,d7
.original:
	rts

rt_hle_substep_view_origin:
	tst.b	port_substep_view_draw
	beq.s	.original
	moveq	#37,d7
	bra.w	substep
.original:
	rts

rt_hle_sprite_screen_x:
	lsr.w	#5,d2
	moveq	#1,d7			; NE: DX is the pixel column
	rts

rt_hle_replay_dialog_page:
	cmp.b	#2,port_substep
	bne.s	.original
	tst.b	port_substep_cockpit
	beq.s	.original
	tst.b	($7fff-$bcf4,a3)	; the graphics driver's selected page
	beq.s	.original
	movem.l	d0-d3/a0,-(a7)
	clr.w	($7ffe-$009a,a3)	; the driving loop's selected page
	addq.w	#2,d4
	clr.w	-1(a2,d4.w)		; 16E8:0003 argument: visible page zero
	jsr	gc_select_graphics_page
	subq.w	#2,d4
	movem.l	(a7)+,d0-d3/a0
.original:
	cmp.w	d7,d7			; run sub dx,dx before the dialog clear
	rts

rt_hle_close_player_wheel:
	tst.b	port_substep_road_active
	beq.s	.original
	moveq	#39,d7
	bra.w	substep
.original:
	rts

rt_hle_substep_road_end:
	sf	port_substep_road_active
	cmp.w	d7,d7
	rts

rt_hle_substep_animation:
	cmp.b	#2,port_substep_car_clock
	seq	d7
	tst.b	d7			; NE: keep the phase from this pass's first step
	rts
rt_hle_substep_car_draw:
	tst.b	port_substep_omit	; NE: clocks updated, return without drawing
	rts

rt_hle_substep_wiper_sweep:
	tst.b	port_substep_road_active
	beq.s	.run
	tst.b	port_substep_wiper_hold
.run:
	rts
rt_hle_substep_wiper_draw:
	tst.b	port_substep_wiper_undrawn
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

; The select screen's frame end (annotations/hle.csv menu_frame): at its loop's head (01EE:170D)
; the last pass's car view and selection box are drawn, so the runtime presents them once
; (rt_video_frame), as the drive does (port_substep.c); without it every driver return
; published a present, and each converted the rows changed since its own buffer's last
; conversion, the car view twice a frame. Then sample the angle for the new draw, after any
; wait or conversion for the last frame. Set both the target and the rendered yaw so the
; world's eight-unit turn at 0E0A:5365 cannot overshoot the angle in the preview.
rt_hle_menu_frame:
	tst.b	port_menu_frame
	beq.s	.angle
	movem.l	d0-d6/a0-a5,-(a7)
	bsr	save_regs
	jsr	rt_video_frame
	movem.l	(a7)+,d0-d6/a0-a5
	moveq	#0,d7
.angle:
	tst.b	port_menu_spin
	beq.s	.run
	cmp.w	#$80,($7ffe-$e55c,a3)	; update only if the guest compare will enter the draw
	bge.s	.compare
	move.l	rt_fields,d7
	sub.l	port_menu_last_field,d7
	add.l	d7,port_menu_last_field
	add.b	($7fff-$a92f,a3),d7
	move.b	d7,($7fff-$a92f,a3)	; target yaw, DS:A92F
	move.b	d7,($7fff-$a930,a3)	; rendered yaw, DS:A930
.compare:
	moveq	#0,d7			; run the guest compare
.run:	rts

; The span fill (annotations/hle.csv span_fill, open work 3c), native: a polygon's rows from
; y = [BA50h] (BX, doubled for the row table [B887h + 2y]) filled with the pattern [BA65h] (its
; bytes swapped where x and y differ in parity) into the frame buffer ES = [9086h] between the
; left edge SI - 20h and the right edge BP + 20h (32nds of a pixel), each row the edges less
; [BA67h] and [BA69h], [BA75h] rows, the count cut at the bottom [BA45h] ([BA77h] cleared) and
; the rows above the top stepped over; then, while [BA77h] holds a second part's rows, its edges
; from [BA7Bh]/[BA7Fh] and [BA7Dh]/[BA81h] by [BA63h]'s bits. A row is cut at the screen's
; edges, the immediates the game writes into its own code (0E0A:411Fh, 4125h, 412Ah, 4133h,
; 413Ch: 2800h, A800h, 27E0h, 2800h, 27E0h as loaded, 2000h wide in the drive's view, MEASURED),
; read once a call; its count halved gives the words, an odd one or a count of 0 a byte after
; them (the original's REP STOSW then STOSB), stored down the reversed guest RAM eight longs a
; pass from a long boundary. AX, BX, CX, DX, SI, DI and BP and the words the range updates are
; left as the original's 0E0A:40D4-418F leaves them. EQ (the original runs) when the buffer's
; segment reaches VRAM or the program's code, when it meets the variables read here, or when a
; row could take the OR fill ([BA4Eh] no more than the high byte of 2 * [BA45h]): decided
; before any store. Off in the host image (port_span_native 0: its sync build takes interrupts at
; the range's poll points); tools/native_check.py turns it on call by call.
rt_hle_span_fill:
	tst.b	port_span_native
	beq	.sf_run
	moveq	#0,d7
	move.w	($7ffe-$9086,a3),d7	; ES
	cmpi.w	#$9000,d7
	bhi	.sf_run			; the segment reaching A0000h
	lsl.l	#4,d7
	cmp.l	smc_hi,d7
	bhi.s	.sf_c1
	move.l	d7,d6
	addi.l	#$ffff,d6
	cmp.l	smc_lo,d6
	bcc	.sf_run
.sf_c1:	moveq	#0,d6
	move.w	G_DS(a6),d6
	lsl.l	#4,d6
	addi.l	#$c000,d6
	cmp.l	d6,d7
	bhi.s	.sf_c2			; the buffer above DS:C000h
	subi.l	#$c000-$9000,d6
	sub.l	d7,d6
	cmpi.l	#$ffff,d6
	ble	.sf_run			; it reaches DS:9000h-BFFFh
.sf_c2:	move.w	($7ffe-$ba45,a3),d6
	bmi	.sf_run
	add.w	d6,d6
	lsr.w	#8,d6
	cmp.b	($7fff-$ba4e,a3),d6
	bcc	.sf_run			; a row's 2y could match [BA4Eh]: the OR fill
	movem.l	d4/a1-a2,-(a7)
	lea	-20(a7),a7
	movea.l	a6,a1
	suba.l	d7,a1
	addq.l	#1,a1			; above ES:di's byte at a1 - di
	move.l	load_segment,d7
	addi.l	#$e0a,d7
	lsl.l	#4,d7
	movea.l	a6,a0
	suba.l	d7,a0
	subq.l	#1,a0			; CS:o's word at a0 - o
	move.w	(-$411f,a0),(a7)	; the right edge
	move.w	(-$4125,a0),2(a7)	; past it, the row left out
	move.w	(-$412a,a0),4(a7)	; the last x
	move.w	(-$4133,a0),6(a7)	; the width
	move.w	(-$413c,a0),8(a7)	; the last x again
	move.w	d5,d6
	eori.w	#$7fff,d6
	addi.w	#$20,d6			; BP + 20h, plain
	lea	(-$20,a4),a4		; SI - 20h
	move.w	($7ffe-$ba50,a3),d3
	move.w	#$ffe0,d2
.sf_top:
	tst.w	d3
	bmi	.sf_neg
.sf_chk:
	cmp.w	($7ffe-$ba45,a3),d3
	bcc	.sf_exit
	move.w	d3,d0
	add.w	($7ffe-$ba75,a3),d0
	sub.w	($7ffe-$ba45,a3),d0
	bmi.s	.sf_nocut
	clr.w	($7ffe-$ba77,a3)
	sub.w	d0,($7ffe-$ba75,a3)
.sf_nocut:
	add.w	d3,d3
	move.w	($7ffe-$ba67,a3),10(a7)
	move.w	($7ffe-$ba69,a3),12(a7)
	move.w	($7ffe-$ba75,a3),14(a7)
	move.w	($7ffe-$ba65,a3),d5	; the pattern
	moveq	#0,d7
	move.w	d3,d7
	movea.l	a3,a2
	suba.l	d7,a2
	lea	($7ffe-$b887+2,a2),a2	; row bx's [B887h+bx] at -(a2)
.sf_row:
	move.w	a4,d0
	and.w	d2,d0
	move.w	d6,d1
	and.w	d2,d1
	cmp.w	(a7),d1
	bls.s	.sf_sub
	cmp.w	2(a7),d1
	bhi	.sf_skip
	cmp.w	4(a7),d0
	bls.s	.sf_wid
	cmp.w	d1,d0
	bls	.sf_skip
.sf_wid:
	move.w	6(a7),d1
.sf_sub:
	sub.w	d0,d1
	bpl.s	.sf_pos
	moveq	#0,d1
.sf_pos:
	cmp.w	8(a7),d0
	bls.s	.sf_conv
	cmpi.w	#$8000,d0
	bls	.sf_skip
	add.w	d0,d1
	bmi	.sf_skip
	moveq	#0,d0
.sf_conv:				; pixels as the original converts them
	lsl.w	#2,d0
	rol.w	#1,d0
	rol.w	#8,d0
	lsl.w	#2,d1
	rol.w	#1,d1
	rol.w	#8,d1
	moveq	#0,d7
	move.w	-(a2),d7
	add.w	d0,d7			; DI
	movea.l	a1,a0
	suba.l	d7,a0			; above its byte
	add.b	d0,d0
	eor.b	d3,d0
	btst	#1,d0
	bne.s	.sf_nosw
	move.w	d5,d0
	rol.w	#8,d0
	bra.s	.sf_pat
.sf_nosw:
	move.w	d5,d0
.sf_pat:
	cmpi.w	#2,d1
	bcs	.sf_tiny
	movea.l	d7,a5
	adda.w	d1,a5			; DI past the row
	cmpa.l	#$10000,a5
	bhi	.sf_wrap
	btst	#0,d1
	beq.s	.sf_even
	ifd	TD3_SYNC
	tst.b	port_span_plant
	bne.s	.sf_even
	endif
	move.w	d1,d4
	neg.w	d4
	move.b	d0,(a0,d4.w)		; the odd byte after the words
.sf_even:
	lsr.w	#1,d1			; words
	move.l	a0,d4
	btst	#1,d4
	beq.s	.sf_al
	move.w	d0,-(a0)
	subq.w	#1,d1
.sf_al:	move.w	d0,d4
	swap	d0
	move.w	d4,d0
	lsr.w	#1,d1			; longs, C the odd word
	scs	d7
	moveq	#7,d4
	and.w	d1,d4
	lsr.w	#3,d1
	neg.w	d4
	jmp	.sf_e8(pc,d4.w*2)
.sf_t8:	move.l	d0,-(a0)
	move.l	d0,-(a0)
	move.l	d0,-(a0)
	move.l	d0,-(a0)
	move.l	d0,-(a0)
	move.l	d0,-(a0)
	move.l	d0,-(a0)
	move.l	d0,-(a0)
.sf_e8:	dbra	d1,.sf_t8
	tst.b	d7
	beq.s	.sf_rowend
	move.w	d0,-(a0)
.sf_rowend:
	moveq	#0,d1
.sf_next:
	addq.w	#2,d3
	suba.w	10(a7),a4
	sub.w	12(a7),d6
	subq.w	#1,14(a7)
	bne	.sf_row
	lsr.w	#1,d3
	clr.w	($7ffe-$ba75,a3)
.sf_end:
	tst.w	($7ffe-$ba77,a3)
	beq	.sf_exit
	move.w	($7ffe-$ba77,a3),d7	; the next part
	move.w	($7ffe-$ba79,a3),($7ffe-$ba77,a3)
	move.w	($7ffe-$ba75,a3),d0
	move.w	d7,($7ffe-$ba75,a3)
	clr.w	($7ffe-$ba79,a3)
	move.b	($7fff-$ba63,a3),d7
	move.b	($7fff-$ba64,a3),($7fff-$ba63,a3)
	move.b	d7,d0
	btst	#0,d0
	beq.s	.sf_s2
	move.w	($7ffe-$ba7b,a3),d7
	move.w	($7ffe-$ba7f,a3),($7ffe-$ba7b,a3)
	movea.w	d7,a4
	lea	(-$20,a4),a4
	move.w	($7ffe-$9416,a3),d1
	move.w	($7ffe-$ba71,a3),($7ffe-$9416,a3)
	move.w	d1,($7ffe-$ba67,a3)
	suba.w	d1,a4
.sf_s2:	btst	#1,d0
	beq	.sf_top
	move.w	($7ffe-$ba7d,a3),d6
	move.w	($7ffe-$ba81,a3),($7ffe-$ba7d,a3)
	addi.w	#$20,d6
	move.w	($7ffe-$9418,a3),d1
	move.w	($7ffe-$ba73,a3),($7ffe-$9418,a3)
	move.w	d1,($7ffe-$ba69,a3)
	sub.w	d1,d6
	bra	.sf_top
.sf_skip:
	subq.l	#2,a2
	bra	.sf_next
.sf_tiny:				; a count of 0 or 1: one byte
	move.b	d0,-1(a0)
	addq.w	#1,d7
	movea.l	d7,a5
	moveq	#0,d1
	bra	.sf_next
.sf_wrap:				; past the segment's end: byte by byte, DI wrapping
	move.w	d0,16(a7)
	move.w	d1,d4
	subq.w	#1,d4
.sf_wl:	movea.l	a1,a0
	suba.l	d7,a0
	move.b	d0,-1(a0)
	rol.w	#8,d0
	addq.w	#1,d7
	dbra	d4,.sf_wl
	move.w	16(a7),d0
	movea.l	d7,a5
	moveq	#0,d1
	bra	.sf_next
.sf_neg:				; rows above the top stepped over
	move.w	d3,d1
	neg.w	d1			; CX
	moveq	#0,d3
	move.w	($7ffe-$ba67,a3),d0
	move.w	($7ffe-$ba69,a3),d7
	movea.w	d7,a5			; DI
	sub.w	d1,($7ffe-$ba75,a3)
	beq.s	.sf_nend
	bpl.s	.sf_npos
.sf_nend:				; the part ends above it
	move.w	($7ffe-$ba75,a3),d3
	add.w	d3,d1
	bsr	.sf_steps
	bra	.sf_end
.sf_npos:
	bsr	.sf_steps
	bra	.sf_chk
.sf_steps:				; CX steps (one for 0 or 1), CX 0
	move.w	d1,d4
	lsr.w	#1,d4
	bne.s	.sf_k
	moveq	#1,d1
.sf_k:	move.w	d1,d4
	mulu.w	d0,d4
	suba.w	d4,a4
	mulu.w	d7,d1
	sub.w	d1,d6
	moveq	#0,d1
	rts
.sf_exit:
	move.w	d6,d5
	eori.w	#$7fff,d5		; BP
	lea	20(a7),a7
	movem.l	(a7)+,d4/a1-a2
	addq.l	#1,port_spans
	moveq	#1,d7			; NE: the range skipped
	rts
.sf_run:
	cmp.w	d7,d7			; EQ: the original
	rts
	section	.data,data
port_spans:
	dc.l	0
; The span fill native (span_fill): on in the Amiga image, off in the host image (as the sort).
port_span_native:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	ifd	TD3_SYNC
port_span_plant:
	dc.b	0
	endif
	even
	section	.text,code
; The near pair search (annotations/hle.csv pair_search, open work 3g), native: the objects'
; collision pass 0E0A:59D3 walks every pair; for object BX it looks down SI = BX - 2, BX - 4, ...
; for one near it: SI 0, or [B32Fh+SI] set, and |[A56Fh+SI] - [A56Fh+BX]|, |[A6AFh+SI] -
; [A6AFh+BX]| and |[A7EFh+SI] / 8 - [A7EFh+BX] / 8| each below [9587h] (unsigned, the difference's
; sign by its 16-bit result as the original's JNS/NEG); about 2.8% of the scripted drive. From
; 0E0A:5A2D: NE at the first near one (0E0A:5A8B: SI, AX, CX, DX as the original's 0E0A:5A38
; loads them, DI the last difference); when SI would go below 0, EQ with the registers as the
; original's last step leaves them, so its own SUB SI,2 leaves the loop. Off in the host image
; (port_pair_native 0, as the sort).
rt_hle_pair_search:
	tst.b	port_pair_native
	beq	.ps_run
	move.w	a4,d7
	subq.w	#2,d7
	bmi	.ps_run			; the original's own exit
	moveq	#0,d6
	move.w	d3,d6
	lea	($7ffe-$a56f,a3),a0
	suba.l	d6,a0			; BX's [A56Fh+BX] at (a0)
	move.w	(a0),d0			; AX
	move.w	(-$140,a0),d1		; CX: [A6AFh+BX]
	move.w	(-$280,a0),d2		; DX: [A7EFh+BX] / 8
	lsr.w	#3,d2
	moveq	#0,d6
	move.w	d7,d6
	lea	($7ffe-$a56f,a3),a0
	suba.l	d6,a0			; SI's at (a0), the next SI's at 2(a0)
.ps_loop:
	tst.w	d7
	beq.s	.ps_zero
	tst.w	(-($b32f-$a56f),a0)	; [B32Fh+SI]
	beq.s	.ps_next
.ps_zero:
	move.w	(a0),d6
	sub.w	d0,d6
	bpl.s	.ps_x
	neg.w	d6
.ps_x:	cmp.w	($7ffe-$9587,a3),d6
	bcc.s	.ps_far
	move.w	(-$140,a0),d6
	sub.w	d1,d6
	bpl.s	.ps_z
	neg.w	d6
.ps_z:	cmp.w	($7ffe-$9587,a3),d6
	bcc.s	.ps_far
	move.w	(-$280,a0),d6
	lsr.w	#3,d6
	sub.w	d2,d6
	bpl.s	.ps_y
	neg.w	d6
.ps_y:	cmp.w	($7ffe-$9587,a3),d6
	bcc.s	.ps_far
	ifd	TD3_SYNC
	tst.b	port_pair_plant
	bne.s	.ps_far
	endif
	movea.w	d7,a4			; SI
	movea.w	d6,a5			; DI
	addq.l	#1,port_pairs
	moveq	#1,d7			; NE: on at 0E0A:5A8B
	rts
.ps_far:
	movea.w	d6,a5			; DI, the difference that failed
.ps_next:
	addq.l	#2,a0
	subq.w	#2,d7
	bpl.s	.ps_loop
	addq.w	#2,d7
	movea.w	d7,a4			; SI, its SUB SI,2 then below 0
	addq.l	#1,port_pairs
.ps_run:
	cmp.w	d7,d7			; EQ: the original from 0E0A:5A2D
	rts
	section	.data,data
port_pairs:
	dc.l	0
; The pair search native (pair_search): on in the Amiga image, off in the host image (as the sort).
port_pair_native:
	ifd	TD3_SYNC
	dc.b	0
	else
	dc.b	1
	endif
	ifd	TD3_SYNC
port_pair_plant:
	dc.b	0
	endif
	even
	section	.text,code
	endm
