#ifndef AMP_PFS_H
#define AMP_PFS_H

/* A PFS directory read uses little-endian 32-bit fields and 64 KiB blocks. */
enum { PFS_BLOCK = 65536, PFS_MAX_NAME = 255 };
typedef struct {
    unsigned type;
    unsigned length;
    const unsigned char *name;
} PfsEntry;

/* Positive means record length, zero means zero padding, -1 means malformed. */
int pfs_record(const unsigned char *data, unsigned available, PfsEntry *entry);
#endif
