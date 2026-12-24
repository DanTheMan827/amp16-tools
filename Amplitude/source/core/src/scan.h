#ifndef AMP_SCAN_H
#define AMP_SCAN_H

#include "platform.h"
#include "registration.h"

/* Register every song folder. Returns 1 only when the whole directory was
 * listed, so a refresh can safely remove songs it did not see. */
int scan(DataArray *world, DataArray *unlock, DataArray *campaign, Refresh *refresh);

#endif
