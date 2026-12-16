/* Test Drive III's src/port/port_config.h (src/runtime/PORT.md): the names, the reference
 * machine at the program's real entry, the options of this game's profile and its tuning.
 *
 * MEASURED values come from the reference (make port-check reruns the entry snapshot at
 * fixed 1,800 cycles with the BIOS ticks pinned and checks every one; make dos-probe for
 * the drive answers). The profile: one EXEPACK MZ launched through LOADFIX, conventional
 * memory only, its own IRQ0 (145.65 Hz, chaining the BIOS every 8th tick) and INT 09h,
 * chained mode 13h built in conventional memory and copied to A000h, the AdLib with its
 * status port polled, the gameport counted with IF set. No EMS, mouse, pointer, Sound
 * Blaster DSP, BIOS keyboard or console reads (docs/source-inventory.md). */
#ifndef PORT_CONFIG_H
#define PORT_CONFIG_H

#include <stdint.h>

/* Build variants: the Makefiles define TD3_SYNC (host lockstep, replay, bench; the
 * translator's SYNC_SYMBOL) and TD3_REPLAY (the diagnostic replay image). */
#ifdef TD3_SYNC
#define RT_SYNC 1
#endif
#ifdef TD3_REPLAY
#define RT_REPLAY 1
#endif

/* -- names: the reference launch, C:\TD3\TD3.EXE (tools/dos install) -- */
#define RT_PORT_TAG "TD3"
#define RT_PORT_EXE "TD3.EXE"
#define RT_PORT_DIR "TD3"
#define RT_PORT_MCB_NAME "TD3\0\0\0\0\0"

/* -- sizes -- */
#define RT_GUEST_BYTES 0x110000u   /* 1 MiB + HMA (A20 on) */
#define RT_EMS 0                   /* no INT 67h call on the reference (MEASURED) */

/* -- the reference machine at the real entry 1913:001C (MEASURED, make port-check) -- */
#define RT_ENV_SEG 0x1001          /* the environment MCB at 1000h: LOADFIX's blocks below */
#define RT_ENV_PARAS 0x49
#define RT_TOP_SEG 0x9fff
#define RT_UMB_MCB_OWNER 0x0008    /* DOSBox-X's link MCB at 9FFF:0 ('M', 0008h, 2C00h paragraphs, "SC"): */
#define RT_UMB_MCB_PARAS 0x2c00    /* MEASURED in the host reference's snapshots (ram.bin 9FFF0h) */
#define RT_UMB_MCB_NAME "SC      "
#define RT_PARENT_PSP 0x0814       /* LOADFIX (the reference runs loadfix -a td3) */
#define RT_PSP_HANDLER_SEG 0x0701  /* COMMAND.COM: PSP INT 23h/24h, not the parent's */
#define RT_PSP_INT22_SEG 0xf000
#define RT_PSP_INT22_OFF 0xdac8
#define RT_PSP_INT23_OFF 0x0128
#define RT_PSP_INT24_OFF 0x0110
#define RT_PSP_SAVED_SP 0x01e8
#define RT_PSP_SAVED_SS 0x0814
#define RT_EXEC_BP 0x091c
#define RT_EXEC_FLAGS 0x7206       /* at the real entry, after the EXEPACK stub */
#define RT_DOS_SDA 0x0a30u         /* DTA 104B:0080, PSP 104B, drive C: at +16h */
#define RT_MEDIA_SEG 0x0410        /* make dos-probe: AH=1Bh's DS:BX, F8h */
#define RT_MEDIA_OFF 0x0059
#define RT_MEDIA_BYTE 0xf8
#define RT_DRIVE_CLUSTER_SECTORS 0x0040  /* make dos-probe (the game never asks) */
#define RT_DRIVE_SECTOR_BYTES 0x0200
#define RT_DRIVE_CLUSTERS 0xffff
#define RT_BIOS_INT08_SEG 0xf000   /* the game's chain target, IVT 08h at the entry */
#define RT_BIOS_INT08_OFF 0xfea5
#define RT_BIOS_INT74_SEG 0xf000
#define RT_BIOS_INT74_OFF 0xd000
/* The IRQ handlers' private guest stack (also port_entry.i PORT_IRQ_STACK): B0000h-B7FFFh,
 * the monochrome window, unmapped in the colour modes the game sets (FFh in every capture),
 * backed in guest RAM (DERIVED). */
#define RT_IRQ_SS 0xb000
#define RT_IRQ_SP 0x8000
#define RT_PIC_MASK 0xf8           /* IRQ 0-2 unmasked; the game never writes 21h (MEASURED) */

/* -- options: the profile -- */
#define RT_EXEC_EXEPACK 1          /* TD3.EXE is EXEPACKed: the runtime unpacks it */
#define RT_PIT_UNLATCHED 1         /* the seed mix at 0C850 reads 40h and 42h unlatched */
#define RT_INT02_IRET 0
#define RT_INT20_EXIT 0            /* the C run-time exits by AH=4Ch */
#define RT_DOS_GET_DRIVE 1         /* AH=19h at start */
#define RT_DOS_WRITE_STRING 1      /* AH=09h: the exit's string before AH=4Ch (make quit) */
#define RT_DOS_DISK_FREE 0
#define RT_DOS_MAKE_DIR 0
#define RT_DOS_GET_DIR 1           /* AH=47h at start */
#define RT_DOS_FREE_MEM 1          /* AH=49h */
#define RT_DOS_EMM_DEVICE 0
#define RT_DEV_KBC 1               /* the game's INT 09h reads 60h */
#define RT_IRQ1_GUEST 1            /* its own INT 09h at 0CFE6, no chain to the BIOS */
#define RT_DEV_PORT61 1            /* its acknowledge pulse (20h/30h/A0h/B0h) */
#define RT_DEV_SLAVE_PIC 0
#define RT_PIT_LATCHES 0           /* no latch command (43h written once, 36h) */
#define RT_PIT_LATCH_ANY 0
#define RT_OPL_ADLIB 1             /* the OPL2 at 388h/389h (td3.cfg: Ad Lib) */
#define RT_DEV_OPL_TIMERS 1        /* the status port 388h read */
#define RT_OPL_STATUS_LOW 0x00     /* the reference's OPL3 (sbtype sb16): 388h reads only 00h and C0h (MEASURED, ports.csv) */
#define RT_DEV_DSP 0
#define RT_DEV_GAMEPORT 1
#define RT_GAMEPORT_TICKED 1       /* counted with IF set, a tick drops the sample (make joy) */
/* The frame: the copy of the conventional-memory frame to A000h publishes it (VRAM_MODULES
 * and the annotated frame call). The CRTC start (1749:000D, start = x/4 + y*80) is 0 but in
 * the collision shake (0E0A:0EA0: F0h, 50h, 50h, 0; nonzero on every longer reference drive,
 * MEASURED, ports.csv), presented at once (RT_FRAME_CRTC_START): the shake's steps come in the
 * crash's loop of one-tick delays (078C:0120), where nothing else presents; shown only at the next
 * present, the start back at 0 stayed unshown for 18 of its delays (about 50 fields, until the
 * unflipped fields' present, MEASURED 2026-12-12). The start is written only while the countdown
 * DS:9432 runs, so a drive without a shake presents no more often. */
#define RT_FRAME_MOUSE_POLL 0
#define RT_FRAME_CRTC_START 1
#define RT_FRAME_UNFLIPPED_FIELDS 50   /* TUNING, not yet measured */
#define RT_VIDEO_PLANAR 0          /* chained mode 13h */
#define RT_POINTER_SPRITE 0
#define RT_DEV_VGA 1               /* the CRTC start at 3D4h (word writes 0Ch, 0Dh) */
#define RT_PRESENT_WINDOW 0
#define RT_FRAME_DRAWN 1
#define RT_VIDEO_IO_FLUSH 1
#define RT_VIDEO_QUERIES 1         /* INT 10h AH=1Ah and AH=0Fh at start */
/* The marked rows' changed groups presented from the view, guest memory itself: compared with a
 * shadow in the view's own order, no byte swap and no frame copy (AmigaXDev ff03f55), and
 * converted by the reversed Kalms kernel (src/platform/amiga/DisplayC2P.s); the start still to
 * the platform (RT_CRTC_START_PLATFORM). */
#define RT_PRESENT_PATCH 1
#define RT_PRESENT_PATCH_COMPARE 1
/* The CRTC start to the platform (design "Collision shake"): the frame stays VGA memory from
 * byte 0 and the AGA copper and BPLCON1 show the start (src/platform/amiga/Td3.cpp). */
#define RT_CRTC_START_PLATFORM 1
#define RT_PALETTE_ROWS 1
#define RT_VIDEO_CHAR_READ 0
#define RT_VIDEO_CURSOR_READ 1     /* INT 10h AH=03h at 16D1B on the way out (make quit) */
#define RT_VIDEO_ALT_SELECT 0
#define RT_IRQ_COUNTED 1
#define RT_DSP_OWED 0
#define RT_KEY_DRAIN_GUARD 1        /* keys wait for IRQ 1 to the game's own INT 09h (0CFE6), not the BIOS model */
#define RT_KEY_WAITS 0
#define RT_PUSH_FRAME_SPAN 1
#define RT_INT67_FAST 0
#define RT_EMS_GUARDS 0
#define RT_EMS_V4_CALLS 0
#define RT_OPL_CAPTURE 0
#define RT_DOS_DEVICE_REFS 0       /* no device handle closed on the route (INFERRED) */
#define RT_DOS_STAMP_SP 1
#define RT_DOS_DOT_PATHS 0
#define RT_DOS_READ_WORDS 1
#define RT_DOS_FIND_DIRS 0         /* no AH=4Eh/4Fh */
#define RT_DOS_GAME_DIR 1          /* AH=47h answers the game directory */
#define RT_DOS_RESIZE_JOIN 1
#define RT_DOS_GET_DTA 0
#define RT_DOS_BREAK_FLAG 0
#define RT_COMMAND_TAIL 0          /* launched without arguments */
#define RT_EXEC_WHOLE_PAGES 0      /* the file ends at the header's module length, 1E41Fh (MEASURED) */
#define RT_EXEC_BUFFERED 1
#define RT_BIOS_DATA 1
#define RT_BIOS_CONFIG 0           /* no INT 15h, no ROM read */
#define RT_INT1A_TICKS 1           /* the delay at 16D30 polls INT 1Ah AH=00h (native in the Amiga image) */
#define RT_KEY_DRAIN_FIRST 1
#define RT_IRQ_HOLD 1
#define RT_OVERLAYS_PLINK 0
#define RT_FAR_RETURN_REDIRECT 0
#define RT_VRAM_STRAY_AT 1
#define RT_SHORT_BRANCHES 0
#define RT_DEV_DAC 1               /* 3C8h/3C9h and the status at 3DAh */
#define RT_DEV_EGA 0
#define RT_KEY_READS 0             /* no INT 16h or console read by the game */
#define RT_KEY_INT15 0
#define RT_MOUSE_SET_POSITION 0
#define RT_EMS_MAP_COPY 0
#define RT_STATICS_ALIGNED 1
/* The VGA registers the game writes besides the CRTC start: none (MEASURED), so each
 * write stops. */
#define RT_VGA_SEQ_MEMORY_OK(v) ((void)(v), 0)
#define RT_VGA_GC_MODE_OK(v) ((void)(v), 0)
#define RT_VGA_GC_MISC_OK(v) ((void)(v), 0)
#define RT_VGA_CRTC_MAX_SCAN_OK(v) ((void)(v), 0)
#define RT_VGA_CRTC_UNDERLINE_OK(v) ((void)(v), 0)
#define RT_VGA_CRTC_MODE_OK(v) ((void)(v), 0)

/* -- options added since the runtime's a331ea7 (AmigaXDev de4cd66), from this game's
 * profile: the services and ports MEASURED on the reference (the service log and the port
 * aggregates; source inventory "Devices and services"); a 0 stops on the call or access -- */
#define RT_ASYNC_HANDLER_TABLE 0   /* the translator's async_handler_table is lineage_b only (the IR emitter
                                    * names no irq0_async_handler): the game's one INT 08h handler
                                    * (annotations/irq-handlers.csv), the one the footprint proof covers */
#define RT_BENCH 1
#define RT_DAC_CHANGES 1
#define RT_DAC_READS 0             /* the game never reads 3C7h/3C9h */
#define RT_DAC_WORD_OUT 0          /* byte writes to 3C8h only */
#define RT_DOS_CURRENT_DIR 1       /* AH=47h at start, from C:\TD3; no AH=3Bh */
#define RT_DOS_DIR_ENTRIES 0       /* no AH=4Eh/4Fh */
#define RT_DOS_DRIVE_SDA 1         /* AH=19h */
#define RT_DOS_EMM_HOLDS_SFT 0     /* no EMMXXXX0 open */
#define RT_DOS_EMM_INFO 0
#define RT_DOS_FREE_OWNED 1        /* AH=49h frees its own block: any other stops */
#define RT_DOS_GET_DATE 0          /* no AH=2Ah */
#define RT_DOS_LOAD_OVERLAY 0
#define RT_DOS_RAW_INPUT 0         /* no AH=07h */
#define RT_DOS_SELECT_DRIVE 0      /* no AH=0Eh */
#define RT_DOS_STATUS_FILES 0      /* AH=44h only AL=00h (handles 0-5), never 4407h */
#define RT_DSP_BUSY_ALTERNATE 0    /* no Sound Blaster DSP */
#define RT_DSP_CARD 0
#define RT_EMS_HANDLE_PAGES 0      /* no EMS */
#define RT_EMS_MERGED_ALIASES 0
#define RT_EMS_SAVE_MAP 0
#define RT_GAMEPORT_ABSENT 0       /* the joystick is an input (design "Input") */
#define RT_GUEST_VECTOR_TOP 1      /* the game's handlers (IRQ0 1C70:10E6, INT 09h) lie between its PSP and RT_TOP_SEG */
#define RT_IRQ0_BIOS_TICK 1        /* the handler chains the BIOS tick every eighth IRQ0 */
#define TD3_IRQ0_VECTOR 0x0c1510e6u /* CS relative to load_segment, then IP (annotations/irq-handlers.csv) */
#define TD3_DGROUP_DELTA 0x1bb7u
#define RT_IRQ_POST_RAISES 1
#define RT_KEY_IDLE 0              /* no key wait: RT_KEY_READS is 0 */
#define RT_MOUSE_SCALE 0           /* no mouse */
#define RT_SMC_WINDOW 0            /* the translator's smc_window is lineage_b only (no smc_seg_lo) */
#define RT_VRAM_WINDOW 0           /* the drawn-frame model (RT_FRAME_DRAWN) */

/* -- tuning (not yet measured: set with the host bench) -- */
#define RT_BENCH_FRAME_TICKS 8
#define RT_BENCH_FRAME_SERVICES 4
#define RT_BENCH_POLLS 1000
#define RT_BENCH_SPIN 8
#define RT_BENCH_WATCH 64
#define RT_MOUSE_FRAME_MS 300
#define RT_MOUSE_POINTER_FIELDS 25

/* -- audio (audio/): the sound driver runs once an IRQ0 tick, 1193182 / 8192 Hz (its call
 * 1AA1:03DA in the handler); output samples a tick FM_EFFECT_RATE / that rate -- */
#define FM_EFFECT_TICK_NUM 67878912u
#define FM_EFFECT_TICK_DEN 596591u
#define FM_EFFECT_TAIL_TICKS 30u   /* TUNING */
#define FM_EFFECT_TICK_HZ (1193182.0 / 8192.0)
#define FM_EFFECT_FIXES 1
#define FM_STATICS_ALIGNED 1
#define FM_LOOP_INDEX 1
#define FM_EFFECT_ATTACK_END 1
#define FM_EFFECT_SHORT_FADE 0      /* the example's; no fm_effect caller here (no capture) */
#define FM_RHYTHM 1                 /* the songs strike rhythm-mode drums (BDh bit 5; the smoke's drums gate) */
#define SB_QUEUE 0                 /* no Sound Blaster */
#define FM_LEVEL_SHIFT 6           /* the melodic voices 6 dB lower, under the Test Drive II samples (docs/design.md, Sound) */
#define FM_DRUM_LEVEL_SHIFT 1      /* the rhythm drums 6 dB lower at render, with the melodic voices (docs/design.md, Sound) */
#define FM_RESERVE_SLOTS 0
#ifndef FILE_BUFFER_BYTES
#define FILE_BUFFER_BYTES 16384u
#endif
#define FILE_BUFFER_EOF_STOP 1
#define FILE_BUFFER_RELEASE 1

#endif
