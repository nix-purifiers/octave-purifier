#ifndef OCTAVE_PROJECT_NATIVE_H
#define OCTAVE_PROJECT_NATIVE_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif
int native_init(void);
int native_answer(int value);
int native_origin(const char *name, char *out, size_t size);
#ifdef __cplusplus
}
#endif

#endif
