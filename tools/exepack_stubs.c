/* Link-only placeholders for tools/exepack_dump.c: the generated program's symbols and the
 * runtime modules other than machine.c. Defined here without the runtime's headers, so
 * their types do not matter; rt_start's EXEC path calls only the three init functions,
 * which do nothing here, and the comparison covers the image and the stub's state only. */
#include <stdint.h>
const uint32_t load_segment = 0x105b;   /* the reference load segment (src/port/, MEASURED) */
char dispatch_count[8], dispatch_table[8], overlay_count[8], overlay_stubs[8];
char smc_hi[8], smc_lo[8], rt_pic_masked[8], rt_key_pending[8], rt_present_due[8];
void irq0_async_handler(void) {}
void rt_bios_int08(void) {}
void rt_dos_init(void) {}
void rt_input_init(void) {}
void rt_video_init(void) {}
void rt_int10(void) {}
void rt_int16(void) {}
void rt_int21(void) {}
void rt_int33(void) {}
void rt_irq_abort(void) {}
void rt_keyboard_irq(void) {}
void rt_keyboard_latch(void) {}
void rt_video_refresh(void) {}
void rt_video_poll_refresh(void) {}
void smc_expose(void) {}
uint16_t rt_psp(void) { return 0x104b; }
