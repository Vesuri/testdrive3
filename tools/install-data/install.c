/* Adapted from Secret Weapons of the Luftwaffe tools/install-data/install.c at 05b56c9 (manifest/references.tsv). */
/* Native installer helper for the Test Drive II sound effects: copies the sampled effects
 * and the engine sample from the user's installed Amiga Test Drive II (Accolade, 1989) into a
 * new drawer for Td3's TD2 option (design "Sound", open work 4). The DOS Test Drive II has no
 * such files: its sound is the PC speaker.
 *
 * The source is the Test Drive II drawer (with data/sfx and data/cars, as the WHDLoad install
 * has them) or its data drawer. Every file is checked by size and SHA-256 before anything is
 * written. The destination must be new; on any failure the files created are removed. */
#include "io.h"
#include "sha256.h"
#include <string.h>

struct donor { const char *dir, *name; uint32_t size; unsigned char sha[32]; };
#ifdef TD3_INSTALL_GAME
static const struct donor files[] = {
#include "game_hashes.h"
};
#else
/* The owner's Amiga Test Drive II (manifest/donor-sound.sha256), shasum -a 256. */
static const struct donor files[] = {
    {"sfx", "crash", 16096UL, {0x75,0x6d,0x68,0xeb,0x81,0xf2,0xf0,0x8c,0x54,0x04,0x9a,0x84,0xfd,0xef,0x8d,0x62,
                               0xca,0x17,0xef,0x13,0x22,0x87,0x58,0xf6,0xf4,0x45,0x70,0x22,0x79,0xe9,0x0a,0xa7}},
    {"sfx", "shortcrash", 5150UL, {0x85,0x9d,0x7f,0x3d,0xf4,0x27,0x8e,0x1d,0x09,0x50,0x9e,0xfc,0x2c,0xad,0xbd,0x3e,
                                   0xbd,0x13,0x66,0x1f,0xa5,0xbe,0x75,0x2f,0xb8,0x6e,0x14,0xfb,0x7f,0x41,0x9c,0xfb}},
    {"sfx", "Bump", 346UL, {0x55,0x4c,0xe6,0x2c,0x16,0x84,0x82,0xe5,0x91,0x68,0x23,0x1a,0xc0,0xd3,0xae,0xf4,
                            0x6f,0xe2,0x7e,0x0a,0x79,0xb6,0xd2,0x41,0x31,0x7d,0xe2,0x37,0x91,0x4f,0x77,0x6a}},
    {"sfx", "Squeal", 910UL, {0xac,0xcd,0xaf,0xdc,0x9c,0xd3,0x50,0x3d,0xdf,0x6c,0x8f,0x2f,0x13,0xc2,0x05,0x22,
                              0xde,0xb4,0x5f,0x30,0x0f,0x0c,0x3d,0x14,0xab,0x89,0x47,0xd6,0x01,0x1b,0xf0,0x4c}},
    {"sfx", "radar", 3360UL, {0xb1,0xa1,0x45,0xea,0x65,0xa9,0xb9,0xba,0x11,0xac,0x40,0x2e,0xf4,0xce,0x4b,0x0d,
                              0x4a,0xf4,0x4e,0x5f,0x34,0xc0,0x00,0x51,0xe1,0xae,0x06,0x1f,0x10,0x85,0xb4,0xdc}},
    {"sfx", "siren", 30UL, {0x73,0xa2,0x5a,0xac,0xe0,0xa6,0x91,0xd4,0x5c,0xaf,0x33,0x23,0x45,0xf0,0x15,0xca,
                            0xf6,0x7c,0xac,0xbe,0xe8,0x4c,0x2e,0xec,0x19,0x5b,0xa8,0x79,0x0a,0x3e,0xa8,0x12}},
    {"cars", "f40engine", 1578UL, {0x46,0x5e,0x66,0x22,0x97,0xb6,0x64,0x2a,0x20,0x78,0x69,0xb9,0xac,0x4b,0x8b,0x7d,
                                   0x47,0xad,0x7f,0x80,0xeb,0x6d,0x27,0x59,0xb2,0xee,0x65,0xd9,0xab,0xaf,0xa6,0xce}},
};
#endif
#define FILES (sizeof files / sizeof files[0])

static unsigned char buffer[4096];
static char source_path[FILES][512];
static int created[FILES];

static int path(char *out, const char *dir, const char *name)
{
    unsigned n = strlen(dir), m = strlen(name);
    if (!n || n + m + 2 > 512) return 0;
    memcpy(out, dir, n);
    if (out[n - 1] != ':' && out[n - 1] != '/') out[n++] = '/';
    memcpy(out + n, name, m + 1);
    return 1;
}

/* source/dir/name or source/data/dir/name. */
static int find(char *out, const char *source, const struct donor *d, int verify)
{
    char sub[512], rel[64];
    if (!d->dir || verify) return path(out, source, d->name) && io_exists(out);
    unsigned k = strlen(d->dir);
    memcpy(rel, d->dir, k);
    rel[k] = '/';
    memcpy(rel + k + 1, d->name, strlen(d->name) + 1);
    if (path(out, source, rel) && io_exists(out)) return 1;
    if (path(sub, source, "data") && path(out, sub, rel) && io_exists(out)) return 1;
    return 0;
}

static int check(const char *file, const struct donor *d)
{
    File f = {0};
    SHA256 sha;
    unsigned char hash[32];
    int ok = 0;
    if (!io_open(&f, file, 0)) goto done;
#ifdef TD3_INSTALL_GAME
    if (f.size == d->size + 1 && strlen(d->name) == 12 && !memcmp(d->name, "PLAYDISK.DAT", 12)) {
        /* The game saves the selected car at A6h and adds one byte. Hash the
         * unchanged catalogue with the car index reset to its default. */
        if (!io_read(&f, buffer, d->size) || buffer[0xA6] > 2) goto done;
        buffer[0xA6] = 0;
        sha_init(&sha);
        sha_update(&sha, buffer, d->size);
    } else
#endif
    {
        if (f.size != d->size) goto done;
        sha_init(&sha);
        while (f.pos < f.size) {
            uint32_t n = f.size - f.pos;
            if (n > sizeof buffer) n = sizeof buffer;
            if (io_cancelled() || !io_read(&f, buffer, n)) goto done;
            sha_update(&sha, buffer, n);
        }
    }
    sha_final(&sha, hash);
    ok = !memcmp(hash, d->sha, 32);
done:
    io_close(&f);
    return ok;
}

static int copy(const char *from, const char *to)
{
    File in = {0}, out = {0};
    int ok = 0;
    if (!io_open(&in, from, 0) || !io_open(&out, to, 1)) goto done;
    while (in.pos < in.size) {
        uint32_t n = in.size - in.pos;
        if (n > sizeof buffer) n = sizeof buffer;
        if (io_cancelled() || !io_read(&in, buffer, n) || !io_write(&out, buffer, n)) goto done;
    }
    ok = io_close(&out);
done:
    io_close(&out);
    io_close(&in);
    return ok;
}

int install_data(const char *source, const char *dest, const char *temp)
{
    char target[512];
    unsigned k;
    int made = 0, ok = 0;
    int verify = strlen(temp) == 6 && !memcmp(temp, "VERIFY", 6);
    if (!verify && io_exists(dest)) {
        io_message("Destination exists; refusing to replace files.");
        return 20;
    }
    for (k = 0; k < FILES; ++k) {
        created[k] = 0;
        if (io_cancelled()) return 20;
        if (!find(source_path[k], source, &files[k], verify) || !check(source_path[k], &files[k])) {
#ifdef TD3_INSTALL_GAME
            io_message("Missing or unsupported DOS game file. Run SETUP for VGA/MCGA and Ad Lib/Sound Blaster.");
#else
            io_message("Missing or unsupported sound file. Select the Amiga Test Drive II drawer.");
            io_message("The DOS version has no sampled sounds.");
#endif
            io_message(files[k].name);
            return 20;
        }
    }
    if (verify) return 0;
    if (!io_mkdir(dest)) goto done;
    made = 1;
    for (k = 0; k < FILES; ++k) {
        if (!path(target, dest, files[k].name)) goto done;
        created[k] = 1;
        if (!copy(source_path[k], target) || !check(target, &files[k])) goto done;
    }
    ok = 1;
    io_message("Copied and checked the files.");
done:
    if (!ok) {
        for (k = 0; k < FILES; ++k)
            if (created[k] && path(target, dest, files[k].name)) io_remove(target);
        if (made) io_remove(dest);
        io_message("Copy failed or cancelled; existing installations were not changed.");
    }
    return ok ? 0 : 20;
}
