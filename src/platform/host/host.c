/* Adapted from Ultima Underworld src/platform/host/host.c at be7b027 (manifest/references.tsv): no pointer sprites. */
/* Host platform entry and the C library pieces gcc may call. */
#include <stddef.h>
#include <stdint.h>
#include "runtime.h"
#include "platform.h"

void rt_run_guest(void);

/* Guest RAM and the state block of the harness memory map (tests/host_run.py BLOCK). */
#define HOST_BLOCK ((uint8_t *)0x00400000)

void host_main(void)
{
    if (!dispatch_count) {
        plat_log("TD3_EMPTY no translated program");
        plat_exit(0);
    }
    rt_start(HOST_BLOCK);
    rt_run_guest();
    rt_stop("guest returned from its entry", 0, 0);
}

void *memcpy(void *d, const void *s, size_t n)
{
    uint8_t *p = d;
    const uint8_t *q = s;
    while (n--) {
        *p++ = *q++;
    }
    return d;
}

void *memset(void *d, int c, size_t n)
{
    uint8_t *p = d;
    while (n--) {
        *p++ = (uint8_t)c;
    }
    return d;
}

void *memmove(void *d, const void *s, size_t n)
{
    uint8_t *p = d;
    const uint8_t *q = s;
    if (p < q) {
        while (n--) {
            *p++ = *q++;
        }
    } else {
        while (n--) {
            p[n] = q[n];
        }
    }
    return d;
}

int memcmp(const void *a, const void *b, size_t n)
{
    const uint8_t *p = a, *q = b;
    for (; n; --n, ++p, ++q) {
        if (*p != *q) {
            return *p - *q;
        }
    }
    return 0;
}
