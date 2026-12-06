/* Adapted from Ultima Underworld src/platform/amiga/Input.h at be7b027 (manifest/references.tsv). */
#ifndef TD3_INPUT_H
#define TD3_INPUT_H

#include "Util.h"

// Keyboard and joystick with the machine taken over: the keyboard from CIA-A's
// serial port at each vertical blank, the digital joystick in port 2 as the PC
// gameport's stick A. Keys reach the runtime as PC set 1 make and break codes
// (rt_key_ring; the CIA tick delivers them to the game's own INT 09h), the stick
// as the gameport's axis counts and buttons (rt_joystick_axis, rt_joystick_buttons).
// No mouse: the game reads none (docs/design.md "Input").
class Input {
public:
    // Disables the keyboard interrupt (CIA-A SP) for reading at the vertical
    // blank; false if ciaa.resource is missing.
    static bool begin();
    static void end();

    // From the vertical blank: keyboard, joystick, typematic repeat.
    static void verticalBlank();
    // From the vertical blank: a byte from the keyboard, if one arrived. Also
    // from the I/O windows' VERTB server.
    static void __attribute__((noinline)) keyboard();

    // An Amiga raw key edge from the keyboard.
    static void key(uint8_t raw, bool up);
};

#endif
