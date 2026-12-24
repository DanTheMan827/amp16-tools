#ifndef AMP_IO_H
#define AMP_IO_H

#include "platform.h"

int is_file(const char *path);
long read_file(const char *path, char *buf, long capacity);
void report(const char *name, const char *message);
int commit(DataArray *unlock, DataArray *campaign, DataArray *world, DataNode *nodes);
/* Remove node i and release the array it held. Returns 0 if out of memory. */
int remove_node(DataArray *a, int i);

#endif
