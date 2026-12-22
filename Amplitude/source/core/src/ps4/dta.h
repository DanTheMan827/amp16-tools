#ifndef AMP_PS4_DTA_H
#define AMP_PS4_DTA_H

/* Prefixes of the native DataResource and string objects. */
typedef struct { void *vtable; const char *path; } DtaResource;
typedef struct { void *vtable; const char *text; } DtaPath;
typedef unsigned long long DtaTime;
_Bool amp_dta(DtaResource *, const char *, DtaPath *, unsigned char *, DtaTime *);
#endif
