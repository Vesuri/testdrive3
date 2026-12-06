/* Adapted from Ultima Underworld tests/memwatch.c at be7b027 (manifest/references.tsv), which copied it from Wing Commander 2's. */
/* Adapted: no IRQ monitor mask yet (tests/host_run.py runs without one), no VGA window
 * watch and no read-modify-write rule (both Ultima Underworld's). */
/* Memory-access filter for tests/host_run.py: Unicorn memory hooks in C that
 * pass an access to the Python hook only when a byte it touches is one the
 * host run's checks act on, so Python sees exactly the accesses it acts on
 * (a superset: the Python hooks keep their own tests).
 *
 * Reads: a machine byte (host_run.machine_ranges).
 * Writes: a masked dead-stack byte.
 * Guest memory is reversed: linear byte a is at address top - a. */
#include <stdbool.h>
#include <stdint.h>

typedef bool (*mem_cb)(void *uc, int type, uint64_t addr, int size, int64_t value, void *user);

struct watch {
    uint64_t top;
    uint64_t size;              /* guest bytes */
    const uint8_t *machine;
    const uint8_t *dead;        /* masked dead-stack bytes */
    mem_cb read_cb;
    mem_cb write_cb;
    int64_t seen[2], passed[2]; /* reads, writes */
};

bool watch_read(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    uint64_t lin = w->top - addr - (uint64_t)size + 1;
    ++w->seen[0];
    bool hit = false;
    for (int k = 0; k < size && !hit; ++k) {
        uint64_t a = lin + (uint64_t)k;
        hit = a < w->size && w->machine[a];
    }
    if (!hit) {
        return true;
    }
    ++w->passed[0];
    return w->read_cb(uc, type, addr, size, value, 0);
}

bool watch_write(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    uint64_t lin = w->top - addr - (uint64_t)size + 1;
    ++w->seen[1];
    bool hit = false;
    for (int k = 0; k < size && !hit; ++k) {
        uint64_t a = lin + (uint64_t)k;
        hit = a < w->size && w->dead[a];
    }
    if (!hit) {
        return true;
    }
    ++w->passed[1];
    return w->write_cb(uc, type, addr, size, value, 0);
}
