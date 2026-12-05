/* Prints src/port/'s reference-machine constants and entry tables as "name value" lines,
 * for tools/port_check.py: built on the host with -Isrc/port, so the values checked are the
 * ones the runtime compiles. */
#include <stdio.h>
#include <stdint.h>

#ifndef RT_ALIGNED
#define RT_ALIGNED
#endif
#include "port_config.h"
#define RT_PORT_DATA_MACHINE
#define RT_PORT_DATA_VIDEO
#include "port_data.c"

#define N(x) printf(#x " %x\n", (unsigned)(x))

int main(void)
{
    N(RT_ENV_SEG); N(RT_ENV_PARAS); N(RT_TOP_SEG); N(RT_PARENT_PSP); N(RT_PSP_HANDLER_SEG);
    N(RT_PSP_INT22_SEG); N(RT_PSP_INT22_OFF); N(RT_PSP_INT23_OFF); N(RT_PSP_INT24_OFF);
    N(RT_PSP_SAVED_SP); N(RT_PSP_SAVED_SS); N(RT_EXEC_BP); N(RT_EXEC_FLAGS); N(RT_DOS_SDA);
    N(RT_MEDIA_SEG); N(RT_MEDIA_OFF); N(RT_MEDIA_BYTE); N(RT_DRIVE_CLUSTER_SECTORS);
    N(RT_DRIVE_SECTOR_BYTES); N(RT_DRIVE_CLUSTERS); N(RT_BIOS_INT08_SEG); N(RT_BIOS_INT08_OFF);
    N(RT_BIOS_INT74_SEG); N(RT_BIOS_INT74_OFF); N(RT_IRQ_SS); N(RT_IRQ_SP); N(RT_PIC_MASK);
    printf("RT_PORT_MCB_NAME");
    for (int k = 0; k < 8; ++k) printf(" %02x", (uint8_t)RT_PORT_MCB_NAME[k]);
    printf("\nenvironment");
    for (size_t k = 0; k < sizeof environment; ++k) printf(" %02x", (uint8_t)environment[k]);
    printf("\n");
    for (size_t k = 0; k < sizeof vectors / sizeof vectors[0]; ++k)
        printf("vector %02x %04x:%04x\n", vectors[k].vector, vectors[k].seg, vectors[k].off);
    for (size_t k = 0; k < sizeof bda / sizeof bda[0]; ++k) {
        printf("bda %03x", bda[k].at);
        for (int j = 0; j < bda[k].n; ++j) printf(" %02x", bda[k].bytes[j]);
        printf("\n");
    }
    printf("attr_palette");
    for (int k = 0; k < 17; ++k) printf(" %02x", attr_palette[k]);
    printf("\n");
    return 0;
}
