/* The runtime's EXEC of TD3.EXE on the host, for tools/exepack_check.py: runs the vendored
 * src/runtime/machine.c rt_start (with src/port/) on the installed TD3.EXE and writes the
 * guest's first MiB, read back through the runtime's rd8, then the entry registers as
 * "name value" lines. Only the platform's file calls are real here; the other runtime
 * modules and the generated program are link-only placeholders (tools/exepack_stubs.c),
 * since rt_start reaches none of them on the EXEC path.
 * Usage: exepack_dump DIR OUT.bin, where DIR holds TD3.EXE. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "runtime.h"
#include "platform.h"

static const char *dir;
static FILE *files[4];

int32_t plat_open(const char *path, int32_t mode)
{
    char full[4096];
    (void)mode;
    snprintf(full, sizeof full, "%s/%s", dir, path);
    for (int32_t k = 0; k < 4; ++k) {
        if (!files[k]) {
            files[k] = fopen(full, "rb");
            return files[k] ? k : -1;
        }
    }
    return -1;
}

int32_t plat_read(int32_t h, void *buffer, uint32_t length)
{
    return (int32_t)fread(buffer, 1, length, files[h]);
}

int32_t plat_seek(int32_t h, int32_t offset, int32_t whence)
{
    fseek(files[h], offset, whence == 0 ? SEEK_SET : whence == 1 ? SEEK_CUR : SEEK_END);
    return (int32_t)ftell(files[h]);
}

void plat_close(int32_t h)
{
    fclose(files[h]);
    files[h] = 0;
}

void *plat_alloc(uint32_t bytes) { return calloc(1, bytes); }
void plat_free(void *memory) { free(memory); }
void plat_log(const char *line) { fprintf(stderr, "%s\n", line); }
void plat_exit(int32_t code) { exit(code ? 3 : 0); }

int main(int argc, char **argv)
{
    if (argc != 3) {
        fprintf(stderr, "usage: exepack_dump DIR OUT.bin\n");
        return 2;
    }
    dir = argv[1];
    uint8_t *mem = calloc(1, RT_GUEST_BYTES + RT_STATE_BYTES + 16);
    rt_start(mem);
    FILE *out = fopen(argv[2], "wb");
    for (uint32_t a = 0; a < 0x100000; ++a) {
        fputc(rd8(a), out);
    }
    fclose(out);
    printf("ax %04x\nbx %04x\ncx %04x\ndx %04x\nsi %04x\ndi %04x\nbp %04x\nsp %04x\n",
           rt_r.ax, rt_r.bx, rt_r.cx, rt_r.dx, rt_r.si, rt_r.di, rt_r.bp, rt_r.sp);
    printf("cs %04x\nip %04x\nss %04x\nds %04x\nes %04x\nflags %04x\n", rt_entry_cs, rt_entry_ip,
           G_SS, G_DS, G_ES, rt_flags_word());
    return 0;
}
