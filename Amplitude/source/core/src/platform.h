#ifndef AMP_PLATFORM_H
#define AMP_PLATFORM_H

#if defined(AMP_PS3) == defined(AMP_PS4)
#error Define exactly one of AMP_PS3 and AMP_PS4
#elif defined(AMP_PS3)
#include "ps3/engine.h"
#else
#include "ps4/engine.h"
#endif

#endif
