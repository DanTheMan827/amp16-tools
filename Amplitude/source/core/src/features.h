#ifndef AMP_FEATURES_H
#define AMP_FEATURES_H

/* Set any switch to 0 and rebuild to omit that component from Load Loose Files.
 * Use the same defaults on PS3 and PS4. No option silently enables another.
 * AMP_REFRESH_SONGS needs AMP_REGISTER_SONGS. */
#define AMP_REGISTER_SONGS      1
#define AMP_LOOSE_FILES         1
#define AMP_SKIP_EMPTY_EVENTS   1
#define AMP_SOURCE_RESOURCES    1
#define AMP_TEXT_DTA            1
#define AMP_REFRESH_SONGS       1

#endif
