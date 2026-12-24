#ifndef AMP_DTA_H
#define AMP_DTA_H

/* Prefixes of the native DataResource and string objects. Both platforms
 * start with a vtable pointer followed by the path or text pointer. */
typedef struct { void *vtable; const char *path; } DtaResource;
typedef struct { void *vtable; const char *text; } DtaPath;
typedef unsigned long long DtaTime;
_Bool amp_dta(DtaResource *, const char *, DtaPath *, unsigned char *, DtaTime *);

/* FileStream size, its 512-byte name field and the compiled file suffix. */
#ifdef AMP_PS3
#define DTA_STREAM_SIZE 0x230
#define DTA_STREAM_NAME 0x1c
#define DTA_COMPILED "_dta_ps3"
#else
#define DTA_STREAM_SIZE 0x250
#define DTA_STREAM_NAME 0x30
#define DTA_COMPILED "_dta_ps4"
#endif

#endif
