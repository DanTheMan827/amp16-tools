#ifndef AMP_TEXT_H
#define AMP_TEXT_H

#include "platform.h"

static inline size_t slen(const char *s) { size_t n = 0; while (s[n]) n++; return n; }
static inline char *scat(char *d, const char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

#endif
