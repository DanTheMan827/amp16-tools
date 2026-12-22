#include "pfs.h"

static unsigned le32(const unsigned char *p) {
    return p[0] | ((unsigned)p[1] << 8) | ((unsigned)p[2] << 16) |
           ((unsigned)p[3] << 24);
}

int pfs_record(const unsigned char *data, unsigned available, PfsEntry *entry) {
    if (available < 16 || le32(data + 12) == 0) {
        for (unsigned i = 0; i < available; ++i)
            if (data[i]) return -1;
        return 0;
    }

    /* Byte 0 is the file number. It is not a stable song identifier. */
    unsigned name_len = le32(data + 8);
    unsigned size = le32(data + 12);
    if (size > available || size < 24 || (size & 7) ||
        !name_len || name_len > PFS_MAX_NAME || name_len > size - 16)
        return -1;

    /* Names are length-delimited. Never read a terminator outside a record. */
    for (unsigned i = 0; i < name_len; ++i)
        if (!data[16+i] || data[16+i] == '/') return -1;
    entry->type = le32(data + 4);
    entry->length = name_len;
    entry->name = data + 16;
    return (int)size;
}
