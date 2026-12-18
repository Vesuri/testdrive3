/* Adapted from Ultima Underworld src/platform/amiga/Uw.cpp at be7b027, the sprites from Comanche src/platform/amiga/Comanche.cpp at ac74aca (manifest/references.tsv). */
#include <proto/exec.h>
#include <proto/graphics.h>
#include <exec/execbase.h>
#include <exec/interrupts.h>
#include <exec/memory.h>
#include <graphics/gfx.h>
#include <graphics/gfxbase.h>
#include <hardware/cia.h>
#include <hardware/dmabits.h>
#include <hardware/intbits.h>
extern "C" {
#include "runtime.h"
#include "platform.h"
#include "amiga_platform.h"
#include "fm_paula.h"
}
#include "Td3.h"
#include "DisplayQueue.h"
#include "Input.h"
#include "Audio.h"
#include "AmigaHardware.h"
#include "CopperList.h"
#include "Palette24Bit.h"

extern struct ExecBase* SysBase;
extern struct GfxBase* GfxBase;

#define SCREEN_WIDTH 320
#define SCREEN_HEIGHT 200
#define SCREEN_PLANES 8
// The collision shake (design "Collision shake"): the picture shown from VGA memory byte
// start x 4 as the VGA does, by the copper and BPLCON1. Every plane is fetched one 64-bit
// word earlier (DDFSTRT $18, the moduli -8: 48 bytes a line, 40 on), its pointers at the
// start rounded up to 64 pixels less that word and the rest delayed: one pixel a VGA byte,
// one plane bit a pixel, 40 plane bytes a row. Each plane: PLANE_PAD bytes the start-0 fetch
// reads before the frame (hidden left of the window), the frame, SPARE_ROWS rows of colour 0
// for VGA memory past it (bytes 64000-65535 all 0 at the shake, MEASURED; then colour 0 where
// the VGA wraps to the frame's top rows, owner 2026-12-07), and PLANE_PAD bytes the deepest
// start's last line fetches past them. The table's deepest start is 282h (8 rows, 8 pixels).
#define SPARE_ROWS 9
#define PLANE_PAD 8
#define PLANE_BYTES (PLANE_PAD + SCREEN_WIDTH / 8 * (SCREEN_HEIGHT + SPARE_ROWS) + PLANE_PAD)
#define SCREEN_BYTES (PLANE_BYTES * SCREEN_PLANES)
#define VGA_BYTES 65536u
#define START_BYTES_MAX ((uint32_t)SCREEN_WIDTH * SPARE_ROWS)
static_assert(PLANE_BYTES % 8 == 0 && PLANE_PAD % 8 == 0, "FMODE 3 fetches planes on 8-byte boundaries");
// The CRTC start in VGA memory bytes (plat_crtc_start), shown from the next present on.
static uint32_t startBytes;
static void showStartIn(uint32_t* copper, struct BitMap* bm);
#define COPPER_LONGS 600

#define DMA_ALL (DMAF_ALL | DMAF_MASTER | DMAF_BLITHOG)

// The interrupts the takeover runs on: our VERTB and SOFTINT vectors (the field
// task; the keyboard is read at the vertical blank), Exec's PORTS chain
// (ciaa.resource for the OS's CIA-A sources) and EXTER (the PIT on a CIA-B timer).
#define TAKEOVER_INTERRUPTS (INTF_INTEN | INTF_VERTB | INTF_SOFTINT | INTF_PORTS | INTF_EXTER)

// The frame as shown (debugger fixtures read them back): the bitplanes, and the
// colour table in LoadRGB32 layout from which the copper palette is built.
extern "C" {
struct BitMap amiga_bitmap;
uint32_t amiga_colours[1 + 256 * 3 + 1];
// Restore bits: inactive, ActiView, VERTB and SOFTINT vectors, DMA, INTENA, LED
// filter off at the hand-back, LED filter restored; all set = 127.
volatile uint16_t amiga_restore_status = 0;
uint32_t amiga_chip_free = 0, amiga_chip_largest = 0;
volatile uint32_t amiga_frames = 0;    // vertical blanks since the takeover (debug fixtures)
volatile uint32_t amiga_io_frames = 0; // of those, inside I/O windows (host-timed disk I/O)
// The blank sprite every SPRxPT of both lists loads (Chip RAM, cleared): the OS turns
// sprite DMA on in the I/O windows (Comanche, MEASURED: DMACONR 038F before one, 03FF
// after), and pointers left where the OS had them fetch garbage.
uint32_t* amiga_null_sprite = 0;
// make smoke's stand-in for Workbench, built with TD3_SMOKE_OS_DISPLAY (a debugger write never
// reaches the emulated memory): each I/O window turns sprite DMA on and sets the other beam
// timing, as a Workbench screen mode can and the emulated boot's OS does not (MEASURED:
// DMACONR 038F after its windows). amiga/smoke.gdb reads both.
// Both referenced in takeOver: unreferenced, the linker's section GC drops them and the
// debugger reads whatever lies at the stale address.
#ifdef TD3_SMOKE_OS_DISPLAY
volatile uint32_t amiga_smoke_os_build = 1;
#else
volatile uint32_t amiga_smoke_os_build = 0;
#endif
volatile uint32_t amiga_smoke_os_windows = 0;
}
#define NULL_SPRITE_BYTES 16    // the control words of a 64-bit fetch, all zero

// Heap storage: a default Shell stack is only 4 KiB. All allocations precede
// takeover; DMA reads only the two Chip bitmaps and their complete lists.
struct DisplayState {
    uint8_t* screen[2];
    uint32_t* copper[2];
    CopperList* list[2];
    struct BitMap bm[2];
    DisplayQueue queue;
    uint32_t paletteIndex;
    uint32_t scrollIndex;   // each list's BPLCON1 move, then its 16 bitplane pointer moves
    uint32_t colours[2][1 + 256 * 3 + 1];
    uint32_t rgb[256], currentRGB[256];
    uint8_t dac[768];
    const uint8_t* frame;
    uint32_t serial;
    volatile uint32_t queuedSerial;
    // Main-thread validity belongs to each physical copper list/colour table.
    bool paletteValid[2];
};

extern "C" {
volatile uint32_t amiga_display_count = 0;
// The smoke's frames check: the field after which a queued buffer first waited unshown
// (0 none; a withdrawn and requeued buffer keeps waiting), and the longest wait shown.
volatile uint32_t amiga_unshown_since = 0, amiga_unshown_max = 0;
volatile uint32_t amiga_display_late = 0;
volatile uint32_t amiga_display_deferred = 0;
volatile uint16_t amiga_display_line = 0;
// Audit seams: queue snapshot before re-enabling interrupts, and actual
// handoff after updating the shown-frame metadata. Neither runs guest code.
void __attribute__((noinline)) amiga_display_queued(uint32_t serial) {
    __asm__ volatile("" : : "r"(serial) : "memory");
}
void __attribute__((noinline)) amiga_display_shown(uint32_t serial) {
    __asm__ volatile("" : : "r"(serial) : "memory");
}
}

static uint16_t beamLine() {
    return (uint16_t)((*(volatile uint32_t*)vposrPointer >> 8) & 511);
}

// The emulated time in PAL lines (fields x 313 + the beam's line), the field read again if
// a vertical blank came between.
static uint32_t beamTime() {
    for (;;) {
        uint32_t f = amiga_frames;
        uint16_t line = beamLine();
        if (f == amiga_frames) return f * 313 + line;
    }
}

extern "C" {
// The lines spent converting (finishDisplayUpdate, entry to return), wherever it runs, and
// the rows converted:
// make amiga-price reads it at every pass head.
volatile uint32_t amiga_convert_lines = 0, amiga_convert_rows = 0;
}

uint8_t amiga_ntsc = 0;

Td3* Td3::application = 0;
Td3* Td3::active = 0;

static struct Interrupt vbiInterrupt, fieldInterrupt, ioKeyboardInterrupt, ioAudioInterrupt;

// Owns the level-3 VERTB vector, so it acknowledges INTREQ itself.
static uint32_t vbiHandler()
{
    amiga_vblank_busy = 1;
    AmigaHardware::clearInterruptRequests(INTF_VERTB);
    if (Td3::active) {
        Td3::active->verticalBlank();
    }
    amiga_vblank_busy = 0;
    return 0;
}

// The field task: our level-1 SOFTINT vector, requested by each vertical blank.
// The platform's per-field work and the due present run here, off the guest's
// poll path, below every hardware interrupt. Owns the vector, so it
// acknowledges INTREQ itself.
static uint32_t fieldHandler()
{
    AmigaHardware::clearInterruptRequests(INTF_SOFTINT);
    if (Td3::active) {
        Td3::active->field();
    }
    return 0;
}

// The sound's field work in I/O windows, at the field task's level: a software
// interrupt Exec dispatches, caused by the window's vertical blank server.
static uint32_t ioAudioHandler()
{
    Audio::service();
    return 0;
}

// The keyboard and the sound in I/O windows, where Exec owns the VERTB vector: a
// server on its chain (Z set: the rest of the chain runs). Paula keeps playing
// what the field task gives it, as outside a window: a window without it would
// repeat each latched loop (a note's attack) until it ends.
static uint32_t ioKeyboardServer()
{
    Input::keyboard();
    Audio::verticalBlank();
    Cause(&ioAudioInterrupt);
    return 0;
}

void Td3::field()
{
    rt_video_refresh();
}

static bool sameVector(const struct IntVector& a, const struct IntVector& b)
{
    return a.iv_Data == b.iv_Data && a.iv_Code == b.iv_Code && a.iv_Node == b.iv_Node;
}

// Our VERTB and SOFTINT vectors (call under Disable).
void Td3::takeVectors()
{
    struct IntVector* vector = &SysBase->IntVects[INTB_VERTB];
    vector->iv_Data = 0;
    vector->iv_Code = (void (*)())vbiHandler;
    vector->iv_Node = &vbiInterrupt.is_Node;
    vector = &SysBase->IntVects[INTB_SOFTINT];
    vector->iv_Data = 0;
    vector->iv_Code = (void (*)())fieldHandler;
    vector->iv_Node = &fieldInterrupt.is_Node;
}

// Exec's (call under Disable). The callers then request SOFTINT once: a cause
// queued while the vector was ours still reaches Exec's dispatch.
void Td3::restoreVectors()
{
    SysBase->IntVects[INTB_VERTB] = oldVerticalBlankVector;
    SysBase->IntVects[INTB_SOFTINT] = oldSoftwareVector;
}

#ifdef TD3_PLANT_START_WAIT
extern "C" volatile uint8_t port_start_wait_skip;
#endif
#ifdef TD3_PLANT_FRAME_WAIT
extern "C" volatile uint8_t port_frame_wait_skip;
#endif
#ifdef TD3_PLANT_SORT
extern "C" volatile uint8_t port_sort_native;
#endif
#ifdef TD3_PLANT_PROJ
extern "C" volatile uint8_t port_proj_native;
#endif
#ifdef TD3_PLANT_SPAN
extern "C" uint8_t port_span_native;
#endif
#ifdef TD3_PLANT_PAIR
extern "C" uint8_t port_pair_native;
#endif
Td3::Td3() :
    display(0),
    oldActiView(0),
    oldCopperList(0),
    oldEnabledDMAChannels(0),
    oldEnabledInterrupts(0),
    ioFrames(0),
    ioDepth(0),
    oldLedFilter(0),
    filterWasOff(false),
    guestOpen(false),
    vectorTaken(false),
    runnable(false)
{
#ifdef TD3_PLANT_START_WAIT  /* the shake's retrace waits' plant (tests/amiga_smoke.py): the hooks decline */
    port_start_wait_skip = 0;
#endif
#ifdef TD3_PLANT_FRAME_WAIT  /* the frame routine's retrace wait's plant (tests/amiga_smoke.py): the hook declines */
    port_frame_wait_skip = 0;
#endif
#ifdef TD3_PLANT_SORT  /* the depth sort's plant (tests/amiga_smoke.py): the native hook declines */
    port_sort_native = 0;
#endif
#ifdef TD3_PLANT_PROJ  /* the projection's plant (tests/amiga_smoke.py): the native hook declines */
    port_proj_native = 0;
#endif
#ifdef TD3_PLANT_SPAN  /* the span fill's plant (tests/amiga_smoke.py): the native hook declines */
    port_span_native = 0;
#endif
#ifdef TD3_PLANT_PAIR  /* the pair search's plant (tests/amiga_smoke.py): the native hook declines */
    port_pair_native = 0;
#endif
    GfxBase = (struct GfxBase*)OpenLibrary("graphics.library", 39);
    if (!GfxBase || !(GfxBase->ChipRevBits0 & GFXF_AA_LISA)) {
        return;
    }
    AmigaHardware::hasAGAChipSet = true;
    amiga_ntsc = (GfxBase->DisplayFlags & NTSC) != 0;
    fm_ntsc = amiga_ntsc;

    display = new DisplayState{};
    if (!display) return;
    display->queue.pending = -1;
    // Largest DMA allocations first; Exec AllocMem provides 8-byte alignment.
    for (uint16_t b = 0; b < 2; ++b) {
        display->screen[b] = (uint8_t*)AllocMem(SCREEN_BYTES, MEMF_CHIP | MEMF_CLEAR);
        if (!display->screen[b]) return;
    }
    amiga_null_sprite = (uint32_t*)AllocMem(NULL_SPRITE_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!amiga_null_sprite) return;
    for (uint16_t b = 0; b < 2; ++b) {
        display->copper[b] = (uint32_t*)AllocMem(COPPER_LONGS * 4, MEMF_CHIP | MEMF_CLEAR);
        if (!display->copper[b]) return;
        display->list[b] = new CopperList(display->copper[b], COPPER_LONGS);
        if (!display->list[b]) return;
        InitBitMap(&display->bm[b], SCREEN_PLANES, SCREEN_WIDTH, SCREEN_HEIGHT);
        for (uint16_t plane = 0; plane < SCREEN_PLANES; ++plane) {
            display->bm[b].Planes[plane] = display->screen[b] + plane * PLANE_BYTES + PLANE_PAD;
        }
        uint32_t at = display->list[b]->setPlayfield(1, SCREEN_WIDTH, SCREEN_HEIGHT,
            SCREEN_PLANES, false, false, false, false, false, true, AMIGA_TOP_LINE + SCREEN_HEIGHT / 2);
        // The framework's AGA fetch ($20-$98) takes the DMA slots of sprites
        // 3-7; FMODE 3 fetches the same 320 pixels at the same place from $38,
        // and from $18 one 64-pixel word more before them (the shake's scroll;
        // sprites 0-7 lose their slots, and none is shown).
        // The machine's own beam timing (PAL or NTSC, from DisplayFlags): a Workbench screen
        // mode's BEAMCON0 can outlive LoadView(NULL) or come back in an I/O window, and the
        // fetch from $18 needs the standard line (INFERRED from the owner's A1200).
#ifndef TD3_PLANT_BEAMCON0     /* tests/amiga_smoke.py: the timing left as found */
        display->copper[b][at++] = copperMove(beamcon0, amiga_ntsc ? 0x0000 : 0x0020);
#endif
        display->copper[b][at++] = copperMove(ddfstrt, 0x18);
        display->copper[b][at++] = copperMove(ddfstop, 0xb0);
        display->copper[b][at++] = copperMove(bpl1mod, (uint16_t)-8);
        display->copper[b][at++] = copperMove(bpl2mod, (uint16_t)-8);
        // No sprites; BPLCON4 cleared (an inherited bitplane XOR mask remaps every pen).
#ifdef TD3_PLANT_BPLCON4     /* the real video's plant (tests/amiga_smoke.py): pens XORed by 1 */
        display->copper[b][at++] = copperMove(bplcon4, 0x0100);
#else
        display->copper[b][at++] = copperMove(bplcon4, 0x0000);
#endif
        // Sprite DMA stays off, and all eight pointers load the blank sprite each field
        // for the I/O windows, where the OS turns it on (amiga_null_sprite).
#ifndef TD3_PLANT_SPRITE_PTR    /* tests/amiga_smoke.py: the pointers left where the OS had them */
        for (uint16_t n = 0; n < 8; ++n) {
            display->copper[b][at++] = copperMove(spr1pth + (n << 2), (uint16_t)((uint32_t)amiga_null_sprite >> 16));
            display->copper[b][at++] = copperMove(spr1ptl + (n << 2), (uint16_t)(uint32_t)amiga_null_sprite);
        }
#endif
        display->scrollIndex = at;
        at += 1 + SCREEN_PLANES * 2;
        showStartIn(display->copper[b] + display->scrollIndex, &display->bm[b]);
        display->paletteIndex = at;
        at = buildPalette(b);
        if (at >= COPPER_LONGS) return;
        display->copper[b][at] = 0xfffffffe;
    }
    if (!Audio::begin()) {
        plat_log("TD3 no Chip RAM for sound");
    }
    amiga_bitmap = display->bm[0];
    for (unsigned k = 0; k < 1 + 256 * 3 + 1; ++k) {
        amiga_colours[k] = display->colours[0][k];
    }

    application = this;
    // close() also unwinds a partially failed guest open.
    guestOpen = true;
    runnable = amiga_guest_open();
    amiga_chip_free = AvailMem(MEMF_CHIP);
    amiga_chip_largest = AvailMem(MEMF_CHIP | MEMF_LARGEST);
}

Td3::~Td3()
{
    if (guestOpen) {
        amiga_guest_close();
    }
    application = 0;
    if (display) {
        for (uint16_t b = 0; b < 2; ++b) {
            delete display->list[b];
            if (display->copper[b]) FreeMem(display->copper[b], COPPER_LONGS * 4);
            if (display->screen[b]) FreeMem(display->screen[b], SCREEN_BYTES);
        }
        delete display;
    }
    if (amiga_null_sprite) {
        FreeMem(amiga_null_sprite, NULL_SPRITE_BYTES);
        amiga_null_sprite = 0;
    }
    Audio::end();
    AmigaHardware::releaseBlitterQueue();
    if (GfxBase) {
        CloseLibrary((struct Library*)GfxBase);
        GfxBase = 0;
    }
}

void Td3::run()
{
    takeOver();
    amiga_guest_run();
    handBack();
}

// Takeover order and its mirror in handBack: the template's ProductionRunner
// sequence, with Exec's VERTB vector in place of the level-3 autovector (PORTS
// and EXTER stay on Exec).
void Td3::takeOver()
{
    amiga_smoke_os_windows = 0;
    if (amiga_smoke_os_build) {
        plat_log("TD3 smoke: the Workbench stand-in in each I/O window");
    }
    oldActiView = GfxBase->ActiView;
    oldCopperList = (uint32_t*)GfxBase->copinit;
    oldEnabledDMAChannels = AmigaHardware::enabledDMAChannels();
    oldEnabledInterrupts = AmigaHardware::enabledInterrupts();
    LoadView(0);
    WaitTOF();
    WaitTOF();

    AmigaHardware::setInterrupts(INTF_ALL, false);
    AmigaHardware::clearInterruptRequests(INTF_ALL);
    AmigaHardware::setDMAChannels(DMA_ALL, false);

    // The LED filter (CIA-A PRA bit 1, set = off) as found: AdLib output has no
    // ~5 kHz low-pass. No interrupt runs here to race the read-modify-write.
    oldLedFilter = *ciaapraPointer & CIAF_LED;
    *ciaapraPointer |= CIAF_LED;

    // Disarm the sprites: a write to SPRxCTL disarms one, a write to its data arms it.
    for (uint16_t n = 0; n < 8; n++) {
        spr1ctlPointer[n * 4] = 0;
    }

    // Own the VERTB and SOFTINT vectors rather than joining exec's server chain
    // or soft-interrupt queue.
    vbiInterrupt.is_Node.ln_Type = NT_INTERRUPT;
    vbiInterrupt.is_Node.ln_Pri = 127;
    vbiInterrupt.is_Node.ln_Name = (char*)"TD3 VBI";
    vbiInterrupt.is_Data = 0;
    vbiInterrupt.is_Code = (void (*)())vbiHandler;
    fieldInterrupt.is_Node.ln_Type = NT_INTERRUPT;
    fieldInterrupt.is_Node.ln_Pri = 0;
    fieldInterrupt.is_Node.ln_Name = (char*)"TD3 field";
    fieldInterrupt.is_Data = 0;
    fieldInterrupt.is_Code = (void (*)())fieldHandler;
    Disable();
    oldVerticalBlankVector = SysBase->IntVects[INTB_VERTB];
    oldSoftwareVector = SysBase->IntVects[INTB_SOFTINT];
    takeVectors();
    Enable();
    vectorTaken = true;
    active = this;

    AmigaHardware::setCopperList(*display->list[display->queue.shown], true);
    AmigaHardware::setDMAChannels(DMAF_MASTER | DMAF_COPPER | DMAF_RASTER, true);
    Audio::takeOver();
    AmigaHardware::setInterrupts(TAKEOVER_INTERRUPTS, true);
    if (!Input::begin()) {
        plat_log("TD3 no ciaa.resource");
    }
    // Nothing inside Wait()s except DOS calls, which run in I/O windows.
    Forbid();
}

void Td3::handBack()
{
    Input::end();
    Audio::handBack();
    AmigaHardware::setInterrupts(INTF_ALL, false);
    AmigaHardware::clearInterruptRequests(INTF_ALL);
    filterWasOff = (*ciaapraPointer & CIAF_LED) != 0;
    *ciaapraPointer = (uint8_t)((*ciaapraPointer & ~CIAF_LED) | oldLedFilter);
    AmigaHardware::setDMAChannels(DMAF_COPPER | DMAF_RASTER | DMAF_SPRITE, false);
    // LoadView restores neither COP1LC nor the ECS border blanking.
    AmigaHardware::setCopperList(CopperList(oldCopperList), true);
    *bplcon3Pointer = 0x0c00;
    AmigaHardware::setDMAChannels(DMAF_MASTER | DMAF_COPPER, true);
    if (vectorTaken) {
        Disable();
        restoreVectors();
        Enable();
        vectorTaken = false;
    }
    active = 0;
    AmigaHardware::setDMAChannels(DMA_ALL, false);
    AmigaHardware::setDMAChannels(oldEnabledDMAChannels & DMA_ALL, true);
    AmigaHardware::clearInterruptRequests(INTF_ALL);
    *intreqPointer = INTF_SETCLR | INTF_SOFTINT;    // Exec's queue (restoreVectors)
    AmigaHardware::setInterrupts(INTF_ALL, false);
    AmigaHardware::setInterrupts(oldEnabledInterrupts & INTF_ALL, true);
    Permit();
    LoadView(oldActiView);
    WaitTOF();
    WaitTOF();
    amiga_restore_status = restoreStatus();
}

// Only readable state: COP1LC and BPLCON3 are write-only. Check after the
// OS has processed the restored view, while our saved state still exists.
uint16_t Td3::restoreStatus() const
{
    uint16_t status = 0;
    if (!active && !vectorTaken) {
        status |= 1;
    }
    if (GfxBase->ActiView == oldActiView) {
        status |= 2;
    }
    if (sameVector(SysBase->IntVects[INTB_VERTB], oldVerticalBlankVector) &&
        sameVector(SysBase->IntVects[INTB_SOFTINT], oldSoftwareVector)) {
        status |= 4;
    }
    if ((AmigaHardware::enabledDMAChannels() & DMA_ALL) ==
        (oldEnabledDMAChannels & DMA_ALL)) {
        status |= 8;
    }
    if ((AmigaHardware::enabledInterrupts() & INTF_ALL) ==
        (oldEnabledInterrupts & INTF_ALL)) {
        status |= 16;
    }
    if (filterWasOff) {
        status |= 32;
    }
    if ((*ciaapraPointer & CIAF_LED) == oldLedFilter) {
        status |= 64;
    }
    return status;
}

// Each vertical blank: the queued frame shown, the keyboard, the joystick and
// typematic repeat, then the field task (a published frame is due).
void Td3::verticalBlank()
{
    // Publish first. A delayed VBI must leave the completed buffer queued,
    // never restart the copper in the visible window. Exclude higher-level
    // IRQs across the beam check only.
    Disable();
    int16_t next = display->queue.pending;
#ifdef TD3_PLANT_WITHDRAW   // the frames check's plant (tests/amiga_smoke.py): 3 of 4 queued buffers dropped
    if (next >= 0 && (amiga_frames & 3)) {
        display->queue.pending = next = -1;
    }
#endif
    bool shown = next >= 0 && beamLine() < 8;
    if (shown) {
        display->queue.flip();
        AmigaHardware::setCopperList(*display->list[next], true);
        amiga_display_line = beamLine();
        if (amiga_display_line >= 16) ++amiga_display_late;
        Enable();
        amiga_bitmap = display->bm[next];
        for (unsigned k = 0; k < 1 + 256 * 3 + 1; ++k) {
            amiga_colours[k] = display->colours[next][k];
        }
        ++amiga_display_count;
        if (amiga_unshown_since) {
            uint32_t wait = amiga_frames + 1 - amiga_unshown_since;
            if (wait > amiga_unshown_max) amiga_unshown_max = wait;
            amiga_unshown_since = 0;
        }
    } else {
        if (next >= 0) ++amiga_display_deferred;
        Enable();
    }
    ++amiga_frames;
    ++rt_fields;
    Input::verticalBlank();
    if (shown) {
        amiga_display_shown(display->queuedSerial);
    }
    Audio::verticalBlank();
    *intreqPointer = INTF_SETCLR | INTF_SOFTINT;
}

// Hand back interrupts and multitasking, not the display: Exec's VERTB and
// SOFTINT vectors, the saved INTENA and DISK|BLITTER DMA; our copper list and
// LoadView(NULL) stay, and the keyboard is read from a VERTB server (keys typed
// during the window still reach the game). The vertical blanks the OS serves are
// counted from graphics.library's own counter.
void Td3::beginIO()
{
    if (!vectorTaken || ioDepth++) {
        return;
    }
    // X-Wing 022ec55: the window stops the field task and the list swaps: first
    // the DAC and rows the VGA would show now, and the queued list shown (at most
    // three fields).
    rt_video_flush();
    waitForDisplay();
    Disable();
    AmigaHardware::setInterrupts(INTF_ALL, false);
    restoreVectors();
    *intreqPointer = INTF_SETCLR | INTF_SOFTINT;    // Exec's queue; no field work in the window
    ioFrames = GfxBase->VBCounter;
    AmigaHardware::setDMAChannels(oldEnabledDMAChannels & (DMAF_DISK | DMAF_BLITTER), true);
    AmigaHardware::setInterrupts(oldEnabledInterrupts & INTF_ALL, true);
    ioKeyboardInterrupt.is_Node.ln_Type = NT_INTERRUPT;
    ioKeyboardInterrupt.is_Node.ln_Pri = 0;
    ioKeyboardInterrupt.is_Node.ln_Name = (char*)"TD3 keyboard";
    ioKeyboardInterrupt.is_Data = 0;
    ioKeyboardInterrupt.is_Code = (void (*)())ioKeyboardServer;
    ioAudioInterrupt.is_Node.ln_Type = NT_INTERRUPT;
    ioAudioInterrupt.is_Node.ln_Pri = 0;
    ioAudioInterrupt.is_Node.ln_Name = (char*)"TD3 sound";
    ioAudioInterrupt.is_Data = 0;
    ioAudioInterrupt.is_Code = (void (*)())ioAudioHandler;
    AddIntServer(INTB_VERTB, &ioKeyboardInterrupt);
#ifdef TD3_SMOKE_OS_DISPLAY
    {
        AmigaHardware::setDMAChannels(DMAF_SPRITE, true);
        *beamcon0Pointer = amiga_ntsc ? 0x0020 : 0x0000;
        ++amiga_smoke_os_windows;
    }
#endif
    Enable();
    Permit();
}

void Td3::endIO()
{
    if (!vectorTaken || --ioDepth) {
        return;
    }
    Forbid();
    RemIntServer(INTB_VERTB, &ioKeyboardInterrupt);
    Disable();
    // A sound interrupt still in Exec's queue (caused, not yet dispatched) leaves
    // it: our SOFTINT vector would never dispatch it, and the next window's
    // beginIO, which resets the node's type, and Cause would link it twice. The
    // field task does that field's work.
    if (ioAudioInterrupt.is_Node.ln_Type == NT_SOFTINT) {
        Remove(&ioAudioInterrupt.is_Node);
        ioAudioInterrupt.is_Node.ln_Type = NT_INTERRUPT;
    }
    AmigaHardware::setInterrupts(INTF_ALL, false);
    takeVectors();
    uint32_t fields = GfxBase->VBCounter - ioFrames;
    amiga_frames += fields;
    rt_fields += fields;
    amiga_io_frames += fields;
#ifdef TD3_PLANT_SPRITE_DMA     /* tests/amiga_smoke.py: the OS's sprite DMA left on */
    AmigaHardware::setDMAChannels(DMAF_DISK | DMAF_BLITTER, false);
#else
    AmigaHardware::setDMAChannels(DMAF_DISK | DMAF_BLITTER | DMAF_SPRITE, false);   // the OS's too
#endif
    AmigaHardware::setInterrupts(TAKEOVER_INTERRUPTS, true);
    Enable();
}

// Give a completed buffer its next VBL before reusing the back bitmap. A late
// conversion can straddle a VBL, leaving that buffer queued with another present
// already due. Withdrawing it then can leave the next VBL empty as well.
void Td3::waitForDisplay()
{
    const uint32_t began = amiga_frames;
    while (display->queue.pending >= 0 && amiga_frames - began < 3) {
    }
}

extern "C" void plat_td3_wait_for_display(void)
{
    if (Td3::active)
        Td3::active->waitForDisplay();
}

// A complete palette is built only in the withdrawn back list. Palette-only
// updates also bring that bitmap up to date before queuing its handoff. The
// DAC's 6 bits widened to 8 by repeating the top bits (x * 0x04104104 >> 24).
uint32_t Td3::buildPalette(uint16_t back)
{
    uint32_t* table = display->colours[back];
    table[0] = 256u << 16;
    for (uint16_t k = 0; k < 256 * 3; ++k) {
        table[1 + k] = (display->dac[k] & 0x3f) * 0x04104104u;
    }
#ifdef TD3_PLANT_PALETTE     /* the display check's plant (tests/amiga_smoke.py): colour 7's red */
    table[1 + 7 * 3] ^= 0x04000000u;
#endif
    table[1 + 256 * 3] = 0;
    for (uint16_t k = 0; k < 256; ++k) {
        display->rgb[k] = ((table[1 + k * 3] >> 24) << 16) |
                         ((table[2 + k * 3] >> 24) << 8) | (table[3 + k * 3] >> 24);
    }
    Palette24Bit palette(display->rgb, display->currentRGB, 256);
    uint32_t end = display->list[back]->setPalette24Bit(display->paletteIndex, palette, 0, 0, 255, true);
    display->paletteValid[back] = true;
    return end;
}

uint16_t Td3::beginDisplayUpdate()
{
    Disable();
    uint16_t back = display->queue.begin();
    Enable();
    return back;
}

// The runtime presents after a palette change (video.c present: plat_palette,
// then plat_present), from its persistent frame: rows still marked for the back
// bitmap are converted from the last frame passed.
void Td3::setPalette(const uint8_t* dac)
{
    uint16_t back = beginDisplayUpdate();
    for (unsigned k = 0; k < 768; ++k) display->dac[k] = dac[k];
    display->paletteValid[0] = false;
    display->paletteValid[1] = false;
    finishDisplayUpdate(back);
}

// AmigaXDev's Kalms rectangle adapter for a byte-reversed source (DisplayC2P.s): source the
// view less the rectangle's first pixel (pixel o at view[-1 - o]), destination plane 0's
// first byte (planes PLANE_BYTES apart), width a multiple of 32 up to 320, rows.
extern "C" void amigaxdevKalmsC2PRectReversed(const uint8_t* source, uint8_t* destination,
                                              uint32_t width, uint32_t rows);
static_assert(PLANE_BYTES == 8376, "DisplayC2P.s C2P_PLANE_STRIDE");

// The start in a list: VGA memory bytes 64000 on that it shows must be 0 (the spare rows
// stand for them); past VGA memory's end colour 0 (design "Collision shake").
static void showStartIn(uint32_t* copper, struct BitMap* bm)
{
    uint32_t start = startBytes;
    uint32_t past = start < VGA_BYTES - SCREEN_WIDTH * SCREEN_HEIGHT ? start : VGA_BYTES - SCREEN_WIDTH * SCREEN_HEIGHT;
    if (past) {
        const uint8_t* vga = rt_span(0xa0000 + SCREEN_WIDTH * SCREEN_HEIGHT, past);
        for (uint32_t k = 0; k < past; ++k) {
            if (vga[k]) rt_stop("CRTC start shows nonzero VGA memory past the frame", start, k);
        }
    }
    uint32_t up = (start + 63) & ~63u;          // the start rounded up to 64 pixels
    uint16_t delay = (uint16_t)(up - start);    // 0-60 pixels, in steps of 4
    // BPLCON1 (AGA): PF1H5-2 (odd planes, lores pixels) bits 0-3 and PF1H7-6 bits 10-11,
    // PF2H5-2 (even) bits 4-7 and PF2H7-6 bits 14-15; the 35 ns bits (8-9, 12-13) clear.
    uint16_t lo = delay & 15, hi = delay >> 4 & 3;
    copper[0] = copperMove(bplcon1, (uint16_t)(lo | lo << 4 | hi << 10 | hi << 14));
    for (uint16_t p = 0; p < SCREEN_PLANES; ++p) {
        uint32_t at = (uint32_t)bm->Planes[p] + up / 8 - 8;
        copper[1 + 2 * p] = copperMove(bpl1pth + 4 * p, (uint16_t)(at >> 16));
        copper[2 + 2 * p] = copperMove(bpl1ptl + 4 * p, (uint16_t)at);
    }
}

void Td3::finishDisplayUpdate(uint16_t back)
{
    uint32_t began = beamTime();
    // Each bitmap remembers changes since its own last conversion, including
    // updates that were replaced before a VBI. Bounds originate in guest
    // painter stores; no framebuffer comparison discovers dirty pixels.
    for (uint16_t y = 0; y < SCREEN_HEIGHT;) {
        DisplayQueue::Row r = display->queue.rows[back][y];
        if (!r.hi) { ++y; continue; }
        uint16_t end = y + 1;
        if (r.lo == 0 && r.hi == SCREEN_WIDTH) {
            while (end < SCREEN_HEIGHT && display->queue.rows[back][end].lo == 0 &&
                   display->queue.rows[back][end].hi == SCREEN_WIDTH) ++end;
        }
        amigaxdevKalmsC2PRectReversed(display->frame - (y * SCREEN_WIDTH + r.lo),
                                      (uint8_t*)display->bm[back].Planes[0] + y * (SCREEN_WIDTH / 8) + r.lo / 8,
                                      r.hi - r.lo, end - y);
        amiga_convert_rows += end - y;
        for (; y < end; ++y) display->queue.clear(back, y);
    }
    showStartIn(display->copper[back] + display->scrollIndex, &display->bm[back]);
#ifdef TD3_PLANT_C2P_ROW     /* the display check's plant (tests/amiga_smoke.py): row 120 x 40-47 */
    for (unsigned k = 0; k < 8; ++k) display->bm[back].Planes[k][120 * display->bm[back].BytesPerRow + 5] = 0x5a;
#endif
    if (!display->paletteValid[back]) {
        buildPalette(back);
    }
    Disable();
    display->queuedSerial = ++display->serial;
    display->queue.queue(back);
    if (!amiga_unshown_since) amiga_unshown_since = amiga_frames + 1;
    amiga_display_queued(display->queuedSerial);
    Enable();
    amiga_convert_lines += beamTime() - began;
}

void Td3::present(const uint8_t* frame, const struct plat_rect* rects, int32_t n)
{
    uint16_t back = beginDisplayUpdate();
    display->frame = frame;
    for (int32_t k = 0; k < n; ++k) {
        const struct plat_rect* r = &rects[k];
#ifdef TD3_PLANT_DROP_ROWS   /* the display check's plant (tests/amiga_smoke.py): rows 160-199 */
        if (r->y0 >= 160) continue;
        display->queue.mark(r->x0, r->y0, r->x1, r->y1 > 160 ? 160 : r->y1);
        continue;
#endif
        display->queue.mark(r->x0, r->y0, r->x1, r->y1);
    }
    finishDisplayUpdate(back);
}

// Chained mode 13h's start (a word address: the picture from VGA memory byte start x 4),
// shown by the next present's list (showStartIn).
extern "C" void plat_crtc_start(uint16_t start)
{
    uint32_t bytes = (uint32_t)start * 4;
    if (bytes > START_BYTES_MAX) rt_stop("CRTC start past the spare rows", start, 0);
#ifdef TD3_PLANT_SHAKE_STILL  // the shake check's plant (tests/amiga_smoke.py): the start never shown
    bytes = 0;
#endif
    startBytes = bytes;
}

// RT_PRESENT_PATCH: the view, guest memory itself (VGA memory from byte 0, pixel o at
// view[-1 - o]), its changed groups (RT_PRESENT_PATCH_COMPARE) converted by the reversed
// Kalms kernel; no pointer sprite, so never a patch.
extern "C" void plat_present(const uint8_t* view, const struct plat_rect* rects, int32_t n,
                             const struct plat_patch* patch)
{
    if (patch) rt_stop("a pointer patch with no pointer sprite", 0, 0);
    if (Td3::application) Td3::application->present(view, rects, n);
}

extern "C" void plat_palette(const uint8_t* dac)
{
    if (Td3::application) {
        Td3::application->setPalette(dac);
    }
}

extern "C" void amiga_io_begin(void)
{
    if (Td3::application) {
        Td3::application->beginIO();
    }
}

extern "C" void amiga_io_end(void)
{
    if (Td3::application) {
        Td3::application->endIO();
    }
}
