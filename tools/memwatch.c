/* Adapted from Ultima Underworld tests/memwatch.c at be7b027 (manifest/references.tsv), which copied it from Wing Commander 2's. */
/* Adapted: no VGA window watch, dead PUSHF word or read-modify-write rule (Ultima Underworld's). */
/* Memory-access filter for tests/host_run.py: Unicorn memory hooks in C that
 * pass an access to the Python hook only when a byte it touches is one the
 * host run's checks act on, so Python sees exactly the accesses it acts on
 * (a superset: the Python hooks keep their own tests).
 *
 * Reads: a machine byte (host_run.machine_ranges), a byte the IRQ monitor
 * marks with any of `rbits` (irq_monitor.WRITTEN: a handler-written byte).
 * Writes: a masked dead-stack byte, a byte the monitor marks with any of `wbits`
 * (ACCESSED; BUFFER, a byte a handler read through a runtime-class pointer).
 * Inside a delivered handler (`all`) every access goes to Python. Inside a service (`svc`, main
 * level) an access passed only for the monitor's bits is counted in svc_hits instead (the
 * monitor records services' accesses, it does not check them: tests/irq_monitor.py).
 * Guest memory is reversed: linear byte a is at address top - a. */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef bool (*mem_cb)(void *uc, int type, uint64_t addr, int size, int64_t value, void *user);

struct watch {
    uint64_t top;
    uint64_t size;              /* guest bytes */
    const uint8_t *mon;         /* the monitor's mask, NULL before its layout */
    const uint8_t *machine;
    const uint8_t *dead;        /* masked dead-stack bytes */
    mem_cb read_cb;
    mem_cb write_cb;
    int64_t all;
    int64_t rbits, wbits;
    int64_t seen[2], passed[2]; /* reads, writes */
    int64_t svc;
    int64_t svc_hits[2];        /* reads, writes */
};

bool watch_read(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    uint64_t lin = w->top - addr - (uint64_t)size + 1;
    ++w->seen[0];
    if (!w->all) {
        bool hit = false, mon = false;
        for (int k = 0; k < size && !hit; ++k) {
            uint64_t a = lin + (uint64_t)k;
            hit = a < w->size && w->machine[a];
            mon = mon || (a < w->size && w->mon && (w->mon[a] & w->rbits));
        }
        if (!hit && mon && w->svc) {
            ++w->svc_hits[0];
            return true;
        }
        if (!hit && !mon) {
            return true;
        }
    }
    ++w->passed[0];
    return w->read_cb(uc, type, addr, size, value, NULL);
}

bool watch_write(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    uint64_t lin = w->top - addr - (uint64_t)size + 1;
    ++w->seen[1];
    if (!w->all) {
        bool hit = false, mon = false;
        for (int k = 0; k < size && !hit; ++k) {
            uint64_t a = lin + (uint64_t)k;
            hit = a < w->size && w->dead[a];
            mon = mon || (a < w->size && w->mon && (w->mon[a] & w->wbits));
        }
        if (!hit && mon && w->svc) {
            ++w->svc_hits[1];
            return true;
        }
        if (!hit && !mon) {
            return true;
        }
    }
    ++w->passed[1];
    return w->write_cb(uc, type, addr, size, value, NULL);
}
