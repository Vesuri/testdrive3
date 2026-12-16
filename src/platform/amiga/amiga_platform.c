/* Adapted from Ultima Underworld src/platform/amiga/amiga_platform.c at be7b027 (manifest/references.tsv). */
/* Platform services for the runtime on AmigaOS (src/runtime/platform.h): the game's
 * files through dos.library (each call in an I/O window of the takeover, Td3.cpp), the
 * PIT on a CIA-B timer delivering IRQ0 asynchronously (docs/design.md "IRQ0
 * delivery") and the game's own INT 09h after it, the VGA status from the beam, and
 * the run of the translated program on its own native stack. Game files are read from
 * the current directory (the configured game tree the launcher puts there; from
 * Workbench, the icon's drawer). Sound: the OPL writes reach the runtime's register file
 * (ports.c), re-hosted on Paula each field (Audio.cpp, the shared fm_paula.c); the status
 * port answers its timer model. */
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/cia.h>
#include <exec/memory.h>
#include <dos/dos.h>
#include <workbench/startup.h>
#include <workbench/workbench.h>
#include <proto/icon.h>
#include <hardware/cia.h>
#include <hardware/intbits.h>
#include <resources/cia.h>
#include "runtime.h"
#include "platform.h"
#include "amiga_platform.h"
#include "FileDate.h"
#include "file_buffer.h"
#include "td2_paula.h"

struct DosLibrary *DOSBase = 0;

#define MAX_FILES 16
#define PATH_BYTES 128
#define GUEST_STACK_BYTES 0x10000

static BPTR files[MAX_FILES];
static char file_paths[MAX_FILES][PATH_BYTES];
static uint8_t file_stamped[MAX_FILES];
static struct DateStamp file_stamps[MAX_FILES];
static struct file_buffer file_buffers[MAX_FILES];  /* read-ahead (file_buffer.h) */
static volatile uint8_t file_io_irq0;

/* Smoke and debugger seams (amiga/smoke.gdb): the last line logged (a stop's text),
 * and 1 once the translated program has returned or stopped. */
char amiga_last_log[160];
volatile uint8_t amiga_guest_ended = 0;
/* The quit seam (amiga/quit.gdb): the bytes the guest wrote to the console (INT 21h AH=09h). */
volatile uint32_t amiga_console_bytes = 0;

/* These file windows only touch native file buffers and display state. Guest
 * copies and DOS bookkeeping are outside the window with the usual hold. */
static void file_io_begin(int allow_irq0)
{
#ifdef TD3_PLANT_FILE_IRQ_HOLD
    allow_irq0 = 0;
#endif
    file_io_irq0 = allow_irq0;
    amiga_io_begin();
}

static void file_io_end(void)
{
    amiga_io_end();
    file_io_irq0 = 0;
}

/* After X-Wing 00183a9 and fdd5436: the read-ahead's raw calls, each made inside an
 * I/O window. */
int32_t file_buffer_raw_read(int32_t f, void *dst, uint32_t n)
{
    return Read((BPTR)f, dst, (LONG)n);
}

int32_t file_buffer_raw_seek(int32_t f, int32_t offset, int32_t whence)
{
    static const LONG mode[3] = {OFFSET_BEGINNING, OFFSET_CURRENT, OFFSET_END};
    if (whence < 0 || whence > 2 || Seek((BPTR)f, offset, mode[whence]) < 0) {
        return -1;
    }
    return Seek((BPTR)f, 0, OFFSET_CURRENT);    /* Seek returns the old position */
}

/* MEMF_REVERSE, as Secret Weapons of the Luftwaffe's: the buffers, freed at each
 * close, come from the top of memory and leave the large blocks below whole. */
uint8_t *file_buffer_raw_alloc(void)
{
    return (uint8_t *)AllocMem(FILE_BUFFER_BYTES, MEMF_ANY | MEMF_REVERSE);
}

void file_buffer_raw_free(uint8_t *data)
{
    FreeMem(data, FILE_BUFFER_BYTES);
}

/* In a window: a file's contents may change (a write, a creation, a deletion, a
 * truncation), so no handle keeps bytes read before it. */
static void drop_buffers(void)
{
    for (int32_t k = 0; k < MAX_FILES; ++k) {
        if (files[k] && file_buffer_drop(&file_buffers[k], (int32_t)files[k]) < 0) {
            rt_stop("cannot seek a buffered file", k, file_buffers[k].pos);
        }
    }
}

int32_t amiga_guest_call(void *stack_top);
static uint8_t *guest_block = 0;
static uint8_t *guest_stack = 0;

void *plat_alloc(uint32_t bytes)
{
    amiga_io_begin();
    void *p = AllocVec(bytes, MEMF_ANY);
    amiga_io_end();
    return p;
}

void plat_free(void *p)
{
    amiga_io_begin();
    FreeVec(p);
    amiga_io_end();
}

/* WHDLoad's kickfs has no ACTION_CHANGE_MODE or ACTION_SET_FILE_SIZE and crashes
 * on a packet it does not know. A new or emptied file is therefore made with
 * MODE_NEWFILE, closed and opened again with MODE_OLDFILE: DOS permits another open
 * while a created file is live, and MODE_NEWFILE starts exclusive. */
static BPTR open_new(const char *path)
{
    BPTR f = Open((CONST_STRPTR)path, MODE_NEWFILE);
    if (!f) {
        return 0;
    }
    Close(f);
    return Open((CONST_STRPTR)path, MODE_OLDFILE);
}

static int32_t open_as(const char *path, LONG mode)
{
    for (int32_t k = 0; k < MAX_FILES; ++k) {
        if (!files[k]) {
            int n = 0;
            while (path[n] && n < PATH_BYTES - 1) {
                file_paths[k][n] = path[n];
                ++n;
            }
            if (path[n]) {
                return -1;
            }
            file_paths[k][n] = 0;
            BPTR f = mode == MODE_NEWFILE ? open_new(path) : Open((CONST_STRPTR)path, mode);
            if (!f) {
                return -1;
            }
            files[k] = f;
            file_buffer_open(&file_buffers[k]);
            file_stamped[k] = 0;
            return k;
        }
    }
    return -1;
}

/* DOS write of 0 bytes: truncate at the position. MODE_NEWFILE fails while another
 * handle holds the file on a disk filesystem, which has SetFileSize; kickfs grants it
 * always. Elsewhere only SetFileSize. */
static int32_t truncate_at(int32_t handle)
{
    if (Seek(files[handle], 0, OFFSET_CURRENT) != 0) {
        return SetFileSize(files[handle], 0, OFFSET_CURRENT) < 0 ? -1 : 0;
    }
    Close(files[handle]);
    files[handle] = open_new(file_paths[handle]);
    if (files[handle]) {
        return 0;
    }
    files[handle] = Open((CONST_STRPTR)file_paths[handle], MODE_OLDFILE);
    return !files[handle] ? -1 : SetFileSize(files[handle], 0, OFFSET_CURRENT) < 0 ? -1 : 0;
}

/* MODE_OLDFILE reads and writes an existing file. */
int32_t plat_open(const char *path, int32_t mode)
{
    (void)mode;
#ifdef TD3_PLANT_STOP       /* the smoke's plant (tests/amiga_smoke.py): a loud stop */
    static int opens;
    if (++opens == 3) rt_stop("TD3_PLANT_STOP the third file open", 0, 0);
#endif
    file_io_begin(1);
    int32_t handle = open_as(path, MODE_OLDFILE);
    file_io_end();
    return handle;
}

int32_t plat_create(const char *path)
{
    amiga_io_begin();
    drop_buffers();
    int32_t handle = open_as(path, MODE_NEWFILE);
    amiga_io_end();
    return handle;
}

int32_t plat_write(int32_t handle, const void *buffer, uint32_t length)
{
    amiga_io_begin();
    drop_buffers();
    int32_t n = length ? Write(files[handle], (APTR)buffer, (LONG)length) : truncate_at(handle);
    int moved = !files[handle] || file_buffer_moved(&file_buffers[handle], (int32_t)files[handle]) >= 0;
    amiga_io_end();
    if (!moved) rt_stop("cannot read a written file's position", handle, 0);
    if (!files[handle]) rt_stop("cannot reopen a truncated file", handle, 0);
    return n;
}

int32_t plat_make_dir(const char *path)
{
    amiga_io_begin();
    BPTR lock = CreateDir((CONST_STRPTR)path);
    if (lock) {
        UnLock(lock);
    }
    amiga_io_end();
    return lock ? 0 : -1;
}

int32_t plat_delete(const char *path)
{
    amiga_io_begin();
    drop_buffers();
    int32_t result = DeleteFile((CONST_STRPTR)path) ? 0 : -1;
    amiga_io_end();
    return result;
}

#ifdef TD3_SMOKE_FILE_IRQ
extern volatile ULONG amiga_ticks;
volatile uint32_t amiga_file_wait_ticks, amiga_file_wait_irq0;

/* The first eligible menu data read gets a controlled wait in Exec's I/O window. */
static void probe_file_wait(const char *path)
{
    static const char name[] = "DATAB.DAT";
    if (amiga_file_wait_ticks) return;
    for (uint32_t k = 0; k < sizeof name; ++k) {
        if (path[k] != name[k]) return;
    }
    Disable();
    uint32_t ticks = amiga_ticks, owed = rt_irq0_owed();
    Enable();
    Delay(8);
    Disable();
    amiga_file_wait_ticks = amiga_ticks - ticks;
    uint32_t runs = rt_irq0_runs;
    /* Deliveries already owed at entry do not count toward the test wait. */
    amiga_file_wait_irq0 = runs > owed ? runs - owed : 0;
    Enable();
}
#endif

static int disjoint(uint32_t first, uint32_t end, uint32_t base, uint32_t size)
{
    return end <= base || first >= base + size;
}

/* dos.c read_file (overlay loading off) uses a native bounce buffer, then copies
 * each chunk into DS:DX. A multi-chunk read can have copied some of its data by
 * this point. Keep the hold for the whole transfer if it can touch IRQ0 memory.
 * Bound the footprint by its DGROUP ranges and the two live segment pointers
 * in DGROUP, as listed in the generator's irq-footprint.csv. Addresses below
 * DGROUP include the IVT, BIOS data and the handler's code and static reads. */
static int read_allows_irq0(void)
{
    uint32_t data = lin((uint16_t)(load_segment + TD3_DGROUP_DELTA), 0);
    uint32_t first = lin(G_DS, rt_r.dx);
    uint32_t end = first + rt_r.cx;
    return first >= data && end <= lin(RT_IRQ_SS, 0) &&
        disjoint(first, end, data + 0x00a0, 2) &&
        disjoint(first, end, data + 0x9109, 0x9405 - 0x9109) &&
        disjoint(first, end, data + 0xc4ec, 0xcbdb - 0xc4ec) &&
        disjoint(first, end, lin(rd16(data + 0xc7f3), 0), 0x10000) &&
        disjoint(first, end, lin(rd16(data + 0xc920), 0), 0x10000);
}

/* Through the handle's read-ahead: an I/O window only when it must read. */
int32_t plat_read(int32_t handle, void *buffer, uint32_t length)
{
    struct file_buffer *b = &file_buffers[handle];
    uint32_t got = file_buffer_take(b, buffer, length);
    if (got == length || file_buffer_ended(b)) {
        return (int32_t)got;
    }
    int allow_irq0 = read_allows_irq0();
    file_io_begin(allow_irq0);
#ifdef TD3_SMOKE_FILE_IRQ
    if (allow_irq0) probe_file_wait(file_paths[handle]);
#endif
    int32_t n = file_buffer_fill(b, (int32_t)files[handle], (uint8_t *)buffer, got, length);
    file_io_end();
    return n;
}

int32_t plat_seek(int32_t handle, int32_t offset, int32_t whence)
{
    struct file_buffer *b = &file_buffers[handle];
    int32_t position = file_buffer_seek_held(b, offset, whence);
    if (position >= 0) {
        return position;
    }
    file_io_begin(1);
    position = file_buffer_seek(b, (int32_t)files[handle], offset, whence);
    file_io_end();
    return position;
}

uint32_t plat_calendar_date(void)
{
    struct DateStamp stamp;
    uint16_t time, date;
    amiga_io_begin();
    DateStamp(&stamp);
    amiga_io_end();
    amiga_file_date(stamp.ds_Days, stamp.ds_Minute, stamp.ds_Tick, &time, &date);
    return (uint32_t)(1980 + (date >> 9)) << 16 |
           (uint32_t)((date >> 5) & 15) << 8 | (date & 31);
}

void plat_file_stamp(int32_t handle, uint32_t time, uint32_t date)
{
    amiga_date_stamp((uint16_t)time, (uint16_t)date,
                     &file_stamps[handle].ds_Days, &file_stamps[handle].ds_Minute,
                     &file_stamps[handle].ds_Tick);
    file_stamped[handle] = 1;
}

void plat_close(int32_t handle)
{
    file_io_begin(1);
    /* After Close, so its filesystem stamp cannot overwrite the DOS timestamp. By the
     * opened path: NameFromFH needs ACTION_PARENT_FH, which kickfs lacks; the current
     * directory changes only around the run. */
    file_buffer_close(&file_buffers[handle]);
    int closed = Close(files[handle]);
    int stamped = !file_stamped[handle] ||
                  (closed && SetFileDate((CONST_STRPTR)file_paths[handle], &file_stamps[handle]));
    file_io_end();
    files[handle] = 0;
    if (!stamped) rt_stop("cannot set file timestamp", handle, 0);
}

int32_t plat_dir_names(const char *dir, char *buffer, uint32_t size)
{
    int32_t bytes = 0;
    amiga_io_begin();
    BPTR lock = Lock((CONST_STRPTR)dir, ACCESS_READ);
    struct FileInfoBlock *fib = AllocDosObject(DOS_FIB, 0);
    if (lock && fib && Examine(lock, fib)) {
        while (ExNext(lock, fib)) {
            int k = 0;
            while (fib->fib_FileName[k] && k <= 12) {
                ++k;
            }
            if (k > 12) {  /* longer: not 8.3 */
                continue;
            }
            if ((uint32_t)bytes + k + 1 <= size) {
                for (int c = 0; c <= k; ++c) {
                    buffer[bytes + c] = fib->fib_FileName[c];
                }
            }
            bytes += k + 1;
        }
    }
    if (fib) {
        FreeDosObject(DOS_FIB, fib);
    }
    if (lock) {
        UnLock(lock);
    }
    amiga_io_end();
    return bytes;
}

int32_t plat_file_info(const char *path, struct plat_file_info *info)
{
    int32_t found = -1;
    amiga_io_begin();
    BPTR lock = Lock((CONST_STRPTR)path, ACCESS_READ);
    struct FileInfoBlock *fib = AllocDosObject(DOS_FIB, 0);
    if (lock && fib && Examine(lock, fib)) {
        info->size = fib->fib_DirEntryType < 0 ? (uint32_t)fib->fib_Size : 0;
        amiga_file_date(fib->fib_Date.ds_Days, fib->fib_Date.ds_Minute,
                        fib->fib_Date.ds_Tick, &info->dos_time, &info->dos_date);
        found = 0;
    }
    if (fib) {
        FreeDosObject(DOS_FIB, fib);
    }
    if (lock) {
        UnLock(lock);
    }
    amiga_io_end();
    return found;
}

/* PIT channel 0 on a CIA-B timer: one CIA period per PIT period, the latch scaled
 * from the PIT clock (1193182 Hz) to the E-clock: PAL 709379 Hz, 35469/59659 within
 * 1e-5; NTSC 715909 Hz, 3/5 (both colour clock / 5). With IVT 08h still the BIOS's
 * the tick is counted at once (X-Wing ed523bf, rt_irq0_bios_tick). Otherwise the
 * interrupt runs the game's own handler at once when the runtime allows it
 * (rt_irq0_ready), with EXTER acknowledged and the mask lowered to 2 so the vertical
 * blank preempts a long tick (a nested tick is posted); else it posts vector 08h,
 * as it does while the vertical blank runs or is requested (vblank_owed); the next
 * tick runs the posted ones first. After a tick that ran, a waiting key goes to the
 * game's own INT 09h (cia_key). */
#define CIAB ((volatile struct CIA *)0xbfd000)
static struct Library *cia_base = 0;
static struct Interrupt cia_interrupt;
static WORD cia_bit = -1;

/* CIA ticks, of them those run at once, and keys run at once (debugger fixtures). */
volatile ULONG amiga_ticks = 0, amiga_ticks_async = 0, amiga_keys_async = 0;
volatile uint8_t amiga_vblank_busy = 0;

#ifndef TD3_SYNC
/* The vertical blank runs or is requested (Exec's level-3 entry, before vbiHandler
 * sets the flag): a guest handler run at once would lower the mask below the
 * interrupted blank (amiga_platform.h amiga_vblank_busy). */
static int vblank_owed(void)
{
    return amiga_vblank_busy || (*(volatile UWORD *)0xdff01e & INTF_VERTB);
}

/* EXTER, written twice: the first write may still be in flight when the mask drops
 * (framework AmigaHardware::clearInterruptRequests). */
static void exter_ack(void)
{
    *(volatile UWORD *)0xdff09c = INTF_EXTER;
    *(volatile UWORD *)0xdff09c = INTF_EXTER;
}

/* Production IRQ 1 (machine.c rt_irq1_ready, RT_IRQ1_GUEST): after a tick that ran,
 * one keyboard event to the program's own INT 09h handler, as cia_tick runs IRQ0's; a
 * tick posted for later keeps the events waiting behind it. */
static void cia_key(void)
{
    if (!rt_irq1_ready()) {
        return;
    }
    UWORD sr;
    rt_irq0_running = 1;    /* before the level drops: a nested tick posts, not takes the key */
    __asm__ volatile("move.w %%sr,%0" : "=d"(sr) : : "memory");
    __asm__ volatile("move.w %0,%%sr" : : "d"((UWORD)((sr & ~0x0700) | 0x0200)) : "memory");
    ++amiga_keys_async;
    rt_irq1_interrupt();
    __asm__ volatile("move.w %0,%%sr" : : "d"(sr) : "memory");
}

/* At CIA interrupt level, ignore the outer DOS service's hold for this IRQ0 check
 * during native file work. Keep every other runtime readiness check, and restore
 * the hold before entering translated code. */
static inline int irq0_check(int (*check)(void), int file_io)
{
    if (file_io) rt_irq_mask = 0;
    int ready = check();
    if (file_io) rt_irq_mask = 1;
    return ready;
}
#endif

extern void amiga_audio_tick(void);
static ULONG cia_tick(void)
{
    amiga_audio_tick();             /* Audio.cpp: paula_out's tick, before this tick's IRQ0 */
    ++amiga_ticks;
#ifndef TD3_SYNC
    if (rt_irq0_bios_tick()) {      /* IVT 08h the BIOS's: counted now, as DOS does */
        return 0;
    }
    /* Production has no poll checks: ticks posted while IRQ0 could not run go first,
     * then this one. */
    /* Only the gameplay vector whose asynchronous footprint was proved. */
    int file_io = file_io_irq0 && rt_irq_mask == 1 &&
        rd32(8 * 4) == (load_segment << 16) + TD3_IRQ0_VECTOR;
    int current = irq0_check(rt_irq0_ready, file_io);  /* else this tick waits behind posted ones */
    if (!vblank_owed() && (current || irq0_check(rt_irq0_take, file_io))) {
        UWORD sr;
        exter_ack();
        __asm__ volatile("move.w %%sr,%0" : "=d"(sr) : : "memory");
        for (;;) {
            /* Claimed at this level, run at level 2, the next decided back at
             * this level: a nested tick never sees a decided run unclaimed. */
            rt_irq0_running = 1;
            ++amiga_ticks_async;
            /* Exec owns the VBlank and software interrupt vectors in an I/O window.
             * Stay at CIA level during this IRQ0 so those handlers cannot nest. */
            if (!file_io) {
                __asm__ volatile("move.w %0,%%sr" : : "d"((UWORD)((sr & ~0x0700) | 0x0200)) : "memory");
            }
            rt_irq_interrupt();
            __asm__ volatile("move.w %0,%%sr" : : "d"(sr) : "memory");
            if (irq0_check(rt_irq0_take, file_io)) {
                continue;
            }
            if (!current && irq0_check(rt_irq0_ready, file_io)) {
                current = 1;
                continue;
            }
            break;
        }
        if (current) {
            cia_key();
            return 0;
        }
    }
#endif
    rt_irq_post(8);                 /* RT_IRQ_POST_RAISES: it raises the interrupt */
    return 0;
}

static void cia_load(uint32_t divisor)
{
    uint32_t latch = amiga_ntsc ? (divisor * 3u + 2u) / 5u : (divisor * 35469u + 29829u) / 59659u;
    volatile UBYTE *cr = cia_bit == CIAICRB_TA ? &CIAB->ciacra : &CIAB->ciacrb;
    volatile UBYTE *lo = cia_bit == CIAICRB_TA ? &CIAB->ciatalo : &CIAB->ciatblo;
    volatile UBYTE *hi = cia_bit == CIAICRB_TA ? &CIAB->ciatahi : &CIAB->ciatbhi;
    *cr &= cia_bit == CIAICRB_TA ? 0xc0 : 0x80;    /* stop; keep TOD/serial bits */
    *lo = (UBYTE)latch;
    *hi = (UBYTE)(latch >> 8);
    *cr |= CIACRAF_LOAD | CIACRAF_START;          /* continuous */
}

static int timer_open(void)
{
    cia_base = (struct Library *)OpenResource((CONST_STRPTR)CIABNAME);
    if (!cia_base) {
        return 0;
    }
    cia_interrupt.is_Node.ln_Type = NT_INTERRUPT;
    cia_interrupt.is_Node.ln_Name = (char *)"TD3 PIT";
    cia_interrupt.is_Code = (void (*)(void))cia_tick;
    for (WORD bit = CIAICRB_TA; bit <= CIAICRB_TB; ++bit) {
        if (!AddICRVector(cia_base, bit, &cia_interrupt)) {
            cia_bit = bit;
            cia_load(rt_pit_divisor);
            return 1;
        }
    }
    return 0;
}

static void timer_close(void)
{
    if (cia_bit >= 0) {
        *(cia_bit == CIAICRB_TA ? &CIAB->ciacra : &CIAB->ciacrb) &= ~CIACRAF_START;
        RemICRVector(cia_base, cia_bit, &cia_interrupt);
        cia_bit = -1;
    }
}

/* The rate the game programs (ports.c, PIT channel 0's reload; 145.65 Hz on the
 * reference, docs/design.md "IRQ0 delivery"). */
void plat_timer_rate(uint32_t divisor)
{
#ifdef TD3_PLANT_NO_TIMER   /* the smoke's plant (tests/amiga_smoke.py): the rate ignored */
    (void)divisor;
#else
    if (cia_bit >= 0) {
        Disable();
        cia_load(divisor);
        Enable();
    }
#endif
}

/* PIT channel 0 from the CIA timer that stands in for it: the CIA counts its latch
 * down once per tick, the PIT (mode 3, as the game programs it) its divisor down by
 * two twice per tick. Channel 2 (the seed mix at 0C850 reads 42h once, unlatched;
 * ports.c keeps its gate off): a PC holds whatever count the BIOS left there, so it
 * answers from the beam position, a value that differs from run to run as a PC's
 * does (INFERRED: only the seed mix reads it). Channel 1 stops. */
uint16_t plat_pit_count(uint32_t ch)
{
    if (ch == 2) {
        return (uint16_t)*(volatile ULONG *)0xdff004;
    }
    if (ch != 0 || cia_bit < 0) {
        rt_stop("PIT count without the CIA timer (channel)", ch, 0);
    }
    volatile UBYTE *lo = cia_bit == CIAICRB_TA ? &CIAB->ciatalo : &CIAB->ciatblo;
    volatile UBYTE *hi = cia_bit == CIAICRB_TA ? &CIAB->ciatahi : &CIAB->ciatbhi;
    uint32_t divisor = rt_pit_divisor;
    uint32_t latch = amiga_ntsc ? (divisor * 3u + 2u) / 5u : (divisor * 35469u + 29829u) / 59659u;
    UBYTE h, l;
    do {
        h = *hi;
        l = *lo;
    } while (h != *hi);
    uint32_t left = (uint32_t)(h << 8 | l);         /* CIA counts this tick still has */
    uint32_t count = (2u * left * divisor / (latch ? latch : 1)) % divisor;
    return (uint16_t)(count & ~1u);
}

/* VGA input status from the beam, around the 200-line display window: bit 0 in the
 * vertical and the horizontal blank, bit 3 only in a 4-line retrace pulse 12 lines after
 * the display, as mode 13h's 2-line retrace 12 of its 49 blank lines in. The palette load
 * (0C15:0ADE) waits for bit 0 without bit 3 over 6 reads: the reference reads 05h there
 * 103,055 times and 0Dh 34 (MEASURED, ports.csv of drive25k); bit 3 through the whole
 * vertical blank left it only the horizontal blank, 14 fields a fade step on a1200-030. */
uint8_t plat_vga_status(void)
{
    ULONG beam = *(volatile ULONG *)0xdff004;       /* VPOSR:VHPOSR */
    UWORD v = (UWORD)((beam >> 8) & 0x1ff), h = (UWORD)(beam & 0xff);
    UWORD top = AMIGA_TOP_LINE;
    UWORD end = (UWORD)(top + 200);
    int vblank = v < top || v >= end;
    int retrace = v >= end + 12 && v < end + 16;
    return (uint8_t)((retrace ? 0x08 : 0) | (vblank || h < 0x38 || h >= 0xd8 ? 0x01 : 0));
}

/* The OPL status (388h, RT_DEV_OPL_TIMERS) answers at once: the model's value (ports.c). */
uint8_t plat_dsp_status(uint32_t port, uint32_t value)
{
    (void)port;
    return (uint8_t)value;
}

/* No Sound Blaster DSP (port_config.h RT_DEV_DSP 0): a block is a loud stop. */
void plat_sb_block(uint32_t linear, uint32_t length, uint32_t rate)
{
    (void)rate;
    rt_stop("Sound Blaster block without a DSP (linear, length)", linear, length);
}

void plat_sb_halt(void)
{
    rt_stop("Sound Blaster halt without a DSP", 0, 0);
}

/* A free run delivers IRQ0 from the CIA timer: rt_joystick_tick_read stays 0, so the
 * runtime never calls this. */
void plat_joystick_tick(uint32_t read)
{
    rt_stop("joystick tick replay in a free run (read)", read, 0);
}

/* No effect capture (port_config.h RT_OPL_CAPTURE 0). */
int plat_sfx_wanted(uint8_t id)
{
    rt_stop("effect capture without one (id)", id, 0);
}

void plat_sfx_captured(void)
{
    rt_stop("effect capture without one", 0, 0);
}

/* The field task: the next field's Paula commands from the OPL registers (Audio.cpp). */
extern void amiga_audio_service(void);
void plat_service(void)
{
    amiga_audio_service();
}

/* Shell start: the Shell's output; Workbench start: none. */
void plat_console(const void *buffer, uint32_t length)
{
    amiga_console_bytes += length;
    amiga_io_begin();
    BPTR out = Output();
    if (out && length) {
        Write(out, (APTR)buffer, (LONG)length);
    }
    amiga_io_end();
}

void plat_log(const char *line)
{
    LONG n = 0;
    while (line[n]) {
        if (n < (LONG)sizeof amiga_last_log - 1) {
            amiga_last_log[n] = line[n];
        }
        ++n;
    }
    amiga_last_log[n < (LONG)sizeof amiga_last_log - 1 ? n : (LONG)sizeof amiga_last_log - 1] = 0;
    amiga_io_begin();
    BPTR out = Output();
    if (out) {
        Write(out, (APTR)line, n);
        Write(out, (APTR)"\n", 1);
    }
    amiga_io_end();
}

/* Workbench start: the program's own drawer becomes the current directory (a
 * Shell's is its own). The tool's name may hold a path relative to its lock: the
 * drawer is the tool file's parent (X-Wing 7b3ab9d). */
static BPTR wb_old_dir = 0;
static BPTR wb_dir = 0;

static int wb_drawer(void)
{
    struct WBArg *tool = amiga_wb_startup->sm_ArgList;
    wb_old_dir = CurrentDir(tool->wa_Lock);
    BPTR file = Lock((CONST_STRPTR)tool->wa_Name, ACCESS_READ);
    if (file) {
        wb_dir = ParentDir(file);
        UnLock(file);
    }
    if (!wb_dir) {
        plat_log("TD3 cannot find its drawer");
        return 0;
    }
    CurrentDir(wb_dir);
    return 1;
}

/* The player's options (README "Running"): TD2, the Test Drive II sound effects. From a Shell
 * ReadArgs, so the keyword is case-insensitive and `?` prompts with the template; from
 * Workbench the icon's tool types (the project icon's when Workbench passed one, else the
 * tool's own), as Secret Weapons of the Luftwaffe's TFH. */
#define SHELL_TEMPLATE "TD2/S"
enum { ARG_TD2, ARG_COUNT };
static int option_td2 = 0;
struct Library *IconBase = 0;

static int shell_options(void)
{
    LONG values[ARG_COUNT] = {0};
    struct RDArgs *args = ReadArgs((CONST_STRPTR)SHELL_TEMPLATE, values, 0);
    if (!args) {
        plat_log("TD3 usage: Td3 [TD2]");
        return 0;
    }
    option_td2 = values[ARG_TD2] != 0;
    FreeArgs(args);
    return 1;
}

static void wb_options(void)
{
    IconBase = OpenLibrary((CONST_STRPTR)"icon.library", 37);
    if (!IconBase) return;
    struct WBArg *named = &amiga_wb_startup->sm_ArgList[amiga_wb_startup->sm_NumArgs - 1];
    BPTR old = CurrentDir(named->wa_Lock);
    struct DiskObject *icon = GetDiskObject((STRPTR)named->wa_Name);
    if (icon) {
        option_td2 = FindToolType((STRPTR *)icon->do_ToolTypes, (STRPTR)"TD2") != 0;
        FreeDiskObject(icon);
    }
    CurrentDir(old);
    CloseLibrary(IconBase);
    IconBase = 0;
}

/* The TD2 option's samples, the installer's copies in the drawer TD2 of the game directory
 * (tools/install-data): each file read into temporary public memory before the takeover;
 * Audio.cpp keeps only their Chip copies. Any missing or unreadable: the FM effects. */
extern int amiga_audio_td2_sample(uint8_t k, const uint8_t *file, uint32_t size);
extern int amiga_audio_td2_ready(void);
static void load_td2(void)
{
    char name[32];
    int ok = 1;
    for (uint8_t k = 0; ok && k < TD2_SOUNDS; ++k) {
        const char *n = td2_names[k];
        LONG i = 0;
        const char *dir = "TD2/";
        while (dir[i]) name[i] = dir[i], ++i;
        for (LONG j = 0; n[j] && i < (LONG)sizeof name - 1; ++j) name[i++] = n[j];
        name[i] = 0;
        ok = 0;
        BPTR f = Open((CONST_STRPTR)name, MODE_OLDFILE);
        if (!f) break;
        Seek(f, 0, OFFSET_END);
        LONG size = Seek(f, 0, OFFSET_BEGINNING);
        if (size > 0 && size < 70000) {
            uint8_t *file = AllocMem((ULONG)size, MEMF_ANY);
            if (file) {
                if (Read(f, file, size) == size) ok = amiga_audio_td2_sample(k, file, (uint32_t)size);
                FreeMem(file, (ULONG)size);
            }
        }
        Close(f);
    }
    plat_log(ok && amiga_audio_td2_ready() ? "TD3 sound TD2" : "TD3 TD2 sound files unavailable; sound FM");
}

int amiga_guest_open(void)
{
    DOSBase = (struct DosLibrary *)OpenLibrary((CONST_STRPTR)"dos.library", 39);
    if (!DOSBase) {
        return 0;
    }
    if (amiga_wb_startup && !wb_drawer()) {
        return 0;
    }
    if (amiga_wb_startup) {
        wb_options();
    } else if (!shell_options()) {
        return 0;
    }
    if (option_td2) {
        load_td2();
    }
    if (!dispatch_count) {
        plat_log("TD3_EMPTY no translated program");
        return 0;
    }
    /* The gameport's stick A (port 2's digital joystick, Input.cpp): the game reads
     * it once Ctrl-J turns joystick steering on (docs/source-inventory.md). */
    rt_joystick = 1;
    /* Guest RAM and the state block below it; Fast RAM when present. */
    guest_block = (uint8_t *)AllocMem(RT_STATE_BYTES + RT_GUEST_BYTES + RT_EMS_BYTES, MEMF_ANY | MEMF_CLEAR);
    guest_stack = (uint8_t *)AllocMem(GUEST_STACK_BYTES, MEMF_ANY);
    if (!guest_block || !guest_stack) {
        plat_log("TD3 not enough memory");
        return 0;
    }
    plat_log("TD3 guest start");
    if (amiga_guest_start(guest_block) != -1) {
        amiga_guest_ended = 1;
        return 0;           /* a loud stop in the start, logged; close() unwinds */
    }
    if (!timer_open()) {
        plat_log("TD3 no CIA-B timer");
        return 0;
    }
    return 1;
}

long amiga_guest_run(void)
{
    long code = amiga_guest_call(guest_stack + GUEST_STACK_BYTES);
    amiga_guest_ended = 1;
    return code;
}

void amiga_guest_close(void)
{
    timer_close();
    rt_dos_close();
    for (int32_t k = 0; k < MAX_FILES; ++k) {
        if (files[k]) {
            plat_close(k);
        }
    }
    if (guest_stack) {
        FreeMem(guest_stack, GUEST_STACK_BYTES);
        guest_stack = 0;
    }
    if (guest_block) {
        FreeMem(guest_block, RT_STATE_BYTES + RT_GUEST_BYTES + RT_EMS_BYTES);
        guest_block = 0;
    }
    if (DOSBase && amiga_wb_startup) {
        CurrentDir(wb_old_dir);
        if (wb_dir) {
            UnLock(wb_dir);
            wb_dir = 0;
        }
    }
    if (DOSBase) {
        CloseLibrary((struct Library *)DOSBase);
        DOSBase = 0;
    }
}
