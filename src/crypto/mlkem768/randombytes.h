#ifndef THC_MLKEM_RANDOMBYTES_H
#define THC_MLKEM_RANDOMBYTES_H
/* THC: no system randomness inside the vendored code. Callers use the _derand
 * functions with coins from the node's own strong RNG. The plain functions fail. */
#include <stddef.h>
#include <stdint.h>
#define randombytes thcpqk_randombytes
int randombytes(uint8_t *output, size_t n);
#endif
