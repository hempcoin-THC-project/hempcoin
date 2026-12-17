/* Independent check of a THC vault signature, for custody providers.
 * Reads one line: <pubkey hex> <message hex> <signature hex> and verifies the ML-DSA-44 signature (FIPS 204, pure,
 * external) over the message with the context string "THC quantum vault v1". Prints VALID or INVALID.
 * Uses the PQClean ML-DSA-44 code shipped in src/crypto/mldsa44 (the same code the node uses). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "api.h"
static size_t unhex(const char* h, unsigned char* out, size_t max) {
    size_t n = strlen(h) / 2; if (n > max) return 0;
    for (size_t i = 0; i < n; i++) { unsigned v; if (sscanf(h + 2 * i, "%2x", &v) != 1) return 0; out[i] = (unsigned char)v; }
    return n;
}
int main(void) {
    static char pk_h[8192], m_h[8192], s_h[16384];
    static unsigned char pk[4096], m[4096], s[8192];
    const char* ctx = "THC quantum vault v1";
    while (scanf("%8191s %8191s %16383s", pk_h, m_h, s_h) == 3) {
        size_t pkl = unhex(pk_h, pk, sizeof pk), ml = unhex(m_h, m, sizeof m), sl = unhex(s_h, s, sizeof s);
        int ok = pkl == 1312 && sl == 2420 &&
                 PQCLEAN_MLDSA44_CLEAN_crypto_sign_verify_ctx(s, sl, m, ml, (const unsigned char*)ctx, strlen(ctx), pk) == 0;
        puts(ok ? "VALID" : "INVALID");
    }
    return 0;
}
