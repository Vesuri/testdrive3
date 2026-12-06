/* Adapted from Ultima Underworld src/platform/amiga/Input.cpp at be7b027 (manifest/references.tsv). */
#include <proto/exec.h>
#include <proto/cia.h>
#include <exec/interrupts.h>
#include <hardware/cia.h>
#include <resources/cia.h>
extern "C" {
#include "runtime.h"
#include "platform.h"
#include "amiga_platform.h"
}
#include "Input.h"
#include "AmigaHardware.h"

// Raw keys to PC set 1 scan codes (US positions; RT_KEY_E0 for the grey
// keys). Caps Lock reports its lock state, so both of its edges are a PC make
// and break (one toggle each).
#define E0 RT_KEY_E0
static const uint16_t rawToScan[0x68] = {
    /* 00 */ 0x29, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x2b, 0, 0x52,
    /* 10 */ 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0, 0x4f, 0x50, 0x51,
    /* 20 */ 0x1e, 0x1f, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0, 0, 0x4b, 0x4c, 0x4d,
    /* 30 */ 0, 0x2c, 0x2d, 0x2e, 0x2f, 0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0, 0x53, 0x47, 0x48, 0x49,
    /* 40 */ 0x39, 0x0e, 0x0f, E0 | 0x1c, 0x1c, 0x01, E0 | 0x53, 0, 0, 0, 0x4a, 0,
             E0 | 0x48, E0 | 0x50, E0 | 0x4d, E0 | 0x4b,
    /* 50 */ 0x3b, 0x3c, 0x3d, 0x3e, 0x3f, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, E0 | 0x35, 0x37, 0x4e, 0,
    /* 60 */ 0x2a, 0x36, 0x3a, 0x1d, 0x38, E0 | 0x38, 0, 0,
};
#define CAPS_LOCK 0x62

// PC typematic defaults: the held key repeats after 500 ms at 10.9 per
// second; fields are 1/50 s (PAL) or 1/60 s (NTSC).
#define REPEAT_DELAY_FIELDS (amiga_ntsc ? 30 : 25)
#define REPEAT_RATE_TENTHS 109
#define FIELD_TENTHS (amiga_ntsc ? 600 : 500)

// The gameport's axis counts (the 201h reads until an axis bit drops) at the
// stick's extremes and centre: 6 at full left or up, 173 centred, 339-340 at
// full right or down on the reference (MEASURED, make joy; docs/source-inventory.md
// "Devices and services"). A digital stick answers those three.
#define AXIS_LOW 6
#define AXIS_CENTRE 173
#define AXIS_HIGH 340

extern "C" {
volatile uint32_t amiga_unmapped_keys = 0;  // raw keys with no PC scan code
}

static struct Library* ciaaBase = 0;
static bool spEnabled = false;
static uint8_t repeatKey = 0xff;
static uint16_t repeatDelay = 0;
static uint16_t repeatPhase = 0;

// Production has no keyboard interrupt: the CIA tick runs IRQ 1 to the program's
// own handler (amiga_platform.c cia_key, machine.c rt_irq1_ready).
static void post(uint16_t scan)
{
    Disable();                      // the ring is shared with the PIT interrupt
    rt_key_ring[rt_key_tail % RT_KEY_RING] = scan;
    ++rt_key_tail;
    Enable();
}

void Input::key(uint8_t raw, bool up)
{
    uint16_t scan = raw < sizeof rawToScan / sizeof rawToScan[0] ? rawToScan[raw] : 0;
    if (!scan) {
        ++amiga_unmapped_keys;
        return;
    }
    Disable();
    if (raw == CAPS_LOCK) {
        post(scan);
        post(scan | 0x80);
    } else if (up) {
        post(scan | 0x80);
        if (raw == repeatKey) {
            repeatKey = 0xff;
        }
    } else {
        post(scan);
        repeatKey = raw;
        repeatDelay = REPEAT_DELAY_FIELDS;
        repeatPhase = 0;
    }
    Enable();
}

// CIA-A serial port, read at the vertical blank: SP stays disabled in the ICR
// mask, so no keyboard interrupt runs; ciaa.resource's copy of the ICR flags
// shows a byte. The keyboard waits for the handshake (143 ms) before its next
// byte, so one byte per field loses none. code = ROR(~SDR, 1); the handshake
// holds SPMODE output for about 85 us.
void Input::keyboard()
{
    if (!ciaaBase || !(SetICR(ciaaBase, 0) & CIAICRF_SP)) {
        return;
    }
    SetICR(ciaaBase, CIAICRF_SP);
    uint8_t code = (uint8_t)~*ciaasdrPointer;
    *ciaacraPointer |= CIACRAF_SPMODE;
    for (volatile uint16_t delay = 0; delay < 200; ++delay) {
    }
    *ciaacraPointer &= (uint8_t)~CIACRAF_SPMODE;
    code = (uint8_t)((code >> 1) | (code << 7));
    Input::key((uint8_t)(code & 0x7f), (code & 0x80) != 0);
}

bool Input::begin()
{
    repeatKey = 0xff;
    ciaaBase = (struct Library*)OpenResource((CONST_STRPTR)CIAANAME);
    if (!ciaaBase) {
        return false;
    }
    // keyboard.device's SP interrupt off; a byte it left is dropped.
    spEnabled = (AbleICR(ciaaBase, 0) & CIAICRF_SP) != 0;
    AbleICR(ciaaBase, CIAICRF_SP);
    SetICR(ciaaBase, CIAICRF_SP);
    return true;
}

void Input::end()
{
    if (!ciaaBase) {
        return;
    }
    SetICR(ciaaBase, CIAICRF_SP);
    if (spEnabled) {
        AbleICR(ciaaBase, CIAICRF_SETCLR | CIAICRF_SP);
    }
    ciaaBase = 0;
}

// The digital joystick in port 2 as stick A (Hardware Manual: JOY1DAT bit 1
// right, bit 9 left, bit 0 ^ bit 1 down, bit 8 ^ bit 9 up; the fire button on
// CIA-A PRA bit 7, low when pressed, pulled up on the board). Only button 1:
// the second button's pin is a pot line, undriven in an empty port (Ultima
// Underworld's owner report: it reads pressed on a real A1200).
static void joystick()
{
#ifdef TD3_PLANT_NO_STICK   /* the joystick check's plant (tests/amiga_smoke.py): port 2 unread */
    rt_joystick_axis[0] = rt_joystick_axis[1] = AXIS_CENTRE;
    return;
#endif
    uint16_t joy = *joy1datPointer;
    bool right = (joy & 2) != 0, left = (joy & 0x200) != 0;
    bool down = ((joy >> 1 ^ joy) & 1) != 0, up = ((joy >> 9 ^ joy >> 8) & 1) != 0;
    rt_joystick_axis[0] = left ? AXIS_LOW : right ? AXIS_HIGH : AXIS_CENTRE;
    rt_joystick_axis[1] = up ? AXIS_LOW : down ? AXIS_HIGH : AXIS_CENTRE;
    rt_joystick_buttons = (*ciaapraPointer & CIAF_GAMEPORT1) ? 0 : 1;
}

void Input::verticalBlank()
{
    keyboard();
    joystick();
    if (repeatKey != 0xff) {
        if (repeatDelay) {
            --repeatDelay;
        } else if ((repeatPhase += REPEAT_RATE_TENTHS) >= FIELD_TENTHS) {
            repeatPhase -= FIELD_TENTHS;
            post(rawToScan[repeatKey]);
        }
    }
}

// No mouse driver: the game makes no INT 33h call (docs/source-inventory.md), so a
// call is a loud stop, never a guessed answer.
extern "C" uint32_t plat_mouse(int32_t* dx, int32_t* dy)
{
    (void)dx;
    (void)dy;
    rt_stop("mouse read without a mouse (INT 33h)", 0, 0);
}
